import os
import plistlib
import tempfile
import unittest
import zipfile
from unittest import mock

from baristore import install
from baristore.device import watch


def _make_standalone_watch_ipa(path):
    watch_info = plistlib.dumps({
        "CFBundleIdentifier": "com.example.solowatch",
        "CFBundleDisplayName": "SoloWatch",
        "CFBundleName": "SoloWatch",
        "CFBundleExecutable": "SoloWatch",
        "CFBundleShortVersionString": "1.0",
        "CFBundleVersion": "1",
        "CFBundleSupportedPlatforms": ["WatchOS"],
        "UIDeviceFamily": [4],
        "WKApplication": True,
        "MinimumOSVersion": "10.0",
    })
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("Payload/SoloWatch.app/Info.plist", watch_info)
        z.writestr("Payload/SoloWatch.app/SoloWatch", b"\xce\xfa\xed\xfe" + b"\x00" * 64)
        z.writestr("Payload/SoloWatch.app/PlugIns/SoloWidget.appex/Info.plist", watch_info)


class StandaloneWatchTests(unittest.TestCase):
    def test_fits_allows_standalone_watchos_ipa(self):
        with tempfile.TemporaryDirectory() as tmp:
            ipa = os.path.join(tmp, "solo.ipa")
            _make_standalone_watch_ipa(ipa)
            # Must not raise InstallError on iPhone.
            install.fits(ipa, {"ProductType": "iPhone13,2", "OSVersion": "18.0"}, tv=False)

    def test_watch_apps_finds_standalone_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            ipa = os.path.join(tmp, "solo.ipa")
            _make_standalone_watch_ipa(ipa)
            apps = watch.watch_apps(ipa)
            self.assertEqual(len(apps), 1)
            name, files = apps[0]
            self.assertEqual(name, "SoloWatch.app")
            paths = {p for p, _ in files}
            self.assertIn("Info.plist", paths)
            self.assertIn("SoloWatch", paths)
            self.assertIn("PlugIns/SoloWidget.appex/Info.plist", paths)

    def test_install_signed_watch_only_skips_iphone_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            signed = os.path.join(tmp, "signed.ipa")
            _make_standalone_watch_ipa(signed)
            entry = install.Installed(bundle_id="com.example.solowatch.TEAM", expires=123456)
            sent_to_watch = []
            with mock.patch.object(install.services, "install") as m_ios, \
                 mock.patch.object(install, "installed", return_value=[]), \
                 mock.patch.object(install, "save_installed"):
                install.install_signed(
                    object(),
                    signed,
                    entry,
                    lambda *_a: None,
                    to_watch=lambda p: sent_to_watch.append(p),
                    watch_only=True,
                )
            m_ios.assert_not_called()
            self.assertEqual(sent_to_watch, [signed])


if __name__ == "__main__":
    unittest.main()
