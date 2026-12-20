"""Download a native cohort tested on exactly the tagged tree; otherwise fail."""
import json
import re
import subprocess
import sys
from pathlib import Path


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def validate_run(run, pr, repository_id, workflow_id):
    require(
        run["workflow_id"] == workflow_id
        and run["repository"]["id"] == repository_id
        and run["head_repository"]["id"] == repository_id
        and run["event"] == "pull_request"
        and run["status"] == "completed"
        and run["conclusion"] == "success",
        "Not a successful same-repository quality PR run",
    )
    require(
        run["path"] == ".github/workflows/quality.yml"
        and run["head_sha"] == pr["head"]["sha"]
        and run["head_branch"] == pr["head"]["ref"],
        "Quality run does not match the merged PR head",
    )
    # GitHub can return an empty pull_requests array after merge. The tagged
    # commit's merged PR supplies both parents. Never ignore a conflicting row.
    rows = run["pull_requests"]
    require(isinstance(rows, list), "Missing PR association metadata")
    if rows:
        require(
            len(rows) == 1 and rows[0]["number"] == pr["number"],
            "Run is not associated with exactly this merged PR",
        )
        row = rows[0]
        require(
            row["head"]["repo"]["id"] == row["base"]["repo"]["id"] == repository_id
            and row["base"]["ref"] == "main"
            and row["base"]["sha"] == pr["base"]["sha"]
            and row["head"]["ref"] == run["head_branch"]
            and row["head"]["sha"] == pr["head"]["sha"],
            "GitHub run PR association disagrees with the merged base or head",
        )


def validate_jobs(run, jobs):
    for name in ("static", "native (amd64, ubuntu-24.04)", "native (arm64, ubuntu-24.04-arm)",
                 "Required quality gate"):
        selected = [job for job in jobs if job["name"] == name]
        require(len(selected) == 1, f"Missing or ambiguous job: {name}")
        job = selected[0]
        require(
            job["run_id"] == run["id"]
            and job["run_attempt"] == run["run_attempt"]
            and job["head_sha"] == run["head_sha"]
            and job["head_branch"] == run["head_branch"]
            and job["status"] == "completed"
            and job["conclusion"] == "success",
            f"Job did not pass on this exact attempt: {name}",
        )


def validate_checkout(run, pr, checkout, tagged, receipt):
    sha, tree, run_id, attempt, number = receipt
    require(
        (run_id, attempt, number)
        == (str(run["id"]), str(run["run_attempt"]), str(pr["number"])),
        "Attestation belongs to a different run, attempt, or PR",
    )
    parents = [pr["base"]["sha"], pr["head"]["sha"]]
    require(
        [parent["sha"] for parent in tagged["parents"]] == parents,
        "Tag parents do not match the merged PR",
    )
    require(
        checkout["sha"] == sha
        and [parent["sha"] for parent in checkout["parents"]]
        == parents,
        "Attested checkout is not the authenticated synthetic PR merge",
    )
    require(
        checkout["tree"]["sha"] == tree == tagged["tree"]["sha"],
        "Tagged main tree differs from the independently verified tested tree",
    )


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True)


def main(repository, commit, destination):
    root = f"repos/{repository}"

    def api(path, *args):
        return json.loads(gh("api", "--method", "GET", f"{root}/{path}", *args))

    repo = json.loads(gh("api", root))
    repository_id = repo["id"]
    associated = api(f"commits/{commit}/pulls")
    matches = [
        row
        for row in associated
        if row["merged_at"]
        and row["merge_commit_sha"] == commit
        and row["base"]["ref"] == "main"
        and row["head"]["repo"] is not None
        and row["head"]["repo"]["id"] == row["base"]["repo"]["id"] == repository_id
    ]
    require(len(matches) == 1, "Tag is not the exact merge of one same-repository PR")
    pr = matches[0]
    workflow = api("actions/workflows/quality.yml")
    require(workflow["path"] == ".github/workflows/quality.yml", "Wrong workflow")
    workflow_id = workflow["id"]
    runs = api(
        f"actions/workflows/{workflow_id}/runs",
        "-f", "event=pull_request",
        "-f", "status=success",
        "-f", "per_page=100",
    )["workflow_runs"]
    matches = [r for r in runs if r["head_sha"] == pr["head"]["sha"]
               and r["head_branch"] == pr["head"]["ref"]]
    require(bool(matches), "No successful full run for the exact merged PR")
    run = max(matches, key=lambda item: item["id"])
    validate_run(run, pr, repository_id, workflow_id)
    jobs = api(f"actions/runs/{run['id']}/attempts/{run['run_attempt']}/jobs")["jobs"]
    validate_jobs(run, jobs)
    gh("run", "download", str(run["id"]), "-R", repository, "-p", "sip-packages-*",
       "--dir", str(destination))
    receipts = [
        (destination / f"sip-packages-{arch}" / "tested-checkout").read_text().splitlines()
        for arch in ("amd64", "arm64")
    ]
    require(receipts[0] == receipts[1] and len(receipts[0]) == 5, "Native attestations differ")
    checkout_sha, tree = receipts[0][:2]
    require(
        all(re.fullmatch(r"[0-9a-f]{40}", value) for value in (checkout_sha, tree)),
        "Malformed Git checkout attestation",
    )
    tagged = api(f"git/commits/{commit}")
    require(tagged["sha"] == commit, "Tag commit lookup mismatch")
    checkout = api(f"git/commits/{checkout_sha}")
    validate_checkout(run, pr, checkout, tagged, receipts[0])
    print(f"Promoting verified exact commit tree {tree} from PR #{pr['number']} run {run['id']}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], Path(sys.argv[3]))
