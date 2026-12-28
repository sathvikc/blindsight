"""The coverage check itself must reject plausible false passes."""
import importlib.util
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

spec = importlib.util.spec_from_file_location("checker", Path(__file__).resolve().parents[1] / "check_coverage.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class CoverageGate(unittest.TestCase):
    def setUp(self):
        self.baseline = {"totals": {"covered_statements": 8, "statements": 10, "covered_branch_exits": 3, "branch_exits": 4},
                         "files": {"a.py": [2, 1], "b.py": [0, 0]}}
        self.report = {"totals": {"covered_lines": 8, "num_statements": 10, "covered_branches": 3, "num_branches": 4, "excluded_lines": 0},
                       "meta": {"branch_coverage": True}, "files": {"a.py": {"missing_lines": [8, 9], "missing_branches": [[8, 9]]},
                                                                    "b.py": {"missing_lines": [], "missing_branches": []}}}

    def errors(self, changes=None):
        return checker.evaluate(self.report, self.baseline, {"a.py", "b.py"}, changes or {})

    def test_exact_baseline_passes(self):
        self.assertEqual([], self.errors())

    def test_global_improvement_cannot_hide_local_loss(self):
        self.report["totals"]["covered_lines"] = 9
        self.report["files"]["a.py"]["missing_lines"] = []
        self.report["files"]["b.py"]["missing_lines"] = [2]
        self.assertTrue(self.errors())

    def test_changed_code_cannot_hide_within_file_cap(self):
        self.assertTrue(self.errors({"a.py": {9}}))
        self.assertEqual([], self.errors({"a.py": {7}}))

    def test_branch_loss_and_exclusions_are_distinct_failures(self):
        self.report["totals"].update(covered_branches=2, excluded_lines=1)
        self.assertEqual(2, len(self.errors()))

    def test_missing_file_fails(self):
        del self.report["files"]["b.py"]
        self.assertTrue(self.errors())

    def test_testcase_must_run(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "junit.xml"
            for content, n in [("", 1), ("<testcase/>", 0), ("<testcase><skipped message='no reader'/></testcase>", 1)]:
                path.write_text("<testsuite>" + content + "</testsuite>")
                self.assertEqual(n, len(checker.suite_errors(path)))

    def test_changed_branch_destination_cannot_hide_even_on_a_hit_line(self):
        self.report["files"]["a.py"]["missing_lines"] = []
        self.assertTrue(self.errors({"a.py": {9}}))

    @patch.object(checker.subprocess, "check_output")
    def test_added_line_positions_exclude_a_pure_deletion(self, git):
        git.return_value = "@@ -1,0 +2,2 @@\n+a\n+b\n@@ -6 +8,0 @@\n-d\n@@ -9 +12 @@\n-x\n+y\n"
        self.assertEqual({2, 3, 12}, checker.changed_lines("a" * 40, "a.py"))

    def test_diff_rejects_non_commit_option_before_git(self):
        with self.assertRaises(ValueError):
            checker.changed_lines("--not-a-commit", "a.py")
