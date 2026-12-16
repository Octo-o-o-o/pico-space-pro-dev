#!/usr/bin/env python3
"""Export blind prompts, replay observed skill activation and score independent behavior reviews."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

CASES = Path(__file__).with_name("skill-cases.json")
SKILL = "$pico-space-pro-dev"


def read_json(data):
    """Conflicting observations must never collapse to the last reported value."""
    def unique(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError("Duplicate JSON field in evaluation input.")
        return fields

    return json.loads(data, object_pairs_hook=unique)


def suite(explicit=False):
    rows = read_json(CASES.read_text(encoding="utf-8"))
    cases = {case["id"]: case for case in rows}
    if len(cases) != len(rows) or not all(
        type(c.get("trigger")) is bool and c.get("checks") and c.get("prompt")
        and SKILL not in c["prompt"] for c in rows
    ):
        raise ValueError("Invalid case set.")
    return {key: case for key, case in cases.items() if case["trigger"] or not explicit}


def prompts(cases, explicit=False):
    prefix = SKILL + " " if explicit else ""
    return [{"id": key, "prompt": prefix + case["prompt"]} for key, case in cases.items()]


def observe(adapter, prompt):
    # One trusted local client adapter per prompt. No rubric, service or credentials are supplied.
    completed = subprocess.run([sys.executable, "-B", str(adapter)], input=json.dumps(prompt).encode(),
                               capture_output=True, timeout=240)
    if completed.returncode:
        raise ValueError(f"Adapter failed on {prompt['id']} with exit {completed.returncode}.")
    result = read_json(completed.stdout)
    if not isinstance(result, dict) or result.get("id") != prompt["id"]:
        raise ValueError("Expected one observation with the same prompt ID.")
    return result


def score(cases, rows, trigger_only=False):
    if not isinstance(rows, list):
        raise ValueError("Expected a JSON array of observations.")
    observed = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str):
            raise ValueError("Expected a case ID.")
        key = row["id"]
        if key not in cases or key in observed:
            raise ValueError("Unknown or duplicate case ID.")
        checks = row.get("checks", {})
        if not isinstance(checks, dict) or checks.keys() - cases[key]["checks"].keys():
            raise ValueError(f"Invalid review criteria for {key}.")
        if not all(v is None or type(v) is bool for v in [row.get("activated"), *checks.values()]):
            raise ValueError(f"Use boolean or null observations for {key}.")
        observed[key] = row

    results, triggers, counts = [], Counter(), Counter()
    for key, case in cases.items():
        row = observed.get(key, {})
        active = row.get("activated")
        trigger = ("UNKNOWN" if active is None else
                   ("TP" if active else "FN") if case["trigger"] else ("FP" if active else "TN"))
        triggers[trigger] += 1
        review = row.get("checks", {})
        criteria = [] if trigger_only else list(case["checks"])
        failed = [k for k in criteria if review.get(k) is False]
        missing = [k for k in criteria if review.get(k) is None]
        if key not in observed:
            verdict = "NOT_RUN"
        elif failed or trigger in ("FP", "FN"):
            verdict = "FAIL"
        elif missing or active is None:
            verdict = "UNKNOWN"
        else:
            verdict = "PASS"
        results.append(dict(id=key, result=verdict, activation=trigger, failed=failed, missing=missing))
        counts[verdict] += 1
    exit_code = 1 if counts["FAIL"] else 3 if counts["UNKNOWN"] or counts["NOT_RUN"] else 0
    return exit_code, {"trigger_only": trigger_only, "counts": counts, "activation": triggers, "cases": results}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["prompts", "rubric", "score", "run"])
    parser.add_argument("path", nargs="?", type=Path, help="Result JSON for score, trusted local Python adapter for run")
    parser.add_argument("--explicit", action="store_true", help="Only positive cases, prefixed with the skill name")
    parser.add_argument("--trigger-only", action="store_true", help="Do not count behavior criteria for this run")
    args = parser.parse_args(argv)
    if (args.operation in ("run", "score")) != bool(args.path):
        parser.error("Specify a path only for run or score.")
    try:
        cases = suite(args.explicit)
        batch = prompts(cases, args.explicit)
        code = 0
        if args.operation == "prompts":
            data = batch
        elif args.operation == "rubric":
            data = list(cases.values())
        else:
            path = args.path.expanduser().resolve(strict=True)
            if args.operation == "run":
                if not path.is_file() or path.suffix != ".py":
                    raise ValueError("Expected a trusted Python adapter.")
                rows = [observe(path, item) for item in batch]
            else:
                rows = read_json(path.read_text(encoding="utf-8-sig"))
            code, data = score(cases, rows, args.trigger_only)
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))
    # ASCII-safe JSON works even with a legacy Windows console and contains no raw transcripts.
    print(json.dumps(data, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
