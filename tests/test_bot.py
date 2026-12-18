"""TECHCLIN bot tests: queue, gate, cache isolation, cancel, formatting."""
import time
import unittest
from types import SimpleNamespace

from bot import (BotConfig, Store, TelegramAuthError,
                 TelegramShortlinkBot, extract_urls, validate_url)


def ok_result(url="https://example.com/final?token=abc"):
    return SimpleNamespace(status=1, family="shrinkme.click",
                           message="OK", stage="done", bypass_url=url)


class FakeEngine:
    def __init__(self, result=None, delay=0.0):
        self.result = result or ok_result()
        self.delay = delay
        self.calls = []

    def analyze(self, url):
        self.calls.append(url)
        if self.delay:
            time.sleep(self.delay)
        return self.result


class FakeBot(TelegramShortlinkBot):
    def __init__(self, config=None, engine=None, autostart=False):
        self.sent = []
        self.edits = []
        self.callback_answers = []
        self.member_status = "member"
        self._msg_id = 100
        engine = engine or FakeEngine()
        super().__init__(
            "dummy-token",
            config=config or BotConfig(cooldown_seconds=0),
            store=Store(":memory:"),
            engine_factory=lambda: engine,
            autostart=autostart,
        )
        self.engine = engine

    def api(self, method, **kwargs):
        if method == "getChatMember":
            return {"status": self.member_status}
        raise AssertionError(f"unexpected api call {method}")

    def send_message(self, chat_id, text, reply_to_message_id=None, reply_markup=None):
        self._msg_id += 1
        self.sent.append({"chat_id": chat_id, "text": text,
                          "reply_markup": reply_markup, "message_id": self._msg_id})
        return {"message_id": self._msg_id}

    def safe_edit_message(self, chat_id, message_id, text, reply_markup=None):
        self.edits.append({"chat_id": chat_id, "message_id": message_id,
                           "text": text, "reply_markup": reply_markup})
        return True

    def answer_callback_query(self, callback_query_id, text=None, show_alert=False):
        self.callback_answers.append({"id": callback_query_id, "text": text})
        return True

    def all_text(self):
        return "\n".join(m["text"] for m in self.sent + self.edits)


def wait_for(predicate, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.05)
    return False


class TelegramAuthTests(unittest.TestCase):
    """Wrong-token behaviour proven on a throwaway VPS 2026-12-18:
    no token in error text, fail fast instead of 401 retry loop."""

    def _bot_with_session(self, session):
        bot = TelegramShortlinkBot(
            "123456:SECRET-TOKEN-VALUE",
            config=BotConfig(cooldown_seconds=0),
            store=Store(":memory:"), autostart=False)
        bot.session = session
        return bot

    def test_401_raises_auth_error_without_token(self):
        class Resp:
            status_code = 401
            def json(self):
                return {"ok": False, "error_code": 401,
                        "description": "Unauthorized"}
        class Session:
            def post(self, url, **kwargs):
                return Resp()
        bot = self._bot_with_session(Session())
        with self.assertRaises(TelegramAuthError) as ctx:
            bot.validate_token()
        self.assertNotIn("SECRET-TOKEN-VALUE", str(ctx.exception))

    def test_request_exception_sanitized_without_token(self):
        import requests as requests_module
        class Session:
            def post(self, url, **kwargs):
                raise requests_module.ConnectionError(
                    f"failed for url: {url}")
        bot = self._bot_with_session(Session())
        with self.assertRaises(RuntimeError) as ctx:
            bot.api("getMe")
        self.assertNotIn("SECRET-TOKEN-VALUE", str(ctx.exception))
        self.assertIsNone(ctx.exception.__cause__)

    def test_validate_token_logs_username(self):
        class Resp:
            status_code = 200
            def json(self):
                return {"ok": True, "result": {"username": "techclin_bot"}}
        class Session:
            def post(self, url, **kwargs):
                assert url.endswith("/getMe")
                return Resp()
        bot = self._bot_with_session(Session())
        with self.assertLogs("techclin-shortlink-bot", level="INFO") as logs:
            me = bot.validate_token()
        self.assertEqual(me["username"], "techclin_bot")
        self.assertTrue(any("@techclin_bot" in line for line in logs.output))


