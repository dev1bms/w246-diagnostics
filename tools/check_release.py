"""Review the Git index for common publication mistakes, without echoing private data."""

import json
from pathlib import PurePosixPath
import posixpath
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

SPECIAL = {".gitattributes", ".gitignore", "LICENSE"}
FIXTURES = {"examples/report.txt", "examples/lights.jsonl", "examples/powertrain.jsonl"}
EXTENSIONS = {".md", ".py", ".cjs", ".html", ".svg", ".yml", ".yaml"}
PATTERNS = {
    "vehicle identifier": r"(?i)\b(?:WDD|WDB|W1K|W1N|WDC|WDF)[A-HJ-NPR-Z0-9]{14}\b",
    # A WIS reference ending in .10-P-4660NKB resembles a registration number.
    "registration": r"(?i)(?<![.]10-P-)\b[0-9]{4}[- ]?[BCDFGHJKLMNPRSTVWXYZ]{3}\b",
    "device serial": r"(?i)usbserial-(?!(?:REPLACE|SYNTHETIC)\b)[0-9A-Z]{5,}",
    "local home": r"(?i)/(?:Users|home)/[^/\s]+/|[A-Z]:\\Users\\",
    "email address": r"(?i)\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b",
    "raw timestamp": r"\b20\d\d-\d\d-\d\d[T ]\d\d:\d\d:\d\d",
    "credential": r"\b(?:gh[pousr]_|github_pat_|sk-)[a-zA-Z0-9_-]{18,}|-----BEGIN [A-Z ]*PRIVATE KEY-----",
}


def git(*args):
    return subprocess.check_output(["git", *args])


def staged():
    entries = {}
    for entry in git("ls-files", "--stage", "-z").split(b"\0"):
        if not entry:
            continue
        meta, name = entry.decode("utf-8").split("\t", 1)
        mode, digest, stage = meta.split()
        if stage != "0" or mode not in {"100644", "100755"}:
            raise ValueError("unresolved entry, symlink or submodule")
        entries[name] = digest
    return entries


def inspect(name, digest, entries):
    path = PurePosixPath(name)
    if {"private", "captures", "logs", ".venv"} & set(path.parts):
        yield "private directory"
        return
    if name not in SPECIAL | FIXTURES and path.suffix not in EXTENSIONS:
        yield "unapproved file type"
        return
    if int(git("cat-file", "-s", digest)) > 250_000:
        yield "oversized file"
        return
    raw = git("cat-file", "blob", digest)
    if b"\x00" in raw:
        yield "binary file"
        return
    text = raw.decode("utf-8")
    for label, pattern in PATTERNS.items():
        if re.search(pattern, name + "\n" + text):
            yield "possible " + label
    if path.suffix == ".md":
        for href in re.findall(r"\]\(([^)\s]+)\)", text):
            target = href.split("#", 1)[0]
            if target and not target.startswith("https://"):
                resolved = posixpath.normpath(posixpath.join(str(path.parent), target))
                if resolved not in entries:
                    yield "unresolved local link"
    if path.suffix == ".svg":
        ET.fromstring(text)
    if path.suffix == ".jsonl":
        rows = [json.loads(line) for line in text.splitlines() if line.strip()]
        if not rows or rows[-1].get("end") != "done" or "synthetic" not in text.lower():
            yield "missing fixture label or completion marker"
    if name == "examples/report.txt" and not text.startswith("SYNTHETIC"):
        yield "missing fixture label"


def main():
    if git("rev-parse", "--show-prefix").strip():
        raise ValueError("run from the repository root")
    entries = staged()
    if not FIXTURES.issubset(entries):
        raise ValueError("missing example")
    problems = 0
    for name, digest in sorted(entries.items()):
        for reason in inspect(name, digest, entries):
            print(f"{name}: {reason}", file=sys.stderr)
            problems += 1
    if problems:
        return 1
    print(f"Checked {len(entries)} staged files. Manual privacy review is still required.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, AttributeError, ET.ParseError, subprocess.CalledProcessError):
        sys.exit("Cannot validate the index. Check Git state, file encoding and example syntax.")
