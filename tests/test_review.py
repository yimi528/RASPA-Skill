"""Offline tests of the advisory review, using invented diffs only."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("advisory", Path(__file__).resolve().parents[1] / ".github/review.py")
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


def change(path, patch=None, additions=1, deletions=0):
    return dict(filename=path, patch=patch, additions=additions, deletions=deletions)


class Review(unittest.TestCase):
    def test_secret_and_title_never_rendered(self):
        marker = "fictional-redaction-marker"
        item = change("private/" + marker, "@@ -1,0 +17 @@\n+password = " + marker)
        output = review.report([item], 1)
        self.assertNotIn(marker, output)
        self.assertIn("new line 17", output)
        self.assertIn("redistribution", output)

    def test_incomplete_review_is_visible(self):
        output = review.report([change("binary.data")], 5)
        self.assertIn("file list is incomplete", output)
        self.assertIn("incomplete patch", output)
        self.assertNotIn("No additional rule", output)

    def test_changed_code_without_new_tests(self):
        output = review.report([change("scripts/validation.py", "@@ -1,0 +1 @@\n+pass"),
                                change("tests/test_math.py", "@@ -1 +0,0 @@\n-assert check", 0, 1)], 2)
        self.assertIn("without additions", output)
        self.assertIn("removed", output)
        self.assertIn("Scientific", output)

    def test_control_and_domain_prompts(self):
        patch_text = "@@ -1,0 +1 @@\n+pass"
        output = review.report([change(p, patch_text) for p in
                                ("scripts/observe.py", "tests/test_cluster.py", ".github/workflows/x.yml")], 3)
        self.assertIn("Execution", output)
        self.assertIn("permissions", output)
        self.assertNotIn("without additions", output)
        self.assertIn("not certify", output)

    def test_stale_head_is_rejected(self):
        before = dict(head={"sha": "a"*40}, base={"sha": "b"*40}, changed_files=1)
        after = dict(before, head={"sha": "c"*40})
        with patch.object(review, "api", side_effect=[before, [], after]):
            with self.assertRaisesRegex(ValueError, "changed"):
                review.collect("org/project", "7", "a"*40)

    def test_untrusted_input_never_becomes_a_command(self):
        with patch.object(review, "api") as request:
            with self.assertRaises(ValueError):
                review.collect("org/project", "1; echo bad", None)
            request.assert_not_called()
