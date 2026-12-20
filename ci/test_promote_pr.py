"""Check release promotion and manifest generation offline."""
import copy
import hashlib
import importlib.util
import json
import subprocess
import sys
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
        head = {"sha": "head", "ref": "sip-release", "repo": repo}
        base = {"ref": "main", "sha": "base", "repo": repo}
        self.pr = {"number": 17, "head": copy.deepcopy(head), "base": copy.deepcopy(base)}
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
            "head_branch": head["ref"],
            "path": ".github/workflows/quality.yml",
        }
        self.checked = {
            "sha": "synthetic",
            "parents": [{"sha": "base"}, {"sha": "head"}],
            "tree": {"sha": "same-tree"},
        }
        self.tagged = {"sha": "tagged", "tree": {"sha": "same-tree"}}
        self.tagged["parents"] = copy.deepcopy(self.checked["parents"])
        self.receipt = ["synthetic", "same-tree", "14", "2", "17"]

    def proof(self):
        promote.validate_run(self.run, self.pr, 9, 40)
        promote.validate_checkout(self.run, self.pr, self.checked, self.tagged, self.receipt)

    def test_exact_same_tree_can_have_different_commits(self):
        self.proof()

    def test_merged_same_repo_run_without_pull_request_list(self):
        self.run["pull_requests"] = []
        self.proof()

    def test_empty_association_still_requires_matching_head_and_branch(self):
        self.run["pull_requests"] = []
        for field in ("head_sha", "head_branch", "path"):
            with self.subTest(field=field), patch.dict(self.run, {field: "other"}):
                with self.assertRaises(ValueError):
                    self.proof()

    def test_merged_tree_needs_the_same_parents(self):
        self.run["pull_requests"] = []
        self.tagged["parents"][0]["sha"] = "other-base"
        with self.assertRaisesRegex(ValueError, "parents"):
            self.proof()

    def test_conflicting_run_base_or_associations_refused(self):
        with patch.dict(self.row["head"], ref="other-branch"), self.assertRaises(ValueError):
            self.proof()
        self.row["base"]["sha"] = "other-base"
        with self.assertRaises(ValueError):
            self.proof()
        self.row["base"]["sha"] = "base"
        self.run["pull_requests"].append(dict(self.row, number=18))
        with self.assertRaisesRegex(ValueError, "associated"):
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


    def jobs(self):
        return [
            dict(name=name, run_id=14, run_attempt=2, head_sha="head",
                 head_branch="sip-release", status="completed", conclusion="success")
            for name in ("static", "native (amd64, ubuntu-24.04)", "native (arm64, ubuntu-24.04-arm)",
                         "Required quality gate")
        ]

    def test_both_native_jobs_must_match_the_successful_attempt(self):
        jobs = self.jobs()
        promote.validate_jobs(self.run, jobs)
        for candidate in (jobs[1:], jobs[:2] + jobs[3:], jobs + [jobs[0]]):
            with self.assertRaises(ValueError):
                promote.validate_jobs(self.run, candidate)
        for key, value in (("head_branch", "other"), ("head_sha", "other"), ("run_id", 15), ("run_attempt", 1),
                           ("status", "in_progress"), ("conclusion", "skipped")):
            with self.subTest(field=key), patch.dict(jobs[1], {key: value}):
                with self.assertRaises(ValueError):
                    promote.validate_jobs(self.run, jobs)

    def test_entrypoint_uses_exact_run_attempt_and_both_attestations(self):
        self.run["pull_requests"] = []
        self.receipt[:2] = self.checked["sha"], self.checked["tree"]["sha"] = "a" * 40, "b" * 40
        self.tagged["tree"]["sha"] = self.receipt[1]
        self.pr.update(merged_at="time", merge_commit_sha="tagged", base=self.row["base"])
        replies = [
            {"id": 9},
            [self.pr],
            {"path": ".github/workflows/quality.yml", "id": 40},
            {"workflow_runs": [self.run]},
            {"jobs": self.jobs()},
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


class ReleaseManifest(unittest.TestCase):
    def test_debian_source_asset_is_bound_to_the_tag(self):
        script = Path(__file__).with_name("release-manifest.py")
        repo, tag = "owner/sip", "v0.1.0-alpha2"
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / f"{tag}-debian-source.tar.gz"
            source.write_bytes(b"release archive")
            subprocess.run([sys.executable, script, temp, repo, tag], check=True)
            manifest = json.loads((Path(temp) / "release-manifest.json").read_bytes())
            self.assertEqual(manifest["sources"], {
                repo: {
                    "url": f"https://github.com/{repo}/releases/download/{tag}/{source.name}",
                    "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                }
            })


if __name__ == "__main__":
    unittest.main()
