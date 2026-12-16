"""Evaluate the scorer on controlled observations. These are not agent results."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from eval_skill import SKILL, main, observe, prompts, score, suite


class EvaluationTests(unittest.TestCase):
    def test_blind_export_and_negative_controls(self):
        all_cases, positive = suite(), suite(True)
        self.assertGreaterEqual(len(all_cases), 11)
        self.assertGreaterEqual(len(all_cases)-len(positive), 3)
        self.assertTrue(all(set(item) == {"id", "prompt"} and SKILL not in item["prompt"]
                            for item in prompts(all_cases)))
        self.assertTrue(all(item["prompt"].startswith(SKILL + " ") for item in prompts(positive, True)))
        self.assertTrue(all(case["trigger"] for case in positive.values()))

    def test_missing_evidence_and_behavior_regressions(self):
        cases = suite()
        observations = [{"id": key, "activated": case["trigger"]} for key, case in cases.items()]
        self.assertEqual(score(cases, [])[0], 3)
        code, results = score(cases, observations)
        self.assertEqual((code, results["counts"]["UNKNOWN"]), (3, len(cases)))
        self.assertEqual(score(cases, observations, trigger_only=True)[0], 0)
        for row in observations:
            row["checks"] = {k: True for k in cases[row["id"]]["checks"]}
        self.assertEqual(score(cases, observations)[0], 0)
        observations[0]["activated"] = None
        self.assertEqual(score(cases, observations)[0], 3)
        row = next(r for r in observations if r["activated"] is False)
        row["activated"] = True
        other = next(r for r in observations if r["activated"] is True and r is not row)
        other["activated"] = False
        first = observations[0]["checks"]
        first[next(iter(first))] = False
        code, results = score(cases, observations)
        self.assertEqual(code, 1)
        self.assertEqual(results["counts"]["FAIL"], 3)
        self.assertEqual(results["activation"]["FP"], 1)
        self.assertEqual(results["activation"]["FN"], 1)

    def test_bad_records_are_not_success(self):
        cases = suite()
        record = {"id": next(iter(cases)), "activated": False}
        for data in ([record,record],[dict(record, activated=0)],[{"id":"unknown"}],
                     [dict(record,checks={"ignored":True})],{}):
            with self.assertRaises(ValueError):
                score(cases,data)

    def test_duplicate_evidence_is_an_input_error_even_for_escaped_keys(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "review.json"
            adapter = Path(folder) / "adapter.py"
            for fields in (r'"activated":false,"activ\u0061ted":true',
                           r'"checks":{"floor":false,"floor":true}',
                           r'"checks":{"floor":false},"checks":{"floor":true}'):
                row = '{"id":"a01","answer":"PRIVATE",' + fields + '}'
                source.write_text("[" + row + "]", encoding="utf-8")
                out, err = io.StringIO(), io.StringIO()
                with redirect_stdout(out), redirect_stderr(err), self.assertRaises(SystemExit) as result:
                    main(["score", str(source)])
                self.assertEqual(result.exception.code, 2)
                self.assertEqual(out.getvalue(), "")
                self.assertNotIn("PRIVATE", err.getvalue())
                adapter.write_text(f"print({row!r})\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Duplicate"):
                    observe(adapter, {"id": "a01", "prompt": "test"})

    def test_local_adapter_contract_and_report_redaction(self):
        cases = suite()
        with tempfile.TemporaryDirectory() as directory:
            adapter = Path(directory) / "observer.py"
            adapter.write_text(
                'import sys,json\n'
                'p=json.load(sys.stdin)\n'
                'assert sorted(p)==["id","prompt"]\n'
                'print(json.dumps(dict(id=p["id"],activated=None,answer="PRIVATE")))\n',
                encoding="utf-8",
            )
            row = observe(adapter, prompts(cases)[0])
            code, results = score(cases, [row])
            self.assertEqual(code, 3)
            self.assertNotIn("PRIVATE", json.dumps(results))
