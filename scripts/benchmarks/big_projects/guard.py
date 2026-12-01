import os
import signal
import subprocess
import threading
import time
from pathlib import Path

from .models import Outcome, ProcessResult, ResourceSample


class ProcessGuard:
    def __init__(self, seconds: float, enforce_deadline: bool = True) -> None:
        self.seconds = seconds
        self.enforce_deadline = enforce_deadline
        self.termination_lock = threading.Lock()
        self.terminated = False

    def members(self, group: int) -> list[tuple[int, int]]:
        result = subprocess.run(["ps", "-axo", "pid=,pgid=,rss="], text=True, capture_output=True, check=True)
        return [
            (int(pid), int(rss) * 1024)
            for row in result.stdout.splitlines()
            for pid, pgid, rss in (row.split(),)
            if int(pgid) == group
        ]

    def terminate(self, group: int) -> None:
        with self.termination_lock:
            if self.terminated:
                return
            try:
                os.killpg(group, signal.SIGKILL)
            except ProcessLookupError:
                self.terminated = True
                return
            self.terminated = True

    def run(self, command: list[str], environment: dict[str, str], directory: Path) -> ProcessResult:
        started = time.perf_counter()
        outcome = Outcome.PASSED
        detail = ""
        samples: list[ResourceSample] = []
        with (directory / "stdout.log").open("x") as stdout, (directory / "stderr.log").open("x") as stderr:
            process = subprocess.Popen(
                command, env=environment, cwd=directory, stdout=stdout, stderr=stderr, start_new_session=True
            )
            timer = threading.Timer(
                max(0, self.seconds - (time.perf_counter() - started)), self.terminate, [process.pid]
            )
            if self.enforce_deadline:
                timer.start()
            try:
                while True:
                    members = self.members(process.pid)
                    elapsed = time.perf_counter() - started
                    samples.append(
                        ResourceSample(
                            seconds=elapsed, rss_bytes=sum(rss for _, rss in members), processes=len(members)
                        )
                    )
                    if self.enforce_deadline and elapsed >= self.seconds:
                        outcome = Outcome.TIMEOUT
                        break
                    if process.poll() is not None:
                        if any(pid != process.pid for pid, _ in members):
                            outcome = Outcome.DIRTY_CLEANUP
                        elif process.returncode != 0:
                            outcome = Outcome.FAILED
                        break
                    try:
                        process.wait(timeout=min(0.1, self.seconds - elapsed) if self.enforce_deadline else 0.1)
                    except subprocess.TimeoutExpired:
                        continue
            except KeyboardInterrupt:
                outcome = Outcome.INTERRUPTED
            except (OSError, subprocess.SubprocessError, ValueError) as error:
                outcome = Outcome.MONITOR_FAILED
                detail = str(error)
            finally:
                elapsed = time.perf_counter() - started
                if self.enforce_deadline and elapsed >= self.seconds and outcome is not Outcome.INTERRUPTED:
                    outcome = Outcome.TIMEOUT
                if self.enforce_deadline:
                    timer.cancel()
                    timer.join()
                self.terminate(process.pid)
                exit_code = process.wait(timeout=2)
            remaining = self.members(process.pid)
            for _ in range(20):
                if not remaining:
                    break
                time.sleep(0.05)
                remaining = self.members(process.pid)
            if remaining:
                outcome = Outcome.DIRTY_CLEANUP
        return ProcessResult(
            outcome=outcome,
            detail=detail,
            wall_seconds=elapsed,
            exit_code=exit_code,
            peak_rss_bytes=max((s.rss_bytes for s in samples), default=0),
            samples=samples,
            remaining_pids=[pid for pid, _ in remaining],
        )
