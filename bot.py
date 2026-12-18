#!/usr/bin/env python3
"""© TECHCLIN Shortlink Bypass Bot.

Telegram front-end for the shortlink bypass engine. Based on the
MIT-licensed IndraYuda13/shortlink-bypass-bot (see LICENSE / README).

Design notes:
- The polling loop never blocks on a bypass job. Jobs run on a small
  worker pool with a queue, per-user limits and a cooldown.
- Cached / de-duplicated results are PER USER only. Final links can be
  one-time verify/reward tokens, so they are never shared across users.
- Cancel is cooperative: the result is suppressed and the user's slot is
  freed at once, but an engine thread already running may finish in the
  background (its result is discarded).
"""
from __future__ import annotations

import ipaddress
import logging
import os
import queue
import re
import sqlite3
import threading
import time
import traceback
import uuid
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from urllib.parse import urlparse, urlunparse

import requests

from engine import ShortlinkBypassEngine
from supported_sites import SUPPORTED_SITES, SupportedSite

log = logging.getLogger("techclin-shortlink-bot")


class TelegramAuthError(RuntimeError):
    """Bot token rejected by Telegram. Message never contains the token."""

API_BASE = "https://api.telegram.org"
POLL_TIMEOUT = 30
MAX_URLS_PER_MESSAGE = 5
ALLOWED_MEMBER_STATUSES = {"member", "administrator", "creator", "restricted"}

# Host suffix -> registry host. Mirrors the routing in engine.analyze(),
# including the downstream aliases the engine accepts.
HOST_ALIASES: dict[str, str] = {
    "adlink.click": "link.adlink.click",
    "cuttlinks.com": "cuty.io",
    "exeygo.com": "exe.io",
    "autodime.com": "xut.io",
    "shrinkme.io": "shrinki.cc",
    "fc.lc": "fc-lc.xyz",
}

URL_RE = re.compile(r"https?://[^\s<>\"'()\[\]{}|\\^`]+", re.IGNORECASE)
_TRAILING_PUNCT = ".,;:!?"


# --------------------------------------------------------------------------
# Config
# --------------------------------------------------------------------------
def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, "").strip() or default)
    except ValueError:
        log.warning("Invalid integer for %s, using %s", name, default)
        return default


@dataclass
class BotConfig:
    # Optional required-join gate. OFF unless chat id + title + link are
    # all configured. There is no hardcoded group.
    required_join_chat_id: int | None = None
    required_join_title: str = ""
    required_join_link: str = ""
    admin_ids: frozenset[int] = frozenset()
    workers: int = 2
    queue_max: int = 20            # max jobs waiting + running, all users
    per_user_max_jobs: int = 5     # 1 running + up to 4 queued per user
    cooldown_seconds: float = 5.0  # between submissions, per user
    job_timeout_seconds: float = 360.0
    cache_ttl_seconds: float = 600.0
    gate_cache_ttl_seconds: float = 300.0
    progress_update_seconds: float = 8.0
    db_path: str = "state/bot.db"

    @property
    def gate_enabled(self) -> bool:
        return bool(
            self.required_join_chat_id
            and self.required_join_title
            and self.required_join_link
        )

    @classmethod
    def from_env(cls) -> "BotConfig":
        chat_id_raw = os.environ.get("SHORTLINK_REQUIRED_JOIN_CHAT_ID", "").strip()
        chat_id: int | None = None
        if chat_id_raw:
            try:
                chat_id = int(chat_id_raw)
            except ValueError:
                log.warning("SHORTLINK_REQUIRED_JOIN_CHAT_ID is not a number; gate disabled")
        admins: set[int] = set()
        for part in re.split(r"[,\s]+", os.environ.get("SHORTLINK_ADMIN_IDS", "")):
            part = part.strip()
            if part.lstrip("-").isdigit():
                admins.add(int(part))
        return cls(
            required_join_chat_id=chat_id,
            required_join_title=os.environ.get("SHORTLINK_REQUIRED_JOIN_TITLE", "").strip(),
            required_join_link=os.environ.get("SHORTLINK_REQUIRED_JOIN_LINK", "").strip(),
            admin_ids=frozenset(admins),
            workers=max(1, _env_int("SHORTLINK_WORKERS", 2)),
            queue_max=max(1, _env_int("SHORTLINK_QUEUE_MAX", 20)),
            per_user_max_jobs=max(1, _env_int("SHORTLINK_PER_USER_MAX_JOBS", 5)),
            cooldown_seconds=max(0, _env_int("SHORTLINK_COOLDOWN_SECONDS", 5)),
            job_timeout_seconds=max(10, _env_int("SHORTLINK_JOB_TIMEOUT_SECONDS", 360)),
            cache_ttl_seconds=max(0, _env_int("SHORTLINK_CACHE_TTL_SECONDS", 600)),
            db_path=os.environ.get("SHORTLINK_DB_PATH", "state/bot.db").strip() or "state/bot.db",
        )


