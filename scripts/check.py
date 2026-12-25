#!/usr/bin/env python3
"""Check the published manifests of this repository. Standard library only.

    python3 -I scripts/check.py [--base REF] [--root DIR]

It checks that `index.json` is one Clyote reads, that the files of every version are the listed ones
with the listed SHA-256, that the manifest names the id and the version of its folders, that the
YAML is block YAML, and, with `--base`, that every version published at REF is still the same.
"""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
VERSION = re.compile(r"(0|[1-9][0-9]*)(\.(0|[1-9][0-9]*)){2}")
FILE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
SHA256 = re.compile(r"[0-9a-f]{64}")
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")

MANIFEST = "manifest.yaml"
# The most Clyote reads of the index and of one file.
MAX_INDEX_BYTES = 1024 * 1024
MAX_FILE_BYTES = 4 * 1024 * 1024
# What the root holds besides one folder per id.
ROOT_NAMES = {
    ".git", ".github", ".gitattributes", ".gitignore",
    "CONTRIBUTING.md", "LICENSE", "NOTICE", "README.md", "SECURITY.md", "index.json", "scripts", "tests",
}

# Published before block YAML was the rule. A published version never changes, so these stay as
# they are. Nothing is added to this list.
FLOW_STYLE_VERSIONS = {"api/0.1.0", "gtfs-realtime/0.1.0", "pokeapi/0.1.0"}

BLOCK_SCALAR = re.compile(r"[|>][0-9+-]*\s*(#.*)?")
PROPERTY = re.compile(r"[&!]\S*\s+")


