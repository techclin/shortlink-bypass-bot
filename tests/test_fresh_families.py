"""Fresh families probed live 2026-12-18 from Clinton's sample links.

Live proof (recorded in README/registry): aii.sh and liteshort.com
reached final links; srnky/oii.io/shrtslug/fc-lc/shrinki/icutlink hit
named blockers. These tests mock the HTTP lanes so the parsing,
routing and blocker behaviour stay covered without live traffic.
"""
import json
import unittest
from unittest.mock import patch

import engine as engine_module
from bot import validate_url
from engine import ShortlinkBypassEngine
from supported_sites import SUPPORTED_SITES


class FakeResponse:
    def __init__(self, text="", url="", status_code=200, headers=None, payload=None):
        self.text = text
        self.url = url
        self.status_code = status_code
        self.headers = headers or {}
        self._payload = payload

    def json(self):
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


class FakeSession:
    """Queue-based session: each get/post pops the next scripted reply."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []
        self.headers = {}
        self.cookies = []

    def _next(self, method, url, kwargs):
        self.calls.append((method, url, kwargs))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    def get(self, url, **kwargs):
        return self._next("get", url, kwargs)

    def post(self, url, **kwargs):
        return self._next("post", url, kwargs)


CLOUD_LANDING = """
<html><head><title>ShrinkBixby</title></head><body>
<form action="/b/AbC123?d=abc&amp;s=def" method="POST">
<input type="hidden" name="url" value="https://aii.sh/AbC123">
<input type="hidden" name="token" value="tok2026AbC1231812">
<input type="hidden" name="mysite" value="shrinkbixby.com">
<input type="hidden" name="alias" value="AbC123">
</form></body></html>
"""


class CloudThemeTests(unittest.TestCase):
    def setUp(self):
        self.engine = ShortlinkBypassEngine()
        patcher = patch.multiple(
            engine_module,
            CLOUD_THEME_STEP_WAIT=0,
            CLOUD_THEME_ALIAS_MIN_AGE=0,
            CLOUD_THEME_GO_WAIT=0,
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_aii_cloud_theme_chain_reaches_final(self):
        replies = [
            FakeResponse(CLOUD_LANDING, "https://aii.sh/AbC123"),
            FakeResponse("", "https://aii.sh/b/AbC123", 307,
                         {"location": "https://techbixby.com/article-1/"}),
            FakeResponse(
                '<form id="getmylink" action="https://techbixby.com/article-2/">'
                '<input type="hidden" name="alias" value="AbC123"></form>',
                "https://techbixby.com/article-1/"),
            FakeResponse(
                '<form id="nextpage" action="https://aii.sh/AbC123">'
                '<input type="hidden" name="alias" value="AbC123"></form>',
                "https://techbixby.com/article-2/"),
            FakeResponse(
                '<form id="go-link" action="/links/go">'
                '<input type="hidden" name="_method" value="POST">'
                '<input type="hidden" name="ad_form_data" value="blob"></form>',
                "https://aii.sh/AbC123"),
            FakeResponse(json.dumps({"status": "success", "url": "/r/AbC123/hash"}),
                         "https://aii.sh/links/go",
                         payload={"status": "success", "url": "/r/AbC123/hash"}),
            FakeResponse("", "https://aii.sh/r/AbC123/hash", 302,
                         {"location": "https://get-to.link/final-page/"}),
        ]
        fake = FakeSession(replies)
        with patch.object(self.engine, "_fresh_session", return_value=fake):
            result = self.engine.analyze("https://aii.sh/AbC123")
        self.assertEqual(result.status, 1)
        self.assertEqual(result.family, "aii.sh")
        self.assertEqual(result.bypass_url, "https://get-to.link/final-page/")

    def test_srnky_dead_blog_fails_cleanly(self):
        landing = CLOUD_LANDING.replace("aii.sh", "srnky.com").replace(
            "shrinkbixby.com", "shrinkearn.com")
        replies = [
            FakeResponse(landing, "https://srnky.com/AbC123"),
            FakeResponse("", "https://srnky.com/b/AbC123", 307,
                         {"location": "https://advertisingcamps.com/taboola1/landing/"}),
            FakeResponse("", "https://advertisingcamps.com/taboola1/landing/",
                         302, {"location": "https://www.taboola.com"}),
        ]
        fake = FakeSession(replies)
        with patch.object(self.engine, "_fresh_session", return_value=fake):
            result = self.engine.analyze("https://srnky.com/AbC123")
        self.assertEqual(result.status, 0)
        self.assertEqual(result.message, "BLOG_STEP_DEAD")
        self.assertIn("taboola.com", result.blockers[0])


class LiteshortTests(unittest.TestCase):
    def test_liteshort_blog_loop_reaches_final(self):
        engine = ShortlinkBypassEngine()
        replies = [
            FakeResponse("", "https://liteshort.com/AbC123", 307,
                         {"location": "https://blog.example/no.php?link=AbC123"}),
            FakeResponse("", "https://blog.example/no.php?link=AbC123", 302,
                         {"location": "https://www.google.com/url?sa=t&url=https://blog.example/"}),
            FakeResponse(
                '<form id="rtg" action="https://blog.example/article-1/">'
                '<input type="hidden" name="newwpsafelink7s" value="abcd1234"></form>',
                "https://blog.example/"),
            FakeResponse(
                '<script>count = 5;</script>'
                '<form id="rtg" action="https://blog.example/article-2/">'
                '<input type="hidden" name="newsafelink1" value="x"></form>',
                "https://blog.example/article-1/"),
            FakeResponse(
                '<script>count = 5;</script>'
                '<a href="https://link.liteshort.com/AbC123">GO TO LINK</a>',
                "https://blog.example/article-2/"),
            FakeResponse(
                '<script>var app_vars = {"counter_value":5,"enable_captcha":"no"};</script>'
                '<form id="go-link" action="/links/go">'
                '<input type="hidden" name="ad_form_data" value="blob"></form>',
                "https://link.liteshort.com/AbC123"),
            FakeResponse(json.dumps({"status": "success", "url": "https://get-to.link/final/"}),
                         "https://link.liteshort.com/links/go",
                         payload={"status": "success", "url": "https://get-to.link/final/"}),
        ]
        fake = FakeSession(replies)
        with patch.object(engine, "_fresh_session", return_value=fake), \
                patch("engine.time.sleep", return_value=None):
            result = engine.analyze("https://liteshort.com/AbC123")
        self.assertEqual(result.status, 1)
        self.assertEqual(result.bypass_url, "https://get-to.link/final/")


class ShrtslugTests(unittest.TestCase):
    def test_shrtslug_loop_with_solver_reaches_final(self):
        engine = ShortlinkBypassEngine()
        landing = (
            '<script>var x_PU = "https:\\/\\/shrtslug.biz\\/ads\\/pagead\\/js\\/probe1";</script>'
            '<form action="https://shrtslug.biz/api-endpoint/verify" method="post">'
            '<input type="hidden" name="_session_key" value="k1">'
            '<input type="hidden" name="action" value="human-verification">'
            '<input type="hidden" name="alias" value="XyZ789"></form>'
        )
        captcha_page = (
            '<form action="https://technons.com/api-endpoint/verify" method="post">'
            '<input type="hidden" name="_session_key" value="k2">'
            '<input type="hidden" name="action" value="captcha">'
            '<input type="hidden" name="payload" value="speedtok"></form>'
            '<div class="cf-turnstile" data-sitekey="0x4TEST"></div>'
        )
        replies = [
            FakeResponse(landing, "https://shrtslug.biz/XyZ789"),
            FakeResponse("/*ok*/", "https://shrtslug.biz/ads/pagead/js/probe1"),
            FakeResponse("{}", "https://shrtslug.biz/api-endpoint/verify",
                         payload={"status": "success", "data": {
                             "next_page": "https://technons.com/article/",
                             "speed_token": "speedtok", "final": ""}}),
            FakeResponse(captcha_page, "https://technons.com/article/"),
            FakeResponse("{}", "https://technons.com/api-endpoint/verify",
                         payload={"status": "success", "data": {
                             "next_page": "", "speed_token": "",
                             "final": "https://final.example/landing"}}),
        ]
        fake = FakeSession(replies)
        with patch.object(engine, "_fresh_session", return_value=fake), \
                patch.object(engine, "_solve_turnstile_token", return_value="tok"):
            result = engine.analyze("https://shrtslug.biz/XyZ789")
        self.assertEqual(result.status, 1)
        self.assertEqual(result.bypass_url, "https://final.example/landing")
        # The captcha POST must carry the solver token.
        verify_calls = [c for c in fake.calls if "api-endpoint/verify" in c[1]]
        self.assertEqual(verify_calls[-1][2]["data"]["cf-turnstile-response"], "tok")

    def test_shrtslug_without_solver_names_blocker(self):
        engine = ShortlinkBypassEngine()
        landing = (
            '<form action="https://shrtslug.biz/api-endpoint/verify" method="post">'
            '<input type="hidden" name="action" value="captcha"></form>'
            '<div class="cf-turnstile" data-sitekey="0x4TEST"></div>'
        )
        fake = FakeSession([FakeResponse(landing, "https://shrtslug.biz/XyZ789")])
        with patch.object(engine, "_fresh_session", return_value=fake), \
                patch.object(engine, "_solve_turnstile_token", return_value=None):
            result = engine.analyze("https://shrtslug.biz/XyZ789")
        self.assertEqual(result.status, 0)
        self.assertEqual(result.message, "TURNSTILE_SOLVER_REQUIRED")


class BlockedFamilyTests(unittest.TestCase):
    def test_oii_io_requires_hcaptcha_solver(self):
        engine = ShortlinkBypassEngine()
        html = (
            '<form id="link-view" action="/QwEr12" method="post">'
            '<input type="hidden" name="_csrfToken" value="x"></form>'
            '<div class="h-captcha" data-sitekey="sitekey-1"></div>'
        )
        fake = FakeSession([FakeResponse(html, "https://oii.io/QwEr12")])
        with patch.object(engine, "_fresh_session", return_value=fake), \
                patch.object(engine_module, "OII_HCAPTCHA_SOLVER_URL", ""):
            result = engine.analyze("https://oii.io/QwEr12")
        self.assertEqual(result.status, 0)
        self.assertEqual(result.message, "HCAPTCHA_SOLVER_REQUIRED")

    def test_fc_lc_cloudflare_challenge(self):
        engine = ShortlinkBypassEngine()
        html = "<html><head><title>Just a moment...</title></head><body>cloudflare</body></html>"
        fake = FakeSession([FakeResponse(html, "https://fc-lc.xyz/AsDf34", 403,
                                         {"server": "cloudflare"})])
        with patch.object(engine, "_fresh_session", return_value=fake):
            result = engine.analyze("https://fc-lc.xyz/AsDf34")
        self.assertEqual(result.message, "CLOUDFLARE_CHALLENGE")

    def test_icutlink_connection_failure(self):
        engine = ShortlinkBypassEngine()
        fake = FakeSession([ConnectionError("closed abruptly")])
        with patch.object(engine, "_fresh_session", return_value=fake):
            result = engine.analyze("https://icutlink.com/ZxCvBn123456")
        self.assertEqual(result.status, 0)
        self.assertEqual(result.message, "REQUEST_FAILED")

    def test_icutlink_custom_captcha_mapped(self):
        engine = ShortlinkBypassEngine()
        html = (
            '<form method="post" action="https://tracking.eu.org/out.php?ld=1.9">'
            '<input type="hidden" name="ci" value="x">'
            '<input type="hidden" name="ct" value=""></form>'
            '<script src="https://challenge.icutlink.com/ic-challenges.js"></script>'
        )
        fake = FakeSession([FakeResponse(html, "https://icutlink.com/ZxCvBn123456")])
        with patch.object(engine, "_fresh_session", return_value=fake):
            result = engine.analyze("https://icutlink.com/ZxCvBn123456")
        self.assertEqual(result.status, 0)
        self.assertEqual(result.message, "CUSTOM_CAPTCHA_REQUIRED")
        self.assertEqual(result.stage, "captcha")

    def test_shrinki_turnstile_enforced_without_solver(self):
        engine = ShortlinkBypassEngine()
        html = (
            '<script>var app_vars = {"captcha_type":"turnstile",'
            '"turnstile_site_key":"0x4TEST","counter_value":10};</script>'
            '<form method="post" action="/GhJk56">'
            '<input type="hidden" name="_csrfToken" value="x">'
            '<input type="hidden" name="action" value="captcha"></form>'
        )
        with patch.object(engine, "_get") as mock_get, \
                patch.object(engine, "_solve_turnstile_token",
                             return_value=None) as mock_solve:
            mock_get.return_value = FakeResponse(html, "https://shrinki.cc/GhJk56")
            result = engine.analyze("https://shrinki.cc/GhJk56")
        self.assertEqual(result.status, 0)
        self.assertEqual(result.message, "TURNSTILE_SOLVER_REQUIRED")
        mock_solve.assert_called_once()

    def test_shrinki_routes_to_shrinkme_handler(self):
        engine = ShortlinkBypassEngine()
        with patch.object(engine, "_handle_shrinkme") as mock_handler:
            mock_handler.return_value = "sentinel"
            self.assertEqual(engine.analyze("https://shrinki.cc/GhJk56"), "sentinel")
            mock_handler.assert_called_once_with(
                "https://shrinki.cc/GhJk56", family="shrinki.cc")

    def test_token_landing_no_embedded_false_positive(self):
        engine = ShortlinkBypassEngine()
        html = """
        <html><head><title>ShrinkBixby</title>
        <link rel="icon" href="https://shrinkbixby.com/webroot/favicon.ico">
        </head><body>
        <a href="https://shrinkbixby.com/">home</a>
        <form action="/b/xyz" method="POST">
          <input type="hidden" name="token" value="abc2026xyz1812">
        </form></body></html>
        """
        with patch.object(engine, "_get") as mock_get:
            mock_get.return_value = FakeResponse(html, "https://oii.la/xyz")
            result = engine.analyze("https://oii.la/xyz")
        self.assertEqual(result.status, 0)
        self.assertIsNone(result.bypass_url)


class FreshRegistryTests(unittest.TestCase):
    def test_fresh_family_statuses(self):
        statuses = {site.host: site.status for site in SUPPORTED_SITES}
        self.assertEqual(statuses["aii.sh"], "live_bypass")
        self.assertEqual(statuses["liteshort.com"], "live_bypass")
        for host in ("srnky.com", "oii.io", "shrtslug.biz", "fc-lc.xyz",
                     "shrinki.cc", "icutlink.com"):
            self.assertEqual(statuses[host], "partial", host)

    def test_bot_allowlist_fresh_families(self):
        self.assertTrue(validate_url("https://aii.sh/AbC123").ok)
        self.assertTrue(validate_url("https://liteshort.com/AbC123").ok)
        self.assertTrue(validate_url("https://link.liteshort.com/AbC123").ok)
        for url in ("https://srnky.com/x", "https://oii.io/x",
                    "https://shrtslug.biz/x", "https://fc-lc.xyz/x",
                    "https://fc.lc/x", "https://shrinki.cc/x",
                    "https://shrinkme.io/x", "https://icutlink.com/x"):
            check = validate_url(url)
            self.assertFalse(check.ok, url)
            self.assertEqual(check.reason, "partial", url)


if __name__ == "__main__":
    unittest.main()
