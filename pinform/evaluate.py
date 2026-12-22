"""Offline regression report or opt-in live model comparison."""

import argparse
import json
import hashlib
from datetime import datetime, timezone
import math
import os
import statistics
import tempfile
from pathlib import Path
from time import perf_counter

from .design import interpret, Issue
from .knowledge import ingest, retrieve


def evaluate(cases, mode, cad):
    if mode == "ollama" and os.getenv("PINFORM_SCOPE") == "lab":
        raise ValueError("Qwen evaluation requires public scope.")
    docs = list(ingest())
    if cad:
        from .cad import build
    started = datetime.now(timezone.utc).isoformat()
    rows = []
    for case in cases:
        prompt = case["prompt"]
        row = dict(prompt=prompt, expected=case.get("want", case.get("error")))
        if case.get("doc"):
            hits = retrieve(prompt, docs, 3)
            row["hit_at_3"] = case["doc"] in [h["source"] for h in hits]
        start = perf_counter()
        trace = {}
        try:
            result = interpret(prompt, docs, mode=mode, trace=trace)
            row["interpretation_ms"] = result["interpretation_ms"]
            actual = result["spec"]
            row.update(
                actual=actual, usage=result["usage"], unused=result["unused"]
            )
            row["match"] = "want" in case and all(
                actual[k] == v for k, v in case.get("want", {}).items()
            )
            if cad:
                with tempfile.TemporaryDirectory() as path:
                    data = build(result, Path(path))
                    row.update(
                        cad_ms=data["cad_ms"],
                        solids=len(data["geometry"]["grid"]) + 1,
                        checks=data["checks"],
                        step_sha256=hashlib.sha256(
                            (Path(path) / "header.step").read_bytes()
                        ).hexdigest(),
                    )
        except Issue as exc:
            row.update(
                stage=exc.stage, detail=str(exc), match=exc.stage == case.get("error")
            )
        except Exception as exc:
            row.update(stage="unhandled", detail=type(exc).__name__, match=False)
        row.update(trace)
        row["elapsed_ms"] = round(1000 * (perf_counter() - start), 2)
        rows.append(row)
    latencies = sorted(r["cad_ms"] for r in rows if "cad_ms" in r)
    times = [
        r["usage"]["inference_ms"] for r in rows if "inference_ms" in r.get("usage", {})
    ]
    accepted = [r for r in rows if isinstance(r["expected"], dict)]
    negative = [r for r in rows if isinstance(r["expected"], str)]
    return dict(
        mode=mode,
        started_utc=started,
        cad_enabled=cad,
        valid_matches=sum(r["match"] for r in accepted),
        valid_cases=len(accepted),
        expected_rejections=sum(r["match"] for r in negative),
        invalid_cases=len(negative),
        false_accepts=sum("actual" in r for r in negative),
        provider_failures=sum(r.get("stage") == "provider" for r in rows),
        guarded=sum(r.get("guard") == "blocked" for r in rows),
        structured_responses=sum("extraction" in r for r in rows),
        inference_median_ms=round(statistics.median(times), 2) if times else None,
        input_tokens=sum(r.get("usage", {}).get("input", 0) for r in rows),
        output_tokens=sum(r.get("usage", {}).get("output", 0) for r in rows),
        usd=round(sum(r.get("usage", {}).get("usd") or 0 for r in rows), 6),
        total=len(rows),
        passed=sum(r["match"] for r in rows),
        retrieval_hits=sum(r.get("hit_at_3", 0) for r in rows),
        retrieval_queries=sum("hit_at_3" in r for r in rows),
        cad_builds=len(latencies),
        cad_median_ms=statistics.median(latencies) if latencies else None,
        cad_p95_ms=(
            latencies[math.ceil(0.95 * len(latencies)) - 1] if latencies else None
        ),
        cases=rows,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cad", action="store_true")
    parser.add_argument(
        "--mode", choices=["local", "openai", "ollama", "claude"], default="local"
    )
    parser.add_argument("--cases", type=Path, default=Path("evals/cases.json"))
    parser.add_argument("--out", type=Path, default=Path("report.json"))
    args = parser.parse_args()
    if args.mode == "openai" and (
        os.getenv("PINFORM_REMOTE") != "1"
        or not os.getenv("OPENAI_API_KEY")
        or os.getenv("PINFORM_SCOPE") == "lab"
    ):
        parser.error("Explicit public remote configuration required.")
    if args.mode == "claude" and (
        os.getenv("PINFORM_CLAUDE") != "1" or os.getenv("PINFORM_SCOPE") == "lab"
    ):
        parser.error("Set PINFORM_CLAUDE=1 with public scope. This spends API credit.")
    report = evaluate(json.loads(args.cases.read_text()), args.mode, args.cad)
    report["cases_sha256"] = hashlib.sha256(args.cases.read_bytes()).hexdigest()
    if args.mode in ("ollama", "claude"):
        from . import claude, ollama
        from .ollama import SYSTEM

        report["model"] = (claude if args.mode == "claude" else ollama).MODEL
        report["instructions_sha256"] = hashlib.sha256(SYSTEM.encode()).hexdigest()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2))
    print({k: v for k, v in report.items() if k != "cases"})
    for row in report["cases"]:
        if not row["match"] or row.get("hit_at_3") is False:
            print(row["prompt"], row.get("detail", row.get("actual")))
    raise SystemExit(int(report["passed"] != report["total"]))


if __name__ == "__main__":
    main()