def full(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def closing_quote(text, start, quote):
    """The position of the quote that closes a scalar, searched from `start`, or -1."""
    position = start
    while position < len(text):
        if quote == '"' and text[position] == "\\":
            position += 2
            continue
        if text[position] == quote:
            if quote == "'" and text[position + 1 : position + 2] == "'":
                position += 2
                continue
            return position
        position += 1
    return -1


def flow_lines(text):
    """The numbers of the lines where a non-empty flow collection starts."""
    found = []
    quote = None  # the quote of a scalar that continues on the next line
    block = None  # the indentation a line must pass to belong to a block scalar
    for number, line in enumerate(text.splitlines(), 1):
        indent = len(line) - len(line.lstrip(" "))
        if block is not None:
            if not line.strip() or indent > block:
                continue
            block = None
        if quote is not None:
            if closing_quote(line, 0, quote) >= 0:
                quote = None
            continue
        rest = line.strip()
        if not rest or rest.startswith(("#", "---", "%")):
            continue
        column = indent
        parent = indent
        while rest == "-" or rest.startswith("- "):
            parent = column
            after = rest[1:].lstrip()
            column += len(rest) - len(after)
            rest = after
        # Skip the key, if the line has one.
        if rest[:1] in ('"', "'"):
            end = closing_quote(rest, 1, rest[0])
            if end < 0:
                quote = rest[0]
                continue
            tail = rest[end + 1 :].lstrip()
            if tail.startswith(":"):
                parent = column
                rest = tail[1:].strip()
            else:
                continue
        elif rest[:1] not in ("{", "["):
            key = re.match(r"[^#]*?:(\s+|$)", rest)
            if key:
                parent = column
                rest = rest[key.end() :]
        while PROPERTY.match(rest):
            rest = rest[PROPERTY.match(rest).end() :]
        if rest.startswith(("{", "[")):
            if not re.fullmatch(r"(\{\}|\[\])(\s+#.*)?", rest):
                found.append(number)
        elif BLOCK_SCALAR.fullmatch(rest):
            block = parent
        elif rest[:1] in ('"', "'") and closing_quote(rest, 1, rest[0]) < 0:
            quote = rest[0]
    return found


def manifest_problems(name, data, source_id, version):
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return [f"{name}: not UTF-8"]
    problems = []
    if f"{source_id}/{version}" not in FLOW_STYLE_VERSIONS:
        problems = [f"{name}:{line}: a flow collection; write block YAML" for line in flow_lines(text)]
    expected = {"api_version": "clyote/v1", "kind": "manifest", "id": source_id, "version": version}
    for key, value in expected.items():
        found = re.findall(rf"^{key}:[ \t]+[\"']?([^\"'#\s]+)[\"']?[ \t]*(?:#.*)?$", text, re.M)
        if found != [value]:
            problems.append(f"{name}: `{key}` must be `{value}`, once, at the top level")
    return problems


def entry_problems(root, source_id, entry, listed):
    """The faults of one index entry and of the files it lists. Adds their paths to `listed`."""
    if not isinstance(entry, dict) or not full(VERSION, entry.get("version")):
        return [f"index.json: {source_id}: a version is not x.y.z"]
    version = entry["version"]
    where = f"index.json: {source_id} {version}"
    problems = []
    if not full(VERSION, entry.get("min_clyote")):
        problems.append(f"{where}: min_clyote is not x.y.z")
    if not full(DATE, entry.get("date")):
        problems.append(f"{where}: date is not YYYY-MM-DD")
    files = entry.get("files")
    if not isinstance(files, list) or not files:
        return problems + [f"{where}: no files list"]
    prefix = f"{source_id}/{version}/"
    names = []
    for file in files:
        path = file.get("path") if isinstance(file, dict) else None
        name = path[len(prefix) :] if isinstance(path, str) and path.startswith(prefix) else None
        if not full(FILE_NAME, name):
            problems.append(f"{where}: a file path is not <id>/<version>/<name>")
            continue
        if name in names:
            problems.append(f"{where}: {name} is listed twice")
            continue
        names.append(name)
        listed.add(path)
        target = root / path
        if not target.is_file() or target.is_symlink():
            problems.append(f"{path}: listed in the index, but not a file")
            continue
        data = target.read_bytes()
        if len(data) > MAX_FILE_BYTES:
            problems.append(f"{path}: larger than Clyote reads")
        if not full(SHA256, file.get("sha256")) or file["sha256"] != hashlib.sha256(data).hexdigest():
            problems.append(f"{path}: the sha256 of the index is not the one of the file")
        if name == MANIFEST:
            problems += manifest_problems(path, data, source_id, version)
    if MANIFEST not in names:
        problems.append(f"{where}: no {MANIFEST}")
    return problems


def load_index(data):
    """The `sources` object of an index, or None when the bytes are not an index."""
    try:
        document = json.loads(data)
    except ValueError:
        return None
    if not isinstance(document, dict) or document.get("schema_version") != 1:
        return None
    sources = document.get("sources")
    if not isinstance(sources, dict):
        return None
    for source in sources.values():
        if not isinstance(source, dict) or not isinstance(source.get("versions"), list):
            return None
    return sources


def tree_problems(root):
    index = root / "index.json"
    if not index.is_file():
        return ["index.json: missing"]
    data = index.read_bytes()
    sources = load_index(data)
    if sources is None:
        return ["index.json: not an index of schema_version 1"]
    problems = []
    if len(data) > MAX_INDEX_BYTES:
        problems.append("index.json: larger than Clyote reads")
    listed = set()
    for source_id, source in sources.items():
        if not full(ID, source_id) or source_id in ROOT_NAMES:
            problems.append(f"index.json: `{source_id}` is not an id")
            continue
        if source.get("stability", "stable") not in ("experimental", "stable"):
            problems.append(f"index.json: {source_id}: stability is not experimental or stable")
        versions = []
        for entry in source["versions"]:
            problems += entry_problems(root, source_id, entry, listed)
            version = entry.get("version") if isinstance(entry, dict) else None
            if version in versions:
                problems.append(f"index.json: {source_id} lists {version} twice")
            versions.append(version)
    for child in sorted(root.iterdir()):
        if child.name in ROOT_NAMES:
            continue
        if child.name not in sources or not child.is_dir() or child.is_symlink():
            problems.append(f"{child.name}: not listed in index.json")
            continue
        for path in sorted(child.rglob("*")):
            relative = path.relative_to(root).as_posix()
            if path.is_dir() and not path.is_symlink():
                if not any(file.startswith(relative + "/") for file in listed):
                    problems.append(f"{relative}: a folder with no listed file")
            elif relative not in listed and relative != f"{child.name}/README.md":
                problems.append(f"{relative}: not listed in index.json")
    return problems


def git(root, *arguments):
    return subprocess.run(["git", "-C", str(root), *arguments], capture_output=True, check=False)


def base_problems(root, base):
    """A version published at `base` is still listed with the same entry and the same bytes."""
    if not base or set(base) == {"0"}:  # the first push of a branch has no earlier commit
        return []
    if git(root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}").returncode != 0:
        return [f"{base}: not a commit of this repository"]
    shown = git(root, "show", f"{base}:index.json")
    if shown.returncode != 0:
        return []
    before = load_index(shown.stdout)
    if before is None:
        return []
    current = root / "index.json"
    after = (load_index(current.read_bytes()) if current.is_file() else None) or {}
    problems = []
    for source_id, source in before.items():
        entries = after.get(source_id, {}).get("versions", [])
        for entry in source["versions"]:
            version = entry.get("version")
            where = f"{source_id} {version}"
            if entry not in entries:
                problems.append(f"{where}: published, but its index entry was changed or removed")
            for file in entry.get("files", []):
                path = file.get("path", "")
                old = git(root, "show", f"{base}:{path}")
                new = root / path
                if old.returncode == 0 and (not new.is_file() or new.read_bytes() != old.stdout):
                    problems.append(f"{path}: published, but changed or removed")
    return problems


def main(arguments=None):
    parser = argparse.ArgumentParser(description="Check the published manifests.")
    parser.add_argument("--base", help="the commit whose published versions must not change")
    parser.add_argument("--root", default=Path(__file__).resolve().parent.parent, type=Path)
    options = parser.parse_args(arguments)
    problems = tree_problems(options.root) + base_problems(options.root, options.base)
    for problem in problems:
        print(problem, file=sys.stderr)
    if not problems:
        print("ok")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