# --------------------------------------------------------------------------
# URL extraction / validation (SSRF guard + supported-host allowlist)
# --------------------------------------------------------------------------
def extract_urls(text: str, limit: int = MAX_URLS_PER_MESSAGE) -> list[str]:
    """Pull up to `limit` URLs out of free text, de-duplicated in order."""
    seen: set[str] = set()
    urls: list[str] = []
    for match in URL_RE.findall(text or ""):
        url = match.rstrip(_TRAILING_PUNCT)
        if url and url not in seen:
            seen.add(url)
            urls.append(url)
            if len(urls) >= limit:
                break
    return urls


def normalize_url(url: str) -> str:
    parsed = urlparse(url.strip())
    return urlunparse((
        parsed.scheme.lower(),
        (parsed.hostname or "").lower()
        + (f":{parsed.port}" if parsed.port else ""),
        parsed.path or "/",
        "",
        parsed.query,
        "",  # fragment never matters for a shortlink
    ))


def site_for_host(host: str) -> SupportedSite | None:
    host = (host or "").lower().rstrip(".")
    by_host = {site.host: site for site in SUPPORTED_SITES}
    candidates = list(by_host) + list(HOST_ALIASES)
    for suffix in sorted(candidates, key=len, reverse=True):
        if host == suffix or host.endswith("." + suffix):
            return by_host[HOST_ALIASES.get(suffix, suffix)]
    return None


def _is_private_host(host: str) -> bool:
    host = host.lower().rstrip(".")
    if host in {"localhost"} or host.endswith((".local", ".internal", ".lan", ".home")):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return bool(
        ip.is_private or ip.is_loopback or ip.is_link_local
        or ip.is_reserved or ip.is_multicast or ip.is_unspecified
    )


@dataclass
class UrlCheck:
    ok: bool
    url: str
    site: SupportedSite | None = None
    reason: str = ""  # unsupported | partial | invalid | private


def validate_url(url: str) -> UrlCheck:
    """Only supported public shortlink hosts ever reach the engine."""
    parsed = urlparse((url or "").strip())
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
        return UrlCheck(False, url, reason="invalid")
    if parsed.username or parsed.password:
        return UrlCheck(False, url, reason="invalid")
    host = parsed.hostname.lower()
    if _is_private_host(host):
        return UrlCheck(False, url, reason="private")
    site = site_for_host(host)
    if site is None:
        return UrlCheck(False, url, reason="unsupported")
    if site.status in {"partial", "unsupported"}:
        # Known family, but not working yet: reject clearly instead of
        # wasting queue time on a handler that cannot finish.
        return UrlCheck(False, url, site=site, reason="partial")
    if host == "autodime.com" or host.endswith(".autodime.com"):
        if not parsed.path.startswith("/cwsafelinkphp/go.php"):
            return UrlCheck(False, url, reason="unsupported")
    return UrlCheck(True, normalize_url(url), site=site)


def supported_host_lines() -> list[str]:
    lines = []
    for site in SUPPORTED_SITES:
        tag = ""
        if site.status in {"partial", "unsupported"}:
            tag = " — not working yet"
        elif site.extra_service:
            tag = f" — needs {site.extra_service}"
        lines.append(f"• <code>{escape(site.host)}</code> ({escape(site.solve_time_label)}){escape(tag)}")
    return lines


# --------------------------------------------------------------------------
# Persistent store (stdlib sqlite): offset, history, stats
# --------------------------------------------------------------------------
class Store:
    def __init__(self, db_path: str):
        self.db_path = db_path
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock, self._conn:
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)"
            )
            self._conn.execute(
                """CREATE TABLE IF NOT EXISTS history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    chat_id INTEGER,
                    input_url TEXT NOT NULL,
                    family TEXT,
                    status TEXT NOT NULL,
                    bypass_url TEXT,
                    seconds REAL,
                    created_at INTEGER NOT NULL
                )"""
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_history_user ON history(user_id, id DESC)"
            )

    def get_offset(self) -> int:
        with self._lock:
            row = self._conn.execute(
                "SELECT value FROM meta WHERE key='update_offset'"
            ).fetchone()
        try:
            return int(row["value"]) if row else 0
        except (TypeError, ValueError):
            return 0

    def set_offset(self, offset: int) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO meta(key, value) VALUES('update_offset', ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (str(offset),),
            )

    def record(self, user_id: int, chat_id: int | None, input_url: str,
               family: str | None, status: str, bypass_url: str | None,
               seconds: float | None) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO history(user_id, chat_id, input_url, family, status,"
                " bypass_url, seconds, created_at) VALUES(?,?,?,?,?,?,?,?)",
                (user_id, chat_id, input_url, family, status, bypass_url,
                 seconds, int(time.time())),
            )

    def history(self, user_id: int, limit: int = 10) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM history WHERE user_id=? ORDER BY id DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
        return [dict(row) for row in rows]

    def user_stats(self, user_id: int) -> dict:
        with self._lock:
            row = self._conn.execute(
                """SELECT COUNT(*) AS total,
                          SUM(status='success') AS success,
                          SUM(status='failed') AS failed,
                          AVG(CASE WHEN status='success' THEN seconds END) AS avg_seconds
                   FROM history WHERE user_id=?""",
                (user_id,),
            ).fetchone()
        return dict(row) if row else {}

    def admin_stats(self) -> dict:
        with self._lock:
            row = self._conn.execute(
                """SELECT COUNT(*) AS total,
                          SUM(status='success') AS success,
                          SUM(status='failed') AS failed,
                          COUNT(DISTINCT user_id) AS users
                   FROM history"""
            ).fetchone()
            top = self._conn.execute(
                "SELECT family, COUNT(*) AS n FROM history "
                "WHERE family IS NOT NULL GROUP BY family ORDER BY n DESC LIMIT 5"
            ).fetchall()
        data = dict(row) if row else {}
        data["top_families"] = [(r["family"], r["n"]) for r in top]
        return data


