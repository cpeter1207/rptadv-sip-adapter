"""Local tests for authenticated PR proof; no network or GitHub mutation."""
import copy
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("promote", Path(__file__).with_name("promote-pr.py"))
promote = importlib.util.module_from_spec(spec)
spec.loader.exec_module(promote)


class Proof(unittest.TestCase):
    def setUp(self):
        repo = {"id": 9}
        head = {"sha": "head", "repo": repo}
        base = {"ref": "main", "sha": "base", "repo": repo}
        self.pr = {"number": 17, "head": copy.deepcopy(head)}
        self.row = {"number": 17, "head": head, "base": base}
        self.run = {
            "event": "pull_request",
            "status": "completed",
            "conclusion": "success",
            "id": 14,
            "run_attempt": 2,
            "workflow_id": 40,
            "repository": repo,
            "head_repository": repo,
            "pull_requests": [self.row],
            "head_sha": "head",
        }
        self.checked = {
            "sha": "synthetic",
            "parents": [{"sha": "base"}, {"sha": "head"}],
            "tree": {"sha": "same-tree"},
        }
        self.tagged = {"sha": "tagged", "tree": {"sha": "same-tree"}}
        self.receipt = ["synthetic", "same-tree", "14", "2", "17"]

    def proof(self):
        row = promote.validate_run(self.run, self.pr, 9, 40)
        promote.validate_checkout(self.run, row, self.checked, self.tagged, self.receipt)

    def test_exact_same_tree_can_have_different_commits(self):
        self.proof()

    def test_tag_tree_mismatch_stops_promotion(self):
        self.tagged["tree"]["sha"] = "extra-untested-change"
        with self.assertRaisesRegex(ValueError, "Tagged main tree differs"):
            self.proof()

    def test_unrelated_synthetic_commit_refused(self):
        self.checked["parents"][0]["sha"] = "another-base"
        with self.assertRaisesRegex(ValueError, "authenticated synthetic PR merge"):
            self.proof()

    def test_stale_artifact_attempt_refused(self):
        self.receipt[3] = "1"
        with self.assertRaisesRegex(ValueError, "different run, attempt, or PR"):
            self.proof()

    def test_fork_refused(self):
        self.run["head_repository"] = {"id": 18}
        with self.assertRaisesRegex(ValueError, "same-repository"):
            self.proof()

    def test_runner_association_cannot_select_another_pr(self):
        self.row["number"] = 18
        with self.assertRaisesRegex(ValueError, "associated"):
            self.proof()

    def test_runner_association_cannot_clobber_head(self):
        self.row["head"]["sha"] = "earlier-pr-head"
        with self.assertRaisesRegex(ValueError, "head"):
            self.proof()


    def test_entrypoint_uses_exact_run_attempt_and_both_attestations(self):
        self.receipt[:2] = self.checked["sha"], self.checked["tree"]["sha"] = "a" * 40, "b" * 40
        self.tagged["tree"]["sha"] = self.receipt[1]
        self.pr.update(merged_at="time", merge_commit_sha="tagged", base=self.row["base"])
        replies = [
            {"id": 9},
            [self.pr],
            {"path": ".github/workflows/quality.yml", "id": 40},
            {"workflow_runs": [self.run]},
            {"jobs": [{"name": "Required quality gate", "status": "completed", "conclusion": "success"}]},
            "",
            self.tagged,
            self.checked,
        ]
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp)
            for arch in ("amd64", "arm64"):
                directory = dest / f"sip-packages-{arch}"
                directory.mkdir()
                (directory / "tested-checkout").write_text("\n".join(self.receipt))
            output = [json.dumps(value) if value != "" else "" for value in replies]
            with patch.object(promote, "gh", side_effect=output) as command:
                promote.main("owner/sip", "tagged", dest)
            args = [call.args for call in command.call_args_list]
            self.assertIn("repos/owner/sip/actions/runs/14/attempts/2/jobs", args[4])
            self.assertEqual(args[5][:6], ("run", "download", "14", "-R", "owner/sip", "-p"))
            self.assertIn("repos/owner/sip/git/commits/" + self.receipt[0], args[7])


if __name__ == "__main__":
    unittest.main()
