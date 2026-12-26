#!/usr/bin/env python3
"""Run the manifests against synthetic answers on loopback. Standard library only.

    python3 -I tests/run.py --clyote PATH [--only ID] [--keep DIR]

Each `tests/fixtures/<name>.json` names a manifest version, the values of a Pipeline, and for every
run the requests expected, in order, with the answer to give. The manifest is copied into a
temporary bundle with its host replaced by a loopback stand-in, and nothing else is changed. A
request that differs from the expected one, one too many or one too few fails the fixture, and so
do rows that differ from the expected ones. No account and no credential is used, and nothing is
sent outside this machine.

An expected request with a body names it as `form` or `body_json`, and the whole body is compared.
The fields listed in `ignore`, and the query parameters listed in `ignore_query`, must be sent, with
any value. A secret of a fixture is a text or an
object, written as JSON; `{fake_rsa_key}` in it is replaced by a throwaway key that `openssl`
makes for the run. A run with `fails` must end with an error that contains that text.

A manifest that reads up to the present makes requests with the date of the day, so a fixture
writes dates from it: `{today}`, `{today-7}`, `{today-7:ymd}` for one without the dashes, and
`{today-7:unix}` for the second the day begins, all in UTC. `"{today-7:unix_number}"`, with its
quotes, becomes that second as a number. `{today-7:year}`, `{today-7:month}` and `{today-7:day}`
are the parts of that date, without leading zeros, for an API that takes them one by one;
`"{today-7:year_number}"` and its like, quotes included, are the same parts as numbers.

A fixture with `"without_rotation": true` also takes the line `rotate: true` out of the copy:
Clyote stores a rotated refresh token only in Google Secret Manager, which the stand-in is not.
Its streams are then run with an ordinary refresh token; the rotation itself is not tested, and
the output says so beside the name of the fixture.

A fixture whose manifest says a `min_clyote` above the version of the binary is not run, and the
output says so.
"""

import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"
PIPELINE = "trial"
FAKE_KEY = "{fake_rsa_key}"


def with_dates(text, today=None):
    """The text of a fixture with its `{today-N}` marks written as dates."""
    today = today or datetime.datetime.now(datetime.timezone.utc).date()

    def date(mark):
        day = today + datetime.timedelta(days=int(mark[1] or 0))
        kind = (mark[2] or "").replace("_number", "")
        if kind == ":unix":
            midnight = datetime.datetime.combine(day, datetime.time(), datetime.timezone.utc)
            return str(int(midnight.timestamp()))
        if kind in (":year", ":month", ":day"):
            return str(getattr(day, kind[1:]))
        return day.strftime("%Y%m%d" if kind else "%Y-%m-%d")

    text = re.sub(r'"\{today([+-]\d+)?((?::unix|:year|:month|:day)_number)\}"', date, text)
    return re.sub(r"\{today([+-]\d+)?(:ymd|:unix|:year|:month|:day)?\}", date, text)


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


def canonical(value):
    """One text for a JSON value, so that 1, 1.0 and true stay different."""
    return json.dumps(value, sort_keys=True)


def body_differences(label, sent, wanted, ignored):
    """The body sent against the expected one. An ignored field must be sent, with any value."""
    found = []
    if isinstance(sent, dict) and isinstance(wanted, dict):
        sent, wanted = dict(sent), dict(wanted)
        for name in ignored:
            if sent.pop(name, None) in (None, ""):
                found.append(f"{label} field {name} is not sent")
            wanted.pop(name, None)
    if canonical(sent) != canonical(wanted):
        found.append(f"{label} {json.dumps(sent)}, expected {json.dumps(wanted)}")
    return found


def query_of(text, wanted):
    """The parameters sent, and whether one was sent twice that the fixture does not list.

    A parameter whose expected value is a list is sent once for each item, in that order."""
    sent = {}
    for name, value in parse_qsl(text, keep_blank_values=True):
        sent.setdefault(name, []).append(value)
    query, twice = {}, False
    for name, values in sent.items():
        if isinstance(wanted.get(name), list):
            query[name] = values
        else:
            query[name] = values[-1]
            twice = twice or len(values) > 1
    return query, twice


