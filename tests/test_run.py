#!/usr/bin/env python3
"""Tests of run.py: `python3 -I tests/test_run.py`. No Clyote is needed; the key test needs openssl."""

import importlib.util
import json
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("run", HERE / "run.py")
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


def found(expected, body):
    return run.differences({"path": "/q", "method": "POST", **expected}, "POST", "/q", {}, body)


class Bodies(unittest.TestCase):
    def test_a_wrong_json_body_fails_the_stand_in(self):
        stand = run.Stand()
        stand.pending = [{"method": "POST", "path": "/q", "body_json": {"query": "a", "first": 1}}]
        handler = type("StandHandler", (run.Handler,), {"stand": stand})
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        opener.open(
            f"http://127.0.0.1:{server.server_address[1]}/q",
            data=json.dumps({"query": "b", "first": 1}).encode(),
        ).close()
        self.assertEqual(len(stand.problems), 1, stand.problems)
        self.assertIn("body", stand.problems[0])

    def test_the_whole_json_body_is_compared(self):
        expected = {"body_json": {"a": {"b": [1]}, "c": "d"}}
        self.assertEqual(found(expected, '{"c": "d", "a": {"b": [1]}}'), [])
        for body in (
            '{"a": {"b": [2]}, "c": "d"}',
            '{"a": {"b": [true]}, "c": "d"}',
            '{"a": {"b": ["1"]}, "c": "d"}',
            '{"a": {"b": [1]}}',
            '{"a": {"b": [1]}, "c": "d", "e": null}',
            "not JSON",
            "",
        ):
            with self.subTest(body=body):
                self.assertEqual(len(found(expected, body)), 1)

    def test_an_ignored_field_is_sent_with_any_value(self):
        for kind, body in (("form", "grant=g&assertion=x.y.z"), ("body_json", '{"grant": "g", "assertion": "x"}')):
            with self.subTest(kind=kind):
                expected = {kind: {"grant": "g"}, "ignore": ["assertion"]}
                self.assertEqual(found(expected, body), [])
        expected = {"form": {"grant": "g"}, "ignore": ["assertion"]}
        self.assertEqual(found(expected, "grant=g"), ["form field assertion is not sent"])
        self.assertEqual(found(expected, "grant=g&assertion="), ["form field assertion is not sent"])

    def test_a_body_that_no_one_expects_fails(self):
        self.assertEqual(found({}, "a=1"), ["a body is sent and the fixture expects none"])
        self.assertEqual(found({}, ""), [])


class Secrets(unittest.TestCase):
    def test_the_throwaway_key_is_made_and_named_as_fake(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            value = {"client_email": "fake@example.com", "private_key": run.FAKE_KEY}
            secret = run.secret_text(value, folder)
            key = json.loads(secret)["private_key"]
            self.assertTrue(key.startswith("-----BEGIN PRIVATE KEY-----"))
            self.assertEqual([path.name for path in folder.iterdir()], ["FAKE-throwaway-key.pem"])
            self.assertEqual(run.secret_text(run.FAKE_KEY, folder), key)
            forbidden = run.forbidden_texts({"runs": []}, {"key": secret}, folder)
            self.assertIn(key.splitlines()[1], forbidden)

    def test_a_run_that_must_fail(self):
        def result(code, stderr):
            return SimpleNamespace(returncode=code, stdout="", stderr=stderr)

        fails = {"fails": "HTTP 401"}
        self.assertEqual(run.outcome_problems(fails, result(1, "HTTP 401"), set()), [])
        self.assertEqual(len(run.outcome_problems(fails, result(0, ""), set())), 1)
        self.assertEqual(len(run.outcome_problems(fails, result(1, "HTTP 500"), set())), 1)
        self.assertEqual(len(run.outcome_problems({}, result(1, "HTTP 401"), set())), 1)
        self.assertEqual(
            run.outcome_problems(fails, result(1, "HTTP 401 FAKE-token"), {"FAKE-token"}),
            ["a secret is in the output of the run"],
        )

    def test_the_credential_of_an_expected_header_is_forbidden(self):
        fixture = {"runs": [{"exchanges": [{"headers": {"Authorization": "Basic RkFLRQ=="}}]}]}
        self.assertEqual(run.forbidden_texts(fixture, {}, HERE), {"RkFLRQ=="})


if __name__ == "__main__":
    unittest.main()
