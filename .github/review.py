"""Generate advisory notes from GitHub's file metadata and patches, never PR code."""
import json
import os
import re
import subprocess
import sys

SCIENCE = {"scripts/audit.py", "scripts/validation.py", "scripts/replicas.py"}
CLUSTER = {"scripts/workflow.py", "scripts/submit.py", "scripts/cluster.py", "scripts/observe.py"}
PRIVATE = re.compile(
    r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|"
    r"\b(?:gh[pousr]_|github_pat_)[A-Za-z0-9_]{15,}|"
    r"(?:/Users/|/home/|/publicfs[^/ ]*/)[^/\s]+/|"
    r"\b(?:password|api_key|access_token)\s*[:=]\s*['\"]?[^\s'\"]{8,}",
    re.I,
)
ARTIFACT = re.compile(
    r"(^|/)(?:\.env(?:\..*)?|id_(?:rsa|ed25519)|runs|snapshots|private|"
    r"cluster\.json|batch\.json|submission\.json)(/|$)|\.(?:cif|key|pem|snapshot\.json|log)$",
    re.I,
)


def changed_lines(patch):
    """Yield changed rows with the corresponding old or new line number."""
    old = new = None
    for line in patch.split("\n"):
        match = re.match(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
        if match:
            old, new = map(int, match.groups())
        elif old is not None:
            if line.startswith("+"):
                yield "+", new, line[1:]
                new += 1
            elif line.startswith("-"):
                yield "-", old, line[1:]
                old += 1
            elif line.startswith(" "):
                old += 1
                new += 1


def report(files, total):
    notes = []
    paths = set()
    added_tests = removed_tests = 0
    partial = 0
    for index, item in enumerate(files, 1):
        path = item["filename"]
        paths.update([path, item.get("previous_filename", path)])
        if item.get("status") != "removed" and ARTIFACT.search(path):
            notes.append(f"File {index} may contain run data or credentials. Check provenance and redistribution rights.")
        lines = list(changed_lines(item.get("patch") or ""))
        plus = sum(sign == "+" for sign, _, _ in lines)
        if (not item.get("patch") or plus != item["additions"]
                or len(lines)-plus != item["deletions"]):
            partial += 1
            notes.append(f"File {index} has an absent or incomplete patch. Inspect it manually.")
        flagged = [number for sign, number, text in lines if sign == "+" and PRIVATE.search(text)]
        if flagged:
            notes.append(f"File {index}, new line {flagged[0]} may expose a credential or private path. "
                         "Inspect privately and avoid quoting it.")
        if path.startswith("tests/") and path.endswith(".py"):
            added_tests += plus
            removed_tests += len(lines)-plus
    review = []
    if paths & SCIENCE or any(p.startswith("examples/") for p in paths):
        review.append("Scientific inputs and results: check units, model references, uncertainty flags and a counterexample.")
    if paths & CLUSTER:
        review.append("Execution: verify read-only paths, CPU limits, duplicate claims and recovery with a fake scheduler.")
    if any(p.startswith(".github/") for p in paths):
        review.append("Repository automation: inspect workflow permissions, pinned actions and any new handling of PR input.")
    if any(p.startswith("scripts/") and p.endswith(".py") for p in paths) and not added_tests:
        notes.append("Python implementation changed without additions to Python tests. Ask what covers the change.")
    if removed_tests:
        notes.append("Python test lines were removed. Confirm that existing assertions still protect the intended behavior.")
    if len(files) != total:
        notes.append("The file list is incomplete. Review the full diff manually.")
    summary = [f"Files returned: {len(files)} of {total}. Missing or incomplete patches: {partial}.",
               f"Python test lines in visible patches: +{added_tests} / -{removed_tests}. This is not a coverage measurement."]
    if not notes:
        notes.append("No additional rule matched in the visible changes. This does not certify safety or correctness.")
    if len(notes) > 25:
        notes = notes[:25] + ["More findings omitted. Check the full diff."]
    return "\n\n".join(summary + ["### Checks for the maintainer",
                                "\n".join("- " + n for n in notes + review)])


def api(route):
    result = subprocess.run(["gh", "api", route], capture_output=True, timeout=25, check=True)
    return json.loads(result.stdout)


def collect(repo, number, expected):
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or not re.fullmatch(r"[1-9][0-9]{0,9}", number):
        raise ValueError("Invalid repository or PR")
    route = f"repos/{repo}/pulls/{number}"
    pr = api(route)
    head = pr["head"]["sha"]
    total = pr["changed_files"]
    if not re.fullmatch("[0-9a-f]{40}", head) or (expected and expected != head):
        raise ValueError("Stale head")
    if type(total) is not int or total < 0:
        raise ValueError("Invalid file count")
    files = []
    for page in range(1, 6):
        batch = api(f"{route}/files?per_page=100&page={page}")
        files.extend(batch)
        if len(batch) < 100 or len(files) >= total:
            break
    after = api(route)
    if any(pr[key]["sha"] != after[key]["sha"] for key in ("head", "base")):
        raise ValueError("Diff changed during review")
    return f"PR #{number} at `{head}`\n\n" + report(files, total)


if __name__ == "__main__":
    try:
        body = collect(os.environ["GITHUB_REPOSITORY"], os.environ["PR_NUMBER"],
                       os.environ.get("EXPECTED_HEAD"))
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError):
        body = "⚠️ **No review produced.** The diff changed or could not be read. Rerun on the latest revision or inspect manually."
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
        print("## Advisory PR review\n\nHuman review required. Check the separate offline tests.\n\n" + body, file=f)
