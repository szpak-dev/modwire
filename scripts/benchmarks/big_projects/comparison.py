from statistics import median

from .models import Comparison, Measurement, Outcome


class RunComparison:
    def __init__(self, *, allow_worker_change: bool = False) -> None:
        self.allow_worker_change = allow_worker_change

    def summarize(self, project: str, rows: list[Measurement]) -> Comparison:
        baseline = [r for r in rows if r.arm == "baseline"]
        candidate = [r for r in rows if r.arm == "candidate"]
        successful_baseline = [r.process.wall_seconds for r in baseline if r.process.outcome is Outcome.PASSED]
        successful_candidate = [r.process.wall_seconds for r in candidate if r.process.outcome is Outcome.PASSED]
        paired = [
            (a, b)
            for a, b in zip(baseline, candidate, strict=True)
            if a.process.outcome is b.process.outcome is Outcome.PASSED
        ]
        for a, b in paired:
            am, bm = a.metrics[0], b.metrics[0]
            if (
                am.selected_sources_sha256,
                am.files_built,
                am.files_found,
                am.files_excluded,
                am.directories_pruned,
            ) != (
                bm.selected_sources_sha256,
                bm.files_built,
                bm.files_found,
                bm.files_excluded,
                bm.directories_pruned,
            ):
                raise ValueError(f"Scan selection changed for {project}")
            if not self.allow_worker_change and am.workers != bm.workers:
                raise ValueError(f"Scan concurrency changed for {project}")
        deltas = [b.process.wall_seconds - a.process.wall_seconds for a, b in paired]
        changes = [abs(a.process.wall_seconds - b.process.wall_seconds) for a, b in zip(baseline, baseline[1:])]
        noise = median(changes) if changes else 0.0
        failed_a = len(baseline) - len(successful_baseline)
        failed_b = len(candidate) - len(successful_candidate)
        decision = "inconclusive"
        if failed_b:
            decision = "deadline or scan failure"
        elif failed_a:
            decision = "invalid control"
        elif deltas:
            delta = median(deltas)
            if delta > noise:
                decision = "slower"
            elif delta > 0 and sum(d > 0 for d in deltas) >= 0.8 * len(deltas):
                decision = "consistently slower within noise"
            elif delta < -noise:
                decision = "faster"
            else:
                decision = "within noise"
        return Comparison(
            project=project,
            pairs=len(baseline),
            baseline_failures=failed_a,
            candidate_failures=failed_b,
            baseline_median=[median(successful_baseline)] if successful_baseline else [],
            candidate_median=[median(successful_candidate)] if successful_candidate else [],
            paired_delta=[median(deltas)] if deltas else [],
            baseline_noise=[noise] if changes else [],
            decision=decision,
        )

    def target_pairs(self, rows: list[Measurement], minimum: int) -> int:
        comparison = self.summarize(rows[0].project, rows)
        target = minimum
        for arm in ("baseline", "candidate"):
            times = [r.process.wall_seconds for r in rows if r.arm == arm]
            if max(times) >= 12 or max(times) - min(times) > 0.05 * median(times):
                target = max(target, 5)
        if comparison.paired_delta and comparison.paired_delta[0] > 0:
            target = max(target, 5)
        if comparison.pairs >= 5 and comparison.decision == "consistently slower within noise":
            target = max(target, 9)
        return target
