"""The page's server on Linux, with the real App: the key and the Host it
answers to, Add IPA's upload, a file shared with LiveContainer, a task
refused while another runs, and exports saved when the page has no share
sheet.

    python3 -I tests/test_web.py"""

import http.client
import json
import os
import plistlib
import socket
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import helpers  # noqa: E402
from baristore import app as app_mod, state, web  # noqa: E402

KEY = "a" * 32


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Web(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.makedirs(state.home(), exist_ok=True)
        cls.app = app_mod.App()
        cls.port = free_port()
        cls.quit = threading.Event()
        cls.web = web.Web(cls.app, cls.port, KEY, cls.quit.set)
        cls.web.start()

    @classmethod
    def tearDownClass(cls):
        cls.web.stop()

    def request(self, method, path, body=None, host=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        h = {"Host": host or "127.0.0.1:%d" % self.port}
        h.update(headers or {})
        c.request(method, path, body=body, headers=h)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r, data

    def action(self, **request):
        r, data = self.request("POST", "/%s/api/action" % KEY, json.dumps(request).encode(),
                               headers={"Content-Type": "application/json"})
        return json.loads(data)

    def test_key_and_host(self):
        r, data = self.request("GET", "/%s/" % KEY)
        self.assertEqual(r.status, 200)
        self.assertIn(b"Picture in Picture", data)
        self.assertEqual(self.request("GET", "/%s/" % KEY, host="localhost:%d" % self.port)[0].status, 200)
        self.assertEqual(self.request("GET", "/%s/" % KEY, host="evil.example:%d" % self.port)[0].status, 403)
        self.assertEqual(self.request("GET", "/%s/" % ("b" * 32))[0].status, 404)
        r, _ = self.request("GET", "/%s" % KEY)
        self.assertEqual((r.status, r.getheader("Location")), (301, "/%s/" % KEY))
        r, data = self.request("GET", "/%s/api/ping" % KEY)
        self.assertEqual(json.loads(data)["busy"], False)
        self.assertTrue(self.web.answers())

    def test_languages_are_discovered_from_bundled_metadata(self):
        root = Path(helpers.scratch("languages"))
        catalogs = {
            "01-japanese.json": {"meta": {"code": "ja", "name": "日本語"}, "strings": {"hello": "こんにちは"}},
            "02-fallback.json": {"meta": {"code": "en", "name": "English"}, "strings": {"hello": "Hello"}},
            "03-partial.json": {"meta": {"code": "fr", "name": "Français"}, "strings": {}},
            "04-bad-tag.json": {"meta": {"code": "../fr", "name": "French"}, "strings": {}},
            "05-bad-string.json": {"meta": {"code": "ru", "name": "Russian"}, "strings": {"hello": None}},
            "06-duplicate.json": {"meta": {"code": "JA", "name": "Duplicate"}, "strings": {}},
        }
        for name, catalog in catalogs.items():
            (root / name).write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")
        (root / "broken.json").write_bytes(b"{")
        (root / "broken-encoding.json").write_bytes(b"\xff")
        with patch.object(web, "LANG_DIR", str(root)):
            url = "/%s/api/languages" % KEY
            r, data = self.request("GET", url)
            self.assertEqual(r.status, 200)
            self.assertEqual(json.loads(data)["languages"], [catalogs[name] for name in
                             ("02-fallback.json", "03-partial.json", "01-japanese.json")])
            self.assertEqual(self.request("GET", "/bad/api/languages")[0].status, 404)

    def test_language_setting_persists_and_can_return_to_device_language(self):
        with patch.dict(os.environ, {"BARISTORE_HOME": helpers.scratch("locale-home")}):
            url = "/%s/api/state" % KEY
            self.assertEqual(json.loads(self.request("GET", url)[1])["settings"]["language"], "")
            self.assertTrue(self.action(action="settings", settings={"theme": "dark", "language": "zh-Hans"})["ok"])
            self.assertEqual(state.settings()["language"], "zh-Hans")
            self.assertEqual(json.loads(self.request("GET", url)[1])["settings"]["language"], "zh-Hans")
            self.action(action="settings", settings={"language": "../en"})
            self.assertEqual(state.settings()["language"], "zh-Hans")
            self.action(action="settings", settings={"language": ""})
            self.assertEqual(state.settings()["language"], "")
            self.assertEqual(state.settings()["theme"], "dark")

    def test_upload_and_share(self):
        src = os.path.join(helpers.scratch("web"), "A.ipa")
        info = plistlib.dumps({"CFBundleIdentifier": "com.example.a", "CFBundleExecutable": "A",
                               "CFBundleDisplayName": "Example", "CFBundleShortVersionString": "1.0"})
        helpers.make_ipa(src, [("Payload/A.app/Info.plist", info, 0o644),
                               ("Payload/A.app/A", helpers.macho(0x4000), 0o755),
                               ("Payload/A.app/big.bin", os.urandom(5 << 20), 0o644)])
        with open(src, "rb") as f:
            data = f.read()
        r, body = self.request("POST", "/%s/api/upload" % KEY, data)
        got = json.loads(body)
        self.assertTrue(got["ok"], got)
        self.assertEqual((got["name"], got["bundle_id"], got["version"], got["size"]),
                         ("Example", "com.example.a", "1.0", len(data)))
        self.assertTrue(os.path.isfile(got["path"]))
        # Install to LiveContainer of an added IPA: LiveContainer downloads it from this address.
        share = web.Share(got["path"])
        try:
            url = share.url()
            self.assertTrue(url.startswith("http://127.0.0.1:%d/share/" % self.port))
            r, served = self.request("GET", url[len("http://127.0.0.1:%d" % self.port):])
            self.assertEqual((r.status, served), (200, data))
            # The server's thread marks it done after its last write, which the client may read first.
            until = time.monotonic() + 5
            while not share.done() and time.monotonic() < until:
                time.sleep(0.01)
            self.assertTrue(share.done())
            self.assertEqual(share.sent(), len(data))
        finally:
            share.close()
        self.assertEqual(self.request("GET", url[len("http://127.0.0.1:%d" % self.port):])[0].status, 404)

    def test_not_an_ipa(self):
        before = set(os.listdir(state.path("ipas"))) if os.path.isdir(state.path("ipas")) else set()
        r, body = self.request("POST", "/%s/api/upload" % KEY, b"not a zip" * 100)
        self.assertFalse(json.loads(body)["ok"])
        self.assertEqual(set(os.listdir(state.path("ipas"))), before)

    def test_one_task_at_a_time(self):
        release = threading.Event()
        self.assertTrue(self.app.spawn("Holding", None, lambda a: release.wait(10) and "held"))
        try:
            got = self.action(action="refresh_all")
            self.assertEqual(got, {"ok": False, "message": web.BUSY})
            got = self.action(action="app_options", bundle_id="x", name="X", increased_memory=True)
            self.assertFalse(got["ok"])
        finally:
            release.set()
        for _ in range(100):
            if not self.app.busy():
                break
            threading.Event().wait(0.05)
        self.action(action="dismiss")
        self.assertEqual(self.action(action="nonsense")["ok"], False)

    def test_hidden_and_cancel(self):
        before = self.app.hidden_at
        r, _ = self.request("POST", "/%s/api/hidden" % KEY, b"")
        self.assertEqual(r.status, 204)
        self.assertGreater(self.app.hidden_at, before)
        self.assertTrue(self.action(action="cancel")["ok"])
        self.assertTrue(self.app.cancelled.is_set())
        self.app.cancelled.clear()

    def test_opened_when_the_page_went_hidden(self):
        # isForeground run from Python's thread answers 0 (in front) every time: the page's beacon decides.
        from baristore import ashell
        saved = ashell._run
        ashell._run = lambda args, timeout=10, data=None: 0
        try:
            sent = time.time()
            hidden = lambda: sent + 1 if time.time() > sent + 0.6 else 0.0
            self.assertTrue(ashell.open_url("livecontainer://x", hidden))
            started = time.monotonic()
            self.assertFalse(ashell.open_url("livecontainer://x", lambda: 0.0))
            self.assertGreater(time.monotonic() - started, 3.5)
        finally:
            ashell._run = saved

    def test_save_export(self):
        import base64
        got = self.action(action="save_export", name="BariStore-Pairing.plist",
                          base64=base64.b64encode(b"<plist/>").decode())
        self.assertTrue(got["ok"])
        self.assertIn("a-Shell › BariStore › BariStore-Pairing.plist", got["message"])
        with open(os.path.join(state.exports(), "BariStore-Pairing.plist"), "rb") as f:
            self.assertEqual(f.read(), b"<plist/>")
        self.assertFalse(self.action(action="save_export", name="../evil.txt", base64="AA==")["ok"])

    def test_watch_makes_a_hung_listener_again(self):
        # A listener that takes connections but never answers (each check hangs until its timeout).
        w = web.Web(self.app, free_port(), KEY, lambda: None)
        w.every, w.late = 0.2, 0.6
        made = []
        w.server = type("S", (), {"shutdown": lambda s: None, "server_close": lambda s: None})()
        w.answers = lambda: threading.Event().wait(0.4)
        w.start = lambda: (made.append(1), w.stopped.set())
        t = threading.Thread(target=w.watch, daemon=True)
        t.start()
        t.join(10)
        web.Share.port = self.port
        self.assertEqual(made, [1])

    def test_the_same_port_after_a_restart(self):
        # The page's last answers leave its port's connections in TIME_WAIT: the next build still gets the port.
        from baristore import main
        port = free_port()
        w = web.Web(self.app, port, KEY, lambda: None)
        w.start()
        for _ in range(3):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            c.request("GET", "/%s/api/ping" % KEY, headers={"Host": "127.0.0.1:%d" % port})
            c.getresponse().read()
            c.close()
        w.stop()
        web.Share.port = self.port          # the store's own server again
        self.assertEqual(main.free_port(port), port)

    def test_listener_made_again(self):
        # As when iOS took a suspended a-Shell's sockets: the old listener is gone, a new one answers.
        self.web.server.shutdown()
        self.web.server.server_close()
        self.assertFalse(self.web.answers())
        self.web.start()
        self.assertTrue(self.web.answers())


if __name__ == "__main__":
    unittest.main()
