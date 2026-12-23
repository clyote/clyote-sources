#!/usr/bin/env python3
"""Run the manifests against synthetic answers on loopback. Standard library only.

    python3 -I tests/run.py --clyote PATH [--only ID] [--keep DIR]

Each `tests/fixtures/<name>.json` names a manifest version, the values of a Pipeline, and for every
run the requests expected, in order, with the answer to give. The manifest is copied into a
temporary bundle with its host replaced by a loopback stand-in, and nothing else is changed. A
request that differs from the expected one, one too many or one too few fails the fixture, and so
do rows that differ from the expected ones. No account and no credential is used, and nothing is
sent outside this machine.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"
PIPELINE = "trial"


class Stand:
    """The expected exchanges of the run in progress, and what went wrong with them."""

    def __init__(self):
        self.lock = threading.Lock()
        self.pending = []
        self.problems = []
        self.sent = 0
        self.base = ""


def form(text):
    return dict(parse_qsl(text, keep_blank_values=True))


def differences(expected, method, target, headers, body):
    """What the request has that the expected exchange does not, one line each."""
    url = urlsplit(target)
    found = []
    if method != expected.get("method", "GET"):
        found.append(f"method {method}")
    if url.path != expected["path"]:
        found.append(f"path {url.path}, expected {expected['path']}")
    pairs = parse_qsl(url.query, keep_blank_values=True)
    query = dict(pairs)
    if len(pairs) != len(query):
        found.append("a query parameter is sent twice")
    if query != expected.get("query", {}):
        found.append(f"query {json.dumps(query)}, expected {json.dumps(expected.get('query', {}))}")
    for name, value in expected.get("headers", {}).items():
        if headers.get(name) != value:
            found.append(f"header {name} is {headers.get(name)!r}, expected {value!r}")
    for name in expected.get("absent_headers", []):
        if headers.get(name) is not None:
            found.append(f"header {name} must not be sent")
    if "form" in expected and form(body) != expected["form"]:
        found.append(f"form {json.dumps(form(body))}, expected {json.dumps(expected['form'])}")
    return found


class Handler(BaseHTTPRequestHandler):
    stand = None

    def log_message(self, *arguments):
        pass

    def answer(self, method):
        stand = self.stand
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length).decode("utf-8", "replace") if length else ""
        with stand.lock:
            stand.sent += 1
            expected = stand.pending.pop(0) if stand.pending else None
            if expected is None:
                stand.problems.append(f"unexpected request: {method} {self.path}")
            else:
                for line in differences(expected, method, self.path, self.headers, body):
                    stand.problems.append(f"request {stand.sent}: {line}")
        if expected is None:
            status, headers, document = 400, {}, {"error": "not expected by the fixture"}
        else:
            status = expected.get("status", 200)
            headers = expected.get("response_headers", {})
            document = expected.get("json", {})
        data = json.dumps(document).replace("{base}", stand.base).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        for name, value in headers.items():
            self.send_header(name, value.replace("{base}", stand.base))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.answer("GET")

    def do_POST(self):
        self.answer("POST")


def clyote(binary, bundle, environment, *arguments):
    return subprocess.run(
        [binary, *arguments], cwd=bundle, env=environment, capture_output=True, text=True, timeout=300
    )


def yaml_document(value):
    """JSON is YAML, so the trial Pipeline is written as JSON."""
    return json.dumps(value, indent=2) + "\n"


def write_bundle(bundle, fixture, base):
    manifest = ROOT / fixture["source"] / fixture["version"] / "manifest.yaml"
    text = manifest.read_text(encoding="utf-8")
    # Only the host differs from the published file.
    for old in fixture["hosts"]:
        if old not in text:
            raise SystemExit(f"{manifest}: the fixture replaces `{old}`, which is not in it")
        text = text.replace(old, base + "/")
    target = bundle / "manifests" / fixture["source"]
    target.mkdir(parents=True)
    (target / "manifest.yaml").write_text(text, encoding="utf-8")
    host = urlsplit(base).netloc
    source = {
        "manifest": fixture["source"],
        "config": fixture.get("config", {}),
        "network": {"allow_hosts": ["127.0.0.1"], "insecure_http_hosts": [host]},
    }
    if fixture.get("secrets"):
        source["secrets"] = {name: f"env:FIXTURE_{name.upper()}" for name in fixture["secrets"]}
    pipeline = {
        "api_version": "clyote/v1",
        "kind": "pipeline",
        "id": PIPELINE,
        "source": source,
        "destination": {"manifest": "local", "config": {"format": "jsonl", "path": "data"}},
        "streams": [
            {"name": name, "sync_mode": mode} for name, mode in fixture["streams"].items()
        ],
        "output": {"write_mode": fixture["write_mode"]},
    }
    folder = bundle / "pipelines" / PIPELINE
    folder.mkdir(parents=True)
    (folder / "pipeline.yaml").write_text(yaml_document(pipeline), encoding="utf-8")


def key_of(row, keys):
    return tuple(str(row.get(key)) for key in keys)


def check_rows(binary, bundle, environment, stream, expected):
    """The committed rows of a stream against the expected count and fields, matched by key."""
    result = clyote(
        binary, bundle, environment, "export", PIPELINE, "--stream", stream,
        "--jsonl", "--max-records", "10000",
    )
    if result.returncode != 0:
        return [f"export {stream}: exit {result.returncode}: {result.stderr.strip()}"]
    rows = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
    keys = expected["key"]
    problems = []
    if len(rows) != len(expected["rows"]):
        problems.append(f"{stream}: {len(rows)} rows, expected {len(expected['rows'])}")
    found = {key_of(row, keys): row for row in rows}
    for wanted in expected["rows"]:
        row = found.get(key_of(wanted, keys))
        if row is None:
            problems.append(f"{stream}: no row {key_of(wanted, keys)}")
            continue
        for name, value in wanted.items():
            if row.get(name) != value:
                problems.append(
                    f"{stream} {key_of(wanted, keys)}: {name} is {row.get(name)!r}, expected {value!r}"
                )
    return problems


def run_fixture(binary, path, keep):
    fixture = json.loads(path.read_text(encoding="utf-8"))
    stand = Stand()
    handler = type("StandHandler", (Handler,), {"stand": stand})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    stand.base = f"http://127.0.0.1:{server.server_address[1]}"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    temporary = Path(tempfile.mkdtemp(prefix=f"{path.stem}-", dir=keep))
    bundle = temporary / "bundle"
    home = temporary / "home"
    home.mkdir()
    environment = {"PATH": os.environ.get("PATH", ""), "HOME": str(home)}
    for name, value in fixture.get("secrets", {}).items():
        environment[f"FIXTURE_{name.upper()}"] = value
    problems = []
    try:
        write_bundle(bundle, fixture, stand.base)
        validated = clyote(binary, bundle, environment, "validate", PIPELINE)
        if validated.returncode != 0:
            return [f"validate: exit {validated.returncode}: {validated.stderr.strip()}"]
        for number, run in enumerate(fixture["runs"], 1):
            stand.pending = list(run["exchanges"])
            stand.problems = []
            stand.sent = 0
            result = clyote(binary, bundle, environment, "run", PIPELINE, "--json")
            found = list(stand.problems)
            if stand.pending:
                found.append(f"{len(stand.pending)} expected request(s) not made, the first {stand.pending[0]['path']}")
            if result.returncode != 0:
                found.append(f"run exit {result.returncode}: {result.stderr.strip()[-2000:]}")
            else:
                for stream, expected in run.get("rows", {}).items():
                    found += check_rows(binary, bundle, environment, stream, expected)
                for value in fixture.get("secrets", {}).values():
                    if value in result.stdout or value in result.stderr:
                        found.append("a secret is in the output of the run")
            problems += [f"run {number}: {line}" for line in found]
            if found:
                break
            total = sum(len(expected["rows"]) for expected in run.get("rows", {}).values())
            print(f"  run {number}: {stand.sent} request(s) as expected, {total} row(s) as expected")
    finally:
        server.shutdown()
        server.server_close()
        if not keep:
            shutil.rmtree(temporary, ignore_errors=True)
    return problems


def main():
    parser = argparse.ArgumentParser(description="Run the manifests against synthetic answers.")
    parser.add_argument("--clyote", default="clyote", help="the Clyote binary to run")
    parser.add_argument("--only", help="run the fixtures whose name starts with this")
    parser.add_argument("--keep", help="keep the trial bundles below this folder")
    options = parser.parse_args()
    binary = options.clyote if os.sep not in options.clyote else str(Path(options.clyote).resolve())
    paths = sorted(FIXTURES.glob("*.json"))
    if options.only:
        paths = [path for path in paths if path.stem.startswith(options.only)]
    if not paths:
        print("no fixture", file=sys.stderr)
        return 1
    if options.keep:
        Path(options.keep).mkdir(parents=True, exist_ok=True)
    failed = 0
    for path in paths:
        print(path.stem)
        problems = run_fixture(binary, path, options.keep)
        for problem in problems:
            print(f"  {problem}", file=sys.stderr)
        failed += bool(problems)
    print(f"{len(paths) - failed} of {len(paths)} fixtures passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
