"""Create a private regression fixture from an exported engineer-reviewed record."""

import argparse
import json
from pathlib import Path

from .design import Spec


def fixture(record, sanitized):
    reviews = record.get("reviews", [])
    if not reviews or reviews[-1]["decision"] != "Ready for prototype":
        raise ValueError(
            "Only use a revision whose last review is Ready for prototype."
        )
    # Keep the target configuration, never reuse free-form notes, prompts or evidence.
    target = Spec.model_validate(record["spec"])
    return dict(
        prompt=sanitized,
        want=target.model_dump(),
        doc=f"PF-{round(target.pitch*100)}.md",
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("record", type=Path)
    parser.add_argument(
        "--brief",
        required=True,
        help="New synthetic brief describing the intended result",
    )
    parser.add_argument("--out", type=Path, default=Path(".pinform/feedback.json"))
    args = parser.parse_args()
    if args.out.resolve() == args.record.resolve():
        parser.error("Use a separate fixture file.")
    try:
        case = fixture(json.loads(args.record.read_text()), args.brief)
    except (KeyError, ValueError) as e:
        parser.error(str(e))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    cases = json.loads(args.out.read_text()) if args.out.exists() else []
    if case not in cases:
        cases.append(case)
    args.out.write_text(json.dumps(cases, indent=2))
    print(f"{len(cases)} private case(s) in {args.out}")


if __name__ == "__main__":
    main()