def differences(expected, method, target, headers, body):
    """What the request has that the expected exchange does not, one line each."""
    url = urlsplit(target)
    found = []
    if method != expected.get("method", "GET"):
        found.append(f"method {method}")
    if url.path != expected["path"]:
        found.append(f"path {url.path}, expected {expected['path']}")
    query, twice = query_of(url.query, expected.get("query", {}))
    if twice:
        found.append("a query parameter is sent twice")
    found += body_differences("query", query, expected.get("query", {}), expected.get("ignore_query", []))
    for name, value in expected.get("headers", {}).items():
        if headers.get(name) != value:
            found.append(f"header {name} is {headers.get(name)!r}, expected {value!r}")
    for name in expected.get("absent_headers", []):
        if headers.get(name) is not None:
            found.append(f"header {name} must not be sent")
    ignored = expected.get("ignore", [])
    if "form" in expected:
        found += body_differences("form", form(body), expected["form"], ignored)
    elif "body_json" in expected:
        try:
            sent = json.loads(body)
        except ValueError:
            found.append("the body is not JSON")
        else:
            found += body_differences("body", sent, expected["body_json"], ignored)
    elif body:
        found.append("a body is sent and the fixture expects none")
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


def without_rotation(manifest, text):
    """The manifest without the rotation of its refresh token, which needs a cloud secret store."""
    line = "\n  rotate: true\n"
    if text.count(line) != 1:
        raise SystemExit(f"{manifest}: the fixture drops `rotate: true`, which is not in it once")
    return text.replace(line, "\n")


def title(name, fixture):
    """The line that names a fixture. It says when the published file is not what ran."""
    return f"{name} (run without rotate: true)" if fixture.get("without_rotation") else name


def write_bundle(bundle, fixture, base):
    manifest = ROOT / fixture["source"] / fixture["version"] / "manifest.yaml"
    text = manifest.read_text(encoding="utf-8")
    # Only the host differs from the published file.
    for old in fixture["hosts"]:
        if old not in text:
            raise SystemExit(f"{manifest}: the fixture replaces `{old}`, which is not in it")
        text = text.replace(old, base + "/")
    if fixture.get("without_rotation"):
        text = without_rotation(manifest, text)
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


def fake_rsa_key(folder):
    """A key that signs nothing anyone trusts, made for this run and removed with its folder."""
    path = folder / "FAKE-throwaway-key.pem"
    if not path.exists():
        subprocess.run(
            ["openssl", "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048",
             "-out", str(path)],
            check=True, capture_output=True,
        )
    return path.read_text(encoding="ascii")


def secret_text(value, folder):
    """The environment value of one secret of a fixture."""
    if isinstance(value, dict):
        return json.dumps({name: secret_text(item, folder) for name, item in value.items()})
    if value == FAKE_KEY:
        return fake_rsa_key(folder)
    return value


def forbidden_texts(fixture, secrets, folder):
    """What the output of a run must not show."""
    found = set(secrets.values())
    key = folder / "FAKE-throwaway-key.pem"
    if key.exists():
        lines = key.read_text(encoding="ascii").splitlines()
        found.update(line for line in lines if line and not line.startswith("-----"))
    for run in fixture["runs"]:
        for exchange in run["exchanges"]:
            authorization = exchange.get("headers", {}).get("Authorization")
            if authorization:
                found.add(authorization.split()[-1])
    return found


def outcome_problems(run, result, forbidden):
    """Whether a run ended as the fixture says, and kept the secrets out of its output."""
    found = []
    output = result.stdout + result.stderr
    wanted = run.get("fails")
    if wanted is None:
        if result.returncode != 0:
            found.append(f"run exit {result.returncode}: {result.stderr.strip()[-2000:]}")
    elif result.returncode == 0:
        found.append(f"the run succeeded, expected it to fail with {wanted!r}")
    elif wanted not in output:
        found.append(f"the error does not say {wanted!r}: {output.strip()[-2000:]}")
    if any(value in output for value in forbidden):
        found.append("a secret is in the output of the run")
    return found


def version_of(text):
    """The first `x.y.z` in a text as numbers, or None."""
    found = re.search(r"(\d+)\.(\d+)\.(\d+)", text)
    return tuple(int(part) for part in found.groups()) if found else None


