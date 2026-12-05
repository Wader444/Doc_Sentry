"""Command-line client for a running DocSentry workbench."""
import argparse
import os
from pathlib import Path

import httpx


def markdown(report):
    def block(text):
        return "\n".join("    " + line for line in str(text).splitlines())
    sections = ["# DocSentry documentation report", block(report["name"]),
                f'{report["files"]} files, {report["symbols"]} symbols, {len(report["rows"])} of {report["total"]} findings. Provider: {report["provider"]}.']
    for row in report["rows"]:
        sections.extend(["## " + row["symbol"], block(f'{row["file"]}:{row["line"]}'),
                         row["status"], block(", ".join(row["changes"])),
                         block(row["previous"]), block(row["signature"]), block(row["draft"]),
                         block("\n".join(c["message"] for c in row["checks"]))])
    if report["skipped"]:
        sections.extend(["## Skipped inputs", block("\n".join(report["skipped"]))])
    return "\n\n".join(s for s in sections if s) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--sample", action="store_true")
    modes.add_argument("--github", metavar="OWNER/REPO")
    modes.add_argument("--python", type=Path)
    modes.add_argument("--zip", type=Path)
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--base", default="")
    parser.add_argument("--path", default="")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--checked-only", action="store_true", help="Fail if the report is partial or a draft needs review.")
    args = parser.parse_args()
    mode = next(m for m in ("github", "python", "zip", "sample") if getattr(args, m))
    query = dict(mode=mode, repo=args.github or "", head=args.head, base=args.base, path=args.path)
    file = args.python or args.zip
    password = os.getenv("WORKSPACE_PASSWORD")
    auth = ("developer", password) if password else None
    endpoint = os.getenv("DOCSENTRY_URL", "http://127.0.0.1:8000").rstrip("/") + "/api/run"
    with httpx.Client(trust_env=False, timeout=190) as client:
        response = client.post(endpoint, params=query, content=file.read_bytes() if file else None,
                               headers={"X-DocSentry": "workbench"}, auth=auth)
    if response.is_error:
        parser.exit(1, f"Run failed ({response.status_code}): {response.text[:300]}\n")
    report = response.json()
    if args.checked_only and (report["skipped"] or len(report["rows"]) < report["total"] or
                              any(row["status"] not in {"Checked", "Removed"} for row in report["rows"])):
        parser.exit(1, "Incomplete report or draft requires review. Narrow the path or inspect the workbench.\n")
    if args.output:
        args.output.write_text(markdown(report), encoding="utf-8")
    else:
        print(markdown(report))


if __name__ == "__main__":
    main()
