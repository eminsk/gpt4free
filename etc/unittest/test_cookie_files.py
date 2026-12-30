"""Cookie files that cannot be read do not stop the others."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from g4f import cookies


class CookieFilesTest(unittest.TestCase):
    def test_damaged_files_are_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            good = [
                {"domain": "a.example", "name": "x", "value": "1"},
                {"domain": "a.example"}, "text", {"name": "y", "value": "2"},
            ]
            (folder / "1.json").write_bytes(b"\xff\xfe\x00")
            (folder / "2.json").write_text(json.dumps(good))
            (folder / "3.har").write_text('{"log": {"entries": [{"request": {"headers": [{}]}}]}}')
            (folder / "4.har").write_text("[1]")
            (folder / "5.json").write_text(
                json.dumps([{"domain": "b.example", "name": "z", "value": "3"}])
            )
            for number, name in enumerate(sorted(os.listdir(folder))):
                os.utime(folder / name, (number, number))
            with patch.object(cookies.CookiesConfig, "cookies", {}):
                cookies.read_cookie_files(tmp)
                self.assertEqual(
                    cookies.CookiesConfig.cookies, {"a.example": {"x": "1"}, "b.example": {"z": "3"}}
                )

    def test_read_har_cookies_supports_netscape_and_json_arrays(self) -> None:
        import time

        future = int(time.time()) + 3600
        past = int(time.time()) - 60
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "cookies.txt").write_text(
                "\n".join(
                    [
                        "# Netscape HTTP Cookie File",
                        f"#HttpOnly_copilot.com\tFALSE\t/\tTRUE\t{future}\tAuthCookie\tVAL=1",
                        f".copilot.com\tTRUE\t/\tTRUE\t{past}\tExpiredCookie\tOLD",
                    ]
                ),
                encoding="utf-8",
            )
            (folder / "export.json").write_text(
                json.dumps(
                    [
                        {
                            "name": "JsonCookie",
                            "value": "JVAL",
                            "domain": ".copilot.com",
                            "path": "/",
                            "secure": True,
                            "httpOnly": True,
                            "sameSite": "no_restriction",
                            "expirationDate": future,
                        }
                    ]
                ),
                encoding="utf-8",
            )
            (folder / "cdp_port.txt").write_text("9222", encoding="utf-8")
            (folder / "auth_dict.json").write_text('{"access_token": "ignored"}', encoding="utf-8")

            loaded = cookies.read_har_cookies(tmp)
            by_name = {c["name"]: c for c in loaded}
            self.assertEqual(set(by_name), {"AuthCookie", "JsonCookie"})
            self.assertTrue(by_name["AuthCookie"]["httpOnly"])
            self.assertEqual(by_name["AuthCookie"]["value"], "VAL=1")
            self.assertEqual(by_name["JsonCookie"]["sameSite"], "None")


if __name__ == "__main__":
    unittest.main()
