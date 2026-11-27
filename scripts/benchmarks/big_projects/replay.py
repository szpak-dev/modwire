import argparse
import hashlib
import time
from pathlib import Path
from statistics import median

from pydantic import BaseModel, TypeAdapter

from modwire.cli.pipeline.transport.output_reader import ExtractorBatchOutputReader
from modwire.extraction.extractors.models.parsed_source_file import ParsedSourceFile
from modwire.shared.code.models.sources.identity import FileId
from modwire.shared.values.models.value_reuse import ValueReuse
from scripts.benchmarks.big_projects.history import RunHistory


class ReplayArguments(argparse.Namespace):
    record: Path
    output: Path
    repetitions: int
    profiled: bool


class ReplayResult(BaseModel):
    profiled: bool
    input_sha256: str
    input_bytes: int
    output_sha256: str
    output_bytes: int
    decode_cpu_ms: list[float]
    encode_cpu_ms: list[float]
    median_decode_cpu_ms: float
    median_encode_cpu_ms: float


class RecordReplay:
    def run(self) -> None:
        parser = argparse.ArgumentParser(description="Replay one captured native record for CPU profiling.")
        parser.add_argument("record", type=Path)
        parser.add_argument("output", type=Path)
        parser.add_argument("--repetitions", type=int, default=9)
        parser.add_argument("--profiled", action="store_true")
        args = parser.parse_args(namespace=ReplayArguments())
        if args.repetitions < 1:
            parser.error("repetitions must be positive")
        document = args.record.read_bytes()
        reader = ExtractorBatchOutputReader()
        adapter = TypeAdapter(tuple[FileId, ParsedSourceFile])
        indexed = document.lstrip().startswith(b"{")
        value = reader.read(document, ValueReuse(indexed=indexed))
        encoded = adapter.dump_json(value, warnings="error")
        decode: list[float] = []
        encode: list[float] = []
        for _ in range(args.repetitions):
            started = time.thread_time_ns()
            value = reader.read(document, ValueReuse(indexed=indexed))
            decode.append((time.thread_time_ns() - started) / 1e6)
            started = time.thread_time_ns()
            encoded = adapter.dump_json(value, warnings="error")
            encode.append((time.thread_time_ns() - started) / 1e6)
        result = ReplayResult(
            profiled=args.profiled,
            input_sha256=hashlib.sha256(document).hexdigest(),
            input_bytes=len(document),
            output_sha256=hashlib.sha256(encoded).hexdigest(),
            output_bytes=len(encoded),
            decode_cpu_ms=decode,
            encode_cpu_ms=encode,
            median_decode_cpu_ms=median(decode),
            median_encode_cpu_ms=median(encode),
        )
        RunHistory(args.output.parent).write(args.output, result)


if __name__ == "__main__":
    RecordReplay().run()