# --------------------------------------------------------------------------
# Jobs
# --------------------------------------------------------------------------
@dataclass
class Job:
    id: str
    user_id: int
    chat_id: int
    reply_to: int | None
    url: str
    site: SupportedSite
    status_message_id: int | None = None
    state: str = "queued"  # queued | running | done | cancelled | timeout
    created_at: float = field(default_factory=time.monotonic)
    started_at: float | None = None
    cancel_event: threading.Event = field(default_factory=threading.Event)


@dataclass
class CachedResult:
    bypass_url: str
    family: str
    seconds: float
    expires_at: float


# --------------------------------------------------------------------------
# Bot
# --------------------------------------------------------------------------
class TelegramShortlinkBot:
    def __init__(
        self,
        token: str,
        config: BotConfig | None = None,
        store: Store | None = None,
        engine_factory=None,
        autostart: bool = True,
    ):
        self.token = token
        self.base_url = f"{API_BASE}/bot{token}"
        self.session = requests.Session()
        self.config = config or BotConfig.from_env()
        self.store = store or Store(self.config.db_path)
        self.offset = self.store.get_offset()
        self.engine_factory = engine_factory or (lambda: ShortlinkBypassEngine())
        self.started_at = time.monotonic()

        self._jobs: dict[str, Job] = {}
        self._queue: queue.Queue[Job] = queue.Queue()
        self._jobs_lock = threading.Lock()
        self._cache: dict[tuple[int, str], CachedResult] = {}
        self._last_submit: dict[int, float] = {}
        self._gate_cache: dict[int, tuple[bool, float]] = {}
        self._workers: list[threading.Thread] = []
        if autostart:
            self.start_workers()

    # -- Telegram API ------------------------------------------------------
    def api(self, method: str, **kwargs):
        # Never let requests raise with the request URL in the message:
        # the URL contains the bot token, and tracebacks land in the
        # journal. All errors are re-raised sanitized, chain suppressed.
        try:
            response = self.session.post(
                f"{self.base_url}/{method}", json=kwargs, timeout=60)
        except requests.RequestException as exc:
            raise RuntimeError(
                f"Telegram API {method} request failed "
                f"({type(exc).__name__})") from None
        try:
            data = response.json()
        except ValueError:
            data = {}
        if response.status_code == 401 or data.get("error_code") == 401:
            raise TelegramAuthError(
                "Telegram rejected the bot token (401 Unauthorized). "
                "Check the token from @BotFather and re-run ./install.sh.")
        if not data.get("ok"):
            raise RuntimeError(
                f"Telegram API {method} failed "
                f"({response.status_code}): {data.get('description')}")
        return data["result"]

    def validate_token(self) -> dict:
        """Fail fast on a wrong token instead of retrying 401s forever."""
        me = self.api("getMe")
        username = me.get("username") or me.get("first_name") or "bot"
        log.info("Connected to Telegram as @%s", username)
        return me

    def send_message(self, chat_id, text, reply_to_message_id=None, reply_markup=None):
        payload = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "link_preview_options": {"is_disabled": True},
        }
        if reply_to_message_id:
            payload["reply_parameters"] = {"message_id": reply_to_message_id}
        if reply_markup:
            payload["reply_markup"] = reply_markup
        try:
            return self.api("sendMessage", **payload)
        except Exception:
            if reply_markup and _has_copy_button(reply_markup):
                payload["reply_markup"] = _without_copy_button(reply_markup)
                return self.api("sendMessage", **payload)
            raise

    def edit_message(self, chat_id, message_id, text, reply_markup=None):
        payload = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": "HTML",
            "link_preview_options": {"is_disabled": True},
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        return self.api("editMessageText", **payload)

    def safe_edit_message(self, chat_id, message_id, text, reply_markup=None) -> bool:
        if not chat_id or not message_id:
            return False
        try:
            self.edit_message(chat_id, message_id, text, reply_markup=reply_markup)
            return True
        except Exception as exc:
            if "message is not modified" in str(exc).lower():
                return True
            if reply_markup and _has_copy_button(reply_markup):
                try:
                    self.edit_message(
                        chat_id, message_id, text,
                        reply_markup=_without_copy_button(reply_markup),
                    )
                    return True
                except Exception:
                    pass
            log.warning("edit_message failed: %s", exc)
            return False

    def answer_callback_query(self, callback_query_id, text=None, show_alert=False):
        payload = {"callback_query_id": callback_query_id}
        if text:
            payload["text"] = text
        if show_alert:
            payload["show_alert"] = True
        return self.api("answerCallbackQuery", **payload)

    # -- Text --------------------------------------------------------------
    def help_text(self) -> str:
        return "\n".join([
            "<b>© TECHCLIN Shortlink Bypass Bot</b>",
            "",
            "Send me a shortlink and I will get the final link for you.",
            "You can send up to 5 links in one message.",
            "",
            "<b>Commands</b>",
            "<code>/bypass URL</code> — bypass a link (or just send the link)",
            "<code>/supported</code> — sites I support + expected times",
            "<code>/history</code> — your recent results",
            "<code>/stats</code> — your stats",
            "<code>/status</code> — bot status",
            "<code>/ping</code> — check I am alive",
            "<code>/help</code> — this message",
            "",
            "<b>Example</b>",
            "<code>https://shrinkme.click/ZTvkQYPJ</code>",
        ])

    def start_text(self) -> str:
        return "\n".join([
            "<b>© TECHCLIN Shortlink Bypass Bot</b>",
            "",
            "Send me a shortlink and I will get the final link for you.",
            "",
            self.help_text().split("\n\n", 2)[-1],
        ])

    def supported_text(self) -> str:
        lines = ["<b>Supported sites</b>", ""]
        lines.extend(supported_host_lines())
        lines += [
            "",
            "Times are typical, not a promise.",
            "Sites marked “needs …” only work when that extra service is running on the server.",
        ]
        return "\n".join(lines)

    def status_text(self) -> str:
        with self._jobs_lock:
            running = sum(1 for j in self._jobs.values() if j.state == "running")
            queued = sum(1 for j in self._jobs.values() if j.state == "queued")
        uptime = int(time.monotonic() - self.started_at)
        live = sum(1 for s in SUPPORTED_SITES if s.status in {"live_bypass", "token_bypass"})
        not_working = sum(1 for s in SUPPORTED_SITES if s.status in {"partial", "unsupported"})
        return "\n".join([
            "<b>© TECHCLIN Shortlink Bypass Bot</b>",
            "",
            "Status: <b>online</b>",
            f"Uptime: {uptime // 3600}h {(uptime % 3600) // 60}m",
            f"Workers: {self.config.workers} · running: {running} · queued: {queued}",
            f"Supported sites: {live} (+{not_working} not working yet)",
            f"Join gate: {'on' if self.config.gate_enabled else 'off'}",
        ])

    def history_text(self, user_id: int) -> str:
        rows = self.store.history(user_id, limit=10)
        if not rows:
            return "No history yet. Send me a shortlink to start."
        lines = ["<b>Your recent results</b>", ""]
        for row in rows:
            mark = "✅" if row["status"] == "success" else "❌"
            host = urlparse(row["input_url"]).hostname or row["input_url"]
            lines.append(f"{mark} <code>{escape(host)}</code> · {escape(row['status'])}")
            if row["status"] == "success" and row["bypass_url"]:
                lines.append(f"<code>{escape(row['bypass_url'])}</code>")
        return "\n".join(lines)

    def stats_text(self, user_id: int) -> str:
        stats = self.store.user_stats(user_id)
        total = stats.get("total") or 0
        success = stats.get("success") or 0
        failed = stats.get("failed") or 0
        avg = stats.get("avg_seconds")
        lines = [
            "<b>Your stats</b>",
            "",
            f"Total: {total}",
            f"Success: {success}",
            f"Failed: {failed}",
        ]
        if avg:
            lines.append(f"Average success time: {avg:.1f}s")
        if user_id in self.config.admin_ids:
            admin = self.store.admin_stats()
            lines += [
                "",
                "<b>Admin — all users</b>",
                f"Users: {admin.get('users') or 0}",
                f"Total: {admin.get('total') or 0} · "
                f"success: {admin.get('success') or 0} · "
                f"failed: {admin.get('failed') or 0}",
            ]
            for family, count in admin.get("top_families", []):
                lines.append(f"• {escape(str(family))}: {count}")
        return "\n".join(lines)

    # -- Join gate (optional, off by default) ------------------------------
    def required_join_keyboard(self) -> dict:
        return {"inline_keyboard": [[
            {"text": f"Join {self.config.required_join_title}",
             "url": self.config.required_join_link},
            {"text": "I joined, check again", "callback_data": "check_join"},
        ]]}

    def required_join_text(self) -> str:
        return "\n".join([
            "<b>One step first.</b>",
            f"Join <b>{escape(self.config.required_join_title)}</b> to use the bypass.",
            "",
            "After joining, tap <b>I joined, check again</b>.",
        ])

    def ensure_join_access(self, user_id: int | None) -> tuple[bool, str | None]:
        if not self.config.gate_enabled:
            return True, None
        if not user_id:
            return False, "missing-user-id"
        if user_id in self.config.admin_ids:
            return True, None
        cached = self._gate_cache.get(user_id)
        if cached and cached[1] > time.monotonic():
            return cached[0], None if cached[0] else "not-member"
        try:
            member = self.api(
                "getChatMember",
                chat_id=self.config.required_join_chat_id,
                user_id=user_id,
            )
        except Exception as exc:
            log.warning("getChatMember failed: %s", exc)
            return False, "check-failed"
        allowed = str(member.get("status") or "").lower() in ALLOWED_MEMBER_STATUSES
        self._gate_cache[user_id] = (
            allowed, time.monotonic() + self.config.gate_cache_ttl_seconds,
        )
        return allowed, None if allowed else "not-member"

    def send_join_gate(self, chat_id, message_id=None):
        return self.send_message(
            chat_id, self.required_join_text(),
            reply_to_message_id=message_id,
            reply_markup=self.required_join_keyboard(),
        )

    # -- Queue / workers ----------------------------------------------------
    def start_workers(self) -> None:
        for index in range(self.config.workers):
            thread = threading.Thread(
                target=self._worker_loop, name=f"bypass-worker-{index}", daemon=True,
            )
            thread.start()
            self._workers.append(thread)

    def _active_jobs(self, user_id: int | None = None) -> list[Job]:
        with self._jobs_lock:
            jobs = [j for j in self._jobs.values() if j.state in {"queued", "running"}]
        if user_id is not None:
            jobs = [j for j in jobs if j.user_id == user_id]
        return jobs

    def queue_position(self, job: Job) -> int:
        """1-based position among waiting jobs; 0 when running/finished."""
        with self._jobs_lock:
            waiting = sorted(
                (j for j in self._jobs.values() if j.state == "queued"),
                key=lambda j: j.created_at,
            )
        for index, waiting_job in enumerate(waiting, start=1):
            if waiting_job.id == job.id:
                return index
        return 0

    def submit_job(self, user_id: int, chat_id: int, reply_to: int | None,
                   check: UrlCheck) -> tuple[Job | None, str]:
        """Returns (job, outcome). Outcome: queued|duplicate|user-limit|queue-full."""
        assert check.site is not None
        with self._jobs_lock:
            active = [j for j in self._jobs.values() if j.state in {"queued", "running"}]
            for job in active:
                if job.user_id == user_id and job.url == check.url:
                    return job, "duplicate"
            if len([j for j in active if j.user_id == user_id]) >= self.config.per_user_max_jobs:
                return None, "user-limit"
            if len(active) >= self.config.queue_max:
                return None, "queue-full"
            job = Job(
                id=uuid.uuid4().hex[:12],
                user_id=user_id, chat_id=chat_id, reply_to=reply_to,
                url=check.url, site=check.site,
            )
            self._jobs[job.id] = job
        self._queue.put(job)
        return job, "queued"

    def cancel_job(self, job_id: str, user_id: int) -> bool:
        with self._jobs_lock:
            job = self._jobs.get(job_id)
            if not job or job.state not in {"queued", "running"}:
                return False
            if job.user_id != user_id and user_id not in self.config.admin_ids:
                return False
            was_queued = job.state == "queued"
            job.cancel_event.set()
            if was_queued:
                job.state = "cancelled"
        if was_queued:
            self._finish_cancelled(job)
        # Running jobs are finished by their worker when it sees the event;
        # the slot frees then (within ~1s), the engine thread may linger.
        return True

    def _worker_loop(self) -> None:
        while True:
            job = self._queue.get()
            try:
                self._run_job(job)
            except Exception:
                log.exception("worker crashed on job %s", job.id)
            finally:
                self._queue.task_done()
                self._refresh_queue_positions()

    def _run_job(self, job: Job) -> None:
        with self._jobs_lock:
            if job.state == "cancelled" or job.cancel_event.is_set():
                job.state = "cancelled"
                return
            job.state = "running"
            job.started_at = time.monotonic()
        self._edit_progress(job)

        box: dict[str, object] = {}

        def run_engine() -> None:
            try:
                box["result"] = self.engine_factory().analyze(job.url)
            except Exception as exc:  # logged server-side, never shown raw
                box["error"] = exc
                log.exception("engine failed for %s", job.url)

        engine_thread = threading.Thread(target=run_engine, daemon=True)
        engine_thread.start()
        deadline = time.monotonic() + self.config.job_timeout_seconds
        next_progress = time.monotonic() + self.config.progress_update_seconds
        while engine_thread.is_alive():
            engine_thread.join(timeout=0.5)
            if job.cancel_event.is_set():
                with self._jobs_lock:
                    job.state = "cancelled"
                self._finish_cancelled(job)
                return
            if time.monotonic() >= deadline:
                with self._jobs_lock:
                    job.state = "timeout"
                seconds = time.monotonic() - (job.started_at or job.created_at)
                self.store.record(job.user_id, job.chat_id, job.url,
                                  job.site.family, "failed", None, seconds)
                self.safe_edit_message(
                    job.chat_id, job.status_message_id,
                    f"❌ <b>Timed out</b> after {seconds:.0f}s.\n"
                    f"Site: <code>{escape(job.site.host)}</code>\n"
                    "The site may be slow or blocking the server. Try again later.",
                )
                return
            if time.monotonic() >= next_progress:
                self._edit_progress(job)
                next_progress = time.monotonic() + self.config.progress_update_seconds

        seconds = time.monotonic() - (job.started_at or job.created_at)
        with self._jobs_lock:
            job.state = "done"
        result = box.get("result")
        if result is not None and getattr(result, "status", 0) == 1 and getattr(result, "bypass_url", None):
            family = str(getattr(result, "family", job.site.family))
            self._cache[(job.user_id, job.url)] = CachedResult(
                bypass_url=result.bypass_url, family=family, seconds=seconds,
                expires_at=time.monotonic() + self.config.cache_ttl_seconds,
            )
            self.store.record(job.user_id, job.chat_id, job.url, family,
                              "success", result.bypass_url, seconds)
            text, markup = self.format_success(result.bypass_url, family, seconds)
            if not self.safe_edit_message(job.chat_id, job.status_message_id, text, reply_markup=markup):
                self.send_message(job.chat_id, text, reply_to_message_id=job.reply_to,
                                  reply_markup=markup)
        else:
            if result is not None:
                log.info("bypass failed url=%s family=%s message=%s stage=%s",
                         job.url, getattr(result, "family", None),
                         getattr(result, "message", None), getattr(result, "stage", None))
            self.store.record(job.user_id, job.chat_id, job.url, job.site.family,
                              "failed", None, seconds)
            text = self.format_failure(job, seconds)
            if not self.safe_edit_message(job.chat_id, job.status_message_id, text):
                self.send_message(job.chat_id, text, reply_to_message_id=job.reply_to)

    def _finish_cancelled(self, job: Job) -> None:
        seconds = time.monotonic() - (job.started_at or job.created_at)
        self.store.record(job.user_id, job.chat_id, job.url, job.site.family,
                          "cancelled", None, seconds)
        self.safe_edit_message(
            job.chat_id, job.status_message_id,
            f"🚫 <b>Cancelled.</b>\nSite: <code>{escape(job.site.host)}</code>",
        )

    def _refresh_queue_positions(self) -> None:
        for job in self._active_jobs():
            if job.state == "queued" and job.status_message_id:
                self._edit_progress(job)

    # -- Formatting ----------------------------------------------------------
    def format_progress(self, job: Job) -> str:
        position = self.queue_position(job)
        if job.state == "queued":
            stage = f"In queue — position {position}"
            elapsed = int(time.monotonic() - job.created_at)
        else:
            stage = "Working on it…"
            elapsed = int(time.monotonic() - (job.started_at or job.created_at))
        return "\n".join([
            "⏳ <b>Bypassing…</b>",
            f"Site: <code>{escape(job.site.host)}</code>",
            stage,
            f"Elapsed: {elapsed}s · usually {escape(job.site.solve_time_label)}",
        ])

    def _edit_progress(self, job: Job) -> None:
        markup = {"inline_keyboard": [[
            {"text": "🚫 Cancel", "callback_data": f"cancel:{job.id}"},
        ]]}
        self.safe_edit_message(
            job.chat_id, job.status_message_id,
            self.format_progress(job), reply_markup=markup,
        )

    def format_success(self, bypass_url: str, family: str, seconds: float,
                       cached: bool = False) -> tuple[str, dict]:
        note = " (from your recent result)" if cached else ""
        text = "\n".join([
            f"✅ <b>Done in {seconds:.1f}s</b>{note}",
            f"Site: <code>{escape(family)}</code>",
            "",
            f"<code>{escape(bypass_url)}</code>",
        ])
        markup = {"inline_keyboard": [[
            {"text": "🔗 Open link", "url": bypass_url},
            {"text": "📋 Copy", "copy_text": {"text": bypass_url}},
        ]]}
        return text, markup

    def format_failure(self, job: Job, seconds: float) -> str:
        lines = [
            f"❌ <b>Could not bypass this link</b> ({seconds:.1f}s)",
            f"Site: <code>{escape(job.site.host)}</code>",
            "",
            "The site may have changed, or it is blocking the server.",
        ]
        if job.site.extra_service:
            lines.append(
                f"This site also needs {escape(job.site.extra_service)} "
                "running on the server."
            )
        lines.append("Try again later, or send a different link.")
        return "\n".join(lines)

    # -- Message handling -----------------------------------------------------
    def parse_command(self, text: str) -> tuple[str, str]:
        raw = (text or "").strip()
        if not raw.startswith("/"):
            return "", raw
        parts = raw.split(maxsplit=1)
        command = parts[0].split("@", 1)[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""
        return command, arg

    def handle_text(self, chat_id, message_id, user_id, chat_type, text):
        command, arg = self.parse_command(text)

        # Info commands are never gated.
        if command in {"/start", "/help"}:
            self.send_message(
                chat_id,
                self.start_text() if command == "/start" else self.help_text(),
                reply_to_message_id=message_id,
            )
            return
        if command in {"/supported", "/sites"}:
            self.send_message(chat_id, self.supported_text(), reply_to_message_id=message_id)
            return
        if command == "/status":
            self.send_message(chat_id, self.status_text(), reply_to_message_id=message_id)
            return
        if command == "/ping":
            self.send_message(chat_id, "🏓 <b>Pong.</b> Bot is online.",
                              reply_to_message_id=message_id)
            return
        if command == "/history":
            self.send_message(chat_id, self.history_text(user_id or 0),
                              reply_to_message_id=message_id)
            return
        if command == "/stats":
            self.send_message(chat_id, self.stats_text(user_id or 0),
                              reply_to_message_id=message_id)
            return

        if command and command not in {"/bypass", "/adlink"}:
            self.send_message(
                chat_id,
                "Unknown command. Send <code>/help</code>, or just send me a shortlink.",
                reply_to_message_id=message_id,
            )
            return

        source = arg if command else text
        urls = extract_urls(source, limit=MAX_URLS_PER_MESSAGE + 1)
        if not urls:
            self.send_message(
                chat_id,
                "Send me a shortlink, for example:\n"
                "<code>https://shrinkme.click/ZTvkQYPJ</code>\n\n"
                "See <code>/supported</code> for the sites I can do.",
                reply_to_message_id=message_id,
            )
            return
        truncated = len(urls) > MAX_URLS_PER_MESSAGE
        urls = urls[:MAX_URLS_PER_MESSAGE]

        allowed, _detail = self.ensure_join_access(user_id)
        if not allowed:
            self.send_join_gate(chat_id, message_id)
            return

        # Cooldown between submissions (one message with many links = one).
        now = time.monotonic()
        last = self._last_submit.get(user_id or 0, 0.0)
        wait = self.config.cooldown_seconds - (now - last)
        if wait > 0:
            self.send_message(
                chat_id,
                f"⏱ Please wait {wait:.0f}s before sending more links.",
                reply_to_message_id=message_id,
            )
            return
        self._last_submit[user_id or 0] = now

        unsupported: list[str] = []
        partial: list[str] = []
        for url in urls:
            check = validate_url(url)
            if not check.ok:
                host = urlparse(url).hostname or url
                (partial if check.reason == "partial" else unsupported).append(host)
                continue
            self._submit_checked(user_id or 0, chat_id, message_id, check)

        notes: list[str] = []
        if truncated:
            notes.append(f"I only take the first {MAX_URLS_PER_MESSAGE} links per message.")
        if partial:
            notes.append(
                "Not working yet: "
                + ", ".join(f"<code>{escape(h)}</code>" for h in partial)
            )
        if unsupported:
            notes.append(
                "I don't support: "
                + ", ".join(f"<code>{escape(h)}</code>" for h in unsupported)
                + "\n\n<b>Supported sites</b>\n" + "\n".join(supported_host_lines())
            )
        if notes:
            self.send_message(chat_id, "\n\n".join(notes), reply_to_message_id=message_id)

    def _submit_checked(self, user_id: int, chat_id: int, message_id, check: UrlCheck) -> None:
        # Per-user cache: never share a final link across users.
        cached = self._cache.get((user_id, check.url))
        if cached and cached.expires_at > time.monotonic():
            text, markup = self.format_success(
                cached.bypass_url, cached.family, cached.seconds, cached=True,
            )
            self.send_message(chat_id, text, reply_to_message_id=message_id,
                              reply_markup=markup)
            return

        job, outcome = self.submit_job(user_id, chat_id, message_id, check)
        if outcome == "duplicate" and job is not None:
            self.send_message(
                chat_id,
                f"⏳ That <code>{escape(check.site.host if check.site else '')}</code> "
                "link is already being processed for you.",
                reply_to_message_id=message_id,
            )
            return
        if outcome == "user-limit":
            self.send_message(
                chat_id,
                f"You already have {self.config.per_user_max_jobs} links in progress. "
                "Wait for one to finish, or cancel one.",
                reply_to_message_id=message_id,
            )
            return
        if outcome == "queue-full" or job is None:
            self.send_message(
                chat_id,
                "The queue is full right now. Please try again in a few minutes.",
                reply_to_message_id=message_id,
            )
            return

        try:
            status_message = self.send_message(
                chat_id, self.format_progress(job),
                reply_to_message_id=message_id,
                reply_markup={"inline_keyboard": [[
                    {"text": "🚫 Cancel", "callback_data": f"cancel:{job.id}"},
                ]]},
            )
            job.status_message_id = status_message.get("message_id")
        except Exception:
            log.exception("could not send progress message")

    def handle_callback(self, callback_query: dict):
        data = (callback_query.get("data") or "").strip()
        query_id = callback_query.get("id")
        from_user = callback_query.get("from") or {}
        message = callback_query.get("message") or {}
        chat_id = (message.get("chat") or {}).get("id")
        message_id = message.get("message_id")
        user_id = from_user.get("id")
        if not query_id:
            return

        if data.startswith("cancel:"):
            job_id = data.split(":", 1)[1]
            if user_id and self.cancel_job(job_id, user_id):
                self.answer_callback_query(query_id, "Cancelling…")
            else:
                self.answer_callback_query(
                    query_id, "That job is already finished.", show_alert=True,
                )
            return

        if data == "check_join":
            if not chat_id or not message_id or not user_id:
                return
            # Force a fresh membership check.
            self._gate_cache.pop(user_id, None)
            allowed, _detail = self.ensure_join_access(user_id)
            if allowed:
                self.answer_callback_query(query_id, "Access unlocked. Send me a link!")
                self.safe_edit_message(chat_id, message_id, self.start_text())
            else:
                self.answer_callback_query(
                    query_id,
                    "I still can't see you in the group. Join first, then tap again.",
                    show_alert=True,
                )
                self.safe_edit_message(
                    chat_id, message_id, self.required_join_text(),
                    reply_markup=self.required_join_keyboard(),
                )
            return

        self.answer_callback_query(query_id)

    # -- Polling ---------------------------------------------------------------
    def run(self):
        log.info("© TECHCLIN Shortlink Bypass Bot starting "
                 "(workers=%s, gate=%s)", self.config.workers,
                 "on" if self.config.gate_enabled else "off")
        self.validate_token()
        while True:
            try:
                updates = self.api(
                    "getUpdates",
                    timeout=POLL_TIMEOUT,
                    offset=self.offset,
                    allowed_updates=["message", "callback_query"],
                )
                for update in updates:
                    self.offset = update["update_id"] + 1
                    self.store.set_offset(self.offset)
                    callback_query = update.get("callback_query") or {}
                    if callback_query:
                        self.handle_callback(callback_query)
                        continue
                    message = update.get("message") or {}
                    text = message.get("text")
                    if not text:
                        continue
                    chat = message.get("chat") or {}
                    from_user = message.get("from") or {}
                    # handle_text only queues work; it never waits on a job,
                    # so one slow link cannot block other users.
                    self.handle_text(
                        chat.get("id"),
                        message.get("message_id"),
                        from_user.get("id"),
                        chat.get("type") or "",
                        text,
                    )
            except KeyboardInterrupt:
                raise
            except TelegramAuthError:
                # Token revoked/wrong: exit so systemd + installer see a
                # real failure instead of an "active" 401 retry loop.
                log.error("Telegram auth failed; stopping. "
                          "Fix the bot token and restart the service.")
                raise
            except Exception:
                log.exception("polling loop error")
                time.sleep(3)


def _has_copy_button(markup: dict) -> bool:
    return any(
        "copy_text" in button
        for row in markup.get("inline_keyboard", [])
        for button in row
    )


def _without_copy_button(markup: dict) -> dict:
    return {"inline_keyboard": [
        [button for button in row if "copy_text" not in button]
        for row in markup.get("inline_keyboard", [])
    ]}


def main() -> int:
    logging.basicConfig(
        level=os.environ.get("SHORTLINK_LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit(
            "TELEGRAM_BOT_TOKEN is not set. Put it in .env (see .env.example) "
            "or run ./install.sh on the server."
        )
    try:
        TelegramShortlinkBot(token).run()
    except TelegramAuthError as exc:
        raise SystemExit(f"ERROR: {exc}") from None
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