class UrlTests(unittest.TestCase):
    def test_extract_multiple_urls_from_free_text(self):
        text = ("try https://shrinkme.click/abc, and (https://ez4short.com/xyz) "
                "plus https://shrinkme.click/abc again")
        self.assertEqual(extract_urls(text),
                         ["https://shrinkme.click/abc", "https://ez4short.com/xyz"])

    def test_extract_caps_at_limit(self):
        text = " ".join(f"https://ez4short.com/{i}" for i in range(9))
        self.assertEqual(len(extract_urls(text)), 5)

    def test_validate_supported_and_alias_hosts(self):
        self.assertTrue(validate_url("https://shrinkme.click/abc").ok)
        self.assertEqual(validate_url("https://cuttlinks.com/abc").site.host, "cuty.io")

    def test_validate_rejects_unsupported_private_and_partial(self):
        self.assertEqual(validate_url("https://example.com/x").reason, "unsupported")
        self.assertEqual(validate_url("http://127.0.0.1/admin").reason, "private")
        self.assertEqual(validate_url("http://192.168.1.1/x").reason, "private")
        self.assertEqual(validate_url("http://localhost:5000/").reason, "private")
        self.assertEqual(validate_url("https://shortano.link/abc").reason, "partial")
        self.assertEqual(validate_url("ftp://shrinkme.click/abc").reason, "invalid")
        self.assertEqual(validate_url("https://user:pass@shrinkme.click/abc").reason,
                         "invalid")


class GateTests(unittest.TestCase):
    def test_gate_off_by_default(self):
        self.assertFalse(BotConfig().gate_enabled)
        bot = FakeBot()
        self.assertEqual(bot.ensure_join_access(42), (True, None))
        bot.handle_text(1, 10, 42, "private", "https://shrinkme.click/abc")
        self.assertIn("Bypassing", bot.all_text())

    def test_info_commands_usable_without_membership(self):
        config = BotConfig(required_join_chat_id=-1001,
                           required_join_title="My Group",
                           required_join_link="https://t.me/+x",
                           cooldown_seconds=0)
        bot = FakeBot(config=config)
        bot.member_status = "left"
        bot.handle_text(1, 10, 42, "private", "/start")
        self.assertIn("TECHCLIN", bot.all_text())
        bot.handle_text(1, 11, 42, "private", "https://shrinkme.click/abc")
        self.assertIn("My Group", bot.all_text())
        self.assertEqual(bot.engine.calls, [])


class QueueTests(unittest.TestCase):
    def test_per_user_limit_and_dedupe(self):
        config = BotConfig(cooldown_seconds=0, per_user_max_jobs=2, queue_max=10)
        bot = FakeBot(config=config)
        bot.handle_text(1, 10, 42, "private",
                        "https://shrinkme.click/a https://ez4short.com/b "
                        "https://lnbz.la/c")
        self.assertIn("already have 2 links", bot.all_text())
        bot.handle_text(1, 11, 42, "private", "https://shrinkme.click/a")
        self.assertIn("already being processed", bot.all_text())

    def test_global_queue_cap(self):
        config = BotConfig(cooldown_seconds=0, per_user_max_jobs=5, queue_max=1)
        bot = FakeBot(config=config)
        bot.handle_text(1, 10, 42, "private", "https://shrinkme.click/a")
        bot.handle_text(2, 11, 43, "private", "https://shrinkme.click/b")
        self.assertIn("queue is full", bot.all_text())

    def test_cooldown(self):
        bot = FakeBot(config=BotConfig(cooldown_seconds=60))
        bot.handle_text(1, 10, 42, "private", "https://shrinkme.click/a")
        bot.handle_text(1, 11, 42, "private", "https://ez4short.com/b")
        self.assertIn("Please wait", bot.all_text())

    def test_unsupported_host_never_reaches_engine(self):
        bot = FakeBot()
        bot.handle_text(1, 10, 42, "private",
                        "https://example.com/x http://127.0.0.1/")
        self.assertIn("don't support", bot.all_text())
        self.assertIn("shrinkme.click", bot.all_text())
        self.assertEqual(bot.engine.calls, [])


