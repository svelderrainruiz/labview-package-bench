"""Read one published release of a repository by its tag name and write its JSON answer to a file.

Usage: release-read.py <tag> <output file>
Environment: GH_TOKEN (the token of the job), GH_REPO (owner/name), GITHUB_API_URL (the API host of the run).
Exit codes: 0 the release was read (its id, draft flag, immutable flag and target commit are printed, one per line);
1 the API answered another status than 200 or a body that is not a release; 2 the arguments or the environment are missing.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: release-read.py <tag> <output file>", file=sys.stderr)
        return 2
    tag, output = sys.argv[1], sys.argv[2]
    names = ("GH_TOKEN", "GH_REPO", "GITHUB_API_URL")
    missing = [name for name in names if not os.environ.get(name)]
    if missing or not tag:
        print("missing:", ", ".join(missing + (["tag"] if not tag else [])), file=sys.stderr)
        return 2
    url = (
        os.environ["GITHUB_API_URL"].rstrip("/")
        + "/repos/"
        + os.environ["GH_REPO"]
        + "/releases/tags/"
        + urllib.parse.quote(tag, safe="")
    )
    request = urllib.request.Request(
        url,
        headers={
            "Authorization": "Bearer " + os.environ["GH_TOKEN"],
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as answer:
            status = answer.status
            body = answer.read()
    except urllib.error.HTTPError as error:
        print("the release of the tag was not read: the API answered", error.code, file=sys.stderr)
        return 1
    except OSError as error:
        print("the release of the tag was not read:", error, file=sys.stderr)
        return 1
    if status != 200:
        print("the release of the tag was not read: the API answered", status, file=sys.stderr)
        return 1
    try:
        release = json.loads(body)
    except ValueError:
        print("the answer of the API is not JSON", file=sys.stderr)
        return 1
    if not isinstance(release, dict) or not isinstance(release.get("id"), int):
        print("the answer of the API is not a release", file=sys.stderr)
        return 1
    with open(output, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(release, handle)
    print(release["id"], str(release.get("draft")).lower(), str(release.get("immutable")).lower(), release.get("target_commitish"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