def binary_version(binary):
    with tempfile.TemporaryDirectory() as home:
        environment = {"PATH": os.environ.get("PATH", ""), "HOME": home}
        return version_of(clyote(binary, home, environment, "--version").stdout)


def too_old(manifest_text, present):
    """Why a binary of version `present` cannot run a manifest, or None."""
    found = re.search(r"(?m)^min_clyote:[ \t]*(.*)$", manifest_text)
    needed = version_of(found.group(1)) if found else None
    if not needed or not present or needed <= present:
        return None
    dotted = [".".join(map(str, version)) for version in (needed, present)]
    return f"needs Clyote {dotted[0]}, this is {dotted[1]}"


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
    """The lines that say what each run did, and the problems."""
    lines = []
    fixture = json.loads(with_dates(path.read_text(encoding="utf-8")))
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
    problems = []
    try:
        secrets = {
            name: secret_text(value, temporary)
            for name, value in fixture.get("secrets", {}).items()
        }
        for name, value in secrets.items():
            environment[f"FIXTURE_{name.upper()}"] = value
        forbidden = forbidden_texts(fixture, secrets, temporary)
        write_bundle(bundle, fixture, stand.base)
        validated = clyote(binary, bundle, environment, "validate", "pipeline", PIPELINE)
        if validated.returncode != 0:
            return lines, [f"validate: exit {validated.returncode}: {validated.stderr.strip()}"]
        for number, run in enumerate(fixture["runs"], 1):
            stand.pending = list(run["exchanges"])
            stand.problems = []
            stand.sent = 0
            result = clyote(binary, bundle, environment, "run", PIPELINE, "--json")
            found = list(stand.problems)
            if stand.pending:
                found.append(f"{len(stand.pending)} expected request(s) not made, the first {stand.pending[0]['path']}")
            outcome = outcome_problems(run, result, forbidden)
            found += outcome
            if not outcome:
                for stream, expected in run.get("rows", {}).items():
                    found += check_rows(binary, bundle, environment, stream, expected)
            problems += [f"run {number}: {line}" for line in found]
            if found:
                break
            total = sum(len(expected["rows"]) for expected in run.get("rows", {}).values())
            end = "failed as expected, " if "fails" in run else ""
            lines.append(f"  run {number}: {stand.sent} request(s) as expected, {end}{total} row(s) as expected")
    finally:
        server.shutdown()
        server.server_close()
        if not keep:
            shutil.rmtree(temporary, ignore_errors=True)
    return lines, problems


def main():
    parser = argparse.ArgumentParser(description="Run the manifests against synthetic answers.")
    parser.add_argument("--clyote", default="clyote", help="the Clyote binary to run")
    parser.add_argument("--only", help="run the fixtures whose name starts with this")
    parser.add_argument("--keep", help="keep the trial bundles below this folder")
    parser.add_argument("--jobs", type=int, default=4, help="how many fixtures run at once")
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
    present = binary_version(binary)
    reasons = {}
    titles = {}
    for path in paths:
        fixture = json.loads(path.read_text(encoding="utf-8"))
        titles[path] = title(path.stem, fixture)
        manifest = ROOT / fixture["source"] / fixture["version"] / "manifest.yaml"
        reasons[path] = too_old(manifest.read_text(encoding="utf-8"), present)
    # Each fixture has its own server, folder and home, and some wait a minute as a service asks.
    failed = skipped = 0
    with ThreadPoolExecutor(max_workers=max(1, options.jobs)) as pool:
        results = {
            path: pool.submit(run_fixture, binary, path, options.keep)
            for path in paths
            if not reasons[path]
        }
        for path in paths:
            if reasons[path]:
                print(f"{titles[path]}\n  skipped: {reasons[path]}", flush=True)
                skipped += 1
                continue
            lines, problems = results[path].result()
            print("\n".join([titles[path], *lines]), flush=True)
            for problem in problems:
                print(f"  {problem}", file=sys.stderr, flush=True)
            failed += bool(problems)
    ran = len(paths) - skipped
    print(f"{ran - failed} of {ran} fixtures passed" + (f", {skipped} skipped" if skipped else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
