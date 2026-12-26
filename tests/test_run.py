#!/usr/bin/env python3
"""Tests of run.py: `python3 -I tests/test_run.py`. No Clyote is needed; the key test needs openssl."""

import contextlib
import datetime
import importlib.util
import io
import json
import tempfile
import threading
import unittest
import unittest.mock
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


class Rotation(unittest.TestCase):
    def test_only_the_rotation_line_is_dropped(self):
        text = "auth:\n  type: oauth2_refresh_token\n  rotate: true\nstreams: []\n"
        self.assertEqual(
            run.without_rotation("m", text), "auth:\n  type: oauth2_refresh_token\nstreams: []\n"
        )

    def test_a_manifest_without_that_line_is_refused(self):
        with self.assertRaises(SystemExit):
            run.without_rotation("m", "auth:\n  type: bearer\n")

    def test_the_output_names_the_fixture_that_drops_the_line(self):
        output = io.StringIO()
        with unittest.mock.patch.object(run, "run_fixture", return_value=(["  ran"], [])), \
                unittest.mock.patch.object(run, "binary_version", return_value=None), \
                unittest.mock.patch("sys.argv", ["run.py", "--only", "quickbooks"]), \
                contextlib.redirect_stdout(output):
            self.assertEqual(run.main(), 0)
        lines = output.getvalue().splitlines()
        self.assertIn("quickbooks (run without rotate: true)", lines)
        self.assertIn("quickbooks-local-secret", lines)


class Queries(unittest.TestCase):
    def sent(self, wanted, query):
        return run.differences({"path": "/q", "query": wanted}, "GET", "/q?" + query, {}, "")

    def test_a_list_is_one_parameter_for_each_item_in_order(self):
        self.assertEqual(self.sent({"id": ["a", "b"]}, "id=a&id=b"), [])
        self.assertEqual(len(self.sent({"id": ["a", "b"]}, "id=b&id=a")), 1)
        self.assertEqual(len(self.sent({"id": ["a", "b"]}, "id=a")), 1)

    def test_a_parameter_sent_twice_fails_unless_it_is_a_list(self):
        self.assertIn("a query parameter is sent twice", self.sent({"id": "a"}, "id=a&id=a"))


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


class Dates(unittest.TestCase):
    def test_dates_are_written_from_the_day_of_the_run(self):
        today = datetime.date(2026, 1, 3)
        self.assertEqual(
            run.with_dates('"{today}" "{today-3}" "{today-3:ymd}" "{base}"', today),
            '"2026-01-03" "2025-12-31" "20251231" "{base}"',
        )

    def test_the_parts_of_a_date_have_no_leading_zeros(self):
        today = datetime.date(2026, 1, 3)
        self.assertEqual(
            run.with_dates("year:{today-3:year},month:{today:month},day:{today:day}", today),
            "year:2025,month:1,day:3",
        )
        self.assertEqual(run.with_dates('[ "{today:month_number}", "{today:day_number}" ]', today), "[ 1, 3 ]")


class Versions(unittest.TestCase):
    def test_a_manifest_that_needs_a_newer_clyote_is_not_run(self):
        manifest = "id: orders\nversion: 0.1.0\nmin_clyote: 0.1.4\n"
        self.assertEqual(run.too_old(manifest, (0, 1, 2)), "needs Clyote 0.1.4, this is 0.1.2")
        self.assertIsNone(run.too_old(manifest, (0, 4, 4)))
        self.assertIsNone(run.too_old(manifest, (0, 10, 0)))
        self.assertIsNone(run.too_old("id: orders\n", (0, 1, 2)))

    def test_the_version_is_read_from_what_the_binary_says(self):
        self.assertEqual(run.version_of("clyote 0.1.2\n"), (0, 1, 2))
        self.assertIsNone(run.version_of("no version"))


if __name__ == "__main__":
    unittest.main()
