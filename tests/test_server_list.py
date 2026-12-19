"""Offline regression cases for availability, server selection and team errors."""

import json
import os
import shutil
import sys
import time
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import helpers
from baristore import app, http, state
from baristore.apple import anisette as ani, gsa, portal


class Availability(unittest.TestCase):
    def setUp(self):
        home = helpers.scratch()
        self.addCleanup(shutil.rmtree, home)
        env = patch.dict(os.environ, BARISTORE_HOME=home)
        env.start()
        self.addCleanup(env.stop)
        self.now = int(time.time())
        self.servers = ["https://one.example", "https://two.example"]
        self.data = dict(schema=1, checked_at=self.now - 100, servers=self.servers)
        self.cache = state.path("anisette-list.json")

    def cache_list(self):
        state.write_private(self.cache, json.dumps(self.data))

    def test_reject_bad_snapshot(self):
        self.assertTrue(ani.valid_feed(self.data, self.now))
        for bad in (None, [], {}, dict(schema=True), dict(schema=2),
                    dict(checked_at=self.now - 86401), dict(checked_at=self.now + 301)):
            candidate = {**self.data, **bad} if bad else bad
            self.assertFalse(ani.valid_feed(candidate, self.now))
        for url in ("http://example.org", "https://127.0.0.1", "https://host.local", "https://x.lan",
                    "https://x.org:443", "https://a@x.org", "https://a.org#x", "https://a.org/",
                    "https://a.org?x", None, {}, "https://a.org\n"):
            self.assertFalse(ani.valid_feed(dict(self.data, servers=[url]), self.now), url)
        for urls in ([], self.servers * 2, ["https://x%d.org" % i for i in range(33)]):
            self.assertFalse(ani.valid_feed(dict(self.data, servers=urls), self.now))

    def test_cache_rollback_and_expiry(self):
        self.cache_list()
        with patch.object(ani, "_download", return_value=dict(self.data, checked_at=self.now - 200,
                                                              servers=["https://old.example"])) as get:
            ani.refresh()
            get.assert_not_called()
            ani.refresh(failed=True)
            ani.refresh(failed=True)
            get.assert_called_once()
        self.assertEqual(ani.servers(), self.servers)
        self.data["checked_at"] -= 90000
        self.cache_list()
        self.assertEqual(ani.servers(), ani.SERVERS)

    def test_empty_or_unreachable_feed_preserves_cache(self):
        self.cache_list()
        for problem in (http.HttpError("offline"), ValueError("bad JSON"), None):
            with patch.object(ani, "_last_attempt", None), patch.object(
                    ani, "_download", side_effect=problem, return_value=dict(self.data, servers=[])):
                ani.refresh(failed=True)
            self.assertEqual(ani.servers(), self.servers)

    def test_download_size_and_redirect_policy(self):
        with patch.object(http, "Client") as client:
            r = client.return_value.get.return_value
            r.status, r.headers = 200, {}
            r.chunk.side_effect = [b" " * 4096] * 5
            self.assertIsNone(ani._download())
            r.close.assert_called_once()
            self.assertEqual(client.return_value.get.call_args.kwargs["redirects"], 0)
            r.chunk.side_effect = [json.dumps(self.data).encode(), b""]
            ani.refresh()
            self.assertEqual(ani.servers(), self.servers)

    def test_new_origin_in_same_operation(self):
        self.cache_list()
        identity = ani.Anisette(self.servers[0], {"client_info": "test"})
        identity.adi_pb = b"existing"
        new = "https://replacement.example"
        with patch.object(ani, "_download", return_value=dict(self.data, checked_at=self.now, servers=[new])), \
                patch.object(identity, "_get_headers", side_effect=[
                    RuntimeError("unavailable"), {"result": "Headers"}]) as ask:
            self.assertEqual(identity._ask(None, {})["result"], "Headers")
            self.assertEqual([c.args[1] for c in ask.call_args_list], [self.servers[0], new])
            self.assertEqual(identity.via, new)
            self.assertEqual(identity.adi_pb, b"existing")

    def test_manual_overrides_saved_server(self):
        self.cache_list()
        identity = ani.Anisette(self.servers[0], {"client_info": "test"})
        state.save_settings({"anisette": "https://manual.example"})
        with patch.object(ani, "_download") as get, patch.object(
                identity, "_get_headers", side_effect=RuntimeError("offline")) as ask:
            with self.assertRaises(RuntimeError):
                identity._ask(None, {})
            ask.assert_called_once_with(None, "https://manual.example", {})
            get.assert_not_called()

    def test_invalid_headers_are_not_saved(self):
        client = Mock()
        response = client.post.return_value
        response.status = 200
        response.json.return_value = {"result": "Headers"}
        with self.assertRaisesRegex(RuntimeError, "incomplete headers"):
            ani.Anisette(self.servers[0], {})._get_headers(client, self.servers[0], {})
        self.assertEqual(client.post.call_args.kwargs["redirects"], 0)

    def test_team_403_is_not_a_login_retry(self):
        service = portal.Portal(Mock(), Mock())
        answer = service.gs.http.post.return_value
        answer.status = 403
        answer.read.return_value = b"<html>403 Forbidden</html>"
        with patch.object(service, "_headers", return_value={}):
            with self.assertRaisesRegex(portal.PortalError, "team list") as error:
                service.teams()
        self.assertNotIn("html", str(error.exception))
        service.gs.http.post.assert_called_once()

    def test_no_partial_session_after_failed_team_lookup(self):
        instance = app.App(reading=True)
        user = Mock()
        with patch.object(instance, "online"), patch.object(instance, "step"), \
                patch.object(gsa, "login", return_value=(Mock(), user)) as login, \
                patch.object(portal.Portal, "teams", side_effect=portal.PortalError("HTTP 403")), \
                patch.object(gsa, "_save_route") as route:
            with self.assertRaises(portal.PortalError):
                instance.login("test@example.invalid", "")
            user.save.assert_not_called()
            login.assert_called_once()
            route.assert_not_called()
            self.assertFalse(instance.signed_in())


if __name__ == "__main__":
    unittest.main()