class WorkerTests(unittest.TestCase):
    def test_job_completes_with_buttons_and_history(self):
        bot = FakeBot(autostart=True)
        bot.handle_text(1, 10, 42, "private", "https://shrinkme.click/abc")
        self.assertTrue(wait_for(lambda: "Done in" in bot.all_text()))
        self.assertIn("https://example.com/final?token=abc", bot.all_text())
        buttons = [b for e in bot.edits if e["reply_markup"]
                   for row in e["reply_markup"]["inline_keyboard"] for b in row]
        self.assertTrue(any(b.get("url") for b in buttons))
        self.assertTrue(any("copy_text" in b for b in buttons))
        self.assertEqual(bot.store.history(42)[0]["status"], "success")
        self.assertIn("Success: 1", bot.stats_text(42))

    def test_cache_is_per_user_only(self):
        bot = FakeBot(autostart=True)
        bot.handle_text(1, 10, 42, "private", "https://shrinkme.click/abc")
        self.assertTrue(wait_for(lambda: "Done in" in bot.all_text()))
        calls = len(bot.engine.calls)
        bot.handle_text(1, 11, 42, "private", "https://shrinkme.click/abc")
        self.assertIn("from your recent result", bot.all_text())
        self.assertEqual(len(bot.engine.calls), calls)
        bot.sent.clear()
        bot.edits.clear()
        bot.handle_text(2, 12, 43, "private", "https://shrinkme.click/abc")
        self.assertTrue(wait_for(lambda: len(bot.engine.calls) > calls))

    def test_cancel_queued_job(self):
        bot = FakeBot()
        bot.handle_text(1, 10, 42, "private", "https://shrinkme.click/abc")
        job = next(iter(bot._jobs.values()))
        self.assertTrue(bot.cancel_job(job.id, 42))
        self.assertEqual(job.state, "cancelled")
        self.assertIn("Cancelled", bot.all_text())
        self.assertEqual(bot.store.history(42)[0]["status"], "cancelled")
        bot.handle_text(1, 11, 42, "private", "https://ez4short.com/xyz")
        job2 = [j for j in bot._jobs.values() if j.state == "queued"][0]
        self.assertFalse(bot.cancel_job(job2.id, 999))

    def test_cancel_running_job_suppresses_result(self):
        bot = FakeBot(engine=FakeEngine(delay=1.0), autostart=True)
        bot.handle_text(1, 10, 42, "private", "https://shrinkme.click/abc")
        self.assertTrue(wait_for(
            lambda: any(j.state == "running" for j in bot._jobs.values())))
        job = next(iter(bot._jobs.values()))
        bot.handle_callback({
            "id": "cb1", "data": f"cancel:{job.id}", "from": {"id": 42},
            "message": {"chat": {"id": 1}, "message_id": job.status_message_id},
        })
        self.assertTrue(wait_for(lambda: "Cancelled" in bot.all_text()))
        time.sleep(1.2)
        self.assertNotIn("Done in", bot.all_text())

    def test_failure_hides_raw_error_and_sitekey(self):
        result = SimpleNamespace(
            status=0, family="cuty.io", message="TURNSTILE_SOLVER_FAILED",
            stage="solver", bypass_url=None,
            facts={"sitekey": "0xSECRET"}, blockers=["boom /root/path"])
        bot = FakeBot(engine=FakeEngine(result=result), autostart=True)
        bot.handle_text(1, 10, 42, "private", "https://cuty.io/abc")
        self.assertTrue(wait_for(lambda: "Could not bypass" in bot.all_text()))
        self.assertNotIn("0xSECRET", bot.all_text())
        self.assertNotIn("/root/path", bot.all_text())
        self.assertIn("Turnstile solver", bot.all_text())


class StoreTests(unittest.TestCase):
    def test_offset_history_stats(self):
        store = Store(":memory:")
        store.set_offset(12345)
        self.assertEqual(store.get_offset(), 12345)
        store.record(42, 1, "https://shrinkme.click/a", "shrinkme.click",
                     "success", "https://example.com/x", 3.0)
        store.record(43, 2, "https://ez4short.com/b", "ez4short.com",
                     "failed", None, 5.0)
        self.assertEqual(store.user_stats(42)["success"], 1)
        admin = store.admin_stats()
        self.assertEqual((admin["total"], admin["users"]), (2, 2))

    def test_admin_stats_only_for_admins(self):
        config = BotConfig(cooldown_seconds=0, admin_ids=frozenset({42}))
        bot = FakeBot(config=config)
        bot.store.record(42, 1, "https://shrinkme.click/a", "shrinkme.click",
                         "success", "https://example.com/x", 1.0)
        self.assertIn("Admin", bot.stats_text(42))
        self.assertNotIn("Admin", bot.stats_text(43))


class FormattingTests(unittest.TestCase):
    def test_success_escapes_html(self):
        text, markup = FakeBot().format_success(
            "https://example.com/?a=<script>", "shrinkme.click", 1.2)
        self.assertNotIn("<script>", text)
        self.assertIn("&lt;script&gt;", text)
        buttons = markup["inline_keyboard"][0]
        self.assertEqual(buttons[0]["url"], "https://example.com/?a=<script>")
        self.assertEqual(buttons[1]["copy_text"]["text"],
                         "https://example.com/?a=<script>")

    def test_supported_lists_partial_and_extra_services(self):
        text = FakeBot().supported_text()
        self.assertIn("shortano.link", text)
        self.assertIn("not working yet", text)
        self.assertIn("Turnstile solver", text)


if __name__ == "__main__":
    unittest.main()
