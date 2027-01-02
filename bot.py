"""
Bot Autónomo de Telegram + Servidor Desktop/Widget para Práctica Espaciada (SRS/FSRS) de Inglés C1.
- FSRS multi-paso (7 pasos en /new y /street, 4 pasos Retrieval-First en /review y /check, 3 pasos en consolidación).
- Ejercicios de producción oral y auditiva (/read, /listen, /shadow, /link, /fluent, /debate, /bugs, /write).
- Cola progresiva (/add, /topic, /grammar), check-in /hard y detección automática de festivos en Colombia.
"""

from __future__ import annotations

import asyncio
import base64
import hmac
import html
import http.server
import io
import json
import logging
import os
import random
import re
import threading
import time
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import holidays
import pytz
import edge_tts
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from dotenv import load_dotenv
from gtts import gTTS
from telegram import (
    BotCommand,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReactionTypeEmoji,
    Update,
)
from telegram.ext import (
    Application,
    ApplicationHandlerStop,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    TypeHandler,
    filters,
)

from ai_tutor import (
    AITutor,
    CORE_INTEREST_READING_TOPICS,
    CORE_NEW_TERM_CATEGORIES,
    OPEN_WORLD_READING_TOPICS,
    STREET_RAW_CATEGORIES,
)
from charts import render_progress_chart
from english_apis import (
    assess_pronunciation_azure,
    fetch_human_pronunciation_audio,
    format_azure_pronunciation_html,
    lookup_dictionary_word,
    validate_term_spelling,
)
from srs_manager import SRSManager

load_dotenv()

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

BOGOTA_TZ = pytz.timezone("America/Bogota")
DEFAULT_DAILY_REVIEW_CAP = 8
BACKLOG_DOWNSIZE_2_THRESHOLD = 16
BACKLOG_DOWNSIZE_1_THRESHOLD = 21
BACKLOG_PAUSE_NEW_THRESHOLD = 26


def _new_terms_target_for_backlog(deferred_count: int) -> int:
    """Devuelve cuántos términos nuevos entregar hoy según el excedente diferido en cola."""
    if deferred_count >= BACKLOG_PAUSE_NEW_THRESHOLD:
        return 0
    if deferred_count >= BACKLOG_DOWNSIZE_1_THRESHOLD:
        return 1
    if deferred_count >= BACKLOG_DOWNSIZE_2_THRESHOLD:
        return 2
    return 3


def _clean_env(name: str, default: str = "") -> str:
    val = os.getenv(name, default)
    if not val:
        return default
    return val.strip().strip('"').strip("'")


def _clean_secret_key(raw_key: str | None) -> str:
    """Elimina agresivamente saltos de línea, espacios y caracteres de control de una clave API."""
    if not raw_key:
        return ""
    cleaned = str(raw_key).strip().strip("\"'")
    cleaned = re.sub(r"[\s\r\n\t\x00-\x1f\x7f-\x9f\u200b-\u200f\ufeff]+", "", cleaned)
    return re.sub(r"[^\x21-\x7E]", "", cleaned)


TELEGRAM_BOT_TOKEN = _clean_secret_key(_clean_env("TELEGRAM_BOT_TOKEN"))
TELEGRAM_CHAT_ID = _clean_secret_key(_clean_env("TELEGRAM_CHAT_ID"))
GEMINI_API_KEY = _clean_env("GEMINI_API_KEY")
GEMINI_API_KEYS = _clean_env("GEMINI_API_KEYS")
DEEPSEEK_API_KEY = _clean_secret_key(_clean_env("DEEPSEEK_API_KEY"))
GROQ_API_KEY = _clean_env("GROQ_API_KEY")
GROQ_API_KEYS = _clean_env("GROQ_API_KEYS")
AZURE_SPEECH_KEY = _clean_secret_key(_clean_env("AZURE_SPEECH_KEY"))
AZURE_SPEECH_REGION = _clean_secret_key(_clean_env("AZURE_SPEECH_REGION", "eastus")) or "eastus"
WIDGET_TOKEN = _clean_secret_key(_clean_env("WIDGET_TOKEN"))

BOT_STARTED_AT = time.monotonic()
LAST_BOT_ERROR: dict[str, Any] | None = None

srs = SRSManager(storage_path=os.getenv("SRS_STORAGE_PATH", "srs_data.json"))
tutor = AITutor(
    api_key=GEMINI_API_KEY,
    gemini_api_keys=GEMINI_API_KEYS,
    deepseek_api_key=DEEPSEEK_API_KEY,
    groq_api_key=GROQ_API_KEY,
    groq_api_keys=GROQ_API_KEYS,
)
scheduler = AsyncIOScheduler(
    timezone=BOGOTA_TZ,
    job_defaults={
        "misfire_grace_time": 300,
        "coalesce": True,
        "max_instances": 1,
    },
)
MAIN_EVENT_LOOP: asyncio.AbstractEventLoop | None = None
BOT_APP: Application | None = None

_DESKTOP_SESSION_TITLES = {
    "morning_new_terms": "Daily Vocabulary",
    "intraday_check": "Midday Recall",
    "nightly_review": "Spaced Review",
    "weekend_rewrite": "Weekend Practice",
    "weekend_prepositions": "Collocations & Prepositions",
    "weekend_production": "Active Recall",
    "fluency_sprint": "Fluency Sprint (4-3-2)",
    "shadowing_drill": "Shadowing & Tongue Twisters",
    "connected_speech": "Connected Speech Lab",
    "weekly_writing": "Weekly Writing",
    "micro_debate": "Hot Take Micro-Debate",
    "bug_hunt": "Hunt Your Own Bug",
}


def get_colombian_holiday_name(target_date=None) -> str | None:
    d = target_date or datetime.now(BOGOTA_TZ).date()
    co_holidays = holidays.country_holidays("CO", years=d.year)
    return co_holidays.get(d)


_SCHEDULE_MODULES: dict[str, dict[str, Any]] = {
    "quiz":       {"cmd": "/quiz",       "label": "Contextual Recall Quiz",          "note": "10 MCQs (tap A–D)", "prewarm": True},
    "mix":        {"cmd": "/mix",        "label": "Adaptive Mix Quiz",               "note": "10 varied MCQs (A–D)", "prewarm": True},
    "weak":       {"cmd": "/weak",       "label": "Rescue Drill (Weak Terms)",       "note": "5-question leech drill", "prewarm": False},
    "review":     {"cmd": "/review",     "label": "Spaced Review (Retrieval-First)", "note": "4 steps • Peek Card", "prewarm": False},
    "check":      {"cmd": "/check",      "label": "Midday Recall Check",             "note": "4 steps • Quick recall", "prewarm": False},
    "new":        {"cmd": "/new",        "label": "Daily C1 Vocabulary",             "note": "3 terms • 7 steps", "prewarm": True},
    "street":     {"cmd": "/street",     "label": "Street & Real-Life English",      "note": "3 terms • 7 steps", "prewarm": True},
    "read":       {"cmd": "/read",       "label": "Context Reading",                 "note": "Article + HVPT Audio + Quiz", "prewarm": True},
    "listen":     {"cmd": "/listen",     "label": "Listening-First Reading",         "note": "HVPT Audio + Quiz before text", "prewarm": True},
    "shadow":     {"cmd": "/shadow",     "label": "Shadowing & Tongue Twisters",     "note": "4x • Azure Phoneme Score", "prewarm": False},
    "rewrite":    {"cmd": "/rewrite",    "label": "Sentence Upgrade",                "note": "3 steps", "prewarm": False},
    "flash":      {"cmd": "/flash",      "label": "Lightning Flashcards",            "note": "5 quick FSRS cards · 60s", "prewarm": False},
    "link":       {"cmd": "/link",       "label": "Connected Speech Lab",            "note": "Natural speed linking", "prewarm": False},
    "write":      {"cmd": "/write",      "label": "Weekly Writing Challenge",        "note": "4 general topics", "prewarm": False},
    "production": {"cmd": "/production", "label": "Active Recall Production",        "note": "3 steps", "prewarm": False},
    "hard":       {"cmd": "/hard",       "label": "Hard Terms Check-in",             "note": "Multi-select to reinforce", "prewarm": False},
    "bugs":       {"cmd": "/bugs",       "label": "Hunt Your Own Bug",               "note": "Fix your real ES➔EN traps", "prewarm": False},
    "fluent":     {"cmd": "/fluent",     "label": "Fluency Sprint 4-3-2",            "note": "Timed speaking sprint", "prewarm": False},
    "debate":     {"cmd": "/debate",     "label": "Micro-Debate",                    "note": "Take a stance & argue", "prewarm": False},
}

_SCHEDULE_DAY_ORDER = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
_SCHEDULE_GROUPS = ("daily", "weekday", "consolidation")

_DEFAULT_SCHEDULE_ENTRIES: list[dict[str, Any]] = [
    {"id": "sch_quiz_daily",      "module": "quiz",       "group": "daily",         "hour": 7,  "minute": 0,  "days": "mon-sun",         "label": "Contextual Recall Quiz",                "note": "10 MCQs (tap A–D)",                          "enabled": True},
    {"id": "sch_review_8am",      "module": "review",     "group": "weekday",       "hour": 8,  "minute": 0,  "days": "mon-fri",         "label": "Early Spaced Review (Retrieval-First)", "note": "4 steps • Peek Card",                        "enabled": True},
    {"id": "sch_new_9am",         "module": "new",        "group": "weekday",       "hour": 9,  "minute": 0,  "days": "mon,wed,fri",     "label": "Daily C1 Vocabulary",                   "note": "3 terms • 7 steps • random category",        "enabled": True},
    {"id": "sch_street_9am",      "module": "street",     "group": "weekday",       "hour": 9,  "minute": 0,  "days": "tue,thu",         "label": "Street & Real-Life English",            "note": "3 terms • 7 steps • random category",        "enabled": True},
    {"id": "sch_read_1020am",     "module": "read",       "group": "weekday",       "hour": 10, "minute": 20, "days": "mon-fri",         "label": "Morning Context Reading",               "note": "Article + HVPT Audio + Quiz",                "enabled": True},
    {"id": "sch_shadow_1115am",   "module": "shadow",     "group": "weekday",       "hour": 11, "minute": 15, "days": "mon-fri",         "label": "Shadowing & Tongue Twisters (4x)",      "note": "Mon–Fri • Azure Phoneme Score",              "enabled": True},
    {"id": "sch_listen_2pm",      "module": "listen",     "group": "weekday",       "hour": 14, "minute": 0,  "days": "mon-fri",         "label": "Listening-First Reading",               "note": "HVPT Audio + Quiz before text",              "enabled": True},
    {"id": "sch_review_310pm",    "module": "review",     "group": "weekday",       "hour": 15, "minute": 10, "days": "mon-fri",         "label": "Afternoon FSRS Review",                 "note": "4 steps • Retrieval-First",                  "enabled": True},
    {"id": "sch_review_6pm",      "module": "review",     "group": "weekday",       "hour": 18, "minute": 0,  "days": "mon-fri",         "label": "Evening Spaced Review (Retrieval-First)","note": "4 steps • Peek Card",                        "enabled": True},
    {"id": "sch_hard_fri",        "module": "hard",       "group": "weekday",       "hour": 19, "minute": 40, "days": "fri",             "label": "Weekly Hard Terms Check-in",            "note": "Fridays (non-holiday) • Multi-select",       "enabled": True},
    {"id": "sch_bugs_wed",        "module": "bugs",       "group": "weekday",       "hour": 20, "minute": 40, "days": "wed",             "label": "Hunt Your Own Bug",                     "note": "Wednesdays • Fix your real ES➔EN traps",     "enabled": True},
    {"id": "sch_rewrite_wknd",    "module": "rewrite",    "group": "consolidation", "hour": 8,  "minute": 30, "days": "mon-sun",         "label": "Morning Sentence Upgrade",              "note": "3 steps",                                    "enabled": True},
    {"id": "sch_shadow_sat",      "module": "shadow",     "group": "consolidation", "hour": 10, "minute": 15, "days": "sat",             "label": "Weekend Shadowing Drill",               "note": "Saturdays only • Azure Phoneme Score",       "enabled": True},
    {"id": "sch_flash_wknd",      "module": "flash",      "group": "consolidation", "hour": 11, "minute": 0,  "days": "mon-sun",         "label": "Lightning Flashcards",                  "note": "5 quick FSRS cards · 60s",                   "enabled": True},
    {"id": "sch_mix_wknd",        "module": "mix",        "group": "consolidation", "hour": 14, "minute": 0,  "days": "mon-sun",         "label": "Afternoon Adaptive Mix Quiz",           "note": "10 varied MCQs (A–D)",                       "enabled": True},
    {"id": "sch_new_wknd",        "module": "new",        "group": "consolidation", "hour": 16, "minute": 0,  "days": "mon,wed,fri,sun", "label": "Daily C1 Vocabulary",                   "note": "Sun & Mon/Wed/Fri hol. • 3 terms • 7 steps", "enabled": True},
    {"id": "sch_street_wknd",     "module": "street",     "group": "consolidation", "hour": 16, "minute": 0,  "days": "tue,thu,sat",     "label": "Street & Real-Life English",            "note": "Sat & Tue/Thu hol. • 3 terms • 7 steps",     "enabled": True},
    {"id": "sch_link_wknd",       "module": "link",       "group": "consolidation", "hour": 17, "minute": 0,  "days": "mon-sun",         "label": "Connected Speech Lab",                  "note": "Natural speed linking",                      "enabled": True},
    {"id": "sch_write_sun",       "module": "write",      "group": "consolidation", "hour": 19, "minute": 0,  "days": "sun",             "label": "Weekly Writing Challenge",              "note": "Sundays only · 4 general topics",            "enabled": True},
    {"id": "sch_production_wknd", "module": "production", "group": "consolidation", "hour": 21, "minute": 30, "days": "mon-sun",         "label": "Nightly Active Recall",                 "note": "3 steps",                                    "enabled": True},
]


def _expand_days_expr(expr: str) -> list[str]:
    clean = str(expr or "").strip().lower().replace(" ", "")
    if not clean or clean in ("all", "everyday", "*"):
        return list(_SCHEDULE_DAY_ORDER)
    if clean in ("weekdays", "weekday"):
        return ["mon", "tue", "wed", "thu", "fri"]
    if clean in ("weekends", "weekend"):
        return ["sat", "sun"]
    picked: list[str] = []
    for part in clean.split(","):
        if not part:
            continue
        if "-" in part:
            bounds = part.split("-", 1)
            if bounds[0] in _SCHEDULE_DAY_ORDER and bounds[1] in _SCHEDULE_DAY_ORDER:
                i0 = _SCHEDULE_DAY_ORDER.index(bounds[0])
                i1 = _SCHEDULE_DAY_ORDER.index(bounds[1])
                if i0 <= i1:
                    rng = _SCHEDULE_DAY_ORDER[i0 : i1 + 1]
                else:
                    rng = _SCHEDULE_DAY_ORDER[i0:] + _SCHEDULE_DAY_ORDER[: i1 + 1]
                for d in rng:
                    if d not in picked:
                        picked.append(d)
                continue
        if part in _SCHEDULE_DAY_ORDER and part not in picked:
            picked.append(part)
    return picked


def _normalize_days_expr(raw: str, group: str = "daily") -> str:
    days = _expand_days_expr(raw)
    if not days:
        return "mon-fri" if group == "weekday" else "mon-sun"
    ordered = [d for d in _SCHEDULE_DAY_ORDER if d in days]
    if ordered == _SCHEDULE_DAY_ORDER:
        return "mon-sun"
    if ordered == ["mon", "tue", "wed", "thu", "fri"]:
        return "mon-fri"
    if ordered == ["sat", "sun"]:
        return "sat,sun"
    return ",".join(ordered)


def _format_time_12h(hour: int, minute: int) -> str:
    h = int(hour) % 24
    m = int(minute) % 60
    suffix = "AM" if h < 12 else "PM"
    h12 = h % 12 or 12
    return f"{h12:02d}:{m:02d} {suffix}"


def _format_days_badge(days_expr: str) -> str:
    norm = _normalize_days_expr(days_expr)
    if norm in ("mon-sun", "mon-fri"):
        return ""
    return ", ".join(p.capitalize() for p in norm.split(","))


def _subtract_minutes_cron(hour: int, minute: int, days_expr: str, delta: int = 15) -> tuple[int, int, str]:
    total = hour * 60 + minute - delta
    if total >= 0:
        return total // 60, total % 60, _normalize_days_expr(days_expr)
    total += 1440
    shifted = []
    for d in _expand_days_expr(days_expr):
        idx = (_SCHEDULE_DAY_ORDER.index(d) - 1) % 7
        sd = _SCHEDULE_DAY_ORDER[idx]
        if sd not in shifted:
            shifted.append(sd)
    return total // 60, total % 60, ",".join(d for d in _SCHEDULE_DAY_ORDER if d in shifted) or "mon-sun"


def _normalize_schedule_entry(payload: dict[str, Any], existing: dict[str, Any] | None = None) -> dict[str, Any]:
    base = dict(existing or {})
    module = str(payload.get("module", base.get("module", ""))).strip().lower().lstrip("/")
    if module not in _SCHEDULE_MODULES:
        raise ValueError(f"Unsupported module '{module}'. Valid: {', '.join(sorted(_SCHEDULE_MODULES.keys()))}")
    spec = _SCHEDULE_MODULES[module]

    group = str(payload.get("group", base.get("group", "daily"))).strip().lower()
    if group not in _SCHEDULE_GROUPS:
        raise ValueError("Group must be daily, weekday, or consolidation.")

    raw_time = payload.get("time_24h")
    if isinstance(raw_time, str) and ":" in raw_time:
        hh_s, mm_s = raw_time.strip().split(":", 1)
        hour = int(hh_s)
        minute = int(mm_s)
    else:
        hour = int(payload.get("hour", base.get("hour", 9)))
        minute = int(payload.get("minute", base.get("minute", 0)))
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError("Time must be between 00:00 and 23:59.")

    raw_days = payload.get("days", base.get("days", "mon-fri" if group == "weekday" else "mon-sun"))
    days = _normalize_days_expr(str(raw_days), group=group)

    label = str(payload.get("label", base.get("label", spec["label"])) or spec["label"]).strip()[:80]
    note = str(payload.get("note", base.get("note", spec["note"])) or spec["note"]).strip()[:100]
    enabled = bool(payload.get("enabled", base.get("enabled", True)))
    entry_id = str(base.get("id") or payload.get("id") or f"sch_{module}_{uuid4().hex[:6]}").strip()[:32]
    return {
        "id": entry_id,
        "module": module,
        "group": group,
        "hour": hour,
        "minute": minute,
        "days": days,
        "label": label or spec["label"],
        "note": note or spec["note"],
        "enabled": enabled,
    }


def _get_effective_schedule_entries() -> list[dict[str, Any]]:
    stored = srs.get_schedule_entries()
    if stored:
        out: list[dict[str, Any]] = []
        for item in stored:
            try:
                out.append(_normalize_schedule_entry(item, existing=item))
            except Exception:
                continue
        if out:
            return out
    return [dict(item) for item in _DEFAULT_SCHEDULE_ENTRIES]


def _entry_display_time(entry: dict[str, Any]) -> str:
    t12 = _format_time_12h(int(entry["hour"]), int(entry["minute"]))
    day_badge = _format_days_badge(str(entry.get("days", "mon-sun")))
    return f"{t12} ({day_badge})" if day_badge else t12


async def _run_scheduled_entry(app: Application | None, entry_id: str) -> None:
    entry = next((e for e in _get_effective_schedule_entries() if e["id"] == entry_id), None)
    if not entry or not entry.get("enabled", True):
        return
    module = entry["module"]
    group = entry["group"]
    sched_mode = None if group == "daily" else group
    if module in ("quiz", "mix", "weak"):
        await job_vocab_quiz(app, schedule_mode=sched_mode, quiz_mode=module)
    elif module == "review":
        await job_nightly_review(app, schedule_mode=group)
    elif module == "check":
        if _should_run_scheduled_job(sched_mode, None, False):
            await job_intraday_check(app)
    elif module == "new":
        await job_morning_new_terms(app, mode="standard", schedule_mode=sched_mode)
    elif module == "street":
        await job_morning_new_terms(app, mode="street", schedule_mode=sched_mode)
    elif module == "read":
        await job_daily_reading(app, listening_first=False, schedule_mode=sched_mode)
    elif module == "listen":
        await job_daily_reading(app, listening_first=True, schedule_mode=sched_mode)
    elif module == "shadow":
        await job_shadowing_drill(app, schedule_mode=sched_mode)
    elif module == "rewrite":
        await job_weekend_rewrite(app, schedule_mode=group)
    elif module == "flash":
        await job_flash_review(app, schedule_mode=sched_mode, limit=5)
    elif module == "link":
        await job_connected_speech_drill(app, schedule_mode=sched_mode)
    elif module == "write":
        if _should_run_scheduled_job(sched_mode, None, False):
            await job_weekly_writing(app)
    elif module == "production":
        await job_weekend_production(app, schedule_mode=group)
    elif module == "hard":
        await job_friday_hard_terms_checkin(app, schedule_mode=sched_mode)
    elif module == "bugs":
        await job_bug_hunt(app, schedule_mode=sched_mode)
    elif module == "fluent":
        await job_fluency_sprint(app, schedule_mode=sched_mode)
    elif module == "debate":
        await job_micro_debate(app, schedule_mode=sched_mode)


async def _run_prewarm_entry(app: Application | None, entry_id: str) -> None:
    entry = next((e for e in _get_effective_schedule_entries() if e["id"] == entry_id), None)
    if not entry or not entry.get("enabled", True):
        return
    module = entry["module"]
    sched_mode = None if entry["group"] == "daily" else entry["group"]
    if module in ("quiz", "mix"):
        await job_prewarm_vocab_quiz(app, schedule_mode=sched_mode, quiz_mode=module)
    elif module == "new":
        await job_prewarm_new_terms(app, mode="standard", schedule_mode=sched_mode)
    elif module == "street":
        await job_prewarm_new_terms(app, mode="street", schedule_mode=sched_mode)
    elif module == "read":
        await job_prewarm_reading(app, listening_first=False, schedule_mode=sched_mode)
    elif module == "listen":
        await job_prewarm_reading(app, listening_first=True, schedule_mode=sched_mode)


def _sync_dynamic_scheduler(application: Application | None) -> int:
    """Reconstruye todos los jobs dinámicos de APScheduler a partir de srs.data['schedule_entries']."""
    if application is None:
        return 0
    for job in list(scheduler.get_jobs()):
        if job.id.startswith("dyn_sched:") or job.id.startswith("dyn_prewarm:"):
            try:
                scheduler.remove_job(job.id)
            except Exception:
                pass

    entries = _get_effective_schedule_entries()
    registered = 0
    for entry in entries:
        if not entry.get("enabled", True):
            continue
        eid = entry["id"]
        hour = int(entry["hour"])
        minute = int(entry["minute"])
        days = _normalize_days_expr(entry["days"], group=entry["group"])
        scheduler.add_job(
            _run_scheduled_entry,
            CronTrigger(day_of_week=days, hour=hour, minute=minute, timezone=BOGOTA_TZ),
            args=[application, eid],
            id=f"dyn_sched:{eid}",
            replace_existing=True,
        )
        registered += 1
        if _SCHEDULE_MODULES.get(entry["module"], {}).get("prewarm"):
            ph, pm, pdays = _subtract_minutes_cron(hour, minute, days, delta=15)
            scheduler.add_job(
                _run_prewarm_entry,
                CronTrigger(day_of_week=pdays, hour=ph, minute=pm, timezone=BOGOTA_TZ),
                args=[application, eid],
                id=f"dyn_prewarm:{eid}",
                replace_existing=True,
            )
    logger.info("Dynamic scheduler synced: %d active schedule entries.", registered)
    return registered


def _build_schedule_overview() -> dict[str, Any]:
    """Fuente única de verdad (editable y sincronizada) con todos los horarios diarios, hábiles y festivos."""
    now_dt = datetime.now(BOGOTA_TZ)
    now_str = now_dt.strftime("%Y-%m-%d %H:%M %Z")
    holiday_name = get_colombian_holiday_name(now_dt.date())
    consolidation = is_consolidation_day(now_dt.date())
    day_mode = (
        f"HOLIDAY ({holiday_name})"
        if holiday_name
        else ("WEEKEND MODE" if consolidation else "WEEKDAY MODE")
    )

    entries = sorted(
        _get_effective_schedule_entries(),
        key=lambda e: (int(e["hour"]), int(e["minute"]), str(e["module"])),
    )

    def _to_item(e: dict[str, Any]) -> dict[str, Any]:
        spec = _SCHEDULE_MODULES.get(e["module"], {"cmd": f"/{e['module']}"})
        days_lbl = _format_days_badge(e["days"])
        note_parts = []
        if not e.get("enabled", True):
            note_parts.append("PAUSED")
        if days_lbl:
            note_parts.append(days_lbl)
        if e.get("note"):
            note_parts.append(str(e["note"]))
        return {
            "id": e["id"],
            "module": e["module"],
            "group": e["group"],
            "hour": int(e["hour"]),
            "minute": int(e["minute"]),
            "days": e["days"],
            "enabled": bool(e.get("enabled", True)),
            "time": _entry_display_time(e),
            "cmd": spec["cmd"],
            "label": e["label"],
            "note": " • ".join(note_parts),
            "raw_note": str(e.get("note") or ""),
        }

    groups = [
        {
            "id": "daily",
            "title": "DAILY (Mon–Sun)",
            "subtitle": "Runs every single day including holidays",
            "active_today": True,
            "items": [_to_item(e) for e in entries if e["group"] == "daily"],
        },
        {
            "id": "weekday",
            "title": "WEEKDAYS (Mon–Fri)",
            "subtitle": "Auto-skips Colombian public holidays",
            "active_today": not consolidation,
            "items": [_to_item(e) for e in entries if e["group"] == "weekday"],
        },
        {
            "id": "consolidation",
            "title": "WEEKENDS & HOLIDAYS",
            "subtitle": "Saturdays, Sundays & Colombian Holidays (Flexible Mode)",
            "active_today": consolidation,
            "items": [_to_item(e) for e in entries if e["group"] == "consolidation"],
        },
    ]

    plain_lines = [f"TIME: {now_str} ({day_mode})"]
    html_lines = [
        "📅 <b>BOT SCHEDULE (EDITABLE)</b>",
        f"<b>TIME:</b> <code>{html.escape(now_str)}</code>",
        f"<b>TODAY'S MODE:</b> <code>{html.escape(day_mode)}</code>",
    ]
    for grp in groups:
        active_tag = " [ACTIVE TODAY]" if grp["active_today"] else ""
        active_html = "  <code>[ACTIVE TODAY]</code>" if grp["active_today"] else ""
        plain_lines.append(f"\n{grp['title']}{active_tag} ({grp['subtitle']}):")
        html_lines.append(f"\n<b>{html.escape(grp['title'])}</b>{active_html}")
        html_lines.append(f"<i>{html.escape(grp['subtitle'])}</i>")
        if not grp["items"]:
            plain_lines.append("• (No slots scheduled)")
            html_lines.append("<i>• No slots scheduled</i>")
        for it in grp["items"]:
            paused_tag = " [PAUSED]" if not it["enabled"] else ""
            plain_lines.append(f"• {it['time']}  {it['label']}{paused_tag} ({it['cmd']} — {it['note']})")
            html_lines.append(
                f"• <code>{html.escape(it['time'])}</code> — "
                f"{'<s>' if not it['enabled'] else ''}<b>{html.escape(it['label'])}</b>{'</s>' if not it['enabled'] else ''} "
                f"(<code>{html.escape(it['cmd'])}</code> · <i>{html.escape(it['note'])}</i>)"
            )
    html_lines.append(
        "\n<i>Commands:</i> <code>/schedule add review 19:30 weekday</code> · "
        "<code>/schedule move &lt;id&gt; 19:00</code> · <code>/schedule del &lt;id&gt;</code> · <code>/schedule reset</code>"
    )

    return {
        "time": now_str,
        "day_mode": day_mode,
        "holiday_name": holiday_name or "",
        "is_consolidation": consolidation,
        "editable": True,
        "groups": groups,
        "entries": entries,
        "modules": [
            {"id": mid, "cmd": mspec["cmd"], "label": mspec["label"], "note": mspec["note"]}
            for mid, mspec in _SCHEDULE_MODULES.items()
        ],
        "plain_text": "\n".join(plain_lines),
        "html_text": "\n".join(html_lines),
    }


def _build_telegram_schedule_keyboard(selected_id: str | None = None) -> InlineKeyboardMarkup:
    entries = sorted(
        _get_effective_schedule_entries(),
        key=lambda e: (int(e["hour"]), int(e["minute"]), str(e["module"])),
    )
    if selected_id:
        ent = next((e for e in entries if e["id"] == selected_id), None)
        if ent:
            t_lbl = _format_time_12h(int(ent["hour"]), int(ent["minute"]))
            toggle_lbl = "⏸ Pause" if ent.get("enabled", True) else "▶️ Enable"
            next_grp = {"daily": "weekday", "weekday": "consolidation", "consolidation": "daily"}[ent["group"]]
            grp_lbl = {"daily": "Daily", "weekday": "Weekday", "consolidation": "Weekend"}[next_grp]
            return InlineKeyboardMarkup([
                [
                    InlineKeyboardButton(f"⏪ -30m ({t_lbl})", callback_data=f"sched:shift:-30:{selected_id}"),
                    InlineKeyboardButton("⏩ +30m", callback_data=f"sched:shift:30:{selected_id}"),
                ],
                [
                    InlineKeyboardButton(toggle_lbl, callback_data=f"sched:toggle:{selected_id}"),
                    InlineKeyboardButton(f"📁 → {grp_lbl}", callback_data=f"sched:group:{next_grp}:{selected_id}"),
                ],
                [
                    InlineKeyboardButton("🗑 Delete", callback_data=f"sched:del:{selected_id}"),
                    InlineKeyboardButton("⬅️ Back", callback_data="sched:list"),
                ],
            ])
    rows: list[list[InlineKeyboardButton]] = []
    pair: list[InlineKeyboardButton] = []
    for e in entries:
        dot = "🟢" if e.get("enabled", True) else "⏸"
        btn_txt = f"{dot} {int(e['hour']):02d}:{int(e['minute']):02d} /{e['module']}"
        pair.append(InlineKeyboardButton(btn_txt, callback_data=f"sched:pick:{e['id']}"))
        if len(pair) == 2:
            rows.append(pair)
            pair = []
    if pair:
        rows.append(pair)
    rows.append([
        InlineKeyboardButton("➕ Add Help", callback_data="sched:addhelp"),
        InlineKeyboardButton("♻️ Reset Defaults", callback_data="sched:reset"),
    ])
    return InlineKeyboardMarkup(rows)


def is_consolidation_day(target_date=None) -> bool:
    d = target_date or datetime.now(BOGOTA_TZ).date()
    if d.weekday() in (5, 6):
        return True
    return get_colombian_holiday_name(d) is not None


def _should_run_scheduled_job(
    schedule_mode: str | None,
    chat_id: str | int | None,
    silent: bool,
) -> bool:
    """Evita choques entre horario de semana y horario de festivos/fines de semana en crons automáticos."""
    if silent or chat_id is not None or not schedule_mode:
        return True
    if srs.is_day_off_today():
        return False
    consolidation = is_consolidation_day()
    if schedule_mode == "weekday":
        return not consolidation
    if schedule_mode == "consolidation":
        return consolidation
    return True


_TG_CELEBRATION_EFFECT_ID = "5046509860389126442"
_TG_FIRE_EFFECT_ID = "5104841245755180586"


def _progress_bar_text(current: int, total: int, width: int = 8) -> str:
    total = max(1, int(total or 1))
    current = max(0, min(total, int(current or 0)))
    filled = round((current / total) * width)
    return "█" * filled + "░" * (width - filled)


def _step_dots_text(current: int, total: int) -> str:
    total_clamped = max(1, min(12, int(total or 1)))
    cur_clamped = max(1, min(total_clamped, int(current or 1)))
    return " ".join("●" if i <= cur_clamped else "○" for i in range(1, total_clamped + 1))


def _build_workout_completed_html(
    session_label: str,
    streak_days: int,
    srs_updates_lines: list[str] | None = None,
    total_steps: int = 0,
) -> str:
    """Construye una tarjeta editorial 'Workout Completed' con bloque expandible de telemetría FSRS."""
    stats = srs.get_stats_summary()
    imp = stats.get("improvement") or {}
    ret = imp.get("fsrs_retention_pct")
    ret_str = f"{ret}%" if ret is not None else "—"
    ema = (srs.data.get("skill_tracker") or {}).get("ema") or {}
    sp = ema.get("spelling")
    nat = ema.get("naturalness")
    co = ema.get("cohesion")
    ema_line = (
        f"• <b>EMA Scores:</b> Spelling <code>{sp}/10</code> • Naturalness <code>{nat}/10</code> • Flow <code>{co}/10</code>"
        if sp is not None and nat is not None and co is not None
        else "• <b>EMA Scores:</b> <code>Calibrating...</code>"
    )
    steps_chip = f"  •  <code>✅ {total_steps}/{total_steps} STEPS</code>" if total_steps > 0 else ""
    lines = [
        f"🏆 <b>WORKOUT COMPLETED — {html.escape(session_label.upper())}</b>\n<code>───────────────</code>",
        f"🔥 <b>ACTIVE STREAK:</b> <code>{streak_days} DAY(S)</code>{steps_chip}",
    ]
    if srs_updates_lines:
        lines.append("📈 <b>FSRS MEMORY PROGRESSION:</b>\n\n" + "\n\n".join(srs_updates_lines))
    lines.append(
        "<blockquote expandable><b>📊 SESSION TELEMETRY &amp; BANK SNAPSHOT (tap to expand):</b>\n\n"
        f"• <b>Memory Bank:</b> <code>{stats['total']}</code> terms "
        f"(🟢 <code>{stats['mastered']}</code> Mastered • 🔵 <code>{stats['reviewing']}</code> Reviewing • 🟡 <code>{stats['learning']}</code> Learning)\n"
        f"• <b>Due Today Remaining:</b> <code>{stats['due_today']}</code> term(s)\n"
        f"• <b>FSRS Retention:</b> <code>{ret_str}</code>\n"
        f"{ema_line}</blockquote>"
    )
    return "\n\n".join(lines)


async def _react_to_message(bot, chat_id: str | int, message_id: int, emoji: str | None) -> None:
    if not bot or not message_id or not emoji:
        return
    try:
        await bot.set_message_reaction(
            chat_id=chat_id,
            message_id=message_id,
            reaction=[ReactionTypeEmoji(emoji)],
            is_big=True,
        )
    except Exception as exc:
        logger.debug("Reaction skip (%s): %s", emoji, exc)


async def _send_celebration_html(
    bot,
    chat_id: str | int,
    text_html: str,
    effect_id: str = _TG_CELEBRATION_EFFECT_ID,
    disable_notification: bool = True,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    sanitized = _sanitize_telegram_html(text_html)
    if len(sanitized) <= 3900:
        try:
            await bot.send_message(
                chat_id=chat_id,
                text=sanitized,
                parse_mode="HTML",
                message_effect_id=effect_id,
                reply_markup=reply_markup,
                disable_notification=disable_notification,
            )
            return
        except Exception as exc:
            logger.debug("Celebration effect fallback (%s): %s", effect_id, exc)
    await send_long_message(bot, chat_id, text_html, reply_markup=reply_markup, disable_notification=disable_notification)


def get_challenge_keyboard(active_challenge: dict[str, Any] | None = None) -> InlineKeyboardMarkup:
    """Botonera inferior limpia debajo de cada paso activo en Telegram (incluye Peek Card en Retrieval-First)."""
    active = active_challenge if active_challenge is not None else srs.get_active_challenge()
    has_hidden_card = False
    tot_steps = 1
    if isinstance(active, dict):
        step_k = str(int(active.get("step", 1) or 1))
        tot_steps = int(active.get("total_steps", 1) or 1)
        has_hidden_card = bool((active.get("hidden_cards") or {}).get(step_k))
    top_row = [
        InlineKeyboardButton("💡 Hint", callback_data="action_hint"),
        InlineKeyboardButton("🔊 Pronounce", callback_data="action_pronounce"),
    ]
    if tot_steps > 1:
        top_row.append(InlineKeyboardButton("⏭️ Next", callback_data="action_skip"))
    rows = [top_row]
    if has_hidden_card:
        rows.append(
            [
                InlineKeyboardButton("👁️ Peek Card", callback_data="action_peek_card"),
                InlineKeyboardButton("🏁 Finish Session", callback_data="action_finish"),
            ]
        )
    else:
        rows.append([InlineKeyboardButton("🏁 Finish Session", callback_data="action_finish")])
    return InlineKeyboardMarkup(rows)


# -----------------------------------------------------------------------------
# Utilidades para API Desktop (Plugin Omarchy Shell) + Servidor HTTP
# -----------------------------------------------------------------------------
_LEADING_DECOR_RE = re.compile(r"^[\s🎯📘🔁⚡📖🎧🎙️🗣️🔗✍️✏️🧩🚀🏁🎉⚠️🔥📐💡🔊📄🔗📝✅❌📊🌍📌🔄⚙️💬🇪🇸🏆📈📅📚•\-─=]+")


def _clean_block_to_plain(raw_fragment: str, spoilers: list[dict[str, str]]) -> dict[str, Any]:
    """Limpia un sub-bloque HTML extrayendo citas, título, cuerpo y spoilers asociados."""
    block_spoiler_idxs: list[int] = []
    quotes: list[str] = []
    text = raw_fragment

    def _collect_expandable(match: re.Match[str]) -> str:
        inner = re.sub(r"<[^>]+>", "", html.unescape(match.group(1))).strip()
        lines = [ln.strip() for ln in inner.splitlines() if ln.strip()]
        label = _LEADING_DECOR_RE.sub("", lines[0].rstrip(":")) if lines else ""
        if not label:
            label = f"Note #{len(spoilers) + 1}"
        body = "\n".join(lines[1:]).strip() if len(lines) > 1 else inner
        idx = len(spoilers)
        spoilers.append({"label": label, "text": body})
        block_spoiler_idxs.append(idx)
        return ""

    text = re.sub(
        r"<blockquote\s+expandable>(.*?)</blockquote>",
        _collect_expandable,
        text,
        flags=re.DOTALL | re.IGNORECASE,
    )

    def _collect_spoiler(match: re.Match[str]) -> str:
        inner = " ".join(re.sub(r"<[^>]+>", "", html.unescape(match.group(1))).split())
        idx = len(spoilers)
        label = f"Reveal #{idx + 1}"
        spoilers.append({"label": label, "text": inner})
        block_spoiler_idxs.append(idx)
        return "••••"

    text = re.sub(
        r"<tg-spoiler>(.*?)</tg-spoiler>",
        _collect_spoiler,
        text,
        flags=re.DOTALL | re.IGNORECASE,
    )

    def _collect_quote(match: re.Match[str]) -> str:
        inner = html.unescape(match.group(1))
        inner = re.sub(r"<[^>]+>", "", inner).strip()
        cleaned = re.sub(r"\n{3,}", "\n\n", inner).strip()
        if cleaned:
            quotes.append(cleaned)
        return "\n"

    text = re.sub(
        r"<blockquote>(.*?)</blockquote>",
        _collect_quote,
        text,
        flags=re.DOTALL | re.IGNORECASE,
    )

    # Detectar posible encabezado si la primera línea no vacía viene envuelta en <b>...</b>
    text_lines = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text_lines = re.sub(r"</p>", "\n\n", text_lines, flags=re.IGNORECASE)
    raw_lines = text_lines.splitlines()
    title = ""
    if raw_lines:
        first_raw = raw_lines[0].strip()
        m_bold = re.fullmatch(r"(?:[^\w<]*?)<b>(.*?)</b>(?:\s*[:—\-–]*)", first_raw, re.IGNORECASE)
        if m_bold:
            cand = _LEADING_DECOR_RE.sub("", re.sub(r"<[^>]+>", "", html.unescape(m_bold.group(1)))).strip(" :-–—")
            if 2 <= len(cand) <= 85:
                title = cand
                raw_lines = raw_lines[1:]

    body = "\n".join(raw_lines)
    body = html.unescape(body)
    body = re.sub(r"<[^>]+>", "", body)
    # Limpiar líneas decorativas ASCII tipo ──── o ----
    body_clean_lines = [
        ln for ln in body.splitlines()
        if not re.fullmatch(r"[\s─\-_=]{4,}", ln)
    ]
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(body_clean_lines)).strip()
    return {
        "title": title,
        "body": body,
        "quotes": quotes,
        "spoiler_indices": block_spoiler_idxs,
    }


def _html_to_desktop_sections(raw_html: str) -> dict[str, Any]:
    """Convierte HTML de Telegram en tarjetas estructuradas y texto plano limpio para el plugin."""
    if not raw_html:
        return {"text": "", "spoilers": [], "sections": []}

    raw_html = _normalize_html_breaks(raw_html)

    spoilers: list[dict[str, str]] = []
    sections: list[dict[str, Any]] = []
    plain_parts: list[str] = []

    raw_blocks = re.split(r"<!--\s*SPLIT\s*-->", raw_html, flags=re.IGNORECASE)
    split_blocks: list[str] = []
    heading_split_re = re.compile(r"(?:\n\s*\n)(?=(?:[^\w<\n]*?)<b>[^<\n]{3,85}</b>\s*[:—\-–]*(?:\n|<br\s*/?>))", re.IGNORECASE)
    for blk in raw_blocks:
        sub_blocks = heading_split_re.split(blk)
        split_blocks.extend(sub_blocks)

    for blk in split_blocks:
        parsed_blk = _clean_block_to_plain(blk, spoilers)
        if parsed_blk["title"] or parsed_blk["body"] or parsed_blk["quotes"] or parsed_blk["spoiler_indices"]:
            sections.append(parsed_blk)
            chunk = []
            if parsed_blk["title"]:
                chunk.append(parsed_blk["title"])
            if parsed_blk["body"]:
                chunk.append(parsed_blk["body"])
            for q in parsed_blk["quotes"]:
                chunk.append(f"\"{q}\"")
            if chunk:
                plain_parts.append("\n".join(chunk))

    return {
        "text": "\n\n".join(plain_parts).strip(),
        "spoilers": spoilers,
        "sections": sections,
    }


def _serialize_desktop_chat_item(item: dict[str, Any]) -> dict[str, Any]:
    role = str(item.get("role", "bot"))
    kind = str(item.get("kind", "feedback"))
    raw_html = str(item.get("html", "") or "")
    raw_text = str(item.get("text", "") or "").strip()
    if role == "user":
        sections = (
            [{"title": "", "body": raw_text, "quotes": [], "spoiler_indices": []}]
            if raw_text
            else []
        )
        spoilers: list[str] = []
        plain_text = raw_text
    else:
        parsed = _html_to_desktop_sections(raw_html)
        sections = parsed["sections"]
        spoilers = parsed["spoilers"]
        plain_text = parsed["text"] or raw_text

    return {
        "id": int(item.get("id", 0)),
        "role": role,
        "kind": kind,
        "title": str(item.get("title", "")),
        "text": plain_text,
        "transcription": str(item.get("transcription", "") or ""),
        "sections": sections,
        "spoilers": spoilers,
        "step": int(item.get("step", 0) or 0),
        "total_steps": int(item.get("total_steps", 0) or 0),
        "session_type": str(item.get("session_type", "")),
        "session_title": _DESKTOP_SESSION_TITLES.get(str(item.get("session_type", "")), str(item.get("title", "Practice"))),
        "target_terms": list(item.get("target_terms", [])),
        "srs_updates": list(item.get("srs_updates", [])),
        "habit_events": list(item.get("habit_events", [])),
        "has_audio": bool(item.get("has_audio", False)),
        "audio_kind": str(item.get("audio_kind", "")),
        "c1_upgrade_text": str(item.get("c1_upgrade_text", "") or ""),
        "time_label": str(item.get("time_label", "")),
        "timestamp": str(item.get("timestamp", "")),
    }


def _build_desktop_state(brief: bool = False) -> dict[str, Any]:
    """Construye snapshot seguro en texto plano para el plugin de Omarchy."""
    feed = srs._ensure_desktop_feed()
    active = srs.get_active_challenge()
    srs.ensure_daily_rebalance(save_now=True, sync_cloud=True)
    pacing_state = srs.get_pacing_state()
    stats = srs.get_stats_summary()
    quiz = srs.get_reading_quiz()
    quiz_unfinished = bool(
        quiz and int(quiz.get("current_index", 0)) < len(quiz.get("questions", []))
    )
    vquiz = srs.get_vocab_quiz()
    vquiz_unfinished = bool(
        vquiz and int(vquiz.get("current_index", 0)) < len(vquiz.get("questions", []))
    )

    session_type = str(active.get("session_type", "")) if active else ""
    step = int(active.get("step", 1)) if active else 0
    total_steps = int(active.get("total_steps", 1)) if active else 0

    if active:
        bar_label = f"{step}/{total_steps}"
    elif quiz_unfinished or vquiz_unfinished:
        bar_label = "Quiz"
    elif int(stats.get("due_today", 0)) > 0:
        bar_label = f"{stats['due_today']} due"
    else:
        bar_label = "C1"

    base = {
        "ok": True,
        "state_version": int(feed.get("state_version", 1)),
        "notify_event_id": int(feed.get("notify_event_id", 0)),
        "notify_event": feed.get("notify_event"),
        "bar_label": bar_label,
        "has_active": bool(active),
        "due_today": int(stats.get("due_today", 0)),
        "streak_current": int(stats.get("streak_current", 0)),
        "pacing": pacing_state,
    }
    if brief:
        return base

    active_payload = None
    if active:
        parsed_challenge = _html_to_desktop_sections(str(active.get("challenge_text", "")))
        target_terms = list(active.get("target_terms", []))
        has_audio = bool(active.get("reference_text")) or bool(target_terms)
        audio_kind = "challenge" if active.get("reference_text") else ("pronounce" if target_terms else "")
        awaiting_final = bool(active.get("awaiting_final_choice", False))
        final_choice_text = (
            _html_to_desktop_sections(_build_final_step_choice_prompt(target_terms))["text"]
            if awaiting_final
            else ""
        )
        has_hidden_card = bool((active.get("hidden_cards") or {}).get(str(step)))
        active_payload = {
            "session_type": session_type,
            "session_title": _DESKTOP_SESSION_TITLES.get(session_type, "Practice Session"),
            "step": step,
            "total_steps": total_steps,
            "target_terms": target_terms,
            "text": parsed_challenge["text"],
            "spoilers": parsed_challenge["spoilers"],
            "sections": parsed_challenge["sections"],
            "has_audio": has_audio,
            "audio_kind": audio_kind,
            "focus_rule": active.get("focus_rule", ""),
            "awaiting_final_choice": awaiting_final,
            "final_choice_text": final_choice_text,
            "has_hidden_card": has_hidden_card,
        }

    reading_raw = feed.get("reading")
    reading_payload = None
    if isinstance(reading_raw, dict):
        revealed = bool(reading_raw.get("revealed", True))
        parsed_read = (
            _html_to_desktop_sections(str(reading_raw.get("formatted_html", "")))
            if revealed
            else {
                "text": "Listening-First challenge: listen to the full neural audio first, then reveal the transcript or answer the quiz.",
                "spoilers": [],
                "sections": [
                    {
                        "title": "Listening-First Mode",
                        "body": "Listen to the full neural audio before reading the article. Click 'Show Full Article' whenever you are ready to inspect the transcript.",
                        "quotes": [],
                        "spoiler_indices": [],
                    }
                ],
            }
        )
        reading_payload = {
            "topic": str(reading_raw.get("topic", "")),
            "title": str(reading_raw.get("title", "")),
            "listening_first": bool(reading_raw.get("listening_first", False)),
            "revealed": revealed,
            "text": parsed_read["text"],
            "spoilers": parsed_read["spoilers"],
            "sections": parsed_read["sections"],
            "has_audio": bool((reading_raw.get("plain_text") or "").strip()),
            "timestamp": str(reading_raw.get("timestamp", "")),
        }

    quiz_payload = None
    if quiz:
        questions = quiz.get("questions", [])
        q_idx = int(quiz.get("current_index", 0))
        finished = q_idx >= len(questions)
        cur_q = None if finished else questions[q_idx]
        quiz_payload = {
            "quiz_id": quiz.get("quiz_id", ""),
            "title": str(quiz.get("title", "Daily Reading")),
            "current_index": q_idx,
            "total": len(questions),
            "score": int(quiz.get("score", 0)),
            "finished": finished,
            "question": tutor._sentence_case(cur_q.get("question", "")) if cur_q else "",
            "options": [tutor._sentence_case(o) for o in cur_q.get("options", [])[:4]] if cur_q else [],
            "answers": list(quiz.get("answers", [])),
        }

    fb_raw = feed.get("last_feedback")
    fb_payload = None
    if isinstance(fb_raw, dict):
        fb_parsed = _html_to_desktop_sections(str(fb_raw.get("feedback_html", "")))
        comp_parsed = _html_to_desktop_sections(str(fb_raw.get("completion_html", "")))
        fb_payload = {
            "transcription": fb_raw.get("transcription") or "",
            "feedback_text": fb_parsed["text"],
            "spoilers": fb_parsed["spoilers"],
            "sections": fb_parsed["sections"],
            "srs_updates": list(fb_raw.get("srs_updates", [])),
            "habit_events": list(fb_raw.get("habit_events", [])),
            "completed": bool(fb_raw.get("completed", False)),
            "passed": bool(fb_raw.get("passed", False)),
            "toast_msg": str(fb_raw.get("toast_msg", "")),
            "c1_upgrade_text": str(fb_raw.get("c1_upgrade_text", "") or ""),
            "completion_text": comp_parsed["text"],
            "timestamp": str(fb_raw.get("timestamp", "")),
        }

    stats_plain_parsed = _html_to_desktop_sections(srs.format_improvement_summary_html(compact=True))
    words_list = [
        {
            "term": str(t.get("term", "")),
            "type": str(t.get("type", "")),
            "pronunciation": str(t.get("pronunciation", "")),
            "meaning": srs._clean_widget_text(t.get("meaning", "")),
            "status": str(t.get("status", "")),
            "interval_days": int(t.get("interval_days", 1)),
            "next_review_date": str(t.get("next_review_date", "")),
            "is_leech": bool(t.get("is_leech", False)),
        }
        for t in stats.get("terms", [])
    ]

    grammar_raw = feed.get("last_grammar_lesson")
    grammar_payload = None
    if isinstance(grammar_raw, dict):
        g_parsed = _html_to_desktop_sections(str(grammar_raw.get("formatted_html", "")))
        grammar_payload = {
            "structure_name": str(grammar_raw.get("structure_name", grammar_raw.get("topic", ""))),
            "formula": str(grammar_raw.get("formula", "")),
            "text": g_parsed["text"],
            "spoilers": g_parsed["spoilers"],
            "sections": g_parsed["sections"],
            "timestamp": str(grammar_raw.get("timestamp", "")),
        }

    sched = _build_schedule_overview()
    bot_status_text = (
        f"TIME: {sched['time']} ({sched['day_mode']})\n"
        f"STREAK: {int(stats.get('streak_current', 0))} day(s)  |  Best: {int(stats.get('streak_best', 0))}d\n"
        f"MEMORY BANK: {int(stats.get('total', 0))} terms "
        f"(Learning: {int(stats.get('learning', 0))} | Reviewing: {int(stats.get('reviewing', 0))} | Mastered: {int(stats.get('mastered', 0))})\n"
        f"DUE TODAY: {int(stats.get('due_today', 0))}  |  Word Queue: {len(stats.get('custom_queue', []))}  |  Topics: {len(stats.get('custom_topics', []))}  |  Grammar: {len(stats.get('grammar_bank', []))}\n\n"
        + sched["plain_text"]
    )

    vquiz_payload = None
    if vquiz:
        v_questions = vquiz.get("questions", [])
        vq_idx = int(vquiz.get("current_index", 0))
        v_finished = vq_idx >= len(v_questions)
        v_cur_q = None if v_finished else v_questions[vq_idx]
        vquiz_payload = {
            "quiz_id": vquiz.get("quiz_id", ""),
            "mode": str(vquiz.get("mode", "quiz")),
            "title": str(vquiz.get("title", "Contextual Recall Quiz")),
            "question_kind": str(v_cur_q.get("question_kind", "context")) if v_cur_q else "",
            "current_index": vq_idx,
            "total": len(v_questions),
            "score": int(vquiz.get("score", 0)),
            "finished": v_finished,
            "question": tutor._sentence_case(v_cur_q.get("question", "")) if v_cur_q else "",
            "options": [tutor._sentence_case(o) for o in v_cur_q.get("options", [])[:4]] if v_cur_q else [],
            "answers": list(vquiz.get("answers", [])),
        }

    chat_raw = feed.get("chat_history") or []
    chat_history = [_serialize_desktop_chat_item(c) for c in chat_raw if isinstance(c, dict)]
    if not chat_history:
        if isinstance(fb_raw, dict):
            chat_history.append(
                _serialize_desktop_chat_item(
                    {
                        "id": 1,
                        "role": "bot",
                        "kind": "feedback",
                        "title": "Tutor Feedback",
                        "html": str(fb_raw.get("feedback_html", "")),
                        "transcription": str(fb_raw.get("transcription", "") or ""),
                        "srs_updates": list(fb_raw.get("srs_updates", [])),
                        "habit_events": list(fb_raw.get("habit_events", [])),
                        "time_label": "",
                    }
                )
            )
        if active_payload:
            chat_history.append(
                {
                    "id": 2,
                    "role": "bot",
                    "kind": "challenge",
                    "title": active_payload["session_title"],
                    "text": active_payload["text"],
                    "transcription": "",
                    "sections": active_payload["sections"],
                    "spoilers": active_payload["spoilers"],
                    "step": active_payload["step"],
                    "total_steps": active_payload["total_steps"],
                    "session_type": active_payload["session_type"],
                    "session_title": active_payload["session_title"],
                    "target_terms": active_payload["target_terms"],
                    "srs_updates": [],
                    "habit_events": [],
                    "has_audio": active_payload["has_audio"],
                    "audio_kind": active_payload["audio_kind"],
                    "time_label": "",
                    "timestamp": "",
                }
            )

    flash_raw = srs.get_flash_session()
    flash_payload = None
    if isinstance(flash_raw, dict):
        f_cards = flash_raw.get("cards", [])
        f_idx = int(flash_raw.get("current_index", 0))
        f_finished = f_idx >= len(f_cards)
        flash_payload = {
            "session_id": str(flash_raw.get("session_id", "")),
            "current_index": f_idx,
            "total": len(f_cards),
            "finished": f_finished,
            "card": None if f_finished else f_cards[f_idx],
            "results": list(flash_raw.get("results", [])),
        }

    return {
        **base,
        "active_challenge": active_payload,
        "chat_history": chat_history,
        "reading": reading_payload,
        "reading_quiz": quiz_payload,
        "vocab_quiz": vquiz_payload,
        "flash_session": flash_payload,
        "last_feedback": fb_payload,
        "last_grammar": grammar_payload,
        "bot_status_text": bot_status_text,
        "schedule_data": {
            "time": sched["time"],
            "day_mode": sched["day_mode"],
            "holiday_name": sched["holiday_name"],
            "is_consolidation": sched["is_consolidation"],
            "editable": bool(sched.get("editable", True)),
            "groups": sched["groups"],
            "entries": sched.get("entries", []),
            "modules": sched.get("modules", []),
        },
        "stats": {
            "total": int(stats.get("total", 0)),
            "learning": int(stats.get("learning", 0)),
            "reviewing": int(stats.get("reviewing", 0)),
            "mastered": int(stats.get("mastered", 0)),
            "leeches_count": int(stats.get("leeches_count", 0)),
            "streak_best": int(stats.get("streak_best", 0)),
            "custom_queue": list(stats.get("custom_queue", [])),
            "custom_topics": list(stats.get("custom_topics", [])),
            "reading_topics": {
                "custom": list(stats.get("custom_topics", [])),
                "core": [
                    t for t in CORE_INTEREST_READING_TOPICS
                    if t.lower() not in {d.lower() for d in srs.get_disabled_reading_topics()}
                ],
                "open_world": [
                    t for t in OPEN_WORLD_READING_TOPICS
                    if t.lower() not in {d.lower() for d in srs.get_disabled_reading_topics()}
                ],
                "disabled": list(srs.get_disabled_reading_topics()),
            },
            "grammar_bank": [
                {"name": str(g.get("name", "")), "formula": str(g.get("formula", ""))}
                for g in stats.get("grammar_bank", [])
                if isinstance(g, dict)
            ],
            "telemetry_text": stats_plain_parsed["text"],
            "words": words_list,
        },
    }


async def _build_desktop_state_async(brief: bool = False) -> dict[str, Any]:
    return _build_desktop_state(brief=brief)


def _run_on_main_loop(coro, timeout: float = 90.0) -> Any:
    if MAIN_EVENT_LOOP is None or MAIN_EVENT_LOOP.is_closed():
        return asyncio.run(coro)
    fut = asyncio.run_coroutine_threadsafe(coro, MAIN_EVENT_LOOP)
    return fut.result(timeout=timeout)


async def _dispatch_desktop_start(command: str) -> dict[str, Any]:
    cmd = (command or "").strip().lower().lstrip("/")
    app_ref = BOT_APP
    if cmd == "new":
        await job_morning_new_terms(app_ref, TELEGRAM_CHAT_ID, force_new=True, silent=True)
    elif cmd in ("street", "raw"):
        await job_morning_new_terms(app_ref, TELEGRAM_CHAT_ID, force_new=True, silent=True, mode="street")
    elif cmd == "check":
        await job_intraday_check(app_ref, TELEGRAM_CHAT_ID, silent=True)
    elif cmd == "review":
        await job_nightly_review(app_ref, TELEGRAM_CHAT_ID, from_backlog_pause=True, silent=True)
    elif cmd == "rewrite":
        await job_weekend_rewrite(app_ref, TELEGRAM_CHAT_ID, silent=True)
    elif cmd == "quiz":
        await job_vocab_quiz(app_ref, TELEGRAM_CHAT_ID, silent=True, quiz_mode="quiz")
    elif cmd in ("mix", "preps"):
        await job_vocab_quiz(app_ref, TELEGRAM_CHAT_ID, silent=True, quiz_mode="mix")
    elif cmd == "weak":
        await job_vocab_quiz(app_ref, TELEGRAM_CHAT_ID, silent=True, quiz_mode="weak")
    elif cmd in ("hard", "checkin"):
        await job_friday_hard_terms_checkin(app_ref, TELEGRAM_CHAT_ID, silent=True)
    elif cmd in ("flash", "cards"):
        srs.start_flash_session(limit=5)
    elif cmd == "production":
        await job_weekend_production(app_ref, TELEGRAM_CHAT_ID, silent=True)
    elif cmd == "read":
        await job_daily_reading(app_ref, TELEGRAM_CHAT_ID, listening_first=False, silent=True)
    elif cmd == "listen":
        await job_daily_reading(app_ref, TELEGRAM_CHAT_ID, listening_first=True, silent=True)
    elif cmd == "fluent":
        await job_fluency_sprint(app_ref, TELEGRAM_CHAT_ID, silent=True)
    elif cmd == "shadow":
        await job_shadowing_drill(app_ref, TELEGRAM_CHAT_ID, silent=True)
    elif cmd == "debate":
        await job_micro_debate(app_ref, TELEGRAM_CHAT_ID, silent=True)
    elif cmd == "bugs":
        await job_bug_hunt(app_ref, TELEGRAM_CHAT_ID, silent=True)
    elif cmd == "link":
        await job_connected_speech_drill(app_ref, TELEGRAM_CHAT_ID, silent=True)
    elif cmd == "write":
        await job_weekly_writing(app_ref, TELEGRAM_CHAT_ID, silent=True)
    else:
        raise ValueError(f"Unsupported desktop command: {command}")
    return _build_desktop_state(brief=False)


async def _dispatch_desktop_action(body: dict[str, Any]) -> dict[str, Any]:
    action = str(body.get("action", "")).strip().lower()
    active = srs.get_active_challenge()
    result_note = ""

    if action == "hint":
        hint_html = await asyncio.to_thread(tutor.generate_hint, active)
        srs.append_desktop_chat(
            role="bot",
            kind="hint",
            title="Tutor Hint",
            html=hint_html,
            save_now=False,
        )
        srs.record_desktop_feedback(
            {
                "transcription": "",
                "feedback_html": hint_html,
                "srs_updates": [],
                "habit_events": [],
                "completed": False,
                "completion_html": "",
            },
            save_now=True,
        )
        result_note = _html_to_desktop_sections(hint_html)["text"]
    elif action == "finish":
        session_t = str(active.get("session_type", "")) if isinstance(active, dict) else ""
        tot_steps = int(active.get("total_steps", 0) or 0) if isinstance(active, dict) else 0
        s_label = _DESKTOP_SESSION_TITLES.get(session_t, "PRACTICE SESSION").upper()
        srs.clear_active_challenge(save_now=False)
        streak_days = srs.update_daily_streak()
        comp_html = _build_workout_completed_html(s_label, streak_days, total_steps=tot_steps)
        srs.append_desktop_chat(
            role="bot",
            kind="summary",
            title="Session Completed",
            html=comp_html,
            save_now=False,
        )
        srs.record_desktop_feedback(
            {
                "transcription": "",
                "feedback_html": "",
                "srs_updates": [],
                "habit_events": [],
                "completed": True,
                "completion_html": comp_html,
            },
            save_now=False,
        )
        srs.save(sync_cloud=False)
        await asyncio.to_thread(srs.flush_cloud)
        result_note = _html_to_desktop_sections(comp_html)["text"]
    elif action == "final_continue":
        if not active or not active.get("awaiting_final_choice"):
            raise ValueError("Step 7 confirmation is not pending.")
        pending_prompt, _ = _activate_pending_final_step()
        srs.append_desktop_chat(
            role="bot",
            kind="challenge",
            title="Step 7 of 7 — Combined Challenge",
            html=pending_prompt,
            step=int(srs.get_active_challenge().get("step", 7) if srs.get_active_challenge() else 7),
            total_steps=int(srs.get_active_challenge().get("total_steps", 7) if srs.get_active_challenge() else 7),
            save_now=False,
        )
        srs.save(sync_cloud=False)
        await asyncio.to_thread(srs.flush_cloud)
        result_note = "Step 7 combined challenge started."
    elif action == "final_finish":
        if not active or not active.get("awaiting_final_choice"):
            raise ValueError("No pending Step 6 checkpoint to finish.")
        comp_html, _ = _complete_step6_checkpoint_state()
        await asyncio.to_thread(srs.flush_cloud)
        result_note = _html_to_desktop_sections(comp_html)["text"]
    elif action in ("skip", "next"):
        if not active:
            raise ValueError("No active session right now.")
        skip_res = _advance_skip_step_state(active)
        await asyncio.to_thread(srs.flush_cloud)
        if skip_res["outcome"] == "final_choice":
            result_note = "Step 6 completed — choose whether to continue to Step 7 or finish here."
        elif skip_res["outcome"] == "advanced":
            result_note = f"Moved to Step {skip_res['step']} of {skip_res['total_steps']}."
        else:
            result_note = _html_to_desktop_sections(skip_res["message"])["text"]
    elif action == "peek_card":
        if not active:
            raise ValueError("No active review session right now.")
        step_k = str(int(active.get("step", 1) or 1))
        card_html = str((active.get("hidden_cards") or {}).get(step_k) or "").strip()
        if not card_html:
            raise ValueError("No hidden reference card for this step.")
        peek_html = f"👁️ <b>REFERENCE CARD (PEEK)</b>\n\n{card_html}"
        srs.append_desktop_chat(
            role="bot",
            kind="hint",
            title="Reference Card",
            html=peek_html,
            save_now=True,
        )
        result_note = _html_to_desktop_sections(peek_html)["text"]
    elif action == "show_article":
        revealed = srs.reveal_desktop_reading()
        if not revealed:
            raise ValueError("No reading article available.")
        result_note = "Article revealed."
    elif action == "quiz":
        quiz_id = str(body.get("quiz_id", "")).strip()
        q_idx = int(body.get("q_idx", 0))
        opt_idx = int(body.get("opt_idx", 0))
        res = srs.record_reading_quiz_answer(quiz_id, q_idx, opt_idx)
        if not res or res.get("stale"):
            raise ValueError("Quiz question is no longer active.")
        q_obj = res["question"]
        is_ok = bool(res["is_correct"])
        cor_idx = int(res["correct_index"])
        cor_letter = _QUIZ_LETTERS[cor_idx] if 0 <= cor_idx < len(_QUIZ_LETTERS) else "?"
        verdict = "✅ Correct!" if is_ok else f"❌ Incorrect (Correct: {cor_letter})"
        expl = str(q_obj.get("explanation", "")).strip()
        result_note = f"{verdict}\n{expl}".strip()
        if res.get("finished"):
            result_note += f"\n\n🏆 Final score: {res['score']}/{res['total']}"
    elif action == "vquiz":
        quiz_id = str(body.get("quiz_id", "")).strip()
        q_idx = int(body.get("q_idx", 0))
        opt_idx = int(body.get("opt_idx", 0))
        res = srs.record_vocab_quiz_answer(quiz_id, q_idx, opt_idx)
        if not res or res.get("stale"):
            raise ValueError("Contextual quiz question is no longer active.")
        q_obj = res["question"]
        is_ok = bool(res["is_correct"])
        cor_idx = int(res["correct_index"])
        cor_letter = _QUIZ_LETTERS[cor_idx] if 0 <= cor_idx < len(_QUIZ_LETTERS) else "?"
        verdict = "✅ Correct!" if is_ok else f"❌ Incorrect (Correct: {cor_letter})"
        expl = str(q_obj.get("explanation", "")).strip()
        result_note = f"{verdict} {expl}".strip()
        if res.get("finished"):
            result_note += f" (Final score: {res['score']}/{res['total']})"
    elif action == "add_word":
        raw_val = str(body.get("value", "")).strip()
        items = [w.strip() for w in raw_val.replace("\n", ",").split(",") if w.strip()]
        added = []
        for item in items:
            ok, _, _ = srs.enqueue_custom_term(item)
            if ok:
                added.append(item)
        result_note = f"Added to word queue: {', '.join(added)}" if added else "No new words added (already learned or queued)."
    elif action == "add_topic":
        raw_val = str(body.get("value", "")).strip()
        items = [t.strip() for t in raw_val.replace("\n", ",").split(",") if t.strip()]
        added = []
        for item in items:
            prev_len = len(srs.get_custom_topics())
            new_len = srs.enqueue_custom_topic(item)
            if new_len > prev_len:
                added.append(item)
        result_note = f"Added topics: {', '.join(added)}" if added else "No new topics added."
    elif action == "remove_topic":
        raw_val = str(body.get("value", "")).strip()
        source = str(body.get("source", "")).strip().lower()
        if not raw_val:
            raise ValueError("Provide a topic name to remove.")
        if source == "custom" or any(t.strip().lower() == raw_val.lower() for t in srs.get_custom_topics()):
            ok, removed = srs.remove_custom_topic(raw_val)
            if ok:
                await asyncio.to_thread(srs.flush_cloud)
                result_note = f"Removed custom topic: {removed}"
            else:
                raise ValueError("Custom topic not found.")
        else:
            ok = srs.disable_reading_topic(raw_val)
            await asyncio.to_thread(srs.flush_cloud)
            result_note = f"Removed topic: {raw_val}" if ok else "Topic was already removed."
    elif action == "restore_topic":
        raw_val = str(body.get("value", "")).strip()
        if not raw_val:
            raise ValueError("Provide a topic name to restore.")
        ok = srs.restore_reading_topic(raw_val)
        await asyncio.to_thread(srs.flush_cloud)
        result_note = f"Restored topic: {raw_val}" if ok else "Topic is already active."
    elif action == "grammar":
        raw_val = str(body.get("value", "")).strip()
        if not raw_val:
            raise ValueError("Provide a grammar structure to study (e.g. Mixed Conditionals).")
        lesson = await asyncio.to_thread(tutor.generate_grammar_lesson, raw_val)
        structure_name = str(lesson.get("structure_name", raw_val)).strip() or raw_val
        formula = str(lesson.get("formula", "")).strip()
        summary = str(lesson.get("summary", "")).strip()
        formatted_html = str(lesson.get("formatted_html", "")).strip()
        srs.add_grammar_structure(name=structure_name, formula=formula, summary=summary)
        srs.record_desktop_grammar_lesson(
            topic=raw_val,
            structure_name=structure_name,
            formula=formula,
            formatted_html=formatted_html,
            save_now=True,
        )
        result_note = f"Saved grammar structure: {structure_name}"
    elif action == "flash_start":
        force_new_flash = bool(body.get("force", False))
        existing_flash = srs.get_flash_session()
        if (
            not force_new_flash
            and isinstance(existing_flash, dict)
            and int(existing_flash.get("current_index", 0)) < len(existing_flash.get("cards", []))
        ):
            result_note = "Resumed active flashcard session."
        else:
            sess = srs.start_flash_session(limit=int(body.get("limit", 5) or 5))
            if not sess:
                raise ValueError("Your vocabulary bank is empty. Start /new first.")
            result_note = f"Started flash review ({len(sess.get('cards', []))} cards)."
    elif action == "flash_rate":
        sid = str(body.get("session_id", "")).strip()
        c_idx = int(body.get("card_idx", 0))
        rating_val = int(body.get("rating", 3))
        f_res = srs.record_flash_rating(sid, c_idx, rating_val)
        if not f_res or f_res.get("stale"):
            raise ValueError("Flashcard is no longer active.")
        result_note = f"{f_res['rating_emoji']} {f_res['rating_label']} · {f_res['srs_update_plain']}"
        if f_res.get("finished"):
            result_note += f"  (Flash review complete! Streak: {f_res['streak_days']}d)"
    elif action == "lookup":
        raw_val = str(body.get("value", "")).strip()
        matches = srs.lookup_terms(raw_val, limit=5)
        if not matches:
            result_note = f"No term matching '{raw_val}' found in your bank."
        else:
            rec = dict(matches[0])
            term_str = str(rec.get("term", raw_val)).strip()
            if not rec.get("pronunciation") and term_str and " " not in term_str:
                ext_ipa = await asyncio.to_thread(lookup_dictionary_word, term_str)
                if ext_ipa.get("ipa"):
                    rec["pronunciation"] = ext_ipa["ipa"]
            card_html = _format_lookup_card_html(rec)
            srs.append_desktop_chat(
                role="bot",
                kind="feedback",
                title=f"Lookup: {rec.get('term', raw_val)}",
                html=card_html,
                save_now=True,
            )
            result_note = f"Found {rec.get('term', raw_val)}."
    elif action == "status":
        srs.load()
        result_note = "Bot status and schedule refreshed."
    elif action == "schedule":
        result_note = "Schedule loaded."
    elif action == "schedule_add":
        entries = _get_effective_schedule_entries()
        new_entry = _normalize_schedule_entry(body)
        entries.append(new_entry)
        srs.set_schedule_entries(entries, save_now=False)
        srs.save(sync_cloud=False)
        await asyncio.to_thread(srs.flush_cloud)
        _sync_dynamic_scheduler(BOT_APP)
        result_note = f"Added {_entry_display_time(new_entry)} · /{new_entry['module']} ({new_entry['group']})."
    elif action == "schedule_update":
        target_id = str(body.get("id", "")).strip()
        if not target_id:
            raise ValueError("Missing schedule entry id.")
        entries = _get_effective_schedule_entries()
        idx = next((i for i, e in enumerate(entries) if e["id"] == target_id), None)
        if idx is None:
            raise ValueError(f"Schedule entry '{target_id}' not found.")
        updated = _normalize_schedule_entry(body, existing=entries[idx])
        entries[idx] = updated
        srs.set_schedule_entries(entries, save_now=False)
        srs.save(sync_cloud=False)
        await asyncio.to_thread(srs.flush_cloud)
        _sync_dynamic_scheduler(BOT_APP)
        result_note = f"Updated {_entry_display_time(updated)} · /{updated['module']} ({updated['group']})."
    elif action == "schedule_delete":
        target_id = str(body.get("id", "")).strip()
        entries = _get_effective_schedule_entries()
        next_entries = [e for e in entries if e["id"] != target_id]
        if len(next_entries) == len(entries):
            raise ValueError(f"Schedule entry '{target_id}' not found.")
        srs.set_schedule_entries(next_entries, save_now=False)
        srs.save(sync_cloud=False)
        await asyncio.to_thread(srs.flush_cloud)
        _sync_dynamic_scheduler(BOT_APP)
        result_note = "Schedule slot deleted."
    elif action == "schedule_reset":
        defaults = [dict(item) for item in _DEFAULT_SCHEDULE_ENTRIES]
        srs.set_schedule_entries(defaults, save_now=False)
        srs.save(sync_cloud=False)
        await asyncio.to_thread(srs.flush_cloud)
        _sync_dynamic_scheduler(BOT_APP)
        result_note = "Schedule reset to defaults."
    elif action == "day_off":
        res = srs.activate_day_off(save_now=False, sync_cloud=False)
        srs.save(sync_cloud=False)
        await asyncio.to_thread(srs.flush_cloud)
        moved = int(res.get("moved_count", 0) or 0)
        prot = int(res.get("streak_protected", 0) or 0)
        result_note = (
            f"Day off active! Streak protected ({prot}d) · "
            f"{moved} term(s) spread smoothly over the next 3–7 days (max {res['daily_cap']}/day)."
        )
    elif action == "rebalance_now":
        res = srs.rebalance_overdue_terms(force=True, include_today=False, save_now=False, sync_cloud=False)
        srs.save(sync_cloud=False)
        await asyncio.to_thread(srs.flush_cloud)
        moved = int(res.get("moved_count", 0) or 0)
        result_note = (
            f"Rebalanced! {res['kept_today']} kept for today · {moved} spread over upcoming days (max {res['daily_cap']}/day)."
        )
    elif action == "clear_chat":
        srs.clear_desktop_chat(save_now=True)
        result_note = "Chat history cleared."
    else:
        raise ValueError(f"Unsupported desktop action: {action}")

    state = _build_desktop_state(brief=False)
    state["action_note"] = result_note
    return state


async def _synthesize_desktop_audio(kind: str, term: str = "") -> bytes:
    clean_kind = (kind or "challenge").strip().lower()
    if clean_kind == "term":
        clean_term = " ".join((term or "").split())[:200].strip()
        if not clean_term:
            raise ValueError("No term provided for pronunciation.")
        buf = await _generate_tts_bytes_async(clean_term, rate="-8%")
        return buf.getvalue()

    if clean_kind == "c1_upgrade":
        up_text = srs.get_c1_upgrade(term or "latest")
        if not up_text:
            raise ValueError("No C1 Upgrade sentence available yet.")
        buf = await _generate_tts_bytes_async(up_text, rate="+0%")
        return buf.getvalue()

    if clean_kind == "reading":
        reading = (srs._ensure_desktop_feed()).get("reading") or {}
        text = str(reading.get("plain_text", "")).strip()
        if not text:
            raise ValueError("No reading audio available.")
        buf = await _generate_tts_bytes_async(text, rate="+0%")
        return buf.getvalue()

    if clean_kind == "smart":
        clean_term = " ".join((term or "").split())[:200].strip()
        if clean_term:
            buf = await _generate_tts_bytes_async(clean_term, rate="-8%")
            return buf.getvalue()
        active = srs.get_active_challenge()
        if active:
            ref = str(active.get("reference_text", "")).strip()
            if ref:
                rate = "+3%" if active.get("session_type") == "connected_speech" else "-8%"
                buf = await _generate_tts_bytes_async(ref, rate=rate)
                return buf.getvalue()
            terms = active.get("target_terms", [])
            if terms:
                buf = await _generate_tts_bytes_async(". ... ".join(terms), rate="-8%")
                return buf.getvalue()
        reading = (srs._ensure_desktop_feed()).get("reading") or {}
        r_text = str(reading.get("plain_text", "")).strip()
        if r_text:
            buf = await _generate_tts_bytes_async(r_text, rate="+0%")
            return buf.getvalue()
        w = srs.get_widget_payload(mode="smart")
        w_term = str(w.get("term", "")).strip()
        if w_term and w_term != "English C1 SRS":
            buf = await _generate_tts_bytes_async(w_term, rate="-8%")
            return buf.getvalue()
        raise ValueError("No audio available yet.")

    active = srs.get_active_challenge()
    if not active:
        raise ValueError("No active challenge.")
    if clean_kind == "pronounce":
        terms = active.get("target_terms", [])
        if not terms:
            raise ValueError("No target terms to pronounce.")
        buf = await _generate_tts_bytes_async(". ... ".join(terms), rate="-8%")
        return buf.getvalue()

    ref = str(active.get("reference_text", "")).strip()
    if ref:
        rate = "+3%" if active.get("session_type") == "connected_speech" else "-8%"
        buf = await _generate_tts_bytes_async(ref, rate=rate)
        return buf.getvalue()

    terms = active.get("target_terms", [])
    if not terms:
        raise ValueError("No audio text available for active challenge.")
    buf = await _generate_tts_bytes_async(". ... ".join(terms), rate="-8%")
    return buf.getvalue()


class _HealthHandler(http.server.BaseHTTPRequestHandler):
    def _is_authorized(self, qs: dict[str, list[str]]) -> bool:
        if not WIDGET_TOKEN:
            return False
        req_token = (qs.get("token", [""])[0] or self.headers.get("X-Widget-Token", "")).strip()
        if not req_token:
            return False
        return hmac.compare_digest(req_token.encode("utf-8"), WIDGET_TOKEN.encode("utf-8"))

    def _send_cors_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Widget-Token")

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._send_cors_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _send_json(self, status_code: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self._send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise ValueError("Invalid Content-Length")
        if length <= 0 or length > 12 * 1024 * 1024:
            raise ValueError("Request body empty or too large")
        raw = self.rfile.read(length).decode("utf-8")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object")
        return data

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/status":
            if not self._is_authorized(qs):
                self._send_json(401, {"ok": False, "error": "Unauthorized"})
                return
            if (qs.get("refresh", [""])[0]).lower() in ("1", "true", "yes"):
                srs.load()
            stats = srs.get_stats_summary()
            payload = {
                "ok": True,
                "terms": [t["term"] for t in stats["terms"]],
                "custom_queue": stats.get("custom_queue", []),
                "custom_topics": stats.get("custom_topics", []),
                "grammar_bank": [g.get("name", "") for g in stats.get("grammar_bank", [])],
                "last_sync_status": getattr(srs, "last_sync_status", "unknown"),
                "diagnostics": {
                    "commit": (os.getenv("RENDER_GIT_COMMIT", "") or "local")[:7],
                    "uptime_sec": round(time.monotonic() - BOT_STARTED_AT, 1),
                    "bot_ready": BOT_APP is not None,
                    "scheduler_running": bool(scheduler.running),
                    "telegram_token_len": len(TELEGRAM_BOT_TOKEN),
                    "telegram_chat_id_set": bool(TELEGRAM_CHAT_ID),
                    "azure_speech_configured": bool(AZURE_SPEECH_KEY),
                    "azure_speech_region": AZURE_SPEECH_REGION,
                    "last_bot_error": LAST_BOT_ERROR,
                    "ai": tutor.get_diagnostics(),
                },
            }
            self._send_json(200, payload)
            return

        if path == "/widget":
            if not self._is_authorized(qs):
                self._send_json(401, {"ok": False, "error": "Unauthorized"})
                return

            refresh_flag = (qs.get("refresh", [""])[0]).lower() in ("1", "true", "yes")
            if refresh_flag or not srs.data.get("terms"):
                srs.load()

            mode = (qs.get("mode", ["smart"])[0] or "smart").strip().lower()
            if mode not in ("smart", "new", "all"):
                mode = "smart"
            try:
                rotate_minutes = max(1, min(1440, int(qs.get("rotate", ["30"])[0])))
            except ValueError:
                rotate_minutes = 30
            pick_random = (qs.get("random", [""])[0]).lower() in ("1", "true", "yes")

            payload = srs.get_widget_payload(
                mode=mode,
                rotate_minutes=rotate_minutes,
                pick_random=pick_random,
            )
            self._send_json(200, payload)
            return

        if path == "/api/desktop/state":
            if not self._is_authorized(qs):
                self._send_json(401, {"ok": False, "error": "Unauthorized"})
                return
            brief = (qs.get("brief", [""])[0]).lower() in ("1", "true", "yes")
            try:
                if brief:
                    payload = _build_desktop_state(brief=True)
                else:
                    payload = _run_on_main_loop(_build_desktop_state_async(brief=False), timeout=15.0)
                self._send_json(200, payload)
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": str(exc)})
            return

        if path == "/api/desktop/audio":
            if not self._is_authorized(qs):
                self._send_json(401, {"ok": False, "error": "Unauthorized"})
                return
            kind = qs.get("kind", ["challenge"])[0]
            term = qs.get("term", [""])[0]
            try:
                audio_bytes = _run_on_main_loop(_synthesize_desktop_audio(kind, term=term), timeout=45.0)
                self.send_response(200)
                self._send_cors_headers()
                self.send_header("Content-Type", "audio/mpeg")
                self.send_header("Content-Length", str(len(audio_bytes)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(audio_bytes)
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/desktop/chart":
            if not self._is_authorized(qs):
                self._send_json(401, {"ok": False, "error": "Unauthorized"})
                return
            try:
                stats = srs.get_stats_summary()
                png_bytes = render_progress_chart(
                    stats,
                    srs.get_terms_snapshot(),
                    srs.data.get("skill_tracker"),
                    activity_14d=srs.get_activity_last_n_days(14),
                )
                self.send_response(200)
                self._send_cors_headers()
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(png_bytes)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(png_bytes)
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": str(exc)})
            return

        self.send_response(200)
        self._send_cors_headers()
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"OK - English C1 SRS Bot Running")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if not self._is_authorized(qs):
            self._send_json(401, {"ok": False, "error": "Unauthorized"})
            return

        try:
            body = self._read_json_body()
        except Exception as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
            return

        try:
            if path == "/api/desktop/start":
                payload = _run_on_main_loop(_dispatch_desktop_start(str(body.get("command", ""))), timeout=90.0)
                self._send_json(200, payload)
                return

            if path == "/api/desktop/reply":
                user_text = body.get("text")
                if user_text is not None:
                    user_text = str(user_text).strip() or None
                audio_b64 = body.get("audio_b64")
                audio_bytes = None
                if audio_b64:
                    if not isinstance(audio_b64, str):
                        self._send_json(400, {"ok": False, "error": "Invalid audio_b64 type"})
                        return
                    try:
                        audio_bytes = base64.b64decode(audio_b64, validate=True)
                    except Exception:
                        self._send_json(400, {"ok": False, "error": "Invalid base64 audio_b64 payload"})
                        return
                voice_duration = int(body.get("duration", 0) or 0)
                if not user_text and not audio_bytes:
                    self._send_json(400, {"ok": False, "error": "Provide text or audio_b64"})
                    return
                active_now = _run_on_main_loop(asyncio.to_thread(srs.get_active_challenge), timeout=15.0)
                if active_now and active_now.get("awaiting_final_choice") and user_text:
                    clean_reply = re.sub(r"[^\wáéíóúüñ\s]", "", user_text.strip().lower()).strip()
                    yes_tokens = {"si", "sí", "yes", "y", "ok", "dale", "vamos", "claro", "continue", "continuar", "seguir", "step 7", "paso 7", "7", "go"}
                    no_tokens = {"no", "n", "finish", "finalizar", "terminar", "done", "stop", "listo", "hasta ahi", "hasta ahí", "aqui", "aquí", "end"}
                    if clean_reply in yes_tokens:
                        _run_on_main_loop(_dispatch_desktop_action({"action": "final_continue"}), timeout=30.0)
                    elif clean_reply in no_tokens:
                        _run_on_main_loop(_dispatch_desktop_action({"action": "final_finish"}), timeout=30.0)
                    payload = _run_on_main_loop(_build_desktop_state_async(brief=False), timeout=15.0)
                    self._send_json(200, payload)
                    return
                _run_on_main_loop(
                    _evaluate_and_save_practice(
                        user_text=user_text,
                        audio_bytes=audio_bytes,
                        voice_duration=voice_duration,
                    ),
                    timeout=90.0,
                )
                payload = _run_on_main_loop(_build_desktop_state_async(brief=False), timeout=15.0)
                self._send_json(200, payload)
                return

            if path == "/api/desktop/action":
                payload = _run_on_main_loop(_dispatch_desktop_action(body), timeout=60.0)
                self._send_json(200, payload)
                return
        except Exception as exc:
            logger.exception("Error en Desktop API %s: %s", path, exc)
            self._send_json(500, {"ok": False, "error": str(exc)})
            return

        self._send_json(404, {"ok": False, "error": "Not found"})

    def log_message(self, format: str, *args: object) -> None:
        return


def start_health_server_if_needed() -> None:
    port_str = os.getenv("PORT")
    if not port_str:
        return
    port = int(port_str)
    server = http.server.ThreadingHTTPServer(("0.0.0.0", port), _HealthHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    logger.info("Servidor HTTP de health-check escuchando en el puerto %d", port)


# -----------------------------------------------------------------------------
# Utilidades de Envío Seguro (Burbujas separadas para <tg-spoiler> individual)
# -----------------------------------------------------------------------------
_ALLOWED_TAG_RE = re.compile(
    r"</?(?:b|u|i|s|code|pre|tg-spoiler|blockquote(?:\s+expandable)?)\s*>",
    re.IGNORECASE,
)


_HTML_TAGS_TO_STRIP: set[str] = {
    "p",
    "br",
    "div",
    "span",
    "strong",
    "em",
    "del",
    "ins",
    "sub",
    "sup",
    "small",
    "mark",
    "a",
    "ul",
    "ol",
    "li",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "header",
    "footer",
    "section",
    "article",
    "main",
    "nav",
    "aside",
    "table",
    "thead",
    "tbody",
    "tr",
    "th",
    "td",
    "hr",
    "img",
    "font",
}


def _balance_html_tags(raw_html: str) -> str:
    """
    Repara el anidamiento de etiquetas HTML permitidas por Telegram:
    - Cierra etiquetas internas abiertas antes de un cierre externo mal cruzado.
    - Descarta etiquetas de cierre huérfanas sin apertura previa.
    - Cierra al final cualquier etiqueta que haya quedado abierta.
    """
    text = str(raw_html or "")
    out: list[str] = []
    stack: list[str] = []
    last_pos = 0
    allowed = {"b", "u", "i", "s", "code", "pre", "tg-spoiler", "blockquote"}

    for m in re.finditer(r"<(/)?([a-z-]+)(?:\s+[^>]*)?>", text, re.IGNORECASE):
        tag_name = m.group(2).lower()
        if tag_name not in allowed:
            continue
        out.append(text[last_pos : m.start()])
        last_pos = m.end()
        is_closing = bool(m.group(1))
        if is_closing:
            if tag_name not in stack:
                # Cierre huérfano: lo descartamos para evitar errores de parseo en Telegram
                continue
            while stack and stack[-1] != tag_name:
                out.append(f"</{stack.pop()}>")
            if stack and stack[-1] == tag_name:
                stack.pop()
                out.append(m.group(0))
        else:
            stack.append(tag_name)
            out.append(m.group(0))

    out.append(text[last_pos:])
    while stack:
        out.append(f"</{stack.pop()}>")
    return "".join(out)


_SECTION_EMOJI_HEADER_RE = re.compile(
    r"^\s*(?:(?:[\U0001F1E6-\U0001F1FF]{2}\s*)+|🇪🇸|📖|🎯|🔄|🔗|⚙️|💬|⚠️|🔊|📌|🌍|🌎|🌏|🌐|✍️|🧩|✅|❌|💡|🎙️|🗣️|👅|🔬|📊|🏆|🏁|🔥|🎉|🔁|📝|📚|📐|📅|⚡|🚀|📘|🎧|📈|🔎|🟢+|🟡+|🔴+|🚦|🧠)\s*<(?:b|i)>",
    re.IGNORECASE,
)
_BOLD_FIELD_HEADER_RE = re.compile(
    r"^\s*<b>(?:SPANISH MEANING|MEANING|DEFINITION|PRIMARY CONTEXT|OTHER CONTEXT|CONTEXT &amp; SCENARIO|CONTEXT & SCENARIO|CONTEXT FOCUS|CONTEXT SHIFT|CONTEXT|EASY STARTER|GRAMMAR BONUS|GLOBAL ENGLISH|REGIONAL USAGE|SOCIAL REGISTER|SOCIAL NUANCE|NEXT REVIEW|SCHEDULED REVIEW|SCHEDULED|PRIORITY FOCUS|SYNONYMS|USAGE|COLLOCATIONS|EXAMPLES|TARGET TERM|COMBINE TERMS|SUGGESTED TOPIC|TOPIC|TITLE|SUGGESTED GRAMMAR|GRAMMAR EXAMPLES|CHALLENGE|WHAT YOU DID WELL|WHAT TO FIX|SUGGESTIONS|PRONUNCIATION|ARTICLE|RESULTS|FSRS MEMORY|FSRS|FOCUS SOUND|MECHANISM|HOW IT WORKS|OPTION [A-D]|STRENGTHS|FIXES|C1 UPGRADE|DAILY STREAK|MEMORY BANK|DUE TODAY|WORD QUEUE|GRAMMAR BANK|READING TOPIC BANK|VOCABULARY BANK|ACTIVE TARGET|HARD TERMS|WEEKLY ACTIVITY|UPCOMING SCHEDULE|HARDEST TERMS|STRONGEST TERMS|VOCABULARY MIX)\b",
    re.IGNORECASE,
)


def _space_feedback_bullets(feedback_html: str) -> str:
    """
    Garantiza un salto de línea (`\\n\\n`) antes de cada viñeta (`• ...`) dentro de las
    secciones de feedback (Qué hiciste bien, Qué corregir, Gramática, Pronunciación, Sugerencias).
    """
    if not feedback_html:
        return ""
    lines = feedback_html.splitlines()
    out: list[str] = []
    blockquote_depth = 0

    for raw_line in lines:
        line = raw_line.rstrip()
        stripped = line.strip()
        if not stripped:
            if out and out[-1] != "":
                out.append("")
            continue

        is_bullet = bool(re.match(r"^(?:•|-|\*)\s+", stripped))
        if blockquote_depth == 0 and is_bullet and out and out[-1] != "":
            out.append("")

        out.append(line)
        opens = len(re.findall(r"<blockquote(?:\s+expandable)?\s*>", line, re.IGNORECASE))
        closes = len(re.findall(r"</blockquote\s*>", line, re.IGNORECASE))
        blockquote_depth = max(0, blockquote_depth + opens - closes)

    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def _ensure_clean_telegram_spacing(text: str) -> str:
    """
    Garantiza saltos de línea limpios (`\\n\\n`) entre bloques, encabezados con emoji/negrita
    y cajas `<blockquote>`, manteniendo agrupadas las viñetas (`•`) y opciones (`A)-D)`).
    """
    if not text:
        return ""
    lines = text.splitlines()
    out: list[str] = []
    blockquote_depth = 0
    just_closed_blockquote = False

    for raw_line in lines:
        line = raw_line.rstrip()
        stripped = line.strip()
        if not stripped:
            if out and out[-1] != "":
                out.append("")
            just_closed_blockquote = False
            continue

        starts_bq = bool(re.match(r"^\s*<blockquote(?:\s+expandable)?\s*>", line, re.IGNORECASE))
        is_section_header = bool(
            _SECTION_EMOJI_HEADER_RE.match(line) or _BOLD_FIELD_HEADER_RE.match(line)
        )

        if blockquote_depth == 0 and out and out[-1] != "":
            if just_closed_blockquote or starts_bq or is_section_header:
                out.append("")

        out.append(line)
        just_closed_blockquote = False

        opens = len(re.findall(r"<blockquote(?:\s+expandable)?\s*>", line, re.IGNORECASE))
        closes = len(re.findall(r"</blockquote\s*>", line, re.IGNORECASE))
        prev_depth = blockquote_depth
        blockquote_depth = max(0, blockquote_depth + opens - closes)
        if closes > 0 and blockquote_depth == 0 and (prev_depth > 0 or opens > 0):
            just_closed_blockquote = True

    result = "\n".join(out)
    result = re.sub(r"\n{3,}", "\n\n", result)
    return result.strip()


def _normalize_html_breaks(text: str) -> str:
    """Normaliza secuencias literales y saltos HTML (<p>, <br>, \\n, /nn) antes de dividir o sanitizar."""
    out = str(text or "")
    out = out.replace("\\n\\n", "\n\n").replace("\\n", "\n")
    out = re.sub(r"(?<!\w)/nn(?!\w)", "\n\n", out, flags=re.IGNORECASE)
    out = re.sub(r"</p\s*>", "\n\n", out, flags=re.IGNORECASE)
    out = re.sub(r"<p(?:\s+[^>]*)?>", "", out, flags=re.IGNORECASE)
    out = re.sub(r"<br\s*/?>", "\n", out, flags=re.IGNORECASE)
    return out


def _sanitize_telegram_html(text: str) -> str:
    """
    Limpia y repara el HTML para el parser estricto de Telegram:
    1. Convierte etiquetas de párrafo y saltos HTML no permitidos (<p>, </p>, <br>) en saltos de línea reales.
    2. Normaliza saltos de línea entre secciones y citas para evitar textos pegados.
    3. Elimina únicamente etiquetas HTML reales no soportadas por Telegram (div, span, a, etc.)
       conservando intactos placeholders gramaticales como <verb> o <clause>.
    4. Corrige etiquetas repetidas como <b>Texto<b> -> <b>Texto</b>.
    5. Escapa los caracteres '&', '<' y '>' que NO formen parte de las etiquetas HTML permitidas.
    6. Asegura que todas las etiquetas abiertas queden balanceadas y correctamente cerradas.
    """
    # 0 y 1. Reparar saltos filtrados y etiquetas <p>/<br>
    text = _normalize_html_breaks(text)

    # 2. Garantizar saltos de línea limpios entre secciones y cajas <blockquote>
    text = _ensure_clean_telegram_spacing(text)

    # 3. Eliminar únicamente etiquetas HTML reales no soportadas por Telegram
    def _strip_unsupported(m: re.Match) -> str:
        full = m.group(0)
        tag = m.group(1).lower()
        if tag in ("b", "u", "i", "s", "code", "pre", "tg-spoiler", "blockquote"):
            return full
        if tag in _HTML_TAGS_TO_STRIP:
            return ""
        return full

    text = re.sub(r"</?([a-z][a-z0-9-]*)(?:\s+[^>]*)?>", _strip_unsupported, text, flags=re.IGNORECASE)

    # 4. Corregir etiquetas mal repetidas en la misma línea
    for tag in ("b", "u", "i", "code", "tg-spoiler"):
        pattern = re.compile(rf"<{tag}>([^<\n]+)<{tag}>", re.IGNORECASE)
        text = pattern.sub(rf"<{tag}>\1</{tag}>", text)

    # 5. Proteger etiquetas válidas y escapar caracteres especiales
    placeholders: list[str] = []

    def _save_tag(match: re.Match) -> str:
        idx = len(placeholders)
        placeholders.append(match.group(0))
        return f"\x00TAG{idx}\x00"

    text = re.sub(r"&(?:amp;)?(?:#x27|#0*39|apos);", "'", text, flags=re.IGNORECASE)
    protected = _ALLOWED_TAG_RE.sub(_save_tag, text)
    protected = re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)", "&amp;", protected)
    protected = protected.replace("<", "&lt;").replace(">", "&gt;")

    for idx, original_tag in enumerate(placeholders):
        protected = protected.replace(f"\x00TAG{idx}\x00", original_tag)

    # 5. Garantizar semáforo triple (🟢🟢🟢 / 🟡🟡🟡 / 🔴🔴🔴) en alertas de registro social en todos los módulos
    protected = re.sub(r"🟢+(?=\s*<b>\s*SOCIAL REGISTER)", "🟢🟢🟢", protected, flags=re.IGNORECASE)
    protected = re.sub(r"🟡+(?=\s*<b>\s*SOCIAL REGISTER)", "🟡🟡🟡", protected, flags=re.IGNORECASE)
    protected = re.sub(r"🔴+(?=\s*<b>\s*SOCIAL REGISTER)", "🔴🔴🔴", protected, flags=re.IGNORECASE)

    return _balance_html_tags(protected)


def _has_visible_html_text(fragment: str) -> bool:
    """Devuelve True si el fragmento contiene texto visible aparte de etiquetas HTML."""
    if not fragment:
        return False
    plain = _ALLOWED_TAG_RE.sub("", fragment)
    return bool(re.sub(r"\s+", "", plain))


def _split_html_safely(section: str, max_len: int = 3600) -> list[str]:
    """
    Divide una sección larga en fragmentos <= max_len sin cortar jamás en medio
    de una etiqueta HTML ni dentro de un bloque <blockquote>...</blockquote>,
    y omitiendo fragmentos vacíos o compuestos únicamente por etiquetas.
    """
    section = (section or "").strip()
    if not _has_visible_html_text(section):
        return []
    if len(section) <= max_len:
        return [section]

    chunks: list[str] = []
    current_lines: list[str] = []
    current_len = 0
    blockquote_depth = 0
    section_oversized = len(section) > max_len

    for line in section.split("\n"):
        line_len = len(line) + (1 if current_lines else 0)
        starts_blockquote = bool(re.match(r"^\s*<blockquote(?:\s+expandable)?\s*>", line, re.IGNORECASE))
        if current_lines and blockquote_depth == 0 and (
            current_len + line_len > max_len
            or (section_oversized and starts_blockquote and current_len >= 1500)
        ):
            chunk_text = "\n".join(current_lines).strip()
            if _has_visible_html_text(chunk_text):
                chunks.append(chunk_text)
            current_lines = []
            current_len = 0

        if len(line) > max_len and not current_lines:
            # Respaldo extremo: una sola línea sin saltos mayor al límite; cortar por espacios fuera de tags
            remaining = line
            while len(remaining) > max_len:
                cut = remaining.rfind(" ", 0, max_len)
                last_lt = remaining.rfind("<", 0, max_len)
                last_gt = remaining.rfind(">", 0, max_len)
                if last_lt > last_gt and last_lt > 0:
                    cut = last_lt
                elif cut <= 0:
                    cut = max_len
                part = remaining[:cut].rstrip()
                if _has_visible_html_text(part):
                    chunks.append(part)
                remaining = remaining[cut:].lstrip()
            if remaining and _has_visible_html_text(remaining):
                current_lines = [remaining]
                current_len = len(remaining)
        else:
            current_lines.append(line)
            current_len += len(line) + (1 if len(current_lines) > 1 else 0)

        opens = len(re.findall(r"<blockquote(?:\s+expandable)?\s*>", line, re.IGNORECASE))
        closes = len(re.findall(r"</blockquote\s*>", line, re.IGNORECASE))
        blockquote_depth = max(0, blockquote_depth + opens - closes)

    if current_lines:
        chunk_text = "\n".join(current_lines).strip()
        if _has_visible_html_text(chunk_text):
            chunks.append(chunk_text)
    return chunks


async def _call_with_async_retry(
    func,
    *args,
    silent: bool = False,
    max_attempts: int = 1,
    **kwargs,
):
    """
    Ejecuta `func(*args, **kwargs)` en un hilo separado con hasta `max_attempts` intentos
    espaciados asíncronamente (`await asyncio.sleep`, 0% bloqueo del event loop).
    Si falla en el intento final, propaga la excepción.
    """
    delays = (3.0, 6.0) if silent else (12.0, 25.0)
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return await asyncio.to_thread(func, *args, **kwargs)
        except Exception as exc:
            last_exc = exc
            if attempt >= max_attempts:
                break
            wait_s = delays[min(attempt - 1, len(delays) - 1)]
            logger.warning(
                "Intento %d/%d de %s falló (%s). Reintentando en %.1fs...",
                attempt,
                max_attempts,
                getattr(func, "__name__", "task"),
                exc,
                wait_s,
            )
            await asyncio.sleep(wait_s)
    assert last_exc is not None
    raise last_exc


async def send_long_message(
    bot,
    chat_id: str | int,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
    disable_notification: bool = False,
) -> None:
    """
    Envía mensajes con formato HTML sanitizado y hasta 3 reintentos ante timeouts o RetryAfter.
    Si el texto incluye '<!-- SPLIT -->', envía cada bloque en una burbuja independiente
    para que cada <tg-spoiler> se destape de forma individual al tocarlo en Telegram.
    """
    raw_text = _normalize_html_breaks(str(text or ""))
    raw_sections = [s.strip() for s in raw_text.split("<!-- SPLIT -->") if _has_visible_html_text(s)]
    raw_chunks: list[str] = []
    for section in raw_sections:
        raw_chunks.extend(_split_html_safely(section, max_len=3600))

    final_pairs: list[tuple[str, str]] = []
    for chunk in raw_chunks:
        if not _has_visible_html_text(chunk):
            continue
        clean_html = _sanitize_telegram_html(chunk)
        if not _has_visible_html_text(clean_html):
            continue
        if len(clean_html) <= 4096:
            final_pairs.append((chunk, clean_html))
        else:
            for subchunk in _split_html_safely(chunk, max_len=2400):
                sub_clean = _sanitize_telegram_html(subchunk)
                if not _has_visible_html_text(sub_clean):
                    continue
                if len(sub_clean) > 4096:
                    sub_plain = html.unescape(_ALLOWED_TAG_RE.sub("", subchunk)).strip()
                    for pos in range(0, len(sub_plain), 3900):
                        piece = sub_plain[pos : pos + 3900].strip()
                        if piece:
                            final_pairs.append((piece, html.escape(piece)))
                else:
                    final_pairs.append((subchunk, sub_clean))

    if not final_pairs:
        logger.warning("send_long_message omitido: texto vacío tras sanitizar.")
        return

    for idx, (chunk, clean_html) in enumerate(final_pairs):
        markup = reply_markup if idx == len(final_pairs) - 1 else None
        sent = False
        last_exc: Exception | None = None
        for attempt in range(1, 4):
            try:
                await bot.send_message(
                    chat_id=chat_id,
                    text=clean_html,
                    parse_mode="HTML",
                    reply_markup=markup,
                    disable_notification=disable_notification,
                    read_timeout=30,
                    write_timeout=30,
                    connect_timeout=20,
                )
                sent = True
                break
            except Exception as exc:
                last_exc = exc
                retry_after = getattr(exc, "retry_after", None)
                err_lower = str(exc).lower()
                is_transient = retry_after is not None or any(
                    k in err_lower for k in ("timed out", "timeout", "network", "connection", "retry after", "bad gateway")
                )
                if is_transient and attempt < 3:
                    wait_s = (float(retry_after) + 0.5) if retry_after is not None else (2.5 * attempt)
                    logger.warning(
                        "Timeout/rate-limit enviando mensaje a Telegram (intento %d/3: %s). Reintentando en %.1fs...",
                        attempt,
                        exc,
                        wait_s,
                    )
                    await asyncio.sleep(min(wait_s, 30.0))
                    continue
                break

        if not sent:
            logger.warning("Fallback HTML en Telegram (%s). Enviando sin etiquetas crudas.", last_exc)
            plain_fallback = html.unescape(_ALLOWED_TAG_RE.sub("", chunk)).strip()
            if not plain_fallback:
                continue
            for pos in range(0, len(plain_fallback), 4000):
                piece = plain_fallback[pos : pos + 4000].strip()
                if not piece:
                    continue
                piece_markup = markup if (pos + 4000) >= len(plain_fallback) else None
                try:
                    await bot.send_message(
                        chat_id=chat_id,
                        text=piece,
                        reply_markup=piece_markup,
                        disable_notification=disable_notification,
                        read_timeout=30,
                        write_timeout=30,
                        connect_timeout=20,
                    )
                except Exception as fb_exc:
                    logger.warning("Fallback de envío plano en Telegram falló: %s", fb_exc)


def _split_progressive_blocks(
    full_html: str,
    deferred_step_nums: list[int],
) -> tuple[str, dict[str, str]]:
    """
    Convierte una sesión multi-tarjeta (`Card 1 <!-- SPLIT --> Card 2 ... <!-- SPLIT --> Step 1`)
    en entrega progresiva paso a paso SIN alterar las llamadas a la IA:
    - Devuelve `(initial_html, deferred_cards)` donde `initial_html` contiene SOLO
      `Card 1 + Step 1`, y `deferred_cards` mapea el número de paso (`"2"`, `"3"`, `"5"`)
      a la tarjeta correspondiente para revelarla justo antes del reto de ese término.
    """
    chunks = [c.strip() for c in str(full_html or "").split("<!-- SPLIT -->") if c.strip()]
    if len(chunks) < 3 or not deferred_step_nums:
        return full_html, {}

    card_1 = chunks[0]
    step_1 = chunks[-1]
    middle_cards = chunks[1:-1]
    deferred: dict[str, str] = {}
    for card_html, step_num in zip(middle_cards, deferred_step_nums):
        deferred[str(step_num)] = card_html

    initial_html = f"{card_1}\n<!-- SPLIT -->\n{step_1}"
    return initial_html, deferred


def _extract_next_step_bundle(
    active_challenge: dict[str, Any] | None,
    ai_next_prompt: str | None,
) -> tuple[str, dict[str, Any] | None, str | None]:
    """
    Combina cualquier tarjeta diferida (ej. Término 2 en paso 3, Término 3 en paso 5,
    o Trabalenguas en paso 2 de /shadow) con el prompt del siguiente paso y recupera
    su audio/referencia diferidos si existen.
    """
    if not isinstance(active_challenge, dict):
        return (ai_next_prompt or ""), None, None
    next_step_key = str(int(active_challenge.get("step", 1)) + 1)
    deferred_card = str((active_challenge.get("deferred_cards") or {}).get(next_step_key) or "").strip()
    deferred_audio = (active_challenge.get("deferred_audios") or {}).get(next_step_key)
    deferred_ref = (active_challenge.get("deferred_references") or {}).get(next_step_key)
    clean_ai = str(ai_next_prompt or "").strip()

    if deferred_card and clean_ai:
        combined = f"{deferred_card}\n<!-- SPLIT -->\n{clean_ai}"
    elif deferred_card:
        combined = deferred_card
    else:
        combined = clean_ai
    return combined, deferred_audio if isinstance(deferred_audio, dict) else None, (
        str(deferred_ref) if deferred_ref is not None else None
    )


async def _guard_active_session_for_auto_job(
    app: Application | None,
    target_chat: str | int,
    *,
    is_automated: bool,
    silent: bool,
    job_kind: str,
    session_label: str,
) -> bool:
    """
    Protección anti-sobrescritura: si llega un job automático mientras tienes una sesión
    incompleta de hace < 3 horas, NO la borra; envía un aviso suave con botón para iniciar
    cuando tú decidas. Devuelve True si se difirió (el job debe retornar sin sobrescribir).
    """
    if not is_automated or silent or not app:
        return False
    active = srs.get_active_challenge()
    if not isinstance(active, dict):
        return False
    cur_step = int(active.get("step", 1))
    tot_steps = int(active.get("total_steps", 1))
    if cur_step > tot_steps:
        return False
    ts_str = str(active.get("timestamp", "")).strip()
    is_recent = False
    if ts_str:
        try:
            dt = datetime.fromisoformat(ts_str)
            if dt.tzinfo is None:
                dt = BOGOTA_TZ.localize(dt)
            age_sec = (datetime.now(BOGOTA_TZ) - dt).total_seconds()
            is_recent = 0 <= age_sec < 3 * 3600
        except Exception:
            is_recent = False
    if not is_recent:
        return False

    cur_title = _DESKTOP_SESSION_TITLES.get(str(active.get("session_type", "")), "Current Session")
    nudge = (
        f"⏳ <b>{html.escape(session_label)} is ready</b> — paused automatically so I don't overwrite your active "
        f"<b>{html.escape(cur_title)}</b> (<code>Step {cur_step}/{tot_steps}</code>).\n\n"
        "<i>Finish your current step first, or tap below whenever you're ready to switch:</i>"
    )
    markup = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(f"▶️ Start {session_label}", callback_data=f"launch_job:{job_kind}"),
                InlineKeyboardButton("↩️ Keep Current", callback_data="dismiss_nudge"),
            ]
        ]
    )
    try:
        await app.bot.send_message(
            chat_id=target_chat,
            text=_sanitize_telegram_html(nudge),
            parse_mode="HTML",
            reply_markup=markup,
            disable_notification=True,
        )
    except Exception as exc:
        logger.warning("No se pudo enviar aviso anti-sobrescritura (%s): %s", job_kind, exc)
    return True


async def _send_deferred_audio(bot, chat_id: str | int, audio_spec: dict[str, Any] | None) -> None:
    """Sintetiza y envía un audio neuronal asociado al nuevo paso (ej. Trabalenguas en /shadow Paso 2-4)."""
    if not bot or not isinstance(audio_spec, dict):
        return
    tts_text = str(audio_spec.get("text") or "").strip()
    if not tts_text:
        return
    rate = str(audio_spec.get("rate") or "-10%")
    caption = str(audio_spec.get("caption") or "🎧 <b>AUDIO</b>")
    try:
        audio_buf = await _generate_tts_bytes_async(tts_text, rate=rate)
        accent_lbl = getattr(audio_buf, "accent_label", "")
        if accent_lbl and accent_lbl not in caption:
            caption = f"{caption}  <code>[{accent_lbl}]</code>"
        await _send_voice_resilient(
            bot,
            chat_id,
            audio_buf,
            caption,
            disable_notification=True,
        )
    except Exception as exc:
        logger.warning("No se pudo enviar audio diferido del paso: %s", exc)


async def send_session_with_clean_notification(
    bot,
    chat_id: str | int,
    full_message: str,
    term_names: list[str],
    *,
    silent: bool = False,
    session_type: str = "",
) -> None:
    """
    Envía las tarjetas de estudio y el reto directamente con los botones
    interactivos, manteniendo el significado oculto bajo <tg-spoiler>.
    Si `silent=True` (sesión lanzada desde PC), omite Telegram y no dispara doble alerta al PC.
    """
    if not silent:
        title = _DESKTOP_SESSION_TITLES.get(session_type, "English C1 Practice")
        terms_str = ", ".join(t.upper() for t in term_names[:3]) if term_names else "Open practice"
        srs.record_desktop_event(
            kind=session_type or "practice",
            title=f"📘 {title} listo",
            body=f"Términos: {terms_str}",
            notify_pc=True,
            save_now=True,
        )
        await send_long_message(
            bot,
            chat_id,
            full_message,
            reply_markup=get_challenge_keyboard(),
            disable_notification=False,
        )


# -----------------------------------------------------------------------------
# Caché de Pre-generación Silenciosa (15–20 min antes) y Reintentos Sin Spam
# -----------------------------------------------------------------------------
_PREGEN_CACHE: dict[str, dict[str, Any]] = {}
_PREGEN_TTL_SECONDS = 3600.0  # 60 min de validez para sesiones pre-generadas
_SILENT_RETRY_COUNTS: dict[str, int] = {}
_SILENT_RETRY_DELAYS_MIN = (3, 8, 15)


def _put_pregen(cache_key: str, payload: Any) -> None:
    _PREGEN_CACHE[cache_key] = {
        "created_at": time.monotonic(),
        "payload": payload,
    }


def _pop_pregen(cache_key: str) -> Any | None:
    entry = _PREGEN_CACHE.pop(cache_key, None)
    if not entry:
        return None
    if (time.monotonic() - float(entry.get("created_at", 0.0))) > _PREGEN_TTL_SECONDS:
        return None
    return entry.get("payload")


def _clear_retry_counter(callback_data: str, job_label: str = "") -> None:
    key = callback_data or job_label
    _SILENT_RETRY_COUNTS.pop(key, None)
    if key and scheduler:
        try:
            job_id = f"silent_retry_{key}"
            if scheduler.get_job(job_id):
                scheduler.remove_job(job_id)
        except Exception:
            pass


async def _notify_job_failure_with_retry(
    app: Application | None,
    target_chat: str | int,
    job_label: str,
    job_func,
    exc: Exception,
    schedule_mode: str | None = None,
    callback_data: str = "",
    extra_args: list | None = None,
    extra_kwargs: dict | None = None,
    *,
    is_automated: bool = False,
) -> None:
    """
    Si es un job automático de horario (`is_automated=True`), hace hasta 3 reintentos 100% SILENCIOSOS
    con espera progresiva (+3m, +8m, +15m) sin molestar en Telegram.
    Solo si los 3 reintentos silenciosos fallan (o si fue un comando manual interactivo), envía
    1 ÚNICO mensaje limpio con el botón [🔄 Reintentar ahora] y detiene el bucle.
    """
    if not app:
        return
    if is_automated and schedule_mode and not _should_run_scheduled_job(schedule_mode, None, False):
        return

    retry_key = callback_data or job_label
    if is_automated and scheduler:
        attempt_num = _SILENT_RETRY_COUNTS.get(retry_key, 0) + 1
        if attempt_num <= len(_SILENT_RETRY_DELAYS_MIN):
            _SILENT_RETRY_COUNTS[retry_key] = attempt_num
            wait_min = _SILENT_RETRY_DELAYS_MIN[attempt_num - 1]
            eff_kwargs = dict(extra_kwargs or {})
            if schedule_mode and "schedule_mode" not in eff_kwargs:
                eff_kwargs["schedule_mode"] = schedule_mode
            try:
                retry_time = datetime.now(BOGOTA_TZ) + timedelta(minutes=wait_min)
                scheduler.add_job(
                    job_func,
                    "date",
                    run_date=retry_time,
                    args=extra_args if extra_args is not None else [app, None],
                    kwargs=eff_kwargs,
                    id=f"silent_retry_{retry_key}",
                    replace_existing=True,
                )
                logger.warning(
                    "Reintento silencioso %d/%d programado para '%s' en +%d min (sin spam a Telegram).",
                    attempt_num,
                    len(_SILENT_RETRY_DELAYS_MIN),
                    job_label,
                    wait_min,
                )
                return
            except Exception as sched_err:
                logger.warning("No se pudo programar reintento silencioso para %s: %s", job_label, sched_err)
        _SILENT_RETRY_COUNTS.pop(retry_key, None)

    retry_markup = (
        InlineKeyboardMarkup([[InlineKeyboardButton("🔄 Reintentar ahora", callback_data=callback_data)]])
        if callback_data
        else None
    )
    try:
        await app.bot.send_message(
            chat_id=target_chat,
            text=(
                f"⚠️ <b>Fallo temporal en {html.escape(job_label)}:</b>\n"
                f"<code>{html.escape(str(exc)[:220])}</code>\n\n"
                "<i>Pulsa el botón abajo cuando quieras reintentar de inmediato:</i>"
            ),
            parse_mode="HTML",
            reply_markup=retry_markup,
        )
    except Exception as send_err:
        logger.exception("Error enviando alerta de reintento: %s", send_err)


# -----------------------------------------------------------------------------
# Tareas Programadas (Lunes a Viernes, Fines de Semana y Festivos CO)
# -----------------------------------------------------------------------------
def _enrich_terms_with_schedule(terms: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Agrega fecha formateada en inglés (día + fecha exacta) a cada término para tarjetas de repaso."""
    enriched: list[dict[str, Any]] = []
    for t in terms:
        copy_t = dict(t)
        nrd = str(t.get("next_review_date", "")).strip()
        if nrd:
            copy_t["next_review_pretty"] = srs.format_review_date_en(nrd, include_relative=True)
        enriched.append(copy_t)
    return enriched


async def job_prewarm_new_terms(
    app: Application | None = None,
    *,
    mode: str = "standard",
    schedule_mode: str | None = None,
) -> None:
    """Pre-genera silenciosamente los 3 términos nuevos 15 min antes del horario sin mutar la cola aún."""
    if not _should_run_scheduled_job(schedule_mode, None, False):
        return
    clean_mode = "street" if str(mode or "").strip().lower() in ("street", "raw") else "standard"
    if schedule_mode is None and clean_mode == "standard" and is_consolidation_day():
        return
    try:
        srs.ensure_daily_rebalance(save_now=True, sync_cloud=True)
        pacing = srs.get_pacing_state()
        target_n = _new_terms_target_for_backlog(int(pacing.get("deferred_count", 0) or 0))
        if target_n <= 0:
            return
        existing = srs.get_all_existing_terms()
        queue_snapshot = list(srs.get_custom_queue())
        grammar_bank = srs.get_grammar_bank()
        recent_grammars = srs.get_recent_grammars()
        next_review_label = srs.get_tomorrow_review_date_en()
        connector_subtype = srs.get_next_connector_subtype(advance=False)

        if clean_mode == "street":
            picked_from_queue: list[str] = []
        else:
            q_len = len(queue_snapshot)
            if q_len >= target_n:
                weights = [0.20, 0.35, 0.30, 0.15][: target_n + 1]
                take_n = random.choices(list(range(target_n + 1)), weights=weights, k=1)[0]
            elif q_len == 2:
                take_n = random.choices([0, 1, min(2, target_n)], weights=[0.30, 0.45, 0.25], k=1)[0]
            elif q_len == 1:
                take_n = random.choices([0, 1], weights=[0.45, 0.55], k=1)[0]
            else:
                take_n = 0
            picked_from_queue = random.sample(queue_snapshot, take_n) if take_n > 0 else []

        total_cats = len(STREET_RAW_CATEGORIES) if clean_mode == "street" else len(CORE_NEW_TERM_CATEGORIES)
        assigned_cat_indices = srs.peek_category_deck(clean_mode, total_cats, max(0, target_n - len(picked_from_queue)))
        result = await _call_with_async_retry(
            tutor.generate_morning_new_terms,
            existing,
            picked_from_queue,
            grammar_bank,
            mode=clean_mode,
            recent_grammars=recent_grammars,
            next_review_label=next_review_label,
            connector_subtype=connector_subtype,
            assigned_category_indices=assigned_cat_indices,
            target_count=target_n,
            silent=True,
        )
        if result.get("terms") and result.get("message"):
            _put_pregen(
                f"new_terms:{clean_mode}",
                {
                    "result": result,
                    "queue_snapshot": queue_snapshot,
                    "picked_from_queue": picked_from_queue,
                    "existing_count": len(existing),
                },
            )
            logger.info("Pre-generación exitosa lista en caché para new_terms (%s).", clean_mode)
    except Exception as exc:
        logger.warning("Pre-generación silenciosa de new_terms (%s) omitida: %s", clean_mode, exc)


async def job_morning_new_terms(
    app: Application | None,
    chat_id: str | int | None = None,
    force_new: bool = False,
    silent: bool = False,
    mode: str = "standard",
    schedule_mode: str | None = None,
    use_pregen: bool = False,
) -> None:
    """
    Lunes a Viernes 09:20 AM (pre-generado a las 09:05 AM): Introduce 3 términos nuevos
    (selección estocástica entre la cola del usuario y la IA, con sub-rotación de Sentence Starters /
    Linking Words / Discourse Markers) e inicia una sesión guiada de ~15 min (7 pasos).
    Si `mode="street"`, dedica los 3 términos a inglés real/emocional (enojo, citas, banter y slang con prudencia).
    """
    clean_mode = "street" if str(mode or "").strip().lower() in ("street", "raw") else "standard"
    if schedule_mode is not None:
        if not force_new and not _should_run_scheduled_job(schedule_mode, chat_id, silent):
            return
    elif not silent and chat_id is None and not force_new and is_consolidation_day():
        logger.info("Hoy es festivo/fin de semana en Colombia; se omite job_morning_new_terms.")
        return

    is_automated = chat_id is None
    cb_key = "retry_job:street" if clean_mode == "street" else "retry_job:morning_terms"
    target_chat = chat_id or TELEGRAM_CHAT_ID
    if await _guard_active_session_for_auto_job(
        app,
        target_chat,
        is_automated=is_automated,
        silent=silent,
        job_kind="street" if clean_mode == "street" else "morning_terms",
        session_label="Street English" if clean_mode == "street" else "Daily Vocabulary",
    ):
        return
    queued_custom_terms: list[str] = []
    popped_live = False
    target_n = 3
    try:
        if not force_new:
            srs.ensure_daily_rebalance(save_now=True, sync_cloud=True)
            pacing = srs.get_pacing_state()
            deferred_count = int(pacing.get("deferred_count", 0) or 0)
            target_n = _new_terms_target_for_backlog(deferred_count)
            if target_n <= 0:
                pause_notice = (
                    f"⚠️ <b>SMART BACKLOG PAUSE ({deferred_count} TERMS IN BUFFER)</b>\n\n"
                    f"We're keeping your daily load at <b>{pacing['daily_cap']}/day</b> and pausing new words "
                    "until your overflow drops below 26. Zero terms are lost — let's do a light review first!"
                )
                if not silent and app:
                    await send_long_message(app.bot, target_chat, pause_notice, disable_notification=True)
                await job_nightly_review(app, target_chat, from_backlog_pause=True, silent=silent)
                return

        result: dict[str, Any] | None = None
        if (is_automated or use_pregen) and not silent and target_n == 3:
            cached_pkg = _pop_pregen(f"new_terms:{clean_mode}")
            if cached_pkg:
                current_q = srs.get_custom_queue()
                cached_cnt = int(cached_pkg.get("existing_count", -1) or -1)
                current_cnt = len(srs.data.get("terms", {}))
                if cached_cnt == current_cnt and (clean_mode == "street" or current_q == cached_pkg.get("queue_snapshot")):
                    result = cached_pkg["result"]
                    picked = cached_pkg.get("picked_from_queue") or []
                    if picked and isinstance(srs.data.get("custom_queue"), list):
                        picked_lower = {p.lower() for p in picked}
                        srs.data["custom_queue"] = [
                            w for w in srs.data["custom_queue"] if str(w).lower() not in picked_lower
                        ]
                        srs.save()
                    logger.info("Entregando new_terms (%s) al instante desde caché pre-generada.", clean_mode)

        if result is None:
            existing = srs.get_all_existing_terms()
            queue = srs.get_custom_queue()
            grammar_bank = srs.get_grammar_bank()
            recent_grammars = srs.get_recent_grammars()
            next_review_label = srs.get_tomorrow_review_date_en()
            connector_subtype = srs.get_next_connector_subtype(advance=False)

            if clean_mode != "street":
                if len(queue) >= target_n:
                    weights = [0.20, 0.35, 0.30, 0.15][: target_n + 1]
                    take_from_queue = random.choices(list(range(target_n + 1)), weights=weights, k=1)[0]
                elif len(queue) == 2:
                    take_from_queue = random.choices([0, 1, min(2, target_n)], weights=[0.30, 0.45, 0.25], k=1)[0]
                elif len(queue) == 1:
                    take_from_queue = random.choices([0, 1], weights=[0.45, 0.55], k=1)[0]
                else:
                    take_from_queue = 0

                if take_from_queue > 0:
                    queued_custom_terms = srs.pop_random_custom_terms(take_from_queue)
                    popped_live = True

            total_cats = len(STREET_RAW_CATEGORIES) if clean_mode == "street" else len(CORE_NEW_TERM_CATEGORIES)
            assigned_cat_indices = srs.peek_category_deck(clean_mode, total_cats, max(0, target_n - len(queued_custom_terms)))
            result = await _call_with_async_retry(
                tutor.generate_morning_new_terms,
                existing,
                queued_custom_terms,
                grammar_bank,
                mode=clean_mode,
                recent_grammars=recent_grammars,
                next_review_label=next_review_label,
                connector_subtype=connector_subtype,
                assigned_category_indices=assigned_cat_indices,
                target_count=target_n,
                silent=silent,
            )

        terms_data = result.get("terms", [])
        message = result.get("message", "")
        if result.get("used_connector_slot"):
            srs.advance_connector_subtype(save_now=False)
        used_cat_indices = result.get("used_category_indices") or []
        if used_cat_indices:
            total_cats_consume = len(STREET_RAW_CATEGORIES) if clean_mode == "street" else len(CORE_NEW_TERM_CATEGORIES)
            srs.consume_category_indices(clean_mode, total_cats_consume, used_cat_indices, save_now=False)
        picked_grammar = str(result.get("suggested_grammar") or result.get("practice_grammar_name") or "").strip()
        if picked_grammar:
            srs.record_used_grammar(picked_grammar, save_now=False)

        saved = srs.add_new_terms(terms_data)
        term_names = [t["term"] for t in saved]
        initial_msg, deferred_cards = _split_progressive_blocks(message, [3, 5])
        extra_payload: dict[str, Any] = {}
        if picked_grammar:
            extra_payload["used_grammars"] = [picked_grammar]
        picked_arch = str(result.get("picked_archetype") or getattr(tutor, "_last_picked_archetype", "") or "").strip()
        if picked_arch:
            extra_payload["used_archetypes"] = [picked_arch]
        if deferred_cards:
            extra_payload["deferred_cards"] = deferred_cards

        total_steps_n = max(3, len(term_names) * 2 + 1)
        srs.set_active_challenge(
            session_type="morning_new_terms",
            target_terms=term_names,
            challenge_text=initial_msg,
            is_intraday=True,
            step=1,
            total_steps=total_steps_n,
            extra=extra_payload or None,
        )
        _clear_retry_counter(cb_key)

        footer = f"\n\n<i>Reply with text or a voice note (Step 1 of {total_steps_n})</i>"
        await send_session_with_clean_notification(
            app.bot if app else None,
            target_chat,
            initial_msg + footer,
            term_names,
            silent=silent,
            session_type="morning_new_terms",
        )
    except Exception as exc:
        if popped_live and queued_custom_terms and isinstance(srs.data.get("custom_queue"), list):
            existing_q = {str(w).lower() for w in srs.data["custom_queue"]}
            for restored_w in queued_custom_terms:
                if restored_w.lower() not in existing_q:
                    srs.data["custom_queue"].append(restored_w)
            srs.save()
        logger.exception("Error en job_morning_new_terms: %s", exc)
        if silent or not app:
            raise
        await _notify_job_failure_with_retry(
            app,
            target_chat,
            "Daily Vocabulary" if clean_mode != "street" else "Street & Real-Life English",
            job_morning_new_terms,
            exc,
            schedule_mode=schedule_mode,
            callback_data=cb_key,
            extra_args=[app, None],
            extra_kwargs={"force_new": force_new, "mode": clean_mode, "schedule_mode": schedule_mode},
            is_automated=is_automated,
        )


async def job_intraday_check(app: Application | None, chat_id: str | int | None = None, silent: bool = False) -> None:
    """Lunes a Viernes 12:05 PM: Check intradía en 4 pasos (2 términos x 2 rondas)."""
    if not silent and chat_id is None and is_consolidation_day():
        return
    target_chat = chat_id or TELEGRAM_CHAT_ID
    try:
        morning_terms = srs.get_today_morning_terms(limit=2)
        if not morning_terms:
            await job_morning_new_terms(app, target_chat, force_new=silent, silent=silent)
            return

        enriched = _enrich_terms_with_schedule(morning_terms)
        message = await _call_with_async_retry(
            tutor.generate_intraday_check,
            enriched,
            recent_grammars=srs.get_recent_grammars(),
            silent=silent,
        )
        picked_g = getattr(tutor, "_last_picked_grammar", "")
        if picked_g:
            srs.record_used_grammar(picked_g, save_now=False)
        term_names = [t["term"] for t in morning_terms]
        srs.set_active_challenge(
            session_type="intraday_check",
            target_terms=term_names,
            challenge_text=message,
            is_intraday=True,
            step=1,
            total_steps=4,
            extra={"used_grammars": [picked_g]} if picked_g else None,
        )
        _clear_retry_counter("retry_job:intraday")
        await send_session_with_clean_notification(
            app.bot if app else None,
            target_chat,
            message,
            term_names,
            silent=silent,
            session_type="intraday_check",
        )
    except Exception as exc:
        logger.exception("Error en job_intraday_check: %s", exc)
        if silent or not app:
            raise
        await _notify_job_failure_with_retry(
            app,
            target_chat,
            "Midday Recall",
            job_intraday_check,
            exc,
            callback_data="retry_job:intraday",
            is_automated=(chat_id is None),
        )


async def job_nightly_review(
    app: Application | None,
    chat_id: str | int | None = None,
    from_backlog_pause: bool = False,
    session_title: str | None = None,
    silent: bool = False,
    schedule_mode: str = "weekday",
) -> None:
    """Lunes a Viernes 08:00 AM / 03:10 PM / 06:00 PM o /review: Repaso espaciado en 4 pasos (2 términos x 2 rondas)."""
    if not silent and chat_id is None and not from_backlog_pause:
        if schedule_mode == "weekday" and is_consolidation_day():
            return
        if schedule_mode == "consolidation" and not is_consolidation_day():
            return
    target_chat = chat_id or TELEGRAM_CHAT_ID
    if await _guard_active_session_for_auto_job(
        app,
        target_chat,
        is_automated=(chat_id is None and not from_backlog_pause),
        silent=silent,
        job_kind="review",
        session_label=session_title or "Spaced Review",
    ):
        return
    try:
        due_terms = srs.get_due_or_interleaved_terms(count=2)
        if not due_terms:
            await job_morning_new_terms(app, target_chat, force_new=True, silent=silent)
            return

        if not session_title:
            now_hour = datetime.now(BOGOTA_TZ).hour
            if now_hour < 12:
                title = "MORNING SPACED REVIEW"
            elif now_hour < 18:
                title = "AFTERNOON SPACED REVIEW"
            else:
                title = "EVENING SPACED REVIEW"
        else:
            title = session_title

        enriched = _enrich_terms_with_schedule(due_terms)
        message = await _call_with_async_retry(
            tutor.generate_nightly_review,
            enriched,
            session_title=title,
            top_errors=srs.get_top_error_patterns(3),
            recent_grammars=srs.get_recent_grammars(),
            silent=silent,
        )
        term_names = [t["term"] for t in due_terms]

        # Retrieval-Before-Exposure (Roediger & Karpicke): oculta las tarjetas tras el botón 👁️ Peek Card
        chunks = [c.strip() for c in str(message or "").split("<!-- SPLIT -->") if c.strip()]
        extra_payload: dict[str, Any] = {}
        if len(chunks) >= 3:
            initial_msg = chunks[-1]
            extra_payload["hidden_cards"] = {
                "1": chunks[0],
                "2": chunks[0],
                "3": chunks[1],
                "4": chunks[1],
            }
        else:
            initial_msg, deferred_cards = _split_progressive_blocks(message, [3])
            if deferred_cards:
                extra_payload["deferred_cards"] = deferred_cards

        srs.set_active_challenge(
            session_type="nightly_review",
            target_terms=term_names,
            challenge_text=initial_msg,
            is_intraday=False,
            step=1,
            total_steps=4,
            extra=extra_payload or None,
        )
        _clear_retry_counter("retry_job:review")
        await send_session_with_clean_notification(
            app.bot if app else None,
            target_chat,
            initial_msg,
            term_names,
            silent=silent,
            session_type="nightly_review",
        )
    except Exception as exc:
        logger.exception("Error en job_nightly_review: %s", exc)
        if silent or not app:
            raise
        await _notify_job_failure_with_retry(
            app,
            target_chat,
            "Spaced Review",
            job_nightly_review,
            exc,
            callback_data="retry_job:review",
            is_automated=(chat_id is None),
        )


async def job_weekend_rewrite(
    app: Application | None,
    chat_id: str | int | None = None,
    silent: bool = False,
    schedule_mode: str = "consolidation",
) -> None:
    if not silent and chat_id is None:
        if schedule_mode == "consolidation" and not is_consolidation_day():
            return
        if schedule_mode == "weekday" and is_consolidation_day():
            return
    target_chat = chat_id or TELEGRAM_CHAT_ID
    if await _guard_active_session_for_auto_job(
        app,
        target_chat,
        is_automated=(chat_id is None),
        silent=silent,
        job_kind="rewrite",
        session_label="Weekend Rewrite",
    ):
        return
    try:
        weekly_terms = srs.get_weekly_terms(limit=2)
        if not weekly_terms:
            await job_morning_new_terms(app, target_chat, force_new=True, silent=silent)
            return

        message = await _call_with_async_retry(
            tutor.generate_weekend_rewrite,
            weekly_terms,
            top_errors=srs.get_top_error_patterns(3),
            recent_grammars=srs.get_recent_grammars(),
            silent=silent,
        )
        picked_g = getattr(tutor, "_last_picked_grammar", "")
        if picked_g:
            srs.record_used_grammar(picked_g, save_now=False)
        term_names = [t["term"] for t in weekly_terms]
        initial_msg, deferred_cards = _split_progressive_blocks(message, [2])
        extra_payload: dict[str, Any] = {}
        if picked_g:
            extra_payload["used_grammars"] = [picked_g]
        if deferred_cards:
            extra_payload["deferred_cards"] = deferred_cards
        srs.set_active_challenge(
            session_type="weekend_rewrite",
            target_terms=term_names,
            challenge_text=initial_msg,
            is_intraday=False,
            step=1,
            total_steps=3,
            extra=extra_payload or None,
        )
        _clear_retry_counter("retry_job:rewrite")
        await send_session_with_clean_notification(
            app.bot if app else None,
            target_chat,
            initial_msg,
            term_names,
            silent=silent,
            session_type="weekend_rewrite",
        )
    except Exception as exc:
        logger.exception("Error en job_weekend_rewrite: %s", exc)
        if silent or not app:
            raise
        await _notify_job_failure_with_retry(
            app,
            target_chat,
            "Weekend Rewrite",
            job_weekend_rewrite,
            exc,
            callback_data="retry_job:rewrite",
            is_automated=(chat_id is None),
        )


async def job_weekend_production(
    app: Application | None,
    chat_id: str | int | None = None,
    silent: bool = False,
    schedule_mode: str = "consolidation",
) -> None:
    if not silent and chat_id is None:
        if schedule_mode == "consolidation" and not is_consolidation_day():
            return
        if schedule_mode == "weekday" and is_consolidation_day():
            return
    target_chat = chat_id or TELEGRAM_CHAT_ID
    if await _guard_active_session_for_auto_job(
        app,
        target_chat,
        is_automated=(chat_id is None),
        silent=silent,
        job_kind="production",
        session_label="Nightly Active Recall",
    ):
        return
    try:
        old_terms = srs.get_old_interleaving_terms(limit=2)
        if not old_terms:
            await job_morning_new_terms(app, target_chat, force_new=True, silent=silent)
            return

        message = await _call_with_async_retry(
            tutor.generate_weekend_free_production,
            old_terms,
            recent_grammars=srs.get_recent_grammars(),
            silent=silent,
        )
        picked_g = getattr(tutor, "_last_picked_grammar", "")
        if picked_g:
            srs.record_used_grammar(picked_g, save_now=False)
        term_names = [t["term"] for t in old_terms]
        initial_msg, deferred_cards = _split_progressive_blocks(message, [2])
        extra_payload_pr: dict[str, Any] = {}
        if picked_g:
            extra_payload_pr["used_grammars"] = [picked_g]
        if deferred_cards:
            extra_payload_pr["deferred_cards"] = deferred_cards
        srs.set_active_challenge(
            session_type="weekend_production",
            target_terms=term_names,
            challenge_text=initial_msg,
            is_intraday=False,
            step=1,
            total_steps=3,
            extra=extra_payload_pr or None,
        )
        _clear_retry_counter("retry_job:production")
        await send_session_with_clean_notification(
            app.bot if app else None,
            target_chat,
            initial_msg,
            term_names,
            silent=silent,
            session_type="weekend_production",
        )
    except Exception as exc:
        logger.exception("Error en job_weekend_production: %s", exc)
        if silent or not app:
            raise
        await _notify_job_failure_with_retry(
            app,
            target_chat,
            "Nightly Active Recall",
            job_weekend_production,
            exc,
            callback_data="retry_job:production",
            is_automated=(chat_id is None),
        )


_QUIZ_LETTERS = ["A", "B", "C", "D"]


def _normalize_quiz_questions(raw_questions: Any) -> list[dict[str, Any]]:
    """Valida y normaliza hasta 3 preguntas de selección múltiple (4 opciones A-D con primera letra en mayúscula)."""
    if not isinstance(raw_questions, list):
        return []
    normalized: list[dict[str, Any]] = []
    for item in raw_questions[:3]:
        if not isinstance(item, dict):
            continue
        q_text = tutor._sentence_case(item.get("question", ""))
        raw_opts = item.get("options", [])
        if not q_text or not isinstance(raw_opts, list) or len(raw_opts) < 2:
            continue
        opts = [tutor._sentence_case(o) for o in raw_opts[:4] if str(o).strip()]
        if len(opts) < 2:
            continue
        try:
            c_idx = int(item.get("correct_index", 0))
        except (TypeError, ValueError):
            c_idx = 0
        if c_idx < 0 or c_idx >= len(opts):
            c_idx = 0
        explanation = str(item.get("explanation", "")).strip() or "Review the article details carefully."
        normalized.append(
            {
                "question": q_text,
                "options": opts,
                "correct_index": c_idx,
                "explanation": explanation,
            }
        )
    return normalized


def _format_reading_quiz_question(quiz: dict[str, Any], q_idx: int) -> str:
    questions = quiz.get("questions", [])
    q_obj = questions[q_idx]
    total = len(questions)
    title_escaped = html.escape(str(quiz.get("title", "Daily Reading")).upper())
    q_escaped = html.escape(tutor._sentence_case(srs._clean_widget_text(q_obj.get("question", ""))))
    options = [tutor._sentence_case(srs._clean_widget_text(o)) for o in q_obj.get("options", [])]

    opt_lines = [
        f"<b>{_QUIZ_LETTERS[idx]})</b> {html.escape(str(opt))}"
        for idx, opt in enumerate(options)
        if idx < len(_QUIZ_LETTERS)
    ]
    bar = _progress_bar_text(q_idx + 1, total)
    return (
        f"📝 <b>READING COMPREHENSION — QUESTION {q_idx + 1} OF {total}</b>  <code>[{bar}]</code>\n\n"
        f"📌 <b>ARTICLE:</b> <code>{title_escaped}</code>\n\n"
        f"<b>{q_escaped}</b>\n\n"
        + "\n".join(opt_lines)
        + "\n\n<i>Tap the correct option below:</i>"
    )


def _get_reading_quiz_keyboard(quiz_id: str, q_idx: int, num_options: int) -> InlineKeyboardMarkup:
    buttons = [
        InlineKeyboardButton(
            _QUIZ_LETTERS[idx],
            callback_data=f"rquiz:{quiz_id}:{q_idx}:{idx}",
        )
        for idx in range(min(num_options, len(_QUIZ_LETTERS)))
    ]
    return InlineKeyboardMarkup([buttons])


_QUIZ_KIND_LABELS = {
    "context": "CONTEXT MATCH",
    "prep_snap": "PREPOSITION SNAP",
    "spot_trap": "SPOT THE TRAP (ES→EN)",
    "c1_upgrade": "C1 UPGRADE",
    "odd_one_out": "ODD ONE OUT",
    "leech_check": "LEECH REINFORCEMENT",
}


def _format_vocab_quiz_question(quiz: dict[str, Any], q_idx: int) -> str:
    questions = quiz.get("questions", [])
    q_obj = questions[q_idx]
    total = len(questions)
    q_escaped = html.escape(tutor._sentence_case(srs._clean_widget_text(q_obj.get("question", ""))))
    options = [tutor._sentence_case(srs._clean_widget_text(o)) for o in q_obj.get("options", [])]
    title = str(quiz.get("title", "CONTEXTUAL RECALL QUIZ")).upper()
    kind_key = str(q_obj.get("question_kind", "context")).lower()
    kind_badge = f" · <code>{_QUIZ_KIND_LABELS.get(kind_key, 'CONTEXT')}</code>" if quiz.get("mode") in ("mix", "weak") else ""

    opt_lines = [
        f"<b>{_QUIZ_LETTERS[idx]})</b> {html.escape(str(opt))}"
        for idx, opt in enumerate(options)
        if idx < len(_QUIZ_LETTERS)
    ]
    bar = _progress_bar_text(q_idx + 1, total)
    return (
        f"🧩 <b>{html.escape(title)} — QUESTION {q_idx + 1} OF {total}</b>  <code>[{bar}]</code>{kind_badge}\n\n"
        f"<blockquote>{q_escaped}</blockquote>\n\n"
        + "\n".join(opt_lines)
        + "\n\n<i>Tap the best option below:</i>"
    )


def _get_vocab_quiz_keyboard(quiz_id: str, q_idx: int, options: list[str]) -> InlineKeyboardMarkup:
    sc_opts = [tutor._sentence_case(opt) for opt in options]
    has_long_option = any(len(opt) > 36 for opt in sc_opts)
    if has_long_option:
        btns = [
            InlineKeyboardButton(_QUIZ_LETTERS[idx], callback_data=f"vquiz:{quiz_id}:{q_idx}:{idx}")
            for idx in range(min(len(sc_opts), len(_QUIZ_LETTERS)))
        ]
        return InlineKeyboardMarkup([btns[i : i + 2] for i in range(0, len(btns), 2)])

    rows: list[list[InlineKeyboardButton]] = []
    for idx, opt in enumerate(sc_opts):
        if idx >= len(_QUIZ_LETTERS):
            break
        label = f"{_QUIZ_LETTERS[idx]}) {opt}"[:48]
        rows.append(
            [
                InlineKeyboardButton(
                    label,
                    callback_data=f"vquiz:{quiz_id}:{q_idx}:{idx}",
                )
            ]
        )
    return InlineKeyboardMarkup(rows)


async def job_flash_review(
    app: Application | None,
    chat_id: str | int | None = None,
    silent: bool = False,
    schedule_mode: str | None = None,
    limit: int = 5,
) -> None:
    """Sesión relámpago programada de flashcards FSRS (/flash) para fines de semana/festivos flexibles."""
    if not _should_run_scheduled_job(schedule_mode, chat_id, silent):
        return
    target_chat = chat_id or TELEGRAM_CHAT_ID
    try:
        await asyncio.to_thread(srs.load)
        sess = srs.start_flash_session(limit=limit, sync_cloud=False)
        if not sess or not sess.get("cards"):
            return
        srs.record_desktop_event(
            kind="flash",
            title=f"⚡ Lightning Flashcards ({len(sess['cards'])} cards)",
            body="60-second quick FSRS flashcard sprint (Again / Hard / Good / Easy).",
            notify_pc=(not silent),
            save_now=True,
        )
        _clear_retry_counter("retry_job:flash")
        if not silent and app:
            first_card = sess["cards"][0]
            card_html = _format_flashcard_html(sess, 0)
            markup = _get_flashcard_keyboard(sess["session_id"], 0, first_card.get("term", ""))
            await app.bot.send_message(
                chat_id=target_chat,
                text=_sanitize_telegram_html(card_html),
                parse_mode="HTML",
                reply_markup=markup,
                disable_notification=False,
            )
    except Exception as exc:
        logger.exception("Error en job_flash_review: %s", exc)
        if silent or not app:
            raise
        await _notify_job_failure_with_retry(
            app,
            target_chat,
            "Lightning Flashcards",
            job_flash_review,
            exc,
            schedule_mode=schedule_mode,
            callback_data="retry_job:flash",
            extra_args=[app, None],
            extra_kwargs={"schedule_mode": schedule_mode, "limit": limit},
            is_automated=(chat_id is None),
        )


async def job_prewarm_vocab_quiz(
    app: Application | None = None,
    *,
    schedule_mode: str | None = None,
    quiz_mode: str = "quiz",
) -> None:
    """Pre-genera silenciosamente el quiz contextual / mix 15 min antes del horario."""
    if not _should_run_scheduled_job(schedule_mode, None, False):
        return
    clean_mode = quiz_mode if quiz_mode in ("mix", "weak") else "quiz"
    try:
        if clean_mode == "weak":
            candidate_terms, distractors = srs.get_weak_rescue_terms(count=5, distractor_count=12)
        else:
            candidate_terms, distractors = srs.get_vocab_quiz_terms(count=10, distractor_count=14)
        if len(candidate_terms) < 2:
            return
        if clean_mode == "mix":
            questions = await _call_with_async_retry(
                tutor.generate_mixed_adaptive_quiz,
                candidate_terms,
                distractors,
                srs.get_top_error_patterns(4),
                10,
                silent=True,
            )
        elif clean_mode == "weak":
            questions = await _call_with_async_retry(
                tutor.generate_weakness_rescue_quiz,
                candidate_terms,
                distractors,
                srs.get_top_error_patterns(4),
                5,
                silent=True,
            )
        else:
            questions = await _call_with_async_retry(
                tutor.generate_contextual_vocab_quiz,
                candidate_terms,
                distractors,
                10,
                silent=True,
            )
        if questions:
            _put_pregen(f"vocab_quiz:{clean_mode}", questions)
            logger.info("Pre-generación exitosa lista en caché para vocab_quiz (%s).", clean_mode)
    except Exception as exc:
        logger.warning("Pre-generación silenciosa de vocab_quiz (%s) omitida: %s", clean_mode, exc)


async def job_vocab_quiz(
    app: Application | None,
    chat_id: str | int | None = None,
    silent: bool = False,
    schedule_mode: str | None = None,
    quiz_mode: str = "quiz",
) -> None:
    """
    Quiz interactivo de 10 preguntas A-D (`/quiz` contextual o `/mix` mixto adaptativo)
    con escenarios cotidianos que actualiza FSRS, error_bank y refuerza términos débiles.
    """
    if not _should_run_scheduled_job(schedule_mode, chat_id, silent):
        return
    clean_mode = quiz_mode if quiz_mode in ("mix", "weak") else "quiz"
    is_automated = chat_id is None
    cb_key = f"retry_job:{clean_mode}"
    target_chat = chat_id or TELEGRAM_CHAT_ID
    try:
        questions = _pop_pregen(f"vocab_quiz:{clean_mode}") if (is_automated and not silent) else None
        if questions:
            logger.info("Entregando vocab_quiz (%s) al instante desde caché pre-generada.", clean_mode)
        else:
            if clean_mode == "weak":
                candidate_terms, distractors = srs.get_weak_rescue_terms(count=5, distractor_count=12)
            else:
                candidate_terms, distractors = srs.get_vocab_quiz_terms(count=10, distractor_count=14)
            if len(candidate_terms) < 2:
                await job_morning_new_terms(app, target_chat, force_new=True, silent=silent)
                return

            if clean_mode == "mix":
                questions = await _call_with_async_retry(
                    tutor.generate_mixed_adaptive_quiz,
                    candidate_terms,
                    distractors,
                    srs.get_top_error_patterns(4),
                    10,
                    silent=silent,
                )
            elif clean_mode == "weak":
                questions = await _call_with_async_retry(
                    tutor.generate_weakness_rescue_quiz,
                    candidate_terms,
                    distractors,
                    srs.get_top_error_patterns(4),
                    5,
                    silent=silent,
                )
            else:
                questions = await _call_with_async_retry(
                    tutor.generate_contextual_vocab_quiz,
                    candidate_terms,
                    distractors,
                    10,
                    silent=silent,
                )
        if not questions:
            raise RuntimeError("Could not generate multiple-choice questions.")

        _clear_retry_counter(cb_key)
        quiz = srs.set_vocab_quiz(questions, quiz_mode=clean_mode)
        if clean_mode == "mix":
            quiz_title = "⚡ Adaptive Mix Quiz"
        elif clean_mode == "weak":
            quiz_title = "🎯 Weakness & Error Rescue Drill"
        else:
            quiz_title = "🧩 Contextual Quiz"
        srs.record_desktop_event(
            kind=clean_mode,
            title=f"{quiz_title} ({len(questions)} questions)",
            body="Tap A/B/C/D options directly in the Practice tab — zero typing required!",
            notify_pc=(not silent),
            save_now=True,
        )

        if not silent and app:
            q_html = _format_vocab_quiz_question(quiz, 0)
            q_markup = _get_vocab_quiz_keyboard(
                quiz["quiz_id"],
                0,
                questions[0].get("options", []),
            )
            await app.bot.send_message(
                chat_id=target_chat,
                text=_sanitize_telegram_html(q_html),
                parse_mode="HTML",
                reply_markup=q_markup,
                disable_notification=False,
            )
    except Exception as exc:
        logger.exception("Error en job_vocab_quiz (%s): %s", clean_mode, exc)
        if silent or not app:
            raise
        await _notify_job_failure_with_retry(
            app,
            target_chat,
            f"Contextual Quiz ({clean_mode.upper()})",
            job_vocab_quiz,
            exc,
            schedule_mode=schedule_mode,
            callback_data=cb_key,
            extra_args=[app, None],
            extra_kwargs={"schedule_mode": schedule_mode, "quiz_mode": clean_mode},
            is_automated=is_automated,
        )


def _extract_plain_text_from_html(formatted_html: str) -> str:
    """Extrae texto limpio para TTS si `plain_text_for_audio` vino vacío."""
    if not formatted_html:
        return ""
    without_notes = re.sub(
        r"<blockquote\s+expandable>.*?</blockquote>",
        "",
        formatted_html,
        flags=re.DOTALL | re.IGNORECASE,
    )
    cleaned = re.sub(r"<[^>]+>", " ", without_notes)
    cleaned = html.unescape(cleaned)
    cleaned = re.sub(r"^(?:📖|DAILY CONTEXT READING|TOPIC:|TITLE:)\s*", "", cleaned, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", cleaned).strip()


async def _send_voice_resilient(
    bot,
    chat_id: str | int,
    audio_buf: io.BytesIO,
    caption_html: str,
    disable_notification: bool = True,
) -> None:
    """Envía audio con caption HTML escapado, timeout amplio y fallback a send_audio/texto plano."""
    safe_caption = caption_html[:1000]
    try:
        audio_buf.seek(0)
        await bot.send_voice(
            chat_id=chat_id,
            voice=audio_buf,
            caption=safe_caption,
            parse_mode="HTML",
            disable_notification=disable_notification,
            write_timeout=60,
            read_timeout=60,
            connect_timeout=20,
        )
        return
    except Exception as voice_exc:
        logger.warning("send_voice falló (%s). Reintentando como send_audio...", voice_exc)

    plain_caption = html.unescape(re.sub(r"<[^>]+>", "", safe_caption))
    audio_buf.seek(0)
    await bot.send_audio(
        chat_id=chat_id,
        audio=audio_buf,
        caption=plain_caption,
        disable_notification=disable_notification,
        write_timeout=60,
        read_timeout=60,
        connect_timeout=20,
    )


async def job_prewarm_reading(
    app: Application | None = None,
    *,
    listening_first: bool = False,
    schedule_mode: str | None = None,
) -> None:
    """Pre-genera silenciosamente artículo + síntesis neuronal TTS 15 min antes de /read o /listen."""
    if not _should_run_scheduled_job(schedule_mode, None, False):
        return
    try:
        nr_state = srs.get_narrow_reading_state()
        narrow_topic = str(nr_state.get("topic") or "").strip() if nr_state else None
        reading_data = await _call_with_async_retry(
            tutor.generate_contextual_reading,
            list(srs.data.get("terms", {}).values()),
            narrow_topic,
            srs.get_custom_queue(),
            srs.get_grammar_bank(),
            srs.get_custom_topics(),
            srs.get_last_reading_topic(),
            srs.get_recent_reading_terms(),
            srs.get_recent_reading_topics(),
            srs.get_disabled_reading_topics(),
            silent=True,
        )
        formatted_html = str(reading_data.get("formatted_html") or "").strip()
        plain_text = str(reading_data.get("plain_text_for_audio") or "").strip()
        if not plain_text and formatted_html:
            plain_text = _extract_plain_text_from_html(formatted_html)
        if not _has_visible_html_text(formatted_html) and not plain_text:
            logger.warning("Pre-generación reading omitida: contenido vacío.")
            return
        audio_raw_bytes: bytes | None = None
        audio_accent_label = ""
        if plain_text:
            try:
                buf = await _generate_tts_bytes_async(plain_text)
                audio_raw_bytes = buf.getvalue()
                audio_accent_label = str(getattr(buf, "accent_label", "") or "")
            except Exception as tts_err:
                logger.warning("Pre-síntesis TTS omitida en prewarm reading: %s", tts_err)
        _put_pregen(
            f"reading:{int(bool(listening_first))}",
            {
                "reading_data": reading_data,
                "audio_bytes": audio_raw_bytes,
                "accent_label": audio_accent_label,
                "narrow_topic": narrow_topic or "",
            },
        )
        logger.info("Pre-generación exitosa lista en caché para reading (listening_first=%s).", listening_first)
    except Exception as exc:
        logger.warning("Pre-generación silenciosa de reading omitida: %s", exc)


async def job_daily_reading(
    app: Application | None,
    chat_id: str | int | None = None,
    listening_first: bool = False,
    silent: bool = False,
    schedule_mode: str | None = None,
) -> None:
    """
    Escoge un tema aleatorio del banco de temas (integrados + /topic del usuario, sin mezclar
    temas ajenos con ingeniería), escoge vocabulario aprendido aleatoriamente, envía el artículo
    (o audio primero en modo Listening-First) y lanza 3 preguntas MCQ en inglés.
    """
    if not _should_run_scheduled_job(schedule_mode, chat_id, silent):
        return
    is_automated = chat_id is None
    cb_key = "retry_job:listening" if listening_first else "retry_job:reading"
    target_chat = chat_id or TELEGRAM_CHAT_ID
    try:
        cached_pkg = _pop_pregen(f"reading:{int(bool(listening_first))}") if (is_automated and not silent) else None
        pregen_audio_bytes: bytes | None = None
        pregen_accent_label = ""
        reading_data: dict[str, Any] | None = None
        if cached_pkg:
            cur_nr = srs.get_narrow_reading_state()
            cur_nr_topic = str(cur_nr.get("topic") or "").strip() if cur_nr else ""
            cached_nr_topic = str(cached_pkg.get("narrow_topic") or "").strip()
            if cur_nr_topic == cached_nr_topic:
                reading_data = cached_pkg.get("reading_data") or {}
                pregen_audio_bytes = cached_pkg.get("audio_bytes")
                pregen_accent_label = str(cached_pkg.get("accent_label") or "")
                if cur_nr_topic:
                    srs.consume_narrow_reading_topic()
                logger.info("Entregando reading (listening_first=%s) al instante desde caché pre-generada.", listening_first)
        if reading_data is None:
            learned_terms = list(srs.data.get("terms", {}).values())
            custom_queued_words = srs.get_custom_queue()
            grammar_bank = srs.get_grammar_bank()
            custom_topics_bank = srs.get_custom_topics()
            recent_topic = srs.get_last_reading_topic()
            recent_terms = srs.get_recent_reading_terms()
            recent_topics = srs.get_recent_reading_topics()
            narrow_forced_topic = srs.consume_narrow_reading_topic()

            reading_data = await _call_with_async_retry(
                tutor.generate_contextual_reading,
                learned_terms,
                narrow_forced_topic,
                custom_queued_words,
                grammar_bank,
                custom_topics_bank,
                recent_topic,
                recent_terms,
                recent_topics,
                srs.get_disabled_reading_topics(),
                silent=silent,
            )
        formatted_html = str(reading_data.get("formatted_html") or "").strip()
        plain_text = str(reading_data.get("plain_text_for_audio") or "").strip()
        if not plain_text and formatted_html:
            plain_text = _extract_plain_text_from_html(formatted_html)
        title = str(reading_data.get("title") or "Daily Reading").strip() or "Daily Reading"
        chosen_topic = str(reading_data.get("chosen_topic") or reading_data.get("topic") or title).strip()
        if not _has_visible_html_text(formatted_html):
            if plain_text:
                formatted_html = (
                    "📖 <b>DAILY CONTEXT READING</b>\n\n"
                    f"🌍 <b>TOPIC:</b> <code>{html.escape(chosen_topic)}</code>\n\n"
                    f"📌 <b>TITLE:</b> <b>{html.escape(title.upper())}</b>\n\n"
                    f"{html.escape(plain_text)}"
                )
            else:
                raise RuntimeError("AI returned an empty reading article.")
        selected_terms = reading_data.get("selected_terms", [])
        questions = _normalize_quiz_questions(reading_data.get("comprehension_questions", []))

        _clear_retry_counter(cb_key)
        srs.record_reading_history(chosen_topic, selected_terms)
        srs.record_desktop_reading(
            topic=chosen_topic,
            title=title,
            formatted_html=formatted_html,
            plain_text=plain_text,
            listening_first=listening_first,
            notify_pc=(not silent),
        )

        if not silent and app:
            if listening_first:
                article_id = srs.save_pending_reading_article(title, chosen_topic, formatted_html)
                intro_html = (
                    "🎧 <b>LISTENING-FIRST CHALLENGE</b>\n\n"
                    f"🌍 <b>TOPIC:</b> <code>{html.escape(chosen_topic)}</code>\n\n"
                    f"📌 <b>TITLE:</b> <b>{html.escape(title.upper())}</b>\n\n"
                    "<i>Listen to the neural voice recording FIRST without reading the text, then answer the comprehension questions below. Tap the button whenever you are ready to read the transcript!</i>"
                )
                show_markup = InlineKeyboardMarkup(
                    [[InlineKeyboardButton("📄 Show Full Article", callback_data=f"rshow:{article_id}")]]
                )
                await app.bot.send_message(
                    chat_id=target_chat,
                    text=_sanitize_telegram_html(intro_html),
                    parse_mode="HTML",
                    reply_markup=show_markup,
                    disable_notification=False,
                )
            else:
                await send_long_message(app.bot, target_chat, formatted_html)

            audio_sent = False
            if plain_text:
                try:
                    if pregen_audio_bytes:
                        audio_buf = io.BytesIO(pregen_audio_bytes)
                        audio_buf.name = "reading.mp3"
                        audio_buf.accent_label = pregen_accent_label
                    else:
                        audio_buf = await _generate_tts_bytes_async(plain_text)
                    accent_lbl = getattr(audio_buf, "accent_label", "")
                    accent_suffix = f" ({accent_lbl})" if accent_lbl else ""
                    safe_title = html.escape(title.upper())
                    await _send_voice_resilient(
                        app.bot,
                        target_chat,
                        audio_buf,
                        f"🔊 <b>FULL AUDIO READING{accent_suffix}:</b> {safe_title}",
                        disable_notification=True,
                    )
                    audio_sent = True
                except Exception as audio_exc:
                    logger.exception("Error enviando audio de lectura: %s", audio_exc)
                    warn_suffix = " Sending full article text instead:" if listening_first else ""
                    await app.bot.send_message(
                        chat_id=target_chat,
                        text=f"⚠️ Audio synthesis/upload failed ({str(audio_exc)[:220]}).{warn_suffix}",
                        disable_notification=True,
                    )
                    if listening_first and formatted_html:
                        await send_long_message(app.bot, target_chat, formatted_html, disable_notification=True)
            elif listening_first and formatted_html:
                await send_long_message(app.bot, target_chat, formatted_html, disable_notification=True)

            if listening_first and not plain_text and not audio_sent:
                logger.warning("Listening-First sin plain_text disponible para audio.")

        if questions:
            quiz = srs.set_reading_quiz(chosen_topic, title, questions)
            if not silent and app:
                nr_state = srs.get_narrow_reading_state()
                nr_btn = (
                    InlineKeyboardButton(
                        f"🛑 Stop Narrow Series ({nr_state['remaining']} left)",
                        callback_data="rseries:off",
                    )
                    if nr_state
                    else InlineKeyboardButton(
                        "📚 Deep-Dive This Topic Next (2x Narrow Reading)",
                        callback_data="rseries:on",
                    )
                )
                start_markup = InlineKeyboardMarkup(
                    [
                        [
                            InlineKeyboardButton(
                                f"🧩 Start Comprehension Quiz ({len(questions)} questions)",
                                callback_data=f"rstart:{quiz['quiz_id']}",
                            )
                        ],
                        [nr_btn],
                    ]
                )
                ready_hint = (
                    "<i>When you finish listening, tap below to start the comprehension quiz one question at a time:</i>"
                    if listening_first
                    else "<i>When you finish reading/listening, tap below to start the comprehension quiz one question at a time:</i>"
                )
                await app.bot.send_message(
                    chat_id=target_chat,
                    text=ready_hint,
                    parse_mode="HTML",
                    reply_markup=start_markup,
                    disable_notification=True,
                )
    except Exception as exc:
        logger.exception("Error en job_daily_reading: %s", exc)
        if silent or not app:
            raise
        await _notify_job_failure_with_retry(
            app,
            target_chat,
            "Listening-First Reading" if listening_first else "Context Reading",
            job_daily_reading,
            exc,
            schedule_mode=schedule_mode,
            callback_data=cb_key,
            extra_args=[app, None, listening_first],
            extra_kwargs={"schedule_mode": schedule_mode},
            is_automated=is_automated,
        )


async def job_fluency_sprint(
    app: Application | None,
    chat_id: str | int | None = None,
    silent: bool = False,
    schedule_mode: str | None = None,
) -> None:
    """
    Lunes, Miércoles y Viernes 11:15 AM (solo días hábiles) o con /fluent:
    Entrenamiento de fluidez pura (Nation's 4th Strand) usando 3 términos conocidos.
    """
    if not _should_run_scheduled_job(schedule_mode, chat_id, silent):
        return
    target_chat = chat_id or TELEGRAM_CHAT_ID
    if await _guard_active_session_for_auto_job(
        app,
        target_chat,
        is_automated=(chat_id is None),
        silent=silent,
        job_kind="fluency",
        session_label="Fluency Sprint (4-3-2)",
    ):
        return
    try:
        fluency_terms = srs.get_fluency_terms(limit=3)
        if not fluency_terms:
            await job_morning_new_terms(app, target_chat, force_new=True, silent=silent)
            return
        message, term_names = await _call_with_async_retry(
            tutor.generate_fluency_challenge,
            fluency_terms,
            recent_grammars=srs.get_recent_grammars(),
            silent=silent,
        )
        picked_g = getattr(tutor, "_last_picked_grammar", "")
        if picked_g:
            srs.record_used_grammar(picked_g, save_now=False)
        srs.set_active_challenge(
            session_type="fluency_sprint",
            target_terms=term_names,
            challenge_text=message,
            is_intraday=True,
            step=1,
            total_steps=2,
            extra={"used_grammars": [picked_g]} if picked_g else None,
        )
        _clear_retry_counter("retry_job:fluency")
        await send_session_with_clean_notification(
            app.bot if app else None,
            target_chat,
            message,
            term_names,
            silent=silent,
            session_type="fluency_sprint",
        )
    except Exception as exc:
        logger.exception("Error en job_fluency_sprint: %s", exc)
        if silent or not app:
            raise
        await _notify_job_failure_with_retry(
            app,
            target_chat,
            "Fluency Sprint",
            job_fluency_sprint,
            exc,
            schedule_mode=schedule_mode,
            callback_data="retry_job:fluency",
            extra_args=[app, None],
            extra_kwargs={"schedule_mode": schedule_mode},
            is_automated=(chat_id is None),
        )


async def job_shadowing_drill(
    app: Application | None,
    chat_id: str | int | None = None,
    silent: bool = False,
    schedule_mode: str | None = None,
) -> None:
    """
    Jueves 11:15 AM (días hábiles) y Sábados 10:15 AM o con /shadow:
    Ejercicio de fonética contrastiva ES->EN y connected speech con audio neuronal.
    """
    if not _should_run_scheduled_job(schedule_mode, chat_id, silent):
        return
    target_chat = chat_id or TELEGRAM_CHAT_ID
    if await _guard_active_session_for_auto_job(
        app,
        target_chat,
        is_automated=(chat_id is None),
        silent=silent,
        job_kind="shadowing",
        session_label="Shadowing & Tongue Twisters",
    ):
        return
    try:
        terms = srs.get_due_or_interleaved_terms(count=2)
        drill = await _call_with_async_retry(tutor.generate_shadowing_exercise, terms, silent=silent)
        step1_html = (drill.get("step1_html") or drill.get("formatted_html") or "").strip()
        step1_audio = (drill.get("step1_audio_text") or drill.get("plain_text_for_audio") or "").strip()
        term_names = drill.get("target_terms", [])

        step_specs = [
            (
                2,
                (drill.get("step2_html") or "").strip(),
                (drill.get("step2_audio_text") or "").strip(),
                "-8%",
                "🎧 <b>SHADOWING MODEL AUDIO — STEP 2/4 (natural rhythm)</b>",
            ),
            (
                3,
                (drill.get("step3_html") or drill.get("tongue_twister_html") or "").strip(),
                (drill.get("step3_audio_text") or drill.get("tongue_twister_audio_text") or "").strip(),
                "-12%",
                "👅 <b>TONGUE TWISTER AUDIO #1 — STEP 3/4 (clear articulation)</b>",
            ),
            (
                4,
                (drill.get("step4_html") or "").strip(),
                (drill.get("step4_audio_text") or "").strip(),
                "-12%",
                "👅 <b>TONGUE TWISTER AUDIO #2 — STEP 4/4 (clear articulation)</b>",
            ),
        ]

        deferred_cards: dict[str, str] = {}
        deferred_refs: dict[str, str] = {}
        deferred_audios: dict[str, dict[str, str]] = {}
        step_counter = 1
        for _, s_html, s_audio, s_rate, s_cap in step_specs:
            if not s_html and not s_audio:
                continue
            step_counter += 1
            s_key = str(step_counter)
            if not s_html:
                s_html = (
                    f"👅 <b>TONGUE TWISTER DRILL — STEP {step_counter} OF 4</b>\n"
                    "<code>───────────────</code>\n\n"
                    f"<blockquote>{html.escape(s_audio)}</blockquote>\n\n"
                    "<i>Listen to the audio below, then record 1 voice note repeating it clearly!</i>"
                )
            deferred_cards[s_key] = s_html
            if s_audio:
                deferred_refs[s_key] = s_audio
                deferred_audios[s_key] = {
                    "text": s_audio,
                    "rate": s_rate,
                    "caption": s_cap,
                }

        extra_shadow: dict[str, Any] = {}
        if deferred_cards:
            extra_shadow["deferred_cards"] = deferred_cards
        if deferred_refs:
            extra_shadow["deferred_references"] = deferred_refs
        if deferred_audios:
            extra_shadow["deferred_audios"] = deferred_audios

        srs.set_active_challenge(
            session_type="shadowing_drill",
            target_terms=term_names,
            challenge_text=step1_html,
            is_intraday=True,
            step=1,
            total_steps=step_counter,
            reference_text=step1_audio,
            extra=extra_shadow or None,
        )
        _clear_retry_counter("retry_job:shadowing")
        await send_session_with_clean_notification(
            app.bot if app else None,
            target_chat,
            step1_html,
            term_names,
            silent=silent,
            session_type="shadowing_drill",
        )
        if not silent and app and step1_audio:
            audio_buf = await _generate_tts_bytes_async(step1_audio, rate="-8%")
            accent_lbl = getattr(audio_buf, "accent_label", "")
            accent_tag = f"  <code>[{accent_lbl}]</code>" if accent_lbl else ""
            await _send_voice_resilient(
                app.bot,
                target_chat,
                audio_buf,
                f"🎧 <b>SHADOWING MODEL AUDIO — STEP 1/{step_counter} (natural rhythm)</b>{accent_tag}",
                disable_notification=True,
            )
    except Exception as exc:
        logger.exception("Error en job_shadowing_drill: %s", exc)
        if silent or not app:
            raise
        await _notify_job_failure_with_retry(
            app,
            target_chat,
            "Shadowing Drill",
            job_shadowing_drill,
            exc,
            schedule_mode=schedule_mode,
            callback_data="retry_job:shadowing",
            extra_args=[app, None],
            extra_kwargs={"schedule_mode": schedule_mode},
            is_automated=(chat_id is None),
        )


async def job_micro_debate(
    app: Application | None,
    chat_id: str | int | None = None,
    silent: bool = False,
    schedule_mode: str | None = None,
) -> None:
    """Martes 11:15 AM o /debate: Micro-Debate 'Hot Take' en 2 turnos con interacción negociada."""
    if not _should_run_scheduled_job(schedule_mode, chat_id, silent):
        return
    target_chat = chat_id or TELEGRAM_CHAT_ID
    if await _guard_active_session_for_auto_job(
        app,
        target_chat,
        is_automated=(chat_id is None),
        silent=silent,
        job_kind="debate",
        session_label="Hot Take Micro-Debate",
    ):
        return
    try:
        boss_recs = srs.get_boss_terms(limit=2)
        due_recs = srs.get_due_or_interleaved_terms(count=2)
        picked: list[dict[str, Any]] = []
        seen_t: set[str] = set()
        for rec in boss_recs[:1] + due_recs + boss_recs[1:]:
            k = str(rec.get("term", "")).lower()
            if k and k not in seen_t:
                seen_t.add(k)
                picked.append(rec)
            if len(picked) >= 2:
                break
        if not picked:
            await job_morning_new_terms(app, target_chat, force_new=True, silent=silent)
            return

        boss_names = [b["term"] for b in boss_recs]
        debate = await _call_with_async_retry(
            tutor.generate_micro_debate,
            picked,
            boss_terms=boss_names,
            silent=silent,
        )
        formatted_html = str(debate.get("formatted_html") or "").strip()
        hot_audio = str(debate.get("hot_take_audio_text") or "").strip()
        term_names = list(debate.get("target_terms") or [t["term"] for t in picked])

        srs.set_active_challenge(
            session_type="micro_debate",
            target_terms=term_names,
            challenge_text=formatted_html,
            is_intraday=False,
            step=1,
            total_steps=2,
            reference_text=hot_audio,
            extra={"hot_take_topic": debate.get("hot_take_topic", "")},
        )
        _clear_retry_counter("retry_job:debate")
        await send_session_with_clean_notification(
            app.bot if app else None,
            target_chat,
            formatted_html,
            term_names,
            silent=silent,
            session_type="micro_debate",
        )
        if not silent and app and hot_audio:
            audio_buf = await _generate_tts_bytes_async(hot_audio, rate="+2%")
            accent_lbl = getattr(audio_buf, "accent_label", "")
            accent_tag = f"  <code>[{accent_lbl}]</code>" if accent_lbl else ""
            await _send_voice_resilient(
                app.bot,
                target_chat,
                audio_buf,
                f"🔥 <b>HOT TAKE AUDIO — TURN 1/2</b>{accent_tag}",
                disable_notification=True,
            )
    except Exception as exc:
        logger.exception("Error en job_micro_debate: %s", exc)
        if silent or not app:
            raise
        await _notify_job_failure_with_retry(
            app,
            target_chat,
            "Hot Take Micro-Debate",
            job_micro_debate,
            exc,
            schedule_mode=schedule_mode,
            callback_data="retry_job:debate",
            extra_args=[app, None],
            extra_kwargs={"schedule_mode": schedule_mode},
            is_automated=(chat_id is None),
        )


async def job_bug_hunt(
    app: Application | None,
    chat_id: str | int | None = None,
    silent: bool = False,
    schedule_mode: str | None = None,
) -> None:
    """Miércoles 07:40 PM o /bugs: Juego de detective con tus propios errores reales ES->EN."""
    if not _should_run_scheduled_job(schedule_mode, chat_id, silent):
        return
    target_chat = chat_id or TELEGRAM_CHAT_ID
    if await _guard_active_session_for_auto_job(
        app,
        target_chat,
        is_automated=(chat_id is None),
        silent=silent,
        job_kind="bugs",
        session_label="Hunt Your Own Bug",
    ):
        return
    try:
        recent_mistakes = srs.get_recent_user_mistakes(limit=6)
        top_errors = srs.get_top_error_patterns(limit=3)
        hunt = await _call_with_async_retry(
            tutor.generate_bug_hunt_drill,
            recent_mistakes,
            top_errors,
            silent=silent,
        )
        formatted_html = str(hunt.get("formatted_html") or "").strip()
        answer_key = str(hunt.get("answer_key") or "").strip()

        srs.set_active_challenge(
            session_type="bug_hunt",
            target_terms=[],
            challenge_text=formatted_html,
            is_intraday=True,
            step=1,
            total_steps=1,
            reference_text=answer_key,
        )
        _clear_retry_counter("retry_job:bugs")
        await send_session_with_clean_notification(
            app.bot if app else None,
            target_chat,
            formatted_html,
            [],
            silent=silent,
            session_type="bug_hunt",
        )
    except Exception as exc:
        logger.exception("Error en job_bug_hunt: %s", exc)
        if silent or not app:
            raise
        await _notify_job_failure_with_retry(
            app,
            target_chat,
            "Hunt Your Own Bug",
            job_bug_hunt,
            exc,
            schedule_mode=schedule_mode,
            callback_data="retry_job:bugs",
            extra_args=[app, None],
            extra_kwargs={"schedule_mode": schedule_mode},
            is_automated=(chat_id is None),
        )


async def job_connected_speech_drill(
    app: Application | None,
    chat_id: str | int | None = None,
    silent: bool = False,
    schedule_mode: str | None = None,
) -> None:
    """
    Todos los días de semana a las 03:40 PM, fines de semana/festivos a las 05:00 PM o con /link:
    Connected Speech Lab (linking, weak forms, flapping, elision, assimilation) a ritmo natural.
    """
    if not _should_run_scheduled_job(schedule_mode, chat_id, silent):
        return
    target_chat = chat_id or TELEGRAM_CHAT_ID
    if await _guard_active_session_for_auto_job(
        app,
        target_chat,
        is_automated=(chat_id is None),
        silent=silent,
        job_kind="connected_speech",
        session_label="Connected Speech Lab",
    ):
        return
    try:
        focus_rule = srs.pick_next_connected_speech_focus()
        terms = srs.get_due_or_interleaved_terms(count=2)
        drill = await _call_with_async_retry(tutor.generate_connected_speech_drill, terms, focus_rule, silent=silent)
        formatted_html = drill.get("formatted_html", "")
        plain_text = drill.get("plain_text_for_audio", "")
        term_names = drill.get("target_terms", [])
        sentences = drill.get("sentences", [])

        srs.set_active_challenge(
            session_type="connected_speech",
            target_terms=term_names,
            challenge_text=formatted_html,
            is_intraday=True,
            step=1,
            total_steps=1,
            reference_text=plain_text,
            extra={"focus_rule": focus_rule, "sentences": sentences},
        )
        _clear_retry_counter("retry_job:connected_speech")
        await send_session_with_clean_notification(
            app.bot if app else None,
            target_chat,
            formatted_html,
            term_names,
            silent=silent,
            session_type="connected_speech",
        )
        if not silent and app and plain_text:
            audio_buf = await _generate_tts_bytes_async(plain_text, rate="+3%")
            await _send_voice_resilient(
                app.bot,
                target_chat,
                audio_buf,
                "🔗 <b>CONNECTED SPEECH AUDIO (Natural Speed — listen first before tapping spoiler)</b>",
                disable_notification=True,
            )
    except Exception as exc:
        logger.exception("Error en job_connected_speech_drill: %s", exc)
        if silent or not app:
            raise
        await _notify_job_failure_with_retry(
            app,
            target_chat,
            "Connected Speech Lab",
            job_connected_speech_drill,
            exc,
            schedule_mode=schedule_mode,
            callback_data="retry_job:connected_speech",
            extra_args=[app, None],
            extra_kwargs={"schedule_mode": schedule_mode},
            is_automated=(chat_id is None),
        )


async def job_weekly_writing(
    app: Application | None,
    chat_id: str | int | None = None,
    silent: bool = False,
) -> None:
    """
    Una vez por semana (Domingos 07:00 PM) o con /write:
    Reto corto de escritura exigente gramaticalmente integrando vocabulario aprendido.
    """
    target_chat = chat_id or TELEGRAM_CHAT_ID
    if await _guard_active_session_for_auto_job(
        app,
        target_chat,
        is_automated=(chat_id is None),
        silent=silent,
        job_kind="writing",
        session_label="Weekly Writing",
    ):
        return
    try:
        learned_terms = list(srs.data.get("terms", {}).values())
        custom_queued_words = srs.get_custom_queue()
        message, term_names = await _call_with_async_retry(
            tutor.generate_weekly_writing_challenge,
            learned_terms,
            custom_queued_words,
            srs.get_top_error_patterns(3),
            silent=silent,
        )
        srs.set_active_challenge(
            session_type="weekly_writing",
            target_terms=term_names,
            challenge_text=message,
            is_intraday=False,
            step=1,
            total_steps=1,
        )
        _clear_retry_counter("retry_job:writing")
        await send_session_with_clean_notification(
            app.bot if app else None,
            target_chat,
            message,
            term_names,
            silent=silent,
            session_type="weekly_writing",
        )
    except Exception as exc:
        logger.exception("Error en job_weekly_writing: %s", exc)
        if silent or not app:
            raise
        await _notify_job_failure_with_retry(
            app,
            target_chat,
            "Weekly Writing",
            job_weekly_writing,
            exc,
            callback_data="retry_job:writing",
            is_automated=(chat_id is None),
        )


# -----------------------------------------------------------------------------
# Check-in Semanal de Términos Difíciles (Viernes 07:40 PM / /hard — Multi-Select)
# -----------------------------------------------------------------------------
_HARD_CHECKIN_PAGE_SIZE = 10


def _get_hard_checkin_active_keys(sess: dict[str, Any]) -> list[str]:
    scope = str(sess.get("scope", "week"))
    keys = sess.get("week_keys") if scope == "week" else sess.get("all_keys")
    if not keys:
        keys = sess.get("all_keys") or []
    return list(keys)


def _format_hard_checkin_view(sess: dict[str, Any]) -> str:
    """Construye la tarjeta HTML interactiva para seleccionar términos difíciles sin escribir."""
    scope = str(sess.get("scope", "week"))
    active_keys = _get_hard_checkin_active_keys(sess)
    selected = list(sess.get("selected") or [])
    terms_map = srs.data.get("terms", {})
    total_items = len(active_keys)
    total_pages = max(1, (total_items + _HARD_CHECKIN_PAGE_SIZE - 1) // _HARD_CHECKIN_PAGE_SIZE)
    page = max(0, min(total_pages - 1, int(sess.get("page", 0) or 0)))

    scope_label = (
        f"📅 This Week's Studied Terms ({total_items})"
        if scope == "week"
        else f"📚 Full Vocabulary Bank ({total_items})"
    )
    page_chip = f"  •  <code>Page {page + 1}/{total_pages}</code>" if total_pages > 1 else ""

    selected_names: list[str] = []
    for sk in selected:
        rec = terms_map.get(sk)
        if isinstance(rec, dict) and rec.get("term"):
            selected_names.append(str(rec["term"]).upper())
    selected_block = (
        f"🎯 <b>MARKED AS DIFFICULT ({len(selected_names)}):</b> "
        + " • ".join(f"<code>{html.escape(n)}</code>" for n in selected_names[:12])
        + (f" <i>(+{len(selected_names) - 12} more)</i>" if len(selected_names) > 12 else "")
        if selected_names
        else "🎯 <b>MARKED AS DIFFICULT (0):</b> <i>Tap any terms below that felt hard to recall.</i>"
    )

    return "\n\n".join(
        [
            f"🧠 <b>WEEKLY HARD TERMS CHECK-IN</b>\n<code>───────────────</code>",
            f"<b>VIEW:</b> <code>{html.escape(scope_label)}</code>{page_chip}",
            "<i>Tap every term you had trouble remembering (zero typing needed). Selected terms will automatically jump to top priority for your upcoming reviews, quizzes, and flashcards!</i>",
            selected_block,
        ]
    )


def _get_hard_checkin_keyboard(sess: dict[str, Any]) -> InlineKeyboardMarkup:
    sid = str(sess.get("session_id", ""))
    scope = str(sess.get("scope", "week"))
    active_keys = _get_hard_checkin_active_keys(sess)
    selected_set = set(sess.get("selected") or [])
    terms_map = srs.data.get("terms", {})

    total_items = len(active_keys)
    total_pages = max(1, (total_items + _HARD_CHECKIN_PAGE_SIZE - 1) // _HARD_CHECKIN_PAGE_SIZE)
    page = max(0, min(total_pages - 1, int(sess.get("page", 0) or 0)))
    start = page * _HARD_CHECKIN_PAGE_SIZE
    end = min(total_items, start + _HARD_CHECKIN_PAGE_SIZE)

    rows: list[list[InlineKeyboardButton]] = []
    current_row: list[InlineKeyboardButton] = []
    for idx in range(start, end):
        tk = active_keys[idx]
        rec = terms_map.get(tk) or {}
        display_term = str(rec.get("term", tk)).strip()
        prefix = "✅ " if tk in selected_set else "⬜ "
        btn_text = f"{prefix}{display_term}"[:30]
        current_row.append(InlineKeyboardButton(btn_text, callback_data=f"hard:t:{sid}:{idx}"))
        if len(current_row) == 2:
            rows.append(current_row)
            current_row = []
    if current_row:
        rows.append(current_row)

    if total_pages > 1:
        nav_row: list[InlineKeyboardButton] = []
        if page > 0:
            nav_row.append(InlineKeyboardButton("⬅️ Prev", callback_data=f"hard:p:{sid}:{page - 1}"))
        nav_row.append(InlineKeyboardButton(f"📄 {page + 1}/{total_pages}", callback_data=f"hard:noop:{sid}"))
        if page < total_pages - 1:
            nav_row.append(InlineKeyboardButton("Next ➡️", callback_data=f"hard:p:{sid}:{page + 1}"))
        rows.append(nav_row)

    week_len = len(sess.get("week_keys") or [])
    all_len = len(sess.get("all_keys") or [])
    if week_len > 0 and all_len > week_len:
        if scope == "week":
            rows.append([InlineKeyboardButton(f"📚 Show Full Bank ({all_len})", callback_data=f"hard:s:{sid}:all")])
        else:
            rows.append([InlineKeyboardButton(f"📅 This Week Only ({week_len})", callback_data=f"hard:s:{sid}:week")])

    sel_cnt = len(selected_set)
    confirm_label = f"✅ Confirm & Study Again ({sel_cnt})" if sel_cnt > 0 else "✅ Confirm (0)"
    rows.append(
        [
            InlineKeyboardButton(confirm_label, callback_data=f"hard:ok:{sid}"),
            InlineKeyboardButton("👍 All Clear!", callback_data=f"hard:none:{sid}"),
        ]
    )
    return InlineKeyboardMarkup(rows)


async def job_friday_hard_terms_checkin(
    app: Application | None,
    chat_id: str | int | None = None,
    silent: bool = False,
    schedule_mode: str | None = None,
) -> None:
    """Viernes 07:40 PM (hábiles, o /hard): Check-in multi-selección de términos difíciles para re-estudiarlos con prioridad."""
    if not _should_run_scheduled_job(schedule_mode, chat_id, silent):
        return
    target_chat = chat_id or TELEGRAM_CHAT_ID
    try:
        await asyncio.to_thread(srs.load)
        sess = srs.start_hard_checkin_session(scope="week", sync_cloud=False)
        if not sess:
            if not silent and app and chat_id is not None:
                await app.bot.send_message(
                    chat_id=target_chat,
                    text="Your vocabulary bank is still empty. Use /new to learn your first terms!",
                )
            return
        _clear_retry_counter("retry_job:hard")
        srs.record_desktop_event(
            kind="hard_checkin",
            title="🧠 Weekly Hard Terms Check-in",
            body="Tap any terms you struggled to remember this week to boost them to top priority.",
            notify_pc=(not silent),
            save_now=True,
        )
        if not silent and app:
            msg_html = _format_hard_checkin_view(sess)
            markup = _get_hard_checkin_keyboard(sess)
            await app.bot.send_message(
                chat_id=target_chat,
                text=_sanitize_telegram_html(msg_html),
                parse_mode="HTML",
                reply_markup=markup,
                disable_notification=False,
            )
    except Exception as exc:
        logger.exception("Error en job_friday_hard_terms_checkin: %s", exc)
        if silent or not app:
            raise
        await _notify_job_failure_with_retry(
            app,
            target_chat,
            "Weekly Hard Terms Check-in",
            job_friday_hard_terms_checkin,
            exc,
            schedule_mode=schedule_mode,
            callback_data="retry_job:hard",
            extra_args=[app, None],
            extra_kwargs={"schedule_mode": schedule_mode},
            is_automated=(chat_id is None),
        )


# -----------------------------------------------------------------------------
# Comandos Manuales y Botones Interactivos
# -----------------------------------------------------------------------------
def _clear_awaiting_input_flags(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Limpia todos los estados conversacionales de entrada esperada al ejecutar otro comando."""
    for flag in (
        "awaiting_custom_word",
        "awaiting_custom_topic",
        "awaiting_grammar_topic",
        "awaiting_lookup_word",
    ):
        context.user_data[flag] = False


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    now_bogota = datetime.now(BOGOTA_TZ).strftime("%Y-%m-%d %H:%M %Z")
    holiday_name = get_colombian_holiday_name()
    day_mode = f"HOLIDAY ({holiday_name})" if holiday_name else ("WEEKEND MODE" if is_consolidation_day() else "WEEKDAY MODE")
    stats = srs.get_stats_summary()
    queue_count = len(stats.get("custom_queue", []))
    mastery_bar = _progress_bar_text(stats["mastered"] + stats["reviewing"], max(1, stats["total"]), width=10)
    welcome = (
        "📘 <b>ENGLISH C1 SRS COACH</b>\n"
        "<code>───────────────</code>\n\n"
        f"🕒 <code>{now_bogota}</code>  •  <code>{day_mode}</code>\n\n"
        f"🔥 <b>STREAK:</b> <code>{stats['streak_current']}d</code> (Best: <code>{stats['streak_best']}d</code>)  •  "
        f"⚡ <b>DUE TODAY:</b> <code>{stats['due_today']}</code>\n\n"
        f"📚 <b>MEMORY BANK:</b> <code>{stats['total']} terms</code>  <code>[{mastery_bar}]</code>\n"
        f"🟢 Mastered: <code>{stats['mastered']}</code>  •  🔵 Reviewing: <code>{stats['reviewing']}</code>  •  "
        f"🟡 Learning: <code>{stats['learning']}</code>  •  📥 Queue: <code>{queue_count}</code>\n\n"
        "🎯 <b>QUICK LAUNCH:</b>\n"
        "• /new — 15-min session with 3 new C1 terms\n"
        "• /street — Real-life native English (hype, banter, dating, street smarts &amp; real slang)\n"
        "• /flash — Lightning 5-card FSRS sprint (60s)\n"
        "• /review — 4-step spaced review session\n"
        "• /check — 4-step intraday recall on today's terms\n"
        "• /mix — 10-question adaptive mix quiz (A–D)\n"
        "• /hard — Multi-select hard terms to study again with priority\n"
        "• /lookup — Instant dictionary lookup + audio\n\n"
        "<blockquote expandable><b>🧭 FULL COMMAND DIRECTORY (tap to expand):</b>\n\n"
        "• /weak — 5-question Rescue Drill for leeches &amp; ES➔EN traps\n"
        "• /chart — Visual dark-mode progress dashboard (4 panels)\n"
        "• /read — Contextual article + neural audio + 3 MCQs\n"
        "• /listen — Listening-First challenge (audio + quiz before text)\n"
        "• /fluent — 2-step 4-3-2 Fluency Sprint voice drill\n"
        "• /debate — 2-turn Hot Take Micro-Debate (voice or text)\n"
        "• /bugs — Hunt Your Own Bug (fix your real ES➔EN traps)\n"
        "• /shadow — 4-step ES ➔ EN Shadowing &amp; Tongue Twisters\n"
        "• /link — Connected speech linking &amp; reductions lab\n"
        "• /quiz — 10-question contextual recall quiz (A–D)\n"
        "• /rewrite — Sentence upgrade &amp; anti-calque practice (3 steps)\n"
        "• /production — Active recall free production (3 steps)\n"
        "• /write — Weekly rigorous writing challenge\n"
        "• /grammar — Master any grammar structure &amp; save for readings\n"
        "• /topic — Add/view/remove topics in your random reading bank\n"
        "• /add — Queue your own words to study progressively\n"
        "• /words — Browse all learned words (tap to reveal Spanish)\n"
        "• /stats — Intuitive performance summary, strengths &amp; hard terms\n"
        "• /schedule — View all automated daily &amp; holiday schedules</blockquote>"
    )
    markup = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("⚡ Flash 5x", callback_data="flash_quick"),
                InlineKeyboardButton("📊 Progress Chart", callback_data="chart_refresh"),
            ],
            [
                InlineKeyboardButton("🧠 Flag Hard Terms", callback_data="hard_open"),
            ],
        ]
    )
    await send_long_message(context.bot, update.effective_chat.id, welcome, reply_markup=markup)


def _extract_c1_upgrade_text(feedback_html: str) -> str:
    """Extrae el texto limpio de la cita C1 Upgrade (último <blockquote>) para sintetizarlo en voz neuronal."""
    if not feedback_html:
        return ""
    upper_html = feedback_html.upper()
    if "UPGRADE" not in upper_html and "SUGGESTION" not in upper_html:
        return ""
    blocks = re.findall(r"<blockquote>(.*?)</blockquote>", feedback_html, flags=re.DOTALL | re.IGNORECASE)
    if not blocks:
        return ""
    raw_last = html.unescape(re.sub(r"<[^>]+>", "", blocks[-1]))
    clean = " ".join(raw_last.split()).strip().strip('"“”\'')
    return clean if len(clean) >= 12 else ""


def _split_primary_other_context(rec: dict[str, Any]) -> tuple[str, str]:
    p_ctx = str(rec.get("primary_context", "") or "").strip()
    o_ctx = str(rec.get("other_context", "") or "").strip()
    if p_ctx or o_ctx:
        return p_ctx, o_ctx
    raw_ctx = str(rec.get("context", "") or "").strip()
    if "|" in raw_ctx:
        left, right = raw_ctx.split("|", 1)
        left = re.sub(r"^primary\s*:\s*", "", left.strip(), flags=re.IGNORECASE)
        right = re.sub(r"^other\s*:\s*", "", right.strip(), flags=re.IGNORECASE)
        return left, right
    return raw_ctx, ""


def _format_lookup_card_html(rec: dict[str, Any]) -> str:
    """Formatea instantáneamente (0 cuota IA) la tarjeta editorial completa de un término del banco."""
    term_upper = html.escape(str(rec.get("term", "")).strip().upper())
    t_type = html.escape(str(rec.get("type", "expression")).strip().upper())
    ipa = html.escape(str(rec.get("pronunciation", "")).strip().strip("/"))
    stress = html.escape(str(rec.get("syllable_guide", "")).strip().strip("()"))
    meaning = html.escape(srs._clean_widget_text(rec.get("meaning", "")) or "—")
    definition = html.escape(srs._clean_widget_text(rec.get("definition", "")))
    p_ctx, o_ctx = _split_primary_other_context(rec)
    synonyms = html.escape(srs._clean_widget_text(rec.get("synonyms", "")))
    collocations = html.escape(srs._clean_widget_text(rec.get("collocations", "")))
    usage = html.escape(srs._clean_widget_text(rec.get("usage", "")))
    examples = rec.get("examples") if isinstance(rec.get("examples"), list) else []
    status = html.escape(str(rec.get("status", "learning")).upper())
    iv = int(rec.get("interval_days", 1) or 1)
    leech_chip = (
        " • <code>🎯 HARD PRIORITY</code>"
        if rec.get("user_flagged_hard")
        else (" • <code>⚠️ LEECH</code>" if rec.get("is_leech") else "")
    )
    nrd_pretty = html.escape(srs.format_review_date_en(rec.get("next_review_date"), include_relative=True))
    intro_pretty = html.escape(srs.format_review_date_en(rec.get("date_introduced")))

    parts = [
        f"🔎 <b><u>{term_upper}</u></b>  •  <code>[{t_type}]</code> • <code>⚡ FSRS: {iv}d</code>{leech_chip}\n<code>───────────────</code>"
    ]
    if ipa:
        stress_part = f"  <i>({stress})</i>" if stress else ""
        parts.append(f"🔊 <b>PRONUNCIATION:</b> <code>/{ipa}/</code>{stress_part}")
    parts.append(f"🇪🇸 <b>SPANISH MEANING:</b> <tg-spoiler><b>{meaning}</b></tg-spoiler>")
    if definition:
        parts.append(f"📖 <b>DEFINITION:</b> {definition}")
    if p_ctx:
        parts.append(f"🎯 <b>PRIMARY CONTEXT:</b> {html.escape(p_ctx)}")
    if o_ctx:
        parts.append(f"🔄 <b>OTHER CONTEXT:</b> {html.escape(o_ctx)}")
    reg_line = tutor._format_regional_usage_line(rec.get("regional_usage"))
    if reg_line:
        parts.append(reg_line)
    social_line = tutor._format_social_register_line(rec.get("social_register"))
    if social_line:
        parts.append(social_line)
    parts.append(f"📅 <b>NEXT REVIEW:</b> <code>{nrd_pretty}</code>")
    if synonyms:
        parts.append(f"🔗 <b>SYNONYMS:</b> {tutor._format_chip_list(synonyms)}")
    if usage:
        parts.append(f"⚙️ <b>USAGE:</b> {usage}")
    if collocations:
        parts.append(f"🧩 <b>COLLOCATIONS:</b> {tutor._format_chip_list(collocations)}")
    if examples:
        parts.append("💬 <b>EXAMPLES:</b>")
        for ex in examples[:3]:
            if isinstance(ex, dict) and ex.get("sentence"):
                e_form = html.escape(str(ex.get("form", "Example")).strip())
                e_sent = str(ex.get("sentence", "")).strip()
                parts.append(f'<blockquote><b>{e_form}:</b> "{e_sent}"</blockquote>')

    rev_c = int(rec.get("reviews_count", 0) or 0)
    ok_c = int(rec.get("success_count", 0) or 0)
    stab = round(float(rec.get("stability", iv) or iv), 1)
    diff = round(float(rec.get("difficulty", 5.0) or 5.0), 1)
    parts.append(
        "<blockquote expandable><b>📈 FSRS MEMORY TELEMETRY (tap to expand):</b>\n\n"
        f"• <b>Stage:</b> <code>{status}</code>  •  <b>Interval:</b> <code>{iv}d</code>\n"
        f"• <b>Next Review:</b> <code>{nrd_pretty}</code>\n"
        f"• <b>Recall Accuracy:</b> <code>{ok_c}/{rev_c}</code>  •  <b>Stability:</b> <code>{stab}d</code>  •  <b>Difficulty:</b> <code>{diff}/10</code>\n"
        f"• <b>Introduced:</b> <code>{intro_pretty}</code></blockquote>"
    )
    return "\n\n".join(parts)


def _format_flashcard_html(sess: dict[str, Any], idx: int) -> str:
    cards = sess.get("cards", [])
    card = cards[idx]
    total = len(cards)
    bar = _progress_bar_text(idx + 1, total)
    dots = _step_dots_text(idx + 1, total)
    term_upper = html.escape(str(card.get("term", "")).strip().upper())
    t_type = html.escape(str(card.get("type", "expression")).strip().upper())
    iv = int(card.get("interval_days", 1) or 1)
    ipa = html.escape(str(card.get("pronunciation", "")).strip().strip("/"))
    meaning = html.escape(str(card.get("meaning", "")).strip() or "—")
    definition = html.escape(str(card.get("definition", "")).strip())
    p_ctx, o_ctx = _split_primary_other_context(card)
    collocations = html.escape(str(card.get("collocations", "")).strip())
    leech_badge = (
        " • <code>🎯 HARD</code>"
        if card.get("user_flagged_hard")
        else (" • <code>⚠️ LEECH</code>" if card.get("is_leech") else "")
    )
    sched_str = srs.format_review_date_en(card.get("next_review_date"), include_relative=True) if card.get("next_review_date") else ""

    parts = [
        f"⚡ <b>FLASH REVIEW — CARD {idx + 1} OF {total}</b>  <code>[{dots}]</code>  <code>[{bar}]</code>\n<code>───────────────</code>",
        f"📌 <b><u>{term_upper}</u></b>  •  <code>[{t_type}]</code> • <code>⚡ FSRS: {iv}d</code>{leech_badge}",
    ]
    if ipa:
        parts.append(f"🔊 <b>PRONUNCIATION:</b> <code>/{ipa}/</code>")
    parts.append(f"🇪🇸 <b>SPANISH MEANING:</b> <tg-spoiler><b>{meaning}</b></tg-spoiler>")
    if definition:
        parts.append(f"📖 <b>DEFINITION:</b> {definition}")
    if p_ctx:
        parts.append(f"🎯 <b>PRIMARY CONTEXT:</b> {html.escape(p_ctx)}")
    if o_ctx:
        parts.append(f"🔄 <b>OTHER CONTEXT:</b> {html.escape(o_ctx)}")
    reg_line = tutor._format_regional_usage_line(card.get("regional_usage"))
    if reg_line:
        parts.append(reg_line)
    social_line = tutor._format_social_register_line(card.get("social_register"))
    if social_line:
        parts.append(social_line)
    if sched_str:
        parts.append(f"📅 <b>SCHEDULED REVIEW:</b> <code>{html.escape(sched_str)}</code>")
    if collocations:
        parts.append(f"🧩 <b>COLLOCATIONS:</b> {tutor._format_chip_list(collocations)}")
    parts.append("<i>Tap the spoiler to verify your recall, then rate how well you knew it:</i>")
    return "\n\n".join(parts)


def _get_flashcard_keyboard(session_id: str, idx: int, term: str) -> InlineKeyboardMarkup:
    clean_term = str(term or "").strip()[:48]
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("🔊 Pronounce", callback_data=f"pron:{clean_term}")],
            [
                InlineKeyboardButton("🔴 Again", callback_data=f"flash:{session_id}:{idx}:1"),
                InlineKeyboardButton("🟡 Hard", callback_data=f"flash:{session_id}:{idx}:2"),
                InlineKeyboardButton("🟢 Good", callback_data=f"flash:{session_id}:{idx}:3"),
                InlineKeyboardButton("🔵 Easy", callback_data=f"flash:{session_id}:{idx}:4"),
            ],
        ]
    )


async def _send_lookup_reply(update: Update, context: ContextTypes.DEFAULT_TYPE, query_text: str) -> None:
    await asyncio.to_thread(srs.load)
    matches = srs.lookup_terms(query_text, limit=6)
    if not matches:
        # Fallback instantáneo a Free Dictionary API (dictionaryapi.dev): IPA real + audio humano + botón /add
        ext = await asyncio.to_thread(lookup_dictionary_word, query_text)
        if ext.get("found"):
            w_title = html.escape(str(ext.get("word") or query_text).upper())
            pos = html.escape(str(ext.get("part_of_speech") or "term").upper())
            ipa = html.escape(str(ext.get("ipa") or "").strip())
            defn = html.escape(str(ext.get("definition") or "").strip())
            ex_txt = html.escape(str(ext.get("example") or "").strip())
            accent_note = f"  •  <code>{html.escape(ext['audio_accent'])}</code>" if ext.get("audio_accent") else ""
            card_lines = [
                f"📖 <b>DICTIONARY LOOKUP:</b> <b><u>{w_title}</u></b>  •  <code>[{pos}]</code>",
            ]
            if ipa:
                card_lines.append(f"🔊 <b>OFFICIAL IPA:</b> <code>/{ipa}/</code>{accent_note}")
            if defn:
                card_lines.append(f"📘 <b>DEFINITION:</b> {defn}")
            if ex_txt:
                card_lines.append(f'💬 <b>EXAMPLE:</b>\n\n<blockquote>"{ex_txt}"</blockquote>')
            card_lines.append("<i>Not in your SRS bank yet — tap below to hear native audio or queue it for /new!</i>")
            clean_q = str(ext.get("word") or query_text).strip()[:48]
            markup = InlineKeyboardMarkup(
                [
                    [
                        InlineKeyboardButton("🔊 Human Audio", callback_data=f"pron:{clean_q}"),
                        InlineKeyboardButton("➕ Add to /add Queue", callback_data=f"addkeep:{clean_q}"),
                    ]
                ]
            )
            await send_long_message(
                context.bot,
                update.effective_chat.id,
                "\n\n".join(card_lines),
                reply_markup=markup,
                disable_notification=True,
            )
            return

        await send_long_message(
            context.bot,
            update.effective_chat.id,
            f"🔎 <b>NO MATCH FOR:</b> <code>{html.escape(query_text)}</code>\n\n"
            "Try another word, use /words to browse your full bank, or use /add to queue this term.",
            disable_notification=True,
        )
        return

    if len(matches) == 1 or str(matches[0].get("term", "")).strip().lower() == query_text.strip().lower():
        rec = dict(matches[0])
        term_str = str(rec.get("term", "")).strip()[:48]
        # Enriquecer IPA oficial gratis si faltara en el registro local
        if not rec.get("pronunciation") and " " not in term_str:
            ext_ipa = await asyncio.to_thread(lookup_dictionary_word, term_str)
            if ext_ipa.get("ipa"):
                rec["pronunciation"] = ext_ipa["ipa"]
        markup = InlineKeyboardMarkup([[InlineKeyboardButton("🔊 Pronounce", callback_data=f"pron:{term_str}")]])
        await send_long_message(
            context.bot,
            update.effective_chat.id,
            _format_lookup_card_html(rec),
            reply_markup=markup,
            disable_notification=True,
        )
        return

    rows = [
        [InlineKeyboardButton(f"🔎 {str(m.get('term', '')).upper()}", callback_data=f"lookup:{str(m.get('term', ''))[:50]}")]
        for m in matches[:6]
    ]
    await send_long_message(
        context.bot,
        update.effective_chat.id,
        f"🔎 <b>MULTIPLE MATCHES FOR:</b> <code>{html.escape(query_text)}</code>\n\n"
        "<i>Tap the term you want to inspect instantly:</i>",
        reply_markup=InlineKeyboardMarkup(rows),
        disable_notification=True,
    )


async def cmd_lookup(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Búsqueda instantánea en el banco local (0 llamadas a la IA)."""
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    query_text = " ".join(context.args).strip() if context.args else ""
    if not query_text:
        context.user_data["awaiting_lookup_word"] = True
        await send_long_message(
            context.bot,
            update.effective_chat.id,
            "🔎 <b>INSTANT BANK LOOKUP</b>\n\n"
            "Reply with the English word, phrase, or partial Spanish meaning you want to look up instantly (0 AI usage):",
            disable_notification=True,
        )
        return
    await _send_lookup_reply(update, context, query_text)


async def cmd_flash(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Modo relámpago de 5 tarjetas rápidas FSRS ([Again] [Hard] [Good] [Easy])."""
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    await asyncio.to_thread(srs.load)
    sess = srs.start_flash_session(limit=5, sync_cloud=False)
    if not sess:
        await update.message.reply_text("Your vocabulary bank is empty. Use /new to learn your first words!")
        return
    first_card = sess["cards"][0]
    card_html = _format_flashcard_html(sess, 0)
    markup = _get_flashcard_keyboard(sess["session_id"], 0, first_card.get("term", ""))
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=_sanitize_telegram_html(card_html),
        parse_mode="HTML",
        reply_markup=markup,
        disable_notification=False,
    )
    await asyncio.to_thread(srs.flush_cloud)


async def cmd_weak(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Rescue Drill de 5 preguntas enfocado exclusivamente en leeches y errores recurrentes ES->EN."""
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    await update.message.reply_text("🎯 Generating 5-question Weakness & Error Rescue Drill...", disable_notification=True)
    await job_vocab_quiz(context.application, update.effective_chat.id, quiz_mode="weak")


async def cmd_hard(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Abre el selector multi-selección de términos difíciles para re-estudiarlos con prioridad."""
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    await job_friday_hard_terms_checkin(context.application, update.effective_chat.id)


async def cmd_chart(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Genera y envía la gráfica visual de progreso FSRS y tendencias (4 paneles)."""
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    status = await update.message.reply_text("📊 Rendering your 4-panel performance dashboard...", disable_notification=True)
    try:
        await asyncio.to_thread(srs.load)
        stats = srs.get_stats_summary()
        intuitive = srs.get_intuitive_stats_report()
        terms = srs.get_terms_snapshot()
        png_bytes = await asyncio.to_thread(
            render_progress_chart,
            stats,
            terms,
            srs.data.get("skill_tracker"),
            intuitive.get("activity_14d"),
        )
        ret = intuitive.get("memory_health_pct")
        ret_str = f"{ret}% ({intuitive['memory_health_label']})" if ret is not None else "Calibrating"
        q_acc = intuitive.get("quiz_accuracy_pct")
        q_str = f"  •  <b>QUIZ ACCURACY:</b> <code>{q_acc}%</code>" if q_acc is not None else ""
        caption = (
            f"📊 <b>ENGLISH C1 PERFORMANCE DASHBOARD</b>\n\n"
            f"🔥 <b>STREAK:</b> <code>{stats['streak_current']}d</code> (Best: <code>{stats['streak_best']}d</code>)  •  "
            f"📅 <b>7-DAY ACTIVE:</b> <code>{intuitive['active_days_7d']}/7 days</code>\n\n"
            f"📚 <b>BANK:</b> <code>{stats['total']}</code> terms "
            f"(🟢 <code>{stats['mastered']}</code> • 🔵 <code>{stats['reviewing']}</code> • 🟡 <code>{stats['learning']}</code>)\n\n"
            f"🧠 <b>MEMORY HEALTH:</b> <code>{ret_str}</code>{q_str}\n\n"
            f"⚡ <b>DUE TODAY:</b> <code>{stats['due_today']}</code>  •  <b>TOMORROW ({intuitive['tomorrow_label']}):</b> <code>{intuitive['due_tomorrow']}</code>"
        )
        buf = io.BytesIO(png_bytes)
        buf.name = "english_srs_progress.png"
        await status.delete()
        chart_markup = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("🔄 Refresh Chart", callback_data="chart_refresh"),
                    InlineKeyboardButton("⚡ Flash 5x", callback_data="flash_quick"),
                ],
                [
                    InlineKeyboardButton("🧠 Flag Hard Terms", callback_data="hard_open"),
                ],
            ]
        )
        await context.bot.send_photo(
            chat_id=update.effective_chat.id,
            photo=buf,
            caption=caption,
            parse_mode="HTML",
            reply_markup=chart_markup,
            disable_notification=True,
        )
    except Exception as exc:
        logger.exception("Error generando gráfica /chart: %s", exc)
        await status.edit_text(f"⚠️ Could not render chart: {exc}")


async def cmd_dayoff(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Activa Día Libre hoy: protege la racha, reparte pendientes (<=8/día) y silencia retos automáticos hoy."""
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    res = await _dispatch_desktop_action({"action": "day_off"})
    await update.message.reply_text(
        f"☕ <b>Day off active!</b>\n\n{html.escape(str(res.get('action_note', '')))}\n"
        "Automated challenges are muted for today. You can still practice manually anytime.",
        parse_mode="HTML",
        disable_notification=True,
    )


async def cmd_schedule(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Gestor interactivo de horarios (add / move / toggle / del / reset) sincronizado con todas las plataformas."""
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    args = list(context.args or [])
    if args:
        sub = args[0].strip().lower()
        try:
            if sub == "modules":
                lines = ["🧩 <b>SCHEDULABLE MODULES</b>"]
                for mid, spec in _SCHEDULE_MODULES.items():
                    lines.append(f"• <code>{mid}</code> ({spec['cmd']}) — {html.escape(spec['label'])}")
                await send_long_message(context.bot, update.effective_chat.id, "\n".join(lines), disable_notification=True)
                return
            if sub == "add" and len(args) >= 3:
                module = args[1].strip().lower()
                time_24h = args[2].strip()
                group = args[3].strip().lower() if len(args) >= 4 else "weekday"
                days = args[4].strip().lower() if len(args) >= 5 else ("mon-fri" if group == "weekday" else "mon-sun")
                label = " ".join(args[5:]).strip() if len(args) >= 6 else ""
                body: dict[str, Any] = {"action": "schedule_add", "module": module, "time_24h": time_24h, "group": group, "days": days}
                if label:
                    body["label"] = label
                res = await _dispatch_desktop_action(body)
                await update.message.reply_text(f"✅ {res['action_note']}", disable_notification=True)
            elif sub == "move" and len(args) >= 3:
                res = await _dispatch_desktop_action({"action": "schedule_update", "id": args[1].strip(), "time_24h": args[2].strip()})
                await update.message.reply_text(f"✅ {res['action_note']}", disable_notification=True)
            elif sub == "toggle" and len(args) >= 2:
                entries = _get_effective_schedule_entries()
                ent = next((e for e in entries if e["id"] == args[1].strip()), None)
                if not ent:
                    raise ValueError("Slot ID not found.")
                res = await _dispatch_desktop_action({"action": "schedule_update", "id": ent["id"], "enabled": not ent.get("enabled", True)})
                await update.message.reply_text(f"✅ {res['action_note']}", disable_notification=True)
            elif sub in ("del", "delete", "rm") and len(args) >= 2:
                res = await _dispatch_desktop_action({"action": "schedule_delete", "id": args[1].strip()})
                await update.message.reply_text(f"🗑 {res['action_note']}", disable_notification=True)
            elif sub == "reset":
                res = await _dispatch_desktop_action({"action": "schedule_reset"})
                await update.message.reply_text(f"♻️ {res['action_note']}", disable_notification=True)
            else:
                await update.message.reply_text(
                    "Usage:\n"
                    "/schedule add <module> <HH:MM> [daily|weekday|consolidation] [days] [label]\n"
                    "/schedule move <id> <HH:MM>\n"
                    "/schedule toggle <id>\n"
                    "/schedule del <id>\n"
                    "/schedule reset\n"
                    "/schedule modules",
                    disable_notification=True,
                )
                return
        except Exception as exc:
            await update.message.reply_text(f"⚠️ {exc}", disable_notification=True)
            return
    sched = _build_schedule_overview()
    await send_long_message(
        context.bot,
        update.effective_chat.id,
        sched["html_text"],
        reply_markup=_build_telegram_schedule_keyboard(),
        disable_notification=True,
    )


async def cmd_new(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    await update.message.reply_text("Preparing your 15-minute vocabulary session (3 terms)...", disable_notification=True)
    await job_morning_new_terms(context.application, update.effective_chat.id, force_new=True)


async def cmd_street(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    await update.message.reply_text(
        "🔥 Preparing your 15-minute Street & Real-Life English session (anger, dating, banter & slang with prudence guide)...",
        disable_notification=True,
    )
    await job_morning_new_terms(context.application, update.effective_chat.id, force_new=True, mode="street")


async def cmd_check(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    await update.message.reply_text("Preparing midday recall...", disable_notification=True)
    await job_intraday_check(context.application, update.effective_chat.id)


async def cmd_review(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    await update.message.reply_text("Loading spaced review session...", disable_notification=True)
    await job_nightly_review(context.application, update.effective_chat.id, from_backlog_pause=True)


async def cmd_rewrite(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    await update.message.reply_text("Preparing rewrite practice...", disable_notification=True)
    await job_weekend_rewrite(context.application, update.effective_chat.id)


async def cmd_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    await update.message.reply_text("🧩 Generating 10 contextual multiple-choice questions...", disable_notification=True)
    await job_vocab_quiz(context.application, update.effective_chat.id, quiz_mode="quiz")


async def cmd_mix(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    await update.message.reply_text("⚡ Generating 10 adaptive mix questions (Context, Preps, ES->EN Traps & C1 Upgrade)...", disable_notification=True)
    await job_vocab_quiz(context.application, update.effective_chat.id, quiz_mode="mix")


async def cmd_preps(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await cmd_mix(update, context)


async def cmd_production(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    await update.message.reply_text("Preparing active recall session...", disable_notification=True)
    await job_weekend_production(context.application, update.effective_chat.id)


async def cmd_read(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    await update.message.reply_text("📖 Generating your contextual reading article + neural audio + quiz...", disable_notification=True)
    await job_daily_reading(context.application, update.effective_chat.id, listening_first=False)


async def cmd_listen(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    await update.message.reply_text("🎧 Preparing Listening-First challenge (audio + quiz first)...", disable_notification=True)
    await job_daily_reading(context.application, update.effective_chat.id, listening_first=True)


async def cmd_fluent(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    await update.message.reply_text("🎙️ Starting Fluency Sprint (45–60s continuous voice)...", disable_notification=True)
    await job_fluency_sprint(context.application, update.effective_chat.id)


async def cmd_shadow(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    await update.message.reply_text("🗣️ Preparing 4-step Shadowing & Tongue Twister drill...", disable_notification=True)
    await job_shadowing_drill(context.application, update.effective_chat.id)


async def cmd_debate(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    await update.message.reply_text("⚡ Cooking up a spicy 2-turn Hot Take Micro-Debate...", disable_notification=True)
    await job_micro_debate(context.application, update.effective_chat.id)


async def cmd_bugs(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    await update.message.reply_text("🕵️ Mining your recent sessions for Hunt Your Own Bug...", disable_notification=True)
    await job_bug_hunt(context.application, update.effective_chat.id)


async def cmd_link(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    await update.message.reply_text("🔗 Preparing Connected Speech Lab (natural linking & reductions)...", disable_notification=True)
    await job_connected_speech_drill(context.application, update.effective_chat.id)


async def cmd_write(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    await update.message.reply_text("✍️ Preparing your writing challenge...", disable_notification=True)
    await job_weekly_writing(context.application, update.effective_chat.id)


async def _enqueue_words_and_reply(update: Update, context: ContextTypes.DEFAULT_TYPE, raw_text: str) -> None:
    """Guarda palabras en la cola progresiva validando ortografía/modismos vía dictionaryapi.dev + Datamuse."""
    items = [w.strip() for w in raw_text.replace("\n", ",").split(",") if w.strip()]
    added: list[str] = []
    already_learned: list[str] = []
    already_in_queue: list[str] = []
    typo_alerts: list[tuple[str, str, str]] = []  # (original, suggestion, reason)

    for item in items:
        check = await asyncio.to_thread(validate_term_spelling, item)
        if not check.get("valid") and check.get("suggestion"):
            typo_alerts.append((item, str(check["suggestion"]), str(check.get("reason") or "")))
            continue
        ok, reason, _ = srs.enqueue_custom_term(item)
        if ok:
            ipa_tag = f" <code>/{html.escape(check['ipa'])}/</code>" if check.get("ipa") else ""
            added.append(f"<b><u>{html.escape(item.upper())}</u></b>{ipa_tag}")
        elif reason == "already_learned":
            already_learned.append(item.upper())
        elif reason == "already_in_queue":
            already_in_queue.append(item.upper())

    queue = srs.get_custom_queue()
    lines: list[str] = []

    if added:
        lines.append(f"✅ <b>ADDED TO QUEUE:</b> {', '.join(added)}")
    if already_in_queue:
        lines.append(f"ℹ️ <b>ALREADY IN QUEUE (Skipped duplicate):</b> {', '.join(f'<code>{html.escape(w)}</code>' for w in already_in_queue)}")
    if already_learned:
        lines.append(f"🏆 <b>ALREADY IN VOCABULARY BANK (Skipped):</b> {', '.join(f'<code>{html.escape(w)}</code>' for w in already_learned)}")

    if lines:
        lines.append(f"<b>PENDING IN QUEUE ({len(queue)}):</b> <code>{html.escape(', '.join(queue)) if queue else 'None'}</code>")
        lines.append("<i>These words will be introduced progressively in your daily sessions alongside the AI's terms.</i>")
        await send_long_message(context.bot, update.effective_chat.id, "\n\n".join(lines))

    # Para cualquier término con posible typo/calco, dar confirmación en 1 toque
    for orig, sug, why in typo_alerts[:4]:
        sug_clean = sug.strip()[:48]
        orig_clean = orig.strip()[:48]
        warn_html = (
            f"🔎 <b>SPELLING CHECK:</b> Did you mean <b><u>{html.escape(sug.upper())}</u></b> instead of "
            f"<code>{html.escape(orig)}</code>?\n\n"
            f"<i>{html.escape(why)}</i>"
        )
        markup = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(f'✨ Add "{sug_clean}"', callback_data=f"addkeep:{sug_clean}"),
                    InlineKeyboardButton(f'➕ Keep "{orig_clean}"', callback_data=f"addkeep:{orig_clean}"),
                ]
            ]
        )
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=_sanitize_telegram_html(warn_html),
            parse_mode="HTML",
            reply_markup=markup,
            disable_notification=True,
        )


async def _enqueue_topics_and_reply(update: Update, context: ContextTypes.DEFAULT_TYPE, raw_text: str) -> None:
    """Guarda 1 o varios temas de lectura en el banco aleatorio de temas (/topic)."""
    items = [t.strip() for t in raw_text.replace("\n", ",").split(",") if t.strip()]
    for item in items:
        srs.enqueue_custom_topic(item)
    topics = srs.get_custom_topics()
    added_formatted = ", ".join(f"<b><u>{t.upper()}</u></b>" for t in items)
    msg = (
        f"<b>TOPIC ADDED TO READING BANK:</b> {added_formatted}\n\n"
        f"<b>YOUR TOPIC BANK ({len(topics)}):</b> <code>{', '.join(topics)}</code>\n"
        "<i>Added to your topic pool — it won't force the very next reading. When reading time comes, a topic is picked at random from your bank + built-in topics.</i>"
    )
    await send_long_message(context.bot, update.effective_chat.id, msg)


async def _teach_and_save_grammar(update: Update, context: ContextTypes.DEFAULT_TYPE, grammar_topic: str) -> None:
    """Genera la lección explicativa de una estructura gramatical y la guarda en grammar_bank."""
    if not update.message:
        return
    status = await update.message.reply_text(
        f"📐 Researching and preparing your masterclass on <b>{html.escape(grammar_topic.upper())}</b>...",
        parse_mode="HTML",
        disable_notification=True,
    )
    try:
        lesson = await asyncio.to_thread(tutor.generate_grammar_lesson, grammar_topic)
        structure_name = lesson.get("structure_name", grammar_topic)
        formula = lesson.get("formula", "")
        summary = lesson.get("summary", "")
        formatted_html = lesson.get("formatted_html", "")

        srs.add_grammar_structure(name=structure_name, formula=formula, summary=summary)
        try:
            await status.delete()
        except Exception:
            pass
        await send_long_message(context.bot, update.effective_chat.id, formatted_html)
    except Exception as exc:
        logger.exception("Error en _teach_and_save_grammar: %s", exc)
        await status.edit_text(f"⚠️ Error generating grammar lesson: {str(exc)[:300]}")


async def cmd_words(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Muestra un listado limpio de todas las palabras aprendidas/en estudio:
    únicamente la palabra en MAYÚSCULAS y su significado en español oculto con <tg-spoiler>.
    """
    if not update.message:
        return
    context.user_data["awaiting_custom_word"] = False
    context.user_data["awaiting_custom_topic"] = False
    context.user_data["awaiting_grammar_topic"] = False
    context.user_data["awaiting_lookup_word"] = False

    await asyncio.to_thread(srs.load)
    terms_map = srs.data.get("terms", {})
    if not terms_map:
        await update.message.reply_text("Your vocabulary bank is currently empty. Use /new to learn words.")
        return

    # Ordenar alfabéticamente y agrupar en lotes (~12 términos por burbuja) para evitar rate limits
    sorted_terms = sorted(terms_map.values(), key=lambda x: str(x.get("term", "")).lower())
    entries: list[str] = []
    for idx, item in enumerate(sorted_terms, start=1):
        term_upper = html.escape(str(item.get("term", "")).upper())
        meaning = html.escape(str(item.get("meaning", "No definition")).strip())
        entries.append(
            f"<b>{idx}. <u>{term_upper}</u></b>\n"
            f"🇪🇸 <tg-spoiler><b>{meaning}</b></tg-spoiler>"
        )

    batch_size = 12
    sections: list[str] = []
    for start in range(0, len(entries), batch_size):
        chunk = entries[start : start + batch_size]
        if start == 0:
            header = (
                f"📚 <b>VOCABULARY LIST ({len(sorted_terms)} TERMS)</b>\n"
                "<i>Tap any blurred box to reveal its Spanish meaning:</i>\n\n"
            )
        else:
            header = ""
        sections.append(header + "\n\n".join(chunk))

    full_message = "\n<!-- SPLIT -->\n".join(sections)
    await send_long_message(context.bot, update.effective_chat.id, full_message)


async def cmd_grammar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Permite al usuario subir una estructura gramatical desde el menú (/grammar o /grammar [estructura]).
    La IA la explica con ejemplos e interpretación en español oculta con <tg-spoiler> y la guarda
    para integrarla en las futuras lecturas (/read).
    """
    if not update.message:
        return
    context.user_data["awaiting_custom_word"] = False
    context.user_data["awaiting_custom_topic"] = False
    context.user_data["awaiting_lookup_word"] = False
    grammar_topic = " ".join(context.args).strip() if context.args else ""
    if not grammar_topic:
        context.user_data["awaiting_grammar_topic"] = True
        bank = srs.get_grammar_bank()
        bank_names = [html.escape(str(g.get("name", ""))) for g in bank if isinstance(g, dict) and g.get("name")]
        bank_line = f"\n<b>LEARNED GRAMMAR BANK ({len(bank_names)}):</b> <code>{', '.join(bank_names)}</code>\n" if bank_names else ""
        await send_long_message(
            context.bot,
            update.effective_chat.id,
            "<b>LEARN A GRAMMAR STRUCTURE</b>\n"
            f"{bank_line}\n"
            "Reply with the grammar structure you want me to research and explain "
            "(e.g., <i>Mixed Conditionals, Inversion with Not only, Cleft Sentences, Passive with reporting verbs, Third Conditional</i>):",
        )
        return

    context.user_data["awaiting_grammar_topic"] = False
    await _teach_and_save_grammar(update, context, grammar_topic)


async def cmd_topic(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Permite al usuario agregar, ver o quitar temas en su banco prioritario de lectura/listening
    (/topic, /topic [tema], /topic remove [tema]).
    """
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    custom_topic = " ".join(context.args).strip() if context.args else ""
    if not custom_topic:
        context.user_data["awaiting_custom_topic"] = True
        topics = srs.get_custom_topics()
        topics_bullets = (
            "\n" + "\n".join(f"• <code>{html.escape(t)}</code>" for t in topics) + "\n"
            if topics
            else "\n<i>No custom topics saved yet.</i>\n"
        )
        await send_long_message(
            context.bot,
            update.effective_chat.id,
            f"🌍 <b>YOUR READING &amp; LISTENING TOPIC BANK ({len(topics)})</b>\n"
            f"{topics_bullets}\n"
            "• Reply with any topic(s) separated by commas to add them (guaranteed regular rotation alongside open-world variety, with 15-topic anti-repeat history!).\n"
            "• To remove one, send <code>/topic remove [topic name]</code>.",
        )
        return

    lower_arg = custom_topic.lower()
    if lower_arg.startswith(("remove ", "del ", "delete ")):
        context.user_data["awaiting_custom_topic"] = False
        query = custom_topic.split(" ", 1)[1].strip()
        ok, removed = srs.remove_custom_topic(query)
        topics = srs.get_custom_topics()
        if ok:
            await send_long_message(
                context.bot,
                update.effective_chat.id,
                f"🗑️ <b>TOPIC REMOVED:</b> <code>{html.escape(removed)}</code>\n\n"
                f"<b>REMAINING TOPICS ({len(topics)}):</b> <code>{html.escape(', '.join(topics) if topics else 'None')}</code>",
            )
        else:
            await send_long_message(
                context.bot,
                update.effective_chat.id,
                f"⚠️ No saved topic matched <code>{html.escape(query)}</code>.",
            )
        return

    context.user_data["awaiting_custom_topic"] = False
    await _enqueue_topics_and_reply(update, context, custom_topic)


async def cmd_add(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Si el usuario toca /add en el menú sin argumentos, le pide que escriba la palabra.
    Si escribe /add [palabra], la guarda directamente en la cola progresiva.
    """
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    custom_term = " ".join(context.args).strip() if context.args else ""
    if not custom_term:
        context.user_data["awaiting_custom_word"] = True
        queue = srs.get_custom_queue()
        queue_line = (
            f"\n<b>CURRENT QUEUE ({len(queue)}):</b> <code>{', '.join(html.escape(str(w)) for w in queue)}</code>\n"
            if queue
            else ""
        )
        await send_long_message(
            context.bot,
            update.effective_chat.id,
            "<b>ADD WORDS TO YOUR STUDY QUEUE</b>\n"
            f"{queue_line}\n"
            "Reply with the English word, phrasal verb, or expression you want to study progressively "
            "(you can send one or several separated by commas):",
        )
        return

    context.user_data["awaiting_custom_word"] = False
    await _enqueue_words_and_reply(update, context, custom_term)


async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    _clear_awaiting_input_flags(context)
    await asyncio.to_thread(srs.load)
    stats = srs.get_stats_summary()
    intuitive = srs.get_intuitive_stats_report()
    queue = stats.get("custom_queue", [])
    topics = stats.get("custom_topics", [])
    grammar_bank = stats.get("grammar_bank", [])
    if stats["total"] == 0 and not queue and not topics and not grammar_bank:
        await update.message.reply_text("Your SRS memory is empty. Use /new to start or /add to queue words.")
        return

    mastery_bar = _progress_bar_text(stats["mastered"] + stats["reviewing"], max(1, stats["total"]), width=10)
    ret_pct = intuitive.get("memory_health_pct")
    ret_bar = _progress_bar_text(round(ret_pct), 100, width=8) if ret_pct is not None else "░░░░░░░░"
    ret_display = (
        f"<code>{ret_pct}%</code> <code>[{ret_bar}]</code> <i>({intuitive['memory_health_label']})</i>"
        if ret_pct is not None
        else "<code>Calibrating...</code>"
    )
    q_acc = intuitive.get("quiz_accuracy_pct")
    q_line = (
        f"• <b>Quiz Accuracy:</b> <code>{q_acc}%</code> ({intuitive['quiz_attempts']} answers)"
        if q_acc is not None
        else "• <b>Quiz Accuracy:</b> <i>Take a /quiz or /mix to measure</i>"
    )

    sections: list[str] = [
        "📊 <b>YOUR ENGLISH C1 PERFORMANCE OVERVIEW</b>\n<code>───────────────</code>",
        (
            f"🔥 <b>STREAK:</b> <code>{stats['streak_current']}d</code> (Best: <code>{stats['streak_best']}d</code>)  •  "
            f"🧠 <b>MEMORY HEALTH:</b> {ret_display}"
        ),
        (
            f"📚 <b>VOCABULARY BANK ({stats['total']} TERMS):</b> <code>[{mastery_bar}]</code>\n"
            f"🟢 Mastered: <code>{stats['mastered']}</code>  •  🔵 Reviewing: <code>{stats['reviewing']}</code>  •  "
            f"🟡 Learning: <code>{stats['learning']}</code>  •  🎯 Hard/Watch: <code>{stats.get('leeches_count', 0)}</code>"
        ),
        (
            "📆 <b>WEEKLY ACTIVITY (LAST 7 DAYS):</b>\n"
            f"• <b>Active Days:</b> <code>{intuitive['active_days_7d']}/7 days</code> ({intuitive['total_actions_7d']} total actions)\n"
            f"• <b>New Terms Learned:</b> <code>+{intuitive['new_terms_7d']}</code>  •  "
            f"<b>Reviews:</b> <code>{intuitive['reviews_7d']}</code>  •  <b>Readings:</b> <code>{intuitive['readings_7d']}</code>\n"
            f"{q_line}"
        ),
        (
            "📅 <b>UPCOMING SCHEDULE:</b>\n"
            f"• <b>Due Today:</b> <code>{intuitive['due_today']}</code>  •  "
            f"<b>Tomorrow ({intuitive['tomorrow_label']}):</b> <code>{intuitive['due_tomorrow']}</code>  •  "
            f"<b>Next 7 Days:</b> <code>{intuitive['due_next_7d']}</code>"
        ),
        srs.format_improvement_summary_html(compact=False),
    ]

    hardest = intuitive.get("hardest_terms") or []
    if hardest:
        hard_lines: list[str] = []
        for h in hardest:
            tag = "🎯 Flagged" if h["user_flagged_hard"] else ("⚠️ Leech" if h["is_leech"] else "🔁 Tricky")
            acc_txt = f"{h['accuracy_pct']}% acc" if h["accuracy_pct"] is not None else "new"
            hard_lines.append(
                f"• <b><u>{html.escape(h['term'].upper())}</u></b> — <code>{acc_txt}</code> · {tag} · Next: <code>{html.escape(h['next_review_pretty'])}</code>"
            )
        sections.append("🎯 <b>HARDEST TERMS TO REINFORCE (TOP 5):</b>\n" + "\n".join(hard_lines))

    strongest = intuitive.get("strongest_terms") or []
    if strongest:
        strong_lines = [
            f"• <b><u>{html.escape(s['term'].upper())}</u></b> — <code>{s['interval_days']}d</code> stability · Next: <code>{html.escape(s['next_review_pretty'])}</code>"
            for s in strongest
        ]
        sections.append("🏆 <b>STRONGEST MASTERED TERMS:</b>\n" + "\n".join(strong_lines))

    cat_breakdown = intuitive.get("category_breakdown") or []
    if cat_breakdown:
        cat_chips = "  •  ".join(f"<code>{html.escape(cat)}: {cnt}</code>" for cat, cnt in cat_breakdown[:6])
        sections.append(f"🧩 <b>VOCABULARY MIX:</b>\n{cat_chips}")

    top_errors = stats.get("top_errors", [])
    if top_errors:
        err_bullets = "\n".join(
            f"• <code>{html.escape(e['category'])}</code> — {e['count']}x ({e.get('clean_streak', 0)}/5 clean streak)"
            for e in top_errors
        )
        sections.append(
            f"<blockquote expandable><b>🎯 ACTIVE ES➔EN HABITS TO ELIMINATE ({len(top_errors)} — tap):</b>\n\n{err_bullets}</blockquote>"
        )

    bank_meta: list[str] = []
    if queue:
        bank_meta.append(f"• <b>Word Queue ({len(queue)}):</b> <code>{html.escape(', '.join(queue))}</code>")
    if topics:
        bank_meta.append(f"• <b>Custom Reading Topics ({len(topics)}):</b> <code>{html.escape(', '.join(topics))}</code>")
    if grammar_bank:
        g_names = [g.get("name", "") for g in grammar_bank if isinstance(g, dict)]
        bank_meta.append(f"• <b>Grammar Bank ({len(g_names)}):</b> <code>{html.escape(', '.join(g_names))}</code>")
    if bank_meta:
        sections.append(
            "<blockquote expandable><b>📥 QUEUES &amp; STUDY BANKS (tap to expand):</b>\n\n"
            + "\n\n".join(bank_meta)
            + "</blockquote>"
        )

    upcoming_lines: list[str] = []
    for item in stats["terms"][:20]:
        term_upper = html.escape(item["term"].upper())
        meaning = html.escape(srs._clean_widget_text(item.get("meaning", "")))
        nrd_pretty = html.escape(srs.format_review_date_en(item.get("next_review_date"), short_weekday=True))
        upcoming_lines.append(
            f"• <b><u>{term_upper}</u></b>  <code>[{html.escape(str(item.get('type', '')))}]</code> — "
            f"<code>{item.get('interval_days')}d</code> (Next: <code>{nrd_pretty}</code>)\n"
            f"<blockquote expandable><b>🇪🇸 MEANING (tap):</b> {meaning}</blockquote>"
        )
    if upcoming_lines:
        sections.append(
            "<!-- SPLIT -->\n📚 <b>UPCOMING VOCABULARY SCHEDULE (NEXT 20):</b>\n<code>───────────────</code>\n\n"
            + "\n\n".join(upcoming_lines)
        )

    stats_markup = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("📊 Visual Chart (4 Panels)", callback_data="chart_refresh"),
                InlineKeyboardButton("🧠 Flag Hard Terms", callback_data="hard_open"),
            ],
            [
                InlineKeyboardButton("⚡ Flash 5x", callback_data="flash_quick"),
            ],
        ]
    )
    await send_long_message(
        context.bot,
        update.effective_chat.id,
        "\n\n".join(sections),
        reply_markup=stats_markup,
    )


async def handle_button_click(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Maneja botones de sesión ([💡 Hint], [🔊 Pronounce], [🏁 Finish]), reintentos, quiz lector (rquiz:...) y transcript (rshow:...)."""
    query = update.callback_query
    if not query or not query.data or not query.message:
        return

    if query.data.startswith("sched:"):
        parts = query.data.split(":")
        sub = parts[1] if len(parts) > 1 else "list"
        try:
            if sub == "list":
                await query.answer()
                sched = _build_schedule_overview()
                await query.edit_message_text(
                    sched["html_text"][:4000],
                    parse_mode="HTML",
                    reply_markup=_build_telegram_schedule_keyboard(),
                )
            elif sub == "pick" and len(parts) >= 3:
                eid = parts[2]
                ent = next((e for e in _get_effective_schedule_entries() if e["id"] == eid), None)
                await query.answer()
                if ent:
                    status_txt = "ACTIVE" if ent.get("enabled", True) else "PAUSED"
                    await query.edit_message_text(
                        f"⚙️ <b>EDIT SLOT</b>\n"
                        f"<b>{html.escape(ent['label'])}</b> (<code>/{html.escape(ent['module'])}</code>)\n"
                        f"<b>ID:</b> <code>{html.escape(eid)}</code>\n"
                        f"<b>Time:</b> <code>{_entry_display_time(ent)}</code> · <b>Group:</b> <code>{ent['group']}</code> · <b>Status:</b> <code>{status_txt}</code>\n\n"
                        f"<i>Tip: for exact time use</i> <code>/schedule move {html.escape(eid)} 19:30</code>",
                        parse_mode="HTML",
                        reply_markup=_build_telegram_schedule_keyboard(selected_id=eid),
                    )
            elif sub == "shift" and len(parts) >= 4:
                delta = int(parts[2])
                eid = parts[3]
                ent = next((e for e in _get_effective_schedule_entries() if e["id"] == eid), None)
                if not ent:
                    await query.answer("Slot not found.", show_alert=False)
                    return
                total = (int(ent["hour"]) * 60 + int(ent["minute"]) + delta) % 1440
                await _dispatch_desktop_action({"action": "schedule_update", "id": eid, "hour": total // 60, "minute": total % 60})
                ent_after = next((e for e in _get_effective_schedule_entries() if e["id"] == eid), ent)
                await query.answer(f"Moved to {_format_time_12h(ent_after['hour'], ent_after['minute'])}")
                status_txt = "ACTIVE" if ent_after.get("enabled", True) else "PAUSED"
                await query.edit_message_text(
                    f"⚙️ <b>EDIT SLOT</b>\n"
                    f"<b>{html.escape(ent_after['label'])}</b> (<code>/{html.escape(ent_after['module'])}</code>)\n"
                    f"<b>ID:</b> <code>{html.escape(eid)}</code>\n"
                    f"<b>Time:</b> <code>{_entry_display_time(ent_after)}</code> · <b>Group:</b> <code>{ent_after['group']}</code> · <b>Status:</b> <code>{status_txt}</code>",
                    parse_mode="HTML",
                    reply_markup=_build_telegram_schedule_keyboard(selected_id=eid),
                )
            elif sub == "toggle" and len(parts) >= 3:
                eid = parts[2]
                ent = next((e for e in _get_effective_schedule_entries() if e["id"] == eid), None)
                if not ent:
                    await query.answer("Slot not found.", show_alert=False)
                    return
                new_en = not ent.get("enabled", True)
                await _dispatch_desktop_action({"action": "schedule_update", "id": eid, "enabled": new_en})
                await query.answer("Enabled!" if new_en else "Paused!")
                sched = _build_schedule_overview()
                await query.edit_message_text(
                    sched["html_text"][:4000],
                    parse_mode="HTML",
                    reply_markup=_build_telegram_schedule_keyboard(),
                )
            elif sub == "group" and len(parts) >= 4:
                new_grp = parts[2]
                eid = parts[3]
                await _dispatch_desktop_action({"action": "schedule_update", "id": eid, "group": new_grp})
                await query.answer(f"Moved to {new_grp}!")
                sched = _build_schedule_overview()
                await query.edit_message_text(
                    sched["html_text"][:4000],
                    parse_mode="HTML",
                    reply_markup=_build_telegram_schedule_keyboard(),
                )
            elif sub == "del" and len(parts) >= 3:
                eid = parts[2]
                await _dispatch_desktop_action({"action": "schedule_delete", "id": eid})
                await query.answer("Deleted!")
                sched = _build_schedule_overview()
                await query.edit_message_text(
                    sched["html_text"][:4000],
                    parse_mode="HTML",
                    reply_markup=_build_telegram_schedule_keyboard(),
                )
            elif sub == "reset":
                await _dispatch_desktop_action({"action": "schedule_reset"})
                await query.answer("Reset to defaults!")
                sched = _build_schedule_overview()
                await query.edit_message_text(
                    sched["html_text"][:4000],
                    parse_mode="HTML",
                    reply_markup=_build_telegram_schedule_keyboard(),
                )
            elif sub == "addhelp":
                await query.answer()
                await query.message.reply_text(
                    "➕ <b>Add a new schedule slot:</b>\n"
                    "<code>/schedule add review 19:30 weekday</code>\n"
                    "<code>/schedule add shadow 17:00 daily mon-sun</code>\n"
                    "<code>/schedule add flash 20:00 consolidation sat,sun Quick Review</code>\n\n"
                    "See all module keys: <code>/schedule modules</code>",
                    parse_mode="HTML",
                    disable_notification=True,
                )
        except Exception as exc:
            await query.answer(f"Error: {str(exc)[:140]}", show_alert=True)
        return

    if query.data == "dismiss_nudge":
        await query.answer("Keeping your current session active!")
        try:
            await query.edit_message_text("↩️ Keeping your active session untouched. Finish whenever ready!")
        except Exception:
            pass
        return

    if query.data.startswith("launch_job:"):
        kind = query.data.split(":", 1)[1].strip()
        await query.answer("Starting session...")
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except Exception:
            pass
        chat_id = query.message.chat_id
        app = context.application
        if kind == "morning_terms":
            await job_morning_new_terms(app, chat_id, force_new=True, use_pregen=True)
        elif kind == "street":
            await job_morning_new_terms(app, chat_id, force_new=True, mode="street", use_pregen=True)
        elif kind == "review":
            await job_nightly_review(app, chat_id, from_backlog_pause=True)
        elif kind == "fluency":
            await job_fluency_sprint(app, chat_id)
        elif kind == "shadowing":
            await job_shadowing_drill(app, chat_id)
        elif kind == "connected_speech":
            await job_connected_speech_drill(app, chat_id)
        elif kind == "debate":
            await job_micro_debate(app, chat_id)
        elif kind == "bugs":
            await job_bug_hunt(app, chat_id)
        elif kind == "rewrite":
            await job_weekend_rewrite(app, chat_id)
        elif kind == "production":
            await job_weekend_production(app, chat_id)
        return

    if query.data.startswith("rseries:"):
        action = query.data.split(":", 1)[1].strip().lower()
        if action == "on":
            cur_topic = srs.get_last_reading_topic()
            if cur_topic:
                srs.set_narrow_reading_topic(cur_topic, sessions=2)
                await query.answer("📚 Narrow Reading ON for next 2 readings!", show_alert=False)
                await context.bot.send_message(
                    chat_id=query.message.chat_id,
                    text=f"📚 <b>Narrow Reading Activated:</b> Your next 2 readings will dive deeper into fresh angles of <code>{html.escape(cur_topic)}</code> to recycle domain vocabulary naturally!",
                    parse_mode="HTML",
                    disable_notification=True,
                )
            else:
                await query.answer("No recent topic found.", show_alert=False)
        else:
            srs.set_narrow_reading_topic("", sessions=0)
            await query.answer("Narrow Reading series stopped — back to open variety!", show_alert=False)
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except Exception:
            pass
        return

    if query.data.startswith("retry_job:"):
        kind = query.data.split(":", 1)[1].strip()
        await query.answer("🔄 Reintentando ahora con todos los modelos...")
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except Exception:
            pass
        chat_id = query.message.chat_id
        app = context.application
        if kind == "reading":
            await job_daily_reading(app, chat_id, listening_first=False)
        elif kind == "listening":
            await job_daily_reading(app, chat_id, listening_first=True)
        elif kind == "morning_terms":
            await job_morning_new_terms(app, chat_id, force_new=True)
        elif kind == "street":
            await job_morning_new_terms(app, chat_id, force_new=True, mode="street")
        elif kind == "fluency":
            await job_fluency_sprint(app, chat_id)
        elif kind == "shadowing":
            await job_shadowing_drill(app, chat_id)
        elif kind == "debate":
            await job_micro_debate(app, chat_id)
        elif kind == "bugs":
            await job_bug_hunt(app, chat_id)
        elif kind == "connected_speech":
            await job_connected_speech_drill(app, chat_id)
        elif kind == "writing":
            await job_weekly_writing(app, chat_id)
        elif kind == "rewrite":
            await job_weekend_rewrite(app, chat_id)
        elif kind == "production":
            await job_weekend_production(app, chat_id)
        elif kind == "flash":
            await job_flash_review(app, chat_id)
        elif kind == "hard":
            await job_friday_hard_terms_checkin(app, chat_id)
        elif kind == "review":
            await job_nightly_review(app, chat_id)
        elif kind == "intraday":
            await job_intraday_check(app, chat_id)
        elif kind in ("quiz", "mix", "weak"):
            await job_vocab_quiz(app, chat_id, quiz_mode=kind)
        return

    if query.data == "retry_eval":
        eval_payload = context.user_data.get("pending_retry_eval")
        if not eval_payload:
            await query.answer("No pending evaluation cached.")
            return
        await query.answer("🔄 Reevaluando con todos los modelos...")
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except Exception:
            pass
        status_msg = await query.message.reply_text("🔄 Re-evaluating your response with all AI models...", disable_notification=True)
        u_text = eval_payload.get("user_text")
        a_bytes = eval_payload.get("audio_bytes")
        v_dur = eval_payload.get("voice_duration")
        try:
            res = await _evaluate_and_save_practice(
                user_text=u_text,
                audio_bytes=a_bytes,
                voice_duration=v_dur,
            )
            context.user_data.pop("pending_retry_eval", None)
            try:
                await status_msg.delete()
            except Exception:
                pass
            await _send_practice_response_telegram(
                context.bot,
                query.message.chat_id,
                res,
            )
        except Exception as retry_err:
            logger.exception("Error re-evaluando: %s", retry_err)
            retry_markup = InlineKeyboardMarkup([
                [InlineKeyboardButton("🔄 Reintentar de nuevo", callback_data="retry_eval")]
            ])
            await status_msg.edit_text(
                "⚠️ Los modelos siguen ocupados tras 5 min. Pulsa abajo para reintentar:",
                reply_markup=retry_markup,
            )
        return

    if query.data.startswith("rstart:"):
        quiz_id = query.data.split(":", 1)[1].strip()
        quiz = srs.get_reading_quiz()
        if not quiz or quiz.get("quiz_id") != quiz_id:
            await query.answer("This reading quiz has expired. Run /read or /listen for a new one.", show_alert=False)
            return
        questions = quiz.get("questions") or []
        if not questions:
            await query.answer("No questions found for this quiz.", show_alert=False)
            return
        await query.answer("Starting comprehension quiz...")
        try:
            old_rows = getattr(getattr(query.message, "reply_markup", None), "inline_keyboard", None) or []
            kept_rows = [
                list(row)
                for row in old_rows
                if not any(str(getattr(btn, "callback_data", "")).startswith("rstart:") for btn in row)
            ]
            await query.edit_message_reply_markup(
                reply_markup=InlineKeyboardMarkup(kept_rows) if kept_rows else None
            )
        except Exception:
            pass
        cur_idx = int(quiz.get("current_index", 0))
        if cur_idx >= len(questions):
            cur_idx = 0
        q_html = _format_reading_quiz_question(quiz, cur_idx)
        q_markup = _get_reading_quiz_keyboard(quiz["quiz_id"], cur_idx, len(questions[cur_idx]["options"]))
        await context.bot.send_message(
            chat_id=query.message.chat_id,
            text=_sanitize_telegram_html(q_html),
            parse_mode="HTML",
            reply_markup=q_markup,
            disable_notification=True,
        )
        return

    if query.data.startswith("rshow:"):
        article_id = query.data.split(":", 1)[1].strip()
        art = srs.get_pending_reading_article(article_id)
        if not art:
            await query.answer("Article text is no longer cached.", show_alert=False)
            return
        await query.answer("Sending full article text...")
        srs.reveal_desktop_reading()
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except Exception:
            pass
        await send_long_message(context.bot, query.message.chat_id, art.get("formatted_html", ""), disable_notification=True)
        return

    if query.data.startswith("rquiz:"):
        parts = query.data.split(":")
        if len(parts) != 4:
            await query.answer("Invalid option.", show_alert=False)
            return
        _, quiz_id, q_idx_str, opt_idx_str = parts
        try:
            q_idx = int(q_idx_str)
            opt_idx = int(opt_idx_str)
        except ValueError:
            await query.answer("Invalid option.", show_alert=False)
            return

        result = srs.record_reading_quiz_answer(quiz_id, q_idx, opt_idx, sync_cloud=False)
        if result is None:
            await query.answer("This reading quiz has already ended or expired.")
            try:
                await query.edit_message_reply_markup(reply_markup=None)
            except Exception:
                pass
            return

        if result.get("stale"):
            await query.answer("This question was already answered.")
            try:
                await query.edit_message_reply_markup(reply_markup=None)
            except Exception:
                pass
            return

        is_correct = bool(result["is_correct"])
        await query.answer("Correct! ✅" if is_correct else "Incorrect ❌")

        q_obj = result["question"]
        options = q_obj.get("options", [])
        correct_idx = int(result["correct_index"])
        total = int(result["total"])
        score = int(result["score"])
        quiz = result["quiz"]
        explanation = html.escape(srs._clean_widget_text(q_obj.get("explanation", "")))
        q_escaped = html.escape(tutor._sentence_case(srs._clean_widget_text(q_obj.get("question", ""))))
        sel_letter = _QUIZ_LETTERS[opt_idx] if 0 <= opt_idx < len(_QUIZ_LETTERS) else "?"
        cor_letter = _QUIZ_LETTERS[correct_idx] if 0 <= correct_idx < len(_QUIZ_LETTERS) else "?"

        opt_lines: list[str] = []
        for idx, opt_text in enumerate(options):
            if idx >= len(_QUIZ_LETTERS):
                break
            marker = ""
            if idx == correct_idx:
                marker = " ✅"
            elif idx == opt_idx and not is_correct:
                marker = " ❌"
            opt_lines.append(f"<b>{_QUIZ_LETTERS[idx]})</b> {html.escape(tutor._sentence_case(opt_text))}{marker}")

        verdict_banner = (
            f"✅ <b>CORRECT!</b> (Your answer: <b>{sel_letter}</b>)"
            if is_correct
            else f"❌ <b>INCORRECT</b> (You chose <b>{sel_letter}</b> · Correct answer: <b>{cor_letter}</b>)"
        )
        edited_html = (
            f"📝 <b>QUESTION {q_idx + 1} OF {total}</b>\n\n"
            f"<b>{q_escaped}</b>\n\n"
            + "\n".join(opt_lines)
            + f"\n\n{verdict_banner}\n\n💡 <i>{explanation}</i>"
        )
        try:
            await query.edit_message_text(
                text=_sanitize_telegram_html(edited_html),
                parse_mode="HTML",
                reply_markup=None,
            )
        except Exception as exc:
            logger.warning("No se pudo editar mensaje de pregunta del quiz: %s", exc)

        if not result.get("finished"):
            next_idx = q_idx + 1
            next_html = _format_reading_quiz_question(quiz, next_idx)
            next_markup = _get_reading_quiz_keyboard(
                quiz["quiz_id"],
                next_idx,
                len(quiz["questions"][next_idx]["options"]),
            )
            await context.bot.send_message(
                chat_id=query.message.chat_id,
                text=_sanitize_telegram_html(next_html),
                parse_mode="HTML",
                reply_markup=next_markup,
                disable_notification=True,
            )
        else:
            pct = round((score / total) * 100) if total else 0
            if score == total:
                eval_header = f"🏆 <b>READING QUIZ COMPLETE ({score}/{total} — {pct}%)</b>"
            elif score * 2 >= total:
                eval_header = f"👍 <b>READING QUIZ COMPLETE ({score}/{total} — {pct}%)</b>"
            else:
                eval_header = f"📖 <b>READING QUIZ COMPLETE ({score}/{total} — {pct}%)</b>"

            breakdown = "  ".join(
                f"Q{ans['q_index'] + 1}: {'✅' if ans['is_correct'] else '❌'}"
                for ans in quiz.get("answers", [])
            )
            final_html = (
                f"{eval_header}\n\n"
                f"📌 <b>ARTICLE:</b> <code>{html.escape(str(quiz.get('title', 'Daily Reading')).upper())}</code>\n\n"
                f"📊 <b>RESULTS:</b> {breakdown}"
            )
            if score == total:
                await _send_celebration_html(
                    context.bot,
                    query.message.chat_id,
                    final_html,
                    effect_id=_TG_CELEBRATION_EFFECT_ID,
                    disable_notification=True,
                )
            else:
                await context.bot.send_message(
                    chat_id=query.message.chat_id,
                    text=_sanitize_telegram_html(final_html),
                    parse_mode="HTML",
                    disable_notification=True,
                )
        await asyncio.to_thread(srs.flush_cloud)
        return

    if query.data.startswith("vquiz:"):
        parts = query.data.split(":")
        if len(parts) != 4:
            await query.answer("Invalid option.", show_alert=False)
            return
        _, quiz_id, q_idx_str, opt_idx_str = parts
        try:
            q_idx = int(q_idx_str)
            opt_idx = int(opt_idx_str)
        except ValueError:
            await query.answer("Invalid option.", show_alert=False)
            return

        result = srs.record_vocab_quiz_answer(quiz_id, q_idx, opt_idx, sync_cloud=False)
        if result is None:
            await query.answer("This contextual quiz has already ended or expired.")
            try:
                await query.edit_message_reply_markup(reply_markup=None)
            except Exception:
                pass
            return

        if result.get("stale"):
            await query.answer("This question was already answered.")
            try:
                await query.edit_message_reply_markup(reply_markup=None)
            except Exception:
                pass
            return

        is_correct = bool(result["is_correct"])
        await query.answer("Correct! ✅" if is_correct else "Incorrect ❌")

        q_obj = result["question"]
        options = q_obj.get("options", [])
        correct_idx = int(result["correct_index"])
        total = int(result["total"])
        score = int(result["score"])
        quiz = result["quiz"]
        explanation = html.escape(srs._clean_widget_text(q_obj.get("explanation", "")))
        q_escaped = html.escape(tutor._sentence_case(srs._clean_widget_text(q_obj.get("question", ""))))
        sel_letter = _QUIZ_LETTERS[opt_idx] if 0 <= opt_idx < len(_QUIZ_LETTERS) else "?"
        cor_letter = _QUIZ_LETTERS[correct_idx] if 0 <= correct_idx < len(_QUIZ_LETTERS) else "?"

        opt_lines: list[str] = []
        for idx, opt_text in enumerate(options):
            if idx >= len(_QUIZ_LETTERS):
                break
            marker = ""
            if idx == correct_idx:
                marker = " ✅"
            elif idx == opt_idx and not is_correct:
                marker = " ❌"
            opt_lines.append(f"<b>{_QUIZ_LETTERS[idx]})</b> {html.escape(tutor._sentence_case(opt_text))}{marker}")

        verdict_banner = (
            f"✅ <b>CORRECT!</b> (Your choice: <b>{sel_letter}</b>)"
            if is_correct
            else f"❌ <b>INCORRECT</b> (You chose <b>{sel_letter}</b> · Correct: <b>{cor_letter}</b>)"
        )
        srs_html_lines = result.get("srs_updates_html") or []
        srs_block = ("\n\n📈 <b>FSRS:</b> " + srs_html_lines[0]) if srs_html_lines else ""
        edited_html = (
            f"🧩 <b>QUESTION {q_idx + 1} OF {total}</b>\n\n"
            f"<blockquote>{q_escaped}</blockquote>\n\n"
            + "\n".join(opt_lines)
            + f"\n\n{verdict_banner}\n\n💡 <i>{explanation}</i>{srs_block}"
        )
        try:
            await query.edit_message_text(
                text=_sanitize_telegram_html(edited_html),
                parse_mode="HTML",
                reply_markup=None,
            )
        except Exception as exc:
            logger.warning("No se pudo editar pregunta vquiz: %s", exc)

        if not result.get("finished"):
            next_idx = q_idx + 1
            next_html = _format_vocab_quiz_question(quiz, next_idx)
            next_markup = _get_vocab_quiz_keyboard(
                quiz["quiz_id"],
                next_idx,
                quiz["questions"][next_idx].get("options", []),
            )
            await context.bot.send_message(
                chat_id=query.message.chat_id,
                text=_sanitize_telegram_html(next_html),
                parse_mode="HTML",
                reply_markup=next_markup,
                disable_notification=True,
            )
        else:
            pct = round((score / total) * 100) if total else 0
            breakdown = "  ".join(
                f"Q{ans['q_index'] + 1}: {'✅' if ans['is_correct'] else '❌'}"
                for ans in quiz.get("answers", [])
            )
            missed_terms = result.get("missed_terms") or []
            reinforce_block = (
                f"\n\n🎯 <b>REINFORCE:</b> <code>{', '.join(missed_terms)}</code>"
                if missed_terms
                else "\n\n✅ <i>Clean sweep!</i>"
            )
            q_title_upper = html.escape(str(quiz.get("title", "CONTEXTUAL RECALL QUIZ")).upper())
            final_html = (
                f"🏆 <b>{q_title_upper} ({score}/{total} — {pct}%)</b>  •  🔥 <b>{int(result.get('streak_days', 0))}d STREAK</b>\n\n"
                f"📊 <b>RESULTS:</b> {breakdown}"
                f"{reinforce_block}"
            )
            if total and (score * 10 >= total * 8):
                await _send_celebration_html(
                    context.bot,
                    query.message.chat_id,
                    final_html,
                    effect_id=_TG_CELEBRATION_EFFECT_ID,
                    disable_notification=True,
                )
            else:
                await context.bot.send_message(
                    chat_id=query.message.chat_id,
                    text=_sanitize_telegram_html(final_html),
                    parse_mode="HTML",
                    disable_notification=True,
                )
        await asyncio.to_thread(srs.flush_cloud)
        return

    if query.data.startswith("c1audio:"):
        uid = query.data.split(":", 1)[1].strip()
        up_text = srs.get_c1_upgrade(uid)
        if not up_text:
            await query.answer("C1 Upgrade audio expired.", show_alert=False)
            return
        await query.answer("Generating C1 Upgrade voice...")
        try:
            audio_buf = await _generate_tts_bytes_async(up_text, rate="+0%")
            caption = f"🔊 <b>C1 UPGRADE AUDIO</b>\n\n<blockquote>\"{html.escape(up_text[:650])}\"</blockquote>"
            await _send_voice_resilient(
                context.bot,
                query.message.chat_id,
                audio_buf,
                caption,
                disable_notification=True,
            )
        except Exception as exc:
            logger.exception("Error generando audio C1 Upgrade: %s", exc)
            await query.message.reply_text(f"⚠️ Could not generate C1 audio: {exc}")
        return

    if query.data.startswith("addkeep:"):
        chosen_word = query.data.split(":", 1)[1].strip()
        if not chosen_word:
            await query.answer("Nothing to add.")
            return
        ok, reason, _ = srs.enqueue_custom_term(chosen_word)
        if ok:
            await query.answer(f'Added "{chosen_word}" to queue!')
            msg_done = f"✅ <b>ADDED TO QUEUE:</b> <b><u>{html.escape(chosen_word.upper())}</u></b>"
        elif reason == "already_learned":
            await query.answer("Already in your vocabulary bank!")
            msg_done = f"🏆 <b>ALREADY IN VOCABULARY BANK:</b> <code>{html.escape(chosen_word.upper())}</code>"
        else:
            await query.answer("Already in your queue!")
            msg_done = f"ℹ️ <b>ALREADY IN QUEUE:</b> <code>{html.escape(chosen_word.upper())}</code>"
        try:
            await query.edit_message_text(msg_done, parse_mode="HTML")
        except Exception:
            await context.bot.send_message(chat_id=query.message.chat_id, text=msg_done, parse_mode="HTML", disable_notification=True)
        return

    if query.data.startswith("pron:"):
        term_str = query.data.split(":", 1)[1].strip()
        if not term_str:
            await query.answer("Nothing to pronounce.")
            return
        await query.answer("Pronouncing...")
        try:
            # Intentar audio humano nativo real (dictionaryapi.dev) si es palabra individual; si no, HVPT edge-tts
            human_buf, human_lbl = await asyncio.to_thread(fetch_human_pronunciation_audio, term_str)
            if human_buf is not None:
                audio_buf = human_buf
                source_tag = f"  <code>[{human_lbl}]</code>"
            else:
                audio_buf = await _generate_tts_bytes_async(term_str, rate="-8%")
                lbl = getattr(audio_buf, "accent_label", "")
                source_tag = f"  <code>[{lbl}]</code>" if lbl else ""
            caption = f"🔊 <b>PRONUNCIATION:</b> <b><u>{html.escape(term_str.upper())}</u></b>{source_tag}"
            await _send_voice_resilient(
                context.bot,
                query.message.chat_id,
                audio_buf,
                caption,
                disable_notification=True,
            )
        except Exception as exc:
            logger.exception("Error generando pronunciación directa: %s", exc)
            await query.message.reply_text(f"⚠️ Could not generate audio: {exc}")
        return

    if query.data.startswith("lookup:"):
        term_str = query.data.split(":", 1)[1].strip()
        await query.answer()
        matches = srs.lookup_terms(term_str, limit=1)
        if not matches:
            await query.message.reply_text(f"Term '{term_str}' not found.")
            return
        rec = matches[0]
        clean_term = str(rec.get("term", term_str)).strip()[:48]
        markup = InlineKeyboardMarkup([[InlineKeyboardButton("🔊 Pronounce", callback_data=f"pron:{clean_term}")]])
        await send_long_message(
            context.bot,
            query.message.chat_id,
            _format_lookup_card_html(rec),
            reply_markup=markup,
            disable_notification=True,
        )
        return

    if query.data.startswith("flash:"):
        parts = query.data.split(":")
        if len(parts) != 4:
            await query.answer("Invalid flash rating.")
            return
        _, sid, idx_str, r_str = parts
        try:
            c_idx = int(idx_str)
            r_val = int(r_str)
        except ValueError:
            await query.answer("Invalid flash rating.")
            return

        res = srs.record_flash_rating(sid, c_idx, r_val, sync_cloud=False)
        if res is None:
            await query.answer("This flash session has ended or expired.")
            try:
                await query.edit_message_reply_markup(reply_markup=None)
            except Exception:
                pass
            return
        if res.get("stale"):
            await query.answer("Card already rated.")
            try:
                await query.edit_message_reply_markup(reply_markup=None)
            except Exception:
                pass
            return

        await query.answer(f"{res['rating_emoji']} {res['rating_label']}")
        card = res["card"]
        total = int(res["total"])
        term_upper = html.escape(str(card.get("term", "")).strip().upper())
        meaning = html.escape(str(card.get("meaning", "")).strip() or "—")
        edited_html = (
            f"⚡ <b>FLASH CARD {c_idx + 1} OF {total}</b>\n\n"
            f"📌 <b><u>{term_upper}</u></b> — <i>{meaning}</i>\n\n"
            f"{res['rating_emoji']} <b>RATED: {res['rating_label'].upper()}</b>\n\n"
            f"📈 <b>FSRS:</b> {res['srs_update_html']}"
        )
        try:
            await query.edit_message_text(
                text=_sanitize_telegram_html(edited_html),
                parse_mode="HTML",
                reply_markup=None,
            )
        except Exception as exc:
            logger.warning("No se pudo editar flashcard: %s", exc)

        if not res.get("finished"):
            next_idx = c_idx + 1
            sess = res["session"]
            next_card = sess["cards"][next_idx]
            next_html = _format_flashcard_html(sess, next_idx)
            next_markup = _get_flashcard_keyboard(sid, next_idx, next_card.get("term", ""))
            await context.bot.send_message(
                chat_id=query.message.chat_id,
                text=_sanitize_telegram_html(next_html),
                parse_mode="HTML",
                reply_markup=next_markup,
                disable_notification=True,
            )
        else:
            sess = res["session"]
            breakdown = "  ".join(f"C{r['card_index'] + 1}: {r['emoji']}" for r in sess.get("results", []))
            final_html = (
                f"⚡ <b>FLASH REVIEW COMPLETE ({total}/{total})</b>  •  🔥 <b>{int(res.get('streak_days', 0))}d STREAK</b>\n"
                f"<code>───────────────</code>\n\n"
                f"📊 <b>RESULTS:</b> {breakdown}"
            )
            again_markup = InlineKeyboardMarkup(
                [[InlineKeyboardButton("⚡ Another 5 Cards", callback_data="flash_quick")]]
            )
            await _send_celebration_html(
                context.bot,
                query.message.chat_id,
                final_html,
                effect_id=_TG_CELEBRATION_EFFECT_ID,
                disable_notification=True,
                reply_markup=again_markup,
            )
        await asyncio.to_thread(srs.flush_cloud)
        return

    if query.data == "flash_quick":
        await query.answer("Starting 5-card Flash sprint...")
        await asyncio.to_thread(srs.load)
        sess = srs.start_flash_session(limit=5, sync_cloud=False)
        if not sess:
            await query.message.reply_text("Your vocabulary bank is empty. Use /new first!")
            return
        first_card = sess["cards"][0]
        await context.bot.send_message(
            chat_id=query.message.chat_id,
            text=_sanitize_telegram_html(_format_flashcard_html(sess, 0)),
            parse_mode="HTML",
            reply_markup=_get_flashcard_keyboard(sess["session_id"], 0, first_card.get("term", "")),
            disable_notification=True,
        )
        await asyncio.to_thread(srs.flush_cloud)
        return

    if query.data == "hard_open":
        await query.answer("Opening Hard Terms selector...")
        await job_friday_hard_terms_checkin(context.application, query.message.chat_id)
        return

    if query.data.startswith("hard:"):
        parts = query.data.split(":")
        action_kind = parts[1] if len(parts) >= 2 else ""
        sid = parts[2] if len(parts) >= 3 else ""
        sess = srs.get_hard_checkin_session()
        if not sess or sess.get("session_id") != sid:
            await query.answer("This check-in session expired. Use /hard to open a new one.")
            try:
                await query.edit_message_reply_markup(reply_markup=None)
            except Exception:
                pass
            return

        if action_kind == "noop":
            await query.answer()
            return

        if action_kind == "t" and len(parts) >= 4:
            try:
                t_idx = int(parts[3])
            except ValueError:
                await query.answer("Invalid selection.")
                return
            active_keys = _get_hard_checkin_active_keys(sess)
            if 0 <= t_idx < len(active_keys):
                tk = active_keys[t_idx]
                sess = srs.toggle_hard_checkin_term(sid, tk, sync_cloud=False) or sess
                is_now_sel = tk in (sess.get("selected") or [])
                await query.answer("✅ Marked as hard" if is_now_sel else "Removed")
            else:
                await query.answer()
            try:
                await query.edit_message_text(
                    text=_sanitize_telegram_html(_format_hard_checkin_view(sess)),
                    parse_mode="HTML",
                    reply_markup=_get_hard_checkin_keyboard(sess),
                )
            except Exception as exc:
                logger.debug("No se pudo actualizar hard_checkin toggle: %s", exc)
            await asyncio.to_thread(srs.flush_cloud)
            return

        if action_kind == "p" and len(parts) >= 4:
            try:
                new_page = int(parts[3])
            except ValueError:
                new_page = 0
            sess = srs.set_hard_checkin_view(sid, page=new_page, sync_cloud=False) or sess
            await query.answer(f"Page {int(sess.get('page', 0)) + 1}")
            try:
                await query.edit_message_text(
                    text=_sanitize_telegram_html(_format_hard_checkin_view(sess)),
                    parse_mode="HTML",
                    reply_markup=_get_hard_checkin_keyboard(sess),
                )
            except Exception as exc:
                logger.debug("No se pudo paginar hard_checkin: %s", exc)
            await asyncio.to_thread(srs.flush_cloud)
            return

        if action_kind == "s" and len(parts) >= 4:
            new_scope = parts[3]
            sess = srs.set_hard_checkin_view(sid, scope=new_scope, sync_cloud=False) or sess
            await query.answer("Switched view")
            try:
                await query.edit_message_text(
                    text=_sanitize_telegram_html(_format_hard_checkin_view(sess)),
                    parse_mode="HTML",
                    reply_markup=_get_hard_checkin_keyboard(sess),
                )
            except Exception as exc:
                logger.debug("No se pudo cambiar vista hard_checkin: %s", exc)
            await asyncio.to_thread(srs.flush_cloud)
            return

        if action_kind == "none":
            srs.clear_hard_checkin_session(sync_cloud=False)
            await query.answer("Awesome! 🎉")
            done_html = (
                "🧠 <b>WEEKLY HARD TERMS CHECK-IN — ALL CLEAR!</b>\n"
                "<code>───────────────</code>\n\n"
                "🏆 <i>Nice work! No terms needed extra reinforcement this week. Your FSRS intervals remain right on track.</i>"
            )
            try:
                await query.edit_message_text(
                    text=_sanitize_telegram_html(done_html),
                    parse_mode="HTML",
                    reply_markup=None,
                )
            except Exception:
                pass
            await asyncio.to_thread(srs.flush_cloud)
            return

        if action_kind == "ok":
            selected_keys = list(sess.get("selected") or [])
            if not selected_keys:
                await query.answer("Tap at least 1 term first, or tap 'All Clear!'", show_alert=False)
                return
            boosted = srs.apply_hard_terms_boost(selected_keys, sync_cloud=False)
            await query.answer(f"🎯 {len(boosted)} term(s) queued for priority review!")
            today_pretty = srs.format_review_date_en(srs._today_str(), include_relative=True)
            term_bullets = "\n".join(
                f"• <b><u>{html.escape(str(r.get('term', '')).upper())}</u></b> — <code>Due {html.escape(today_pretty)}</code>"
                for r in boosted
            )
            confirmed_html = (
                f"🎯 <b>PRIORITY REINFORCEMENT SCHEDULED ({len(boosted)} TERMS)</b>\n"
                "<code>───────────────</code>\n\n"
                f"{term_bullets}\n\n"
                "<i>These terms are now #1 priority in your upcoming /review, /flash, /weak, /quiz, /mix sessions, and widgets!</i>"
            )
            quick_markup = InlineKeyboardMarkup(
                [
                    [
                        InlineKeyboardButton("⚡ Flash Them Now", callback_data="flash_quick"),
                        InlineKeyboardButton("🎯 Start Rescue Drill", callback_data="retry_job:weak"),
                    ]
                ]
            )
            try:
                await query.edit_message_text(
                    text=_sanitize_telegram_html(confirmed_html),
                    parse_mode="HTML",
                    reply_markup=quick_markup,
                )
            except Exception as exc:
                logger.warning("Error editando confirmación hard_checkin (%s). Usando send_long_message.", exc)
                try:
                    await query.edit_message_reply_markup(reply_markup=None)
                except Exception:
                    pass
                await send_long_message(
                    context.bot,
                    query.message.chat_id,
                    confirmed_html,
                    reply_markup=quick_markup,
                )
            await asyncio.to_thread(srs.flush_cloud)
            return

    if query.data == "chart_refresh":
        await query.answer("Rendering 4-panel dashboard...")
        try:
            await asyncio.to_thread(srs.load)
            stats = srs.get_stats_summary()
            intuitive = srs.get_intuitive_stats_report()
            terms = srs.get_terms_snapshot()
            png_bytes = await asyncio.to_thread(
                render_progress_chart,
                stats,
                terms,
                srs.data.get("skill_tracker"),
                intuitive.get("activity_14d"),
            )
            ret = intuitive.get("memory_health_pct")
            ret_str = f"{ret}% ({intuitive['memory_health_label']})" if ret is not None else "Calibrating"
            q_acc = intuitive.get("quiz_accuracy_pct")
            q_str = f"  •  <b>QUIZ ACCURACY:</b> <code>{q_acc}%</code>" if q_acc is not None else ""
            caption = (
                f"📊 <b>ENGLISH C1 PERFORMANCE DASHBOARD</b>\n\n"
                f"🔥 <b>STREAK:</b> <code>{stats['streak_current']}d</code> (Best: <code>{stats['streak_best']}d</code>)  •  "
                f"📅 <b>7-DAY ACTIVE:</b> <code>{intuitive['active_days_7d']}/7 days</code>\n\n"
                f"📚 <b>BANK:</b> <code>{stats['total']}</code> terms "
                f"(🟢 <code>{stats['mastered']}</code> • 🔵 <code>{stats['reviewing']}</code> • 🟡 <code>{stats['learning']}</code>)\n\n"
                f"🧠 <b>MEMORY HEALTH:</b> <code>{ret_str}</code>{q_str}\n\n"
                f"⚡ <b>DUE TODAY:</b> <code>{stats['due_today']}</code>  •  <b>TOMORROW ({intuitive['tomorrow_label']}):</b> <code>{intuitive['due_tomorrow']}</code>"
            )
            buf = io.BytesIO(png_bytes)
            buf.name = "english_srs_progress.png"
            chart_markup = InlineKeyboardMarkup(
                [
                    [
                        InlineKeyboardButton("🔄 Refresh Chart", callback_data="chart_refresh"),
                        InlineKeyboardButton("⚡ Flash 5x", callback_data="flash_quick"),
                    ],
                    [
                        InlineKeyboardButton("🧠 Flag Hard Terms", callback_data="hard_open"),
                    ],
                ]
            )
            await context.bot.send_photo(
                chat_id=query.message.chat_id,
                photo=buf,
                caption=caption,
                parse_mode="HTML",
                reply_markup=chart_markup,
                disable_notification=True,
            )
        except Exception as exc:
            logger.exception("Error en chart_refresh: %s", exc)
        return

    await query.answer()

    active = srs.get_active_challenge()
    target_terms = active.get("target_terms", []) if active else []

    if query.data == "action_hint":
        hint_text = await asyncio.to_thread(tutor.generate_hint, active)
        await send_long_message(context.bot, query.message.chat_id, hint_text, disable_notification=True)
    elif query.data == "action_peek_card":
        if not active:
            await query.message.reply_text("No active review session right now.")
            return
        step_k = str(int(active.get("step", 1)))
        card_html = str((active.get("hidden_cards") or {}).get(step_k) or "").strip()
        if not card_html:
            await query.message.reply_text("No hidden reference card for this step.")
            return
        await send_long_message(
            context.bot,
            query.message.chat_id,
            f"👁️ <b>REFERENCE CARD (PEEK)</b>\n\n{card_html}",
            disable_notification=True,
        )
    elif query.data == "action_pronounce":
        session_t_pron = str(active.get("session_type", "")) if active else ""
        if active and session_t_pron in ("shadowing_drill", "connected_speech", "micro_debate") and active.get("reference_text"):
            try:
                ref_audio = str(active.get("reference_text", "")).strip()
                cur_s = int(active.get("step", 1) or 1)
                tot_s = int(active.get("total_steps", 1) or 1)
                if session_t_pron == "shadowing_drill":
                    is_twister_s = (tot_s >= 4 and cur_s >= 3) or (tot_s == 2 and cur_s >= 2)
                    rate = "-12%" if is_twister_s else "-8%"
                    cap = (
                        f"👅 <b>TONGUE TWISTER AUDIO — STEP {cur_s}/{tot_s}</b>"
                        if is_twister_s
                        else f"🎧 <b>SHADOWING MODEL AUDIO — STEP {cur_s}/{tot_s}</b>"
                    )
                elif session_t_pron == "connected_speech":
                    rate = "+3%"
                    cap = f"🔗 <b>CONNECTED SPEECH MODEL AUDIO — STEP {cur_s}/{tot_s}</b>"
                else:
                    rate = "-4%"
                    cap = f"🎙️ <b>MICRO-DEBATE PROMPT AUDIO — STEP {cur_s}/{tot_s}</b>"
                audio_buf = await _generate_tts_bytes_async(ref_audio, rate=rate)
                accent_lbl = getattr(audio_buf, "accent_label", "")
                if accent_lbl:
                    cap = f"{cap}  <code>[{accent_lbl}]</code>"
                await _send_voice_resilient(
                    context.bot,
                    query.message.chat_id,
                    audio_buf,
                    cap,
                    disable_notification=True,
                )
            except Exception as exc:
                logger.exception("Error generando audio del reto (%s): %s", session_t_pron, exc)
                await query.message.reply_text(f"Could not generate audio: {str(exc)[:220]}")
            return
        if not target_terms:
            await query.message.reply_text("Start a session with /new or /review first.")
            return
        # En sesiones paso a paso, pronuncia solo el/los términos ya revelados hasta el paso actual
        terms_to_say = list(target_terms)
        if active and active.get("deferred_cards"):
            cur_s = int(active.get("step", 1))
            tot_s = int(active.get("total_steps", 1))
            if tot_s <= 3:
                reveal_cnt = min(len(target_terms), cur_s)
            else:
                reveal_cnt = min(len(target_terms), (cur_s + 1) // 2)
            if reveal_cnt >= 1:
                terms_to_say = target_terms[:reveal_cnt]
        try:
            source_tag = ""
            if len(terms_to_say) == 1 and " " not in terms_to_say[0].strip():
                human_buf, human_lbl = await asyncio.to_thread(fetch_human_pronunciation_audio, terms_to_say[0].strip())
                if human_buf is not None:
                    audio_buf = human_buf
                    source_tag = f"  <code>[{human_lbl}]</code>"
                else:
                    audio_buf = await _generate_tts_bytes_async(terms_to_say[0], rate="-8%")
                    lbl = getattr(audio_buf, "accent_label", "")
                    source_tag = f"  <code>[{lbl}]</code>" if lbl else ""
            else:
                tts_text = ". ... ".join(terms_to_say)
                audio_buf = await _generate_tts_bytes_async(tts_text, rate="-8%")
                lbl = getattr(audio_buf, "accent_label", "")
                source_tag = f"  <code>[{lbl}]</code>" if lbl else ""
            caption = "🔊 <b>PRONUNCIATION:</b> " + " • ".join(f"<b><u>{html.escape(t.upper())}</u></b>" for t in terms_to_say) + source_tag
            await _send_voice_resilient(
                context.bot,
                query.message.chat_id,
                audio_buf,
                caption,
                disable_notification=True,
            )
        except Exception as exc:
            logger.exception("Error generando pronunciación TTS: %s", exc)
            await query.message.reply_text(f"Could not generate audio: {exc}")
    elif query.data == "action_skip":
        if not active:
            await query.message.reply_text("No active session. Use /new, /street, or /review to start!")
            return
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except Exception:
            pass
        skip_res = _advance_skip_step_state(active)
        await asyncio.to_thread(srs.flush_cloud)
        if skip_res["outcome"] == "final_choice":
            await send_long_message(
                context.bot,
                query.message.chat_id,
                skip_res["message"],
                reply_markup=_get_final_step_choice_keyboard(),
                disable_notification=True,
            )
        elif skip_res["outcome"] == "advanced":
            await send_long_message(
                context.bot,
                query.message.chat_id,
                skip_res["message"],
                reply_markup=get_challenge_keyboard(),
                disable_notification=True,
            )
            await _send_deferred_audio(context.bot, query.message.chat_id, skip_res.get("next_audio"))
        else:
            await _send_celebration_html(
                context.bot,
                query.message.chat_id,
                skip_res["message"],
                effect_id=_TG_CELEBRATION_EFFECT_ID,
                disable_notification=True,
            )
    elif query.data == "final_step:continue":
        if not active or not active.get("awaiting_final_choice"):
            await query.message.reply_text("Step 7 is no longer pending. Use /new or /review to start a fresh session!")
            return
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except Exception:
            pass
        await _deliver_pending_final_step(context.bot, query.message.chat_id)
    elif query.data == "final_step:finish":
        if not active or not active.get("awaiting_final_choice"):
            await query.message.reply_text("Step 6 checkpoint is no longer pending.")
            return
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except Exception:
            pass
        await _finish_at_step6_checkpoint(context.bot, query.message.chat_id)
    elif query.data == "action_finish":
        if not active:
            await query.message.reply_text("No active session right now.")
            return
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except Exception:
            pass
        session_t = str(active.get("session_type", ""))
        tot_steps = int(active.get("total_steps", 0) or 0)
        s_label = _DESKTOP_SESSION_TITLES.get(session_t, "PRACTICE SESSION").upper()
        srs.clear_active_challenge(save_now=False)
        streak_days = srs.update_daily_streak()
        comp_html = _build_workout_completed_html(s_label, streak_days, total_steps=tot_steps)
        srs.append_desktop_chat(
            role="bot",
            kind="summary",
            title=f"Session Finished — {s_label.title()}",
            html=comp_html,
            save_now=False,
        )
        srs.record_desktop_feedback(
            {
                "transcription": "",
                "feedback_html": "",
                "srs_updates": [],
                "habit_events": [],
                "completed": True,
                "completion_html": comp_html,
            },
            save_now=False,
        )
        srs.save(sync_cloud=False)
        await asyncio.to_thread(srs.flush_cloud)
        await _send_celebration_html(
            context.bot,
            query.message.chat_id,
            comp_html,
            effect_id=_TG_CELEBRATION_EFFECT_ID,
            disable_notification=True,
        )


def _get_final_step_choice_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("🔥 Continue to Step 7 (Combined)", callback_data="final_step:continue")],
            [InlineKeyboardButton("🏁 Finish Here (6/6 Done)", callback_data="final_step:finish")],
        ]
    )


def _build_final_step_choice_prompt(target_terms: list[str] | None = None) -> str:
    clean_terms = [str(t).strip().upper() for t in (target_terms or []) if str(t).strip()]
    terms_html = (
        " + ".join(f"<b><u>{html.escape(t)}</u></b>" for t in clean_terms)
        if clean_terms
        else "<b><u>ALL 3 TERMS</u></b>"
    )
    return (
        "🏁 <b>STEP 6 OF 7 COMPLETED!</b>  <code>[● ● ● ● ● ● ○]</code>\n"
        "<code>───────────────</code>\n\n"
        "✅ You've finished practicing all 3 terms individually!\n\n"
        f"🔥 <b>OPTIONAL BONUS — STEP 7 (COMBINED CHALLENGE):</b>\n"
        f"Combine {terms_html} together in one cohesive 2–3 sentence response.\n\n"
        "<i>Do you want to continue with Step 7, or wrap up your session here?</i>"
    )


def _activate_pending_final_step() -> tuple[str, str]:
    """Activa el Paso 7 combinado previamente preparado en `srs` (compartido por Telegram y Desktop)."""
    active = srs.get_active_challenge()
    if not active:
        return "", ""
    pending_prompt = str(active.get("pending_final_step") or "").strip()
    pending_grammar = str(active.get("pending_final_grammar") or "").strip()
    pending_arch = str(active.get("pending_final_archetype") or "").strip()
    if not pending_prompt:
        pending_prompt = tutor.build_skip_step_prompt(
            active,
            recent_grammars=srs.get_recent_grammars(),
            term_records=srs.data.get("terms"),
            grammar_bank=srs.get_grammar_bank(),
        )
        pending_grammar = getattr(tutor, "_last_picked_grammar", "") or pending_grammar
    if pending_grammar:
        srs.record_used_grammar(pending_grammar, save_now=False)
    srs.advance_challenge_step(
        pending_prompt,
        used_grammar=pending_grammar or None,
        used_archetype=pending_arch or None,
        save_now=False,
    )
    return pending_prompt, pending_grammar


async def _deliver_pending_final_step(bot: Bot, chat_id: int) -> bool:
    pending_prompt, _ = _activate_pending_final_step()
    if not pending_prompt:
        return False
    srs.save(sync_cloud=False)
    await asyncio.to_thread(srs.flush_cloud)
    await send_long_message(
        bot,
        chat_id,
        pending_prompt,
        reply_markup=get_challenge_keyboard(),
        disable_notification=True,
    )
    return True


def _advance_skip_step_state(active: dict[str, Any]) -> dict[str, Any]:
    """Avanza/omite al siguiente paso (compartido por Telegram action_skip y API desktop/mobile)."""
    if active.get("awaiting_final_choice"):
        return {
            "outcome": "final_choice",
            "message": _build_final_step_choice_prompt(active.get("target_terms")),
        }
    cur_step = int(active.get("step", 1) or 1)
    tot_steps = int(active.get("total_steps", 1) or 1)
    session_t = str(active.get("session_type", ""))
    if cur_step < tot_steps:
        raw_skip_prompt = (
            ""
            if session_t == "shadowing_drill"
            else tutor.build_skip_step_prompt(
                active,
                recent_grammars=srs.get_recent_grammars(),
                term_records=srs.data.get("terms"),
                grammar_bank=srs.get_grammar_bank(),
            )
        )
        combined_next, next_audio, next_ref = _extract_next_step_bundle(active, raw_skip_prompt)
        if not combined_next:
            combined_next = tutor.build_skip_step_prompt(
                active,
                recent_grammars=srs.get_recent_grammars(),
                term_records=srs.data.get("terms"),
                grammar_bank=srs.get_grammar_bank(),
            )
        picked_g = (
            getattr(tutor, "_last_picked_grammar", "")
            if session_t not in ("shadowing_drill", "fluency_sprint", "micro_debate")
            else ""
        )
        picked_a = str(getattr(tutor, "_last_picked_archetype", "") or "").strip()
        if session_t == "morning_new_terms" and cur_step == 6 and tot_steps == 7:
            srs.stage_pending_final_step(
                combined_next,
                pending_grammar=picked_g or None,
                pending_archetype=picked_a or None,
                save_now=False,
            )
            srs.save(sync_cloud=False)
            return {
                "outcome": "final_choice",
                "message": _build_final_step_choice_prompt(active.get("target_terms")),
            }
        if picked_g:
            srs.record_used_grammar(picked_g, save_now=False)
        srs.advance_challenge_step(
            combined_next,
            used_grammar=picked_g or None,
            used_archetype=picked_a or None,
            next_reference_text=next_ref,
            save_now=False,
        )
        srs.save(sync_cloud=False)
        return {
            "outcome": "advanced",
            "message": combined_next,
            "next_audio": next_audio,
            "step": cur_step + 1,
            "total_steps": tot_steps,
        }

    s_label = _DESKTOP_SESSION_TITLES.get(session_t, "PRACTICE SESSION").upper()
    srs.clear_active_challenge(save_now=False)
    streak_days = srs.update_daily_streak()
    comp_html = _build_workout_completed_html(s_label, streak_days, total_steps=tot_steps)
    srs.append_desktop_chat(
        role="bot",
        kind="summary",
        title=f"Workout Completed — {s_label.title()}",
        html=comp_html,
        save_now=False,
    )
    srs.record_desktop_feedback(
        {
            "transcription": "",
            "feedback_html": "",
            "srs_updates": [],
            "habit_events": [],
            "completed": True,
            "completion_html": comp_html,
        },
        save_now=False,
    )
    srs.save(sync_cloud=False)
    return {
        "outcome": "completed",
        "message": comp_html,
    }


def _complete_step6_checkpoint_state() -> tuple[str, int]:
    """Cierra la sesión en el punto de control del Paso 6 y actualiza racha y feed desktop."""
    srs.clear_active_challenge(save_now=False)
    streak_days = srs.update_daily_streak()
    comp_html = _build_workout_completed_html("DAILY VOCABULARY", streak_days, total_steps=6)
    srs.append_desktop_chat(
        role="bot",
        kind="summary",
        title="Workout Completed — Daily Vocabulary",
        html=comp_html,
        save_now=False,
    )
    srs.record_desktop_feedback(
        {
            "transcription": "",
            "feedback_html": "",
            "srs_updates": [],
            "habit_events": [],
            "completed": True,
            "completion_html": comp_html,
        },
        save_now=False,
    )
    srs.save(sync_cloud=False)
    return comp_html, streak_days


async def _finish_at_step6_checkpoint(bot: Bot, chat_id: int) -> None:
    comp_html, _ = _complete_step6_checkpoint_state()
    await asyncio.to_thread(srs.flush_cloud)
    done_markup = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("⚡ Flash 5x", callback_data="flash_quick"),
                InlineKeyboardButton("📊 Progress Chart", callback_data="chart_refresh"),
            ]
        ]
    )
    await _send_celebration_html(
        bot,
        chat_id,
        comp_html,
        effect_id=_TG_CELEBRATION_EFFECT_ID,
        disable_notification=False,
        reply_markup=done_markup,
    )


# High Variability Phonetic Training (HVPT — Logan et al.): voces neuronales 100% verificadas US / UK / AU
_NEURAL_VOICE_POOL: list[tuple[str, str]] = [
    ("en-US-AndrewNeural", "🇺🇸 US — Andrew"),
    ("en-US-AriaNeural", "🇺🇸 US — Aria"),
    ("en-US-GuyNeural", "🇺🇸 US — Guy"),
    ("en-GB-RyanNeural", "🇬🇧 UK — Ryan"),
    ("en-GB-SoniaNeural", "🇬🇧 UK — Sonia"),
    ("en-AU-NatashaNeural", "🇦🇺 AU — Natasha"),
]
_NEURAL_VOICES = [v for v, _ in _NEURAL_VOICE_POOL]


def _generate_tts_bytes(text: str) -> io.BytesIO:
    buf = io.BytesIO()
    tts = gTTS(text=text, lang="en", tld="us")
    tts.write_to_fp(buf)
    buf.seek(0)
    buf.name = "pronunciation.mp3"
    buf.accent_label = "🌐 Standard"
    return buf


async def _generate_tts_bytes_async(text: str, rate: str = "+0%") -> io.BytesIO:
    """Genera audio neuronal con rotación HVPT de acentos (US / UK / AU), con fallback a gTTS."""
    pool = list(_NEURAL_VOICE_POOL)
    random.shuffle(pool)
    candidates = pool[:2] + [("en-US-AriaNeural", "🇺🇸 US — Aria")]
    tried: set[str] = set()
    for voice, accent_label in candidates:
        if voice in tried:
            continue
        tried.add(voice)
        try:
            async def _synthesize() -> bytes:
                comm = edge_tts.Communicate(text, voice, rate=rate)
                buf = io.BytesIO()
                async for chunk in comm.stream():
                    if chunk.get("type") == "audio":
                        buf.write(chunk["data"])
                return buf.getvalue()

            data = await asyncio.wait_for(_synthesize(), timeout=25.0)
            if len(data) > 256:
                out = io.BytesIO(data)
                out.seek(0)
                out.name = "reading.mp3"
                out.accent_label = accent_label
                return out
        except Exception as exc:
            logger.warning("edge-tts (%s) falló (%s). Probando siguiente/gTTS...", voice, exc)

    return await asyncio.to_thread(_generate_tts_bytes, text)


# -----------------------------------------------------------------------------
# Evaluación de Respuestas del Usuario (Sesión de ~5 Minutos en 3 Pasos)
# -----------------------------------------------------------------------------
_ACCIDENTAL_UTTERANCES = {
    "none",
    "null",
    "silence",
    "inaudible",
    "empty",
    "[silence]",
    "[inaudible]",
    "hola",
    "test",
    "testing",
    "ok",
    "okay",
    "yes",
    "no",
    "si",
    "sí",
    "alo",
    "aló",
    "hello",
    "hi",
    "hey",
    "you",
    "thank you",
    "thanks",
    "gracias",
}


def _is_meaningful_practice_input(text: str | None, min_words: int = 2) -> bool:
    """Verifica que el texto o transcripción de voz contenga un intento real y no un envío accidental o vacío."""
    raw = str(text or "").strip()
    if not raw:
        return False
    norm = re.sub(r"[^\w\sÀ-ÿ']", " ", raw.lower())
    norm = re.sub(r"\s+", " ", norm).strip()
    if not norm or norm in _ACCIDENTAL_UTTERANCES:
        return False
    words = re.findall(r"[A-Za-zÀ-ÿ]+", norm)
    return len(words) >= min_words


def _build_invalid_attempt_response(
    active_challenge: dict[str, Any] | None,
    user_text: str | None,
    transcription: str | None,
    is_audio: bool,
) -> dict[str, Any]:
    """
    Construye una respuesta limpia cuando el usuario envía un audio/mensaje vacío o por error,
    sin calificar 10/10, sin tocar FSRS y permitiendo responder de nuevo en el mismo paso.
    """
    cur_step = int(active_challenge.get("step", 1)) if active_challenge else 1
    cur_total = int(active_challenge.get("total_steps", 1)) if active_challenge else 1
    target_terms = list(active_challenge.get("target_terms", [])) if active_challenge else []
    target_str = ", ".join(f"<b><u>{html.escape(t.upper())}</u></b>" for t in target_terms if t) or "current prompt"
    step_label = f"STEP {cur_step}/{cur_total}" if active_challenge else "PRACTICE"
    kind_desc = "voice recording" if is_audio else "message"

    retry_html = (
        f"⚠️ <b>NO VALID ANSWER DETECTED ({step_label})</b>\n\n"
        f"• That {kind_desc} looks empty or wasn't the response needed for this challenge.\n"
        f"• <b>Active Target:</b> {target_str}\n\n"
        f"<i>Send your text or voice note again right now to continue on {step_label}!</i>"
    )

    srs.append_desktop_chat(
        role="user",
        kind="user",
        title="You",
        text=(user_text or ""),
        transcription=(transcription or ""),
        step=cur_step,
        total_steps=cur_total,
        save_now=False,
    )
    srs.append_desktop_chat(
        role="bot",
        kind="feedback",
        title=f"Retry ({step_label})",
        html=retry_html,
        step=cur_step,
        total_steps=cur_total,
        save_now=False,
    )
    toast_msg = "⚠️ No answer detected — write or record again to continue!"
    srs.record_desktop_feedback(
        {
            "transcription": transcription or "",
            "feedback_html": retry_html,
            "srs_updates": [],
            "habit_events": [],
            "completed": False,
            "completion_html": "",
            "passed": False,
            "toast_msg": toast_msg,
        },
        save_now=True,
    )
    return {
        "parts": [retry_html],
        "feedback_html": retry_html,
        "next_step_html": "",
        "next_audio": None,
        "awaiting_final_choice": False,
        "invalid_attempt": True,
        "has_next": bool(active_challenge),
        "reaction_emoji": None,
        "toast_msg": toast_msg,
        "c1_upgrade_id": "",
    }


async def _evaluate_and_save_practice(
    user_text: str | None,
    audio_bytes: bytes | None,
    voice_duration: int = 0,
) -> dict[str, Any]:
    """Evalúa texto/audio del usuario contra el reto activo, actualiza FSRS y guarda feedback para Telegram y desktop."""
    active_challenge = srs.get_active_challenge()
    session_type = active_challenge.get("session_type", "") if active_challenge else ""
    known_terms = list(srs.data.get("terms", {}).values())
    is_intraday = bool(active_challenge and active_challenge.get("is_intraday"))
    top_errors = srs.get_top_error_patterns(3)

    # 1. Validación determinista previa a la IA (audios vacíos/cortos o mensajes accidentales de 1 palabra)
    if audio_bytes is not None:
        if (voice_duration and voice_duration < 1) or len(audio_bytes) < 1200:
            return _build_invalid_attempt_response(active_challenge, user_text, "", is_audio=True)
    elif not _is_meaningful_practice_input(user_text, min_words=2):
        return _build_invalid_attempt_response(active_challenge, user_text, None, is_audio=False)

    # Lanzar Azure Speech Pronunciation Assessment en paralelo (0ms de latencia extra; solo audios <= 29s)
    azure_task: asyncio.Task | None = None
    if audio_bytes is not None and AZURE_SPEECH_KEY and (not voice_duration or voice_duration <= 29):
        azure_ref = (
            str(active_challenge.get("reference_text", "")).strip()
            if (active_challenge and session_type in ("shadowing_drill", "connected_speech"))
            else ""
        )
        azure_task = asyncio.create_task(
            asyncio.to_thread(
                assess_pronunciation_azure,
                audio_bytes,
                reference_text=azure_ref,
                api_key=AZURE_SPEECH_KEY,
                region=AZURE_SPEECH_REGION,
                duration_sec=voice_duration,
            )
        )

    if session_type == "weekly_writing":
        eval_result = await _call_with_async_retry(
            tutor.evaluate_weekly_writing,
            user_text,
            audio_bytes,
            active_challenge,
            known_terms,
            silent=True,
        )
    elif session_type == "fluency_sprint":
        eval_result = await _call_with_async_retry(
            tutor.evaluate_fluency_voice,
            user_text,
            audio_bytes,
            active_challenge,
            voice_duration,
            silent=True,
        )
    elif session_type == "shadowing_drill":
        eval_result = await _call_with_async_retry(
            tutor.evaluate_shadowing_voice,
            user_text,
            audio_bytes,
            active_challenge,
            silent=True,
        )
    elif session_type == "connected_speech":
        eval_result = await _call_with_async_retry(
            tutor.evaluate_connected_speech_response,
            user_text,
            audio_bytes,
            active_challenge,
            silent=True,
        )
    elif session_type == "micro_debate":
        eval_result = await _call_with_async_retry(
            tutor.evaluate_micro_debate,
            user_text,
            audio_bytes,
            active_challenge,
            known_terms,
            silent=True,
        )
    elif session_type == "bug_hunt":
        eval_result = await _call_with_async_retry(
            tutor.evaluate_bug_hunt_response,
            user_text,
            audio_bytes,
            active_challenge,
            silent=True,
        )
    else:
        eval_result = await _call_with_async_retry(
            tutor.evaluate_user_response,
            user_text,
            audio_bytes,
            active_challenge,
            known_terms,
            top_errors,
            recent_grammars=srs.get_recent_grammars(),
            grammar_bank=srs.get_grammar_bank(),
            silent=True,
        )

    transcription = eval_result.get("transcription")
    is_valid_attempt = bool(eval_result.get("is_valid_attempt", True))
    if audio_bytes is not None and not _is_meaningful_practice_input(transcription, min_words=2):
        is_valid_attempt = False
    if not is_valid_attempt:
        if azure_task is not None and not azure_task.done():
            azure_task.cancel()
        return _build_invalid_attempt_response(
            active_challenge,
            user_text,
            str(transcription or ""),
            is_audio=(audio_bytes is not None),
        )

    cur_step_pre = int(active_challenge.get("step", 1) or 1) if active_challenge else 1
    cur_total_pre = int(active_challenge.get("total_steps", 1) or 1) if active_challenge else 1
    is_step6_checkpoint_pre = bool(
        active_challenge
        and session_type == "morning_new_terms"
        and cur_step_pre == 6
        and cur_total_pre == 7
    )
    evaluations = eval_result.get("evaluations", [])
    error_patterns = eval_result.get("error_patterns", [])
    lt_matches = eval_result.get("languagetool_matches") or []
    grammar_bonus_used = eval_result.get("grammar_bonus_used")
    writing_metrics = eval_result.get("writing_metrics")
    feedback_message = _space_feedback_bullets(eval_result.get("feedback_message", ""))
    next_step_prompt = eval_result.get("next_step_prompt")
    next_suggested_grammar = str(eval_result.get("suggested_grammar") or "").strip()
    if next_suggested_grammar and not is_step6_checkpoint_pre:
        srs.record_used_grammar(next_suggested_grammar, save_now=False)

    error_events = srs.record_error_patterns(
        error_patterns,
        update_streaks=(session_type not in {"fluency_sprint", "shadowing_drill", "connected_speech"}),
        save_now=False,
    )
    if session_type == "connected_speech":
        srs.record_connected_speech_result(
            str(active_challenge.get("focus_rule", "cv_linking")),
            bool(eval_result.get("connected_flow_natural", False)),
            save_now=False,
        )
    verified_lt_count = sum(
        1 for m in lt_matches if m.get("category") in ("TYPOS", "CONFUSED_WORDS", "GRAMMAR")
    )
    effective_error_count = max(len(error_patterns or []), verified_lt_count)
    was_grammar_shown_for_current_step = False
    if session_type == "morning_new_terms":
        was_grammar_shown_for_current_step = cur_step_pre in (2, 4, 6, 7)
    elif session_type in ("intraday_check", "nightly_review"):
        was_grammar_shown_for_current_step = (cur_total_pre <= 3) or (cur_step_pre % 2 == 0)
    elif session_type in ("weekend_rewrite", "weekend_prepositions", "weekend_production"):
        was_grammar_shown_for_current_step = True

    srs.record_writing_telemetry(
        text_for_analysis=(user_text or transcription or ""),
        writing_metrics=writing_metrics,
        error_count=effective_error_count,
        grammar_suggested=was_grammar_shown_for_current_step,
        grammar_bonus_used=grammar_bonus_used,
        save_now=False,
    )

    streak_days = srs.update_daily_streak()

    srs_updates_lines: list[str] = []
    srs_updates_plain: list[str] = []
    for ev in evaluations:
        term_name = ev.get("term", "")
        passed = bool(ev.get("passed", False))
        rating = ev.get("rating")
        updated_rec = srs.update_term_review(
            term_name,
            passed=passed,
            is_intraday=is_intraday,
            rating=rating,
            save_now=False,
        )
        if updated_rec:
            old_i = updated_rec.get("old_interval_days", 1)
            new_i = updated_rec.get("interval_days", 1)
            next_d = updated_rec.get("next_review_date", "")
            next_pretty = srs.format_review_date_en(next_d)
            term_upper = updated_rec["term"].upper()
            leech_tag = " ⚠️Leech" if updated_rec.get("is_leech") else ""
            if passed:
                srs_updates_lines.append(
                    f"• <b><u>{term_upper}</u></b>: <code>{old_i}d</code> ➔ <code>{new_i}d</code> (Next: <code>{next_pretty}</code>){leech_tag}"
                )
                srs_updates_plain.append(f"• {term_upper}: {old_i}d -> {new_i}d (Next: {next_pretty}){leech_tag}")
            else:
                srs_updates_lines.append(
                    f"• <b><u>{term_upper}</u></b>: reset <code>{new_i}d</code> (Next: <code>{next_pretty}</code>){leech_tag}"
                )
                srs_updates_plain.append(f"• {term_upper}: short cycle {new_i}d (Next: {next_pretty}){leech_tag}")

    if not srs_updates_lines:
        srs.record_daily_activity("reviews", count=1, save_now=False)

    srs.record_practice_interaction(
        user_text=user_text,
        transcription=transcription,
        evaluations=evaluations,
        feedback_message=feedback_message,
        save_now=False,
    )

    azure_pron_result: dict[str, Any] | None = None
    if azure_task is not None:
        try:
            azure_pron_result = await azure_task
        except Exception as az_exc:
            logger.warning("Azure Speech task omitida: %s", az_exc)
            azure_pron_result = None

    if azure_pron_result:
        srs.record_pronunciation_telemetry(azure_pron_result, save_now=False)

    parts: list[str] = []
    if transcription:
        parts.append(f"🎙️ <b>TRANSCRIPT:</b>\n\n<blockquote>\"{transcription}\"</blockquote>")
    parts.append(feedback_message)
    azure_html = format_azure_pronunciation_html(azure_pron_result)
    if azure_html:
        parts.append(azure_html)

    telemetry_bullets: list[str] = []
    for ep in (error_patterns or [])[:3]:
        if isinstance(ep, dict) and ep.get("category"):
            cat_str = html.escape(str(ep.get("category", "")).strip())
            ex_str = html.escape(str(ep.get("example", "")).strip())
            telemetry_bullets.append(f"• <b>L1-Spanish Pattern:</b> <code>{cat_str}</code> ({ex_str})")
    for m in (lt_matches or [])[:3]:
        if isinstance(m, dict) and m.get("message"):
            span_str = html.escape(str(m.get("span", "")).strip())
            msg_str = html.escape(str(m.get("message", "")).strip())
            sug_list = ", ".join(html.escape(str(s)) for s in (m.get("suggestions") or [])[:2])
            fix_hint = f" ➔ <code>{sug_list}</code>" if sug_list else ""
            telemetry_bullets.append(f"• <b>Mechanics (<code>{span_str}</code>):</b> {msg_str}{fix_hint}")
    if telemetry_bullets:
        parts.append(
            "<blockquote expandable><b>🔎 MECHANICS &amp; L1-SPANISH TELEMETRY (tap to expand):</b>\n\n"
            + "\n\n".join(telemetry_bullets)
            + "</blockquote>"
        )

    habit_events: list[str] = []
    if error_events.get("newly_resolved"):
        resolved_str = ", ".join(error_events["newly_resolved"])
        parts.append(f"🎉 <b>HABIT MASTERED:</b> Zero <code>{resolved_str}</code> errors for 5 straight sessions!")
        habit_events.append(f"🎉 HABIT MASTERED: Zero {resolved_str} errors for 5 straight sessions!")
    elif error_events.get("relapsed"):
        relapsed_str = ", ".join(error_events["relapsed"])
        parts.append(f"🔁 <b>PATTERN WATCH:</b> <code>{relapsed_str}</code> resurfaced.")
        habit_events.append(f"🔁 PATTERN WATCH: {relapsed_str} resurfaced.")

    c1_upgrade_text = (
        _extract_c1_upgrade_text(feedback_message)
        if session_type not in {"shadowing_drill", "connected_speech"}
        else ""
    )
    c1_upgrade_id = srs.save_c1_upgrade(c1_upgrade_text, save_now=False) if c1_upgrade_text else ""

    cur_step = int(active_challenge.get("step", 1)) if active_challenge else 1
    cur_total = int(active_challenge.get("total_steps", 1)) if active_challenge else 1
    srs.append_desktop_chat(
        role="user",
        kind="user",
        title="You",
        text=(user_text or ""),
        transcription=(transcription or ""),
        step=cur_step,
        total_steps=cur_total,
        save_now=False,
    )
    srs.append_desktop_chat(
        role="bot",
        kind="feedback",
        title=f"Tutor Feedback (Step {cur_step}/{cur_total})" if active_challenge else "Tutor Feedback",
        html=feedback_message,
        step=cur_step,
        total_steps=cur_total,
        srs_updates=srs_updates_plain,
        habit_events=habit_events,
        c1_upgrade_text=c1_upgrade_text,
        save_now=False,
    )

    if active_challenge and cur_step < cur_total and session_type != "shadowing_drill" and not str(next_step_prompt or "").strip():
        next_step_prompt = tutor.build_skip_step_prompt(
            active_challenge,
            recent_grammars=srs.get_recent_grammars(),
            term_records=srs.data.get("terms"),
            grammar_bank=srs.get_grammar_bank(),
        )
        if not next_suggested_grammar:
            next_suggested_grammar = str(getattr(tutor, "_last_picked_grammar", "") or "").strip()
            if next_suggested_grammar and not (session_type == "morning_new_terms" and cur_step == 6 and cur_total == 7):
                srs.record_used_grammar(next_suggested_grammar, save_now=False)

    combined_next_html, next_audio_spec, next_ref_text = (
        _extract_next_step_bundle(active_challenge, next_step_prompt)
        if (active_challenge and cur_step < cur_total)
        else ("", None, None)
    )
    is_step6_checkpoint = bool(
        active_challenge
        and session_type == "morning_new_terms"
        and cur_step == 6
        and cur_total == 7
        and combined_next_html
    )
    final_choice_html = ""
    if is_step6_checkpoint:
        updated_challenge = srs.stage_pending_final_step(
            combined_next_html,
            pending_grammar=next_suggested_grammar or None,
            pending_archetype=str(eval_result.get("challenge_archetype") or "").strip() or None,
            save_now=False,
        )
        final_choice_html = _build_final_step_choice_prompt(active_challenge.get("target_terms"))
        has_next = True
    else:
        updated_challenge = (
            srs.advance_challenge_step(
                combined_next_html,
                used_grammar=next_suggested_grammar or None,
                used_archetype=str(eval_result.get("challenge_archetype") or "").strip() or None,
                next_reference_text=next_ref_text,
                save_now=False,
            )
            if active_challenge
            else None
        )
        has_next = bool(updated_challenge and combined_next_html)

    feedback_block_html = "\n\n".join(parts)
    completion_html = ""
    if is_step6_checkpoint:
        parts.append(f"\n<!-- SPLIT -->\n{final_choice_html}")
    elif has_next:
        parts.append(f"\n<!-- SPLIT -->\n{combined_next_html}")
    else:
        session_label = _DESKTOP_SESSION_TITLES.get(session_type, "PRACTICE SESSION").upper()
        completion_html = _build_workout_completed_html(
            session_label=session_label,
            streak_days=streak_days,
            srs_updates_lines=srs_updates_lines,
            total_steps=cur_total,
        )
        parts.extend(["\n<!-- SPLIT -->", completion_html])
        srs.append_desktop_chat(
            role="bot",
            kind="summary",
            title=f"Workout Completed — {session_label.title()}",
            html=completion_html,
            srs_updates=srs_updates_plain,
            save_now=False,
        )

    any_passed = (not evaluations) or any(bool(ev.get("passed", False)) for ev in evaluations)
    got_easy = any(ev.get("rating") == 4 for ev in evaluations)
    if not has_next or error_events.get("newly_resolved"):
        reaction_emoji = "🎉"
    elif grammar_bonus_used or got_easy:
        reaction_emoji = "🔥"
    elif any_passed:
        reaction_emoji = "👍"
    else:
        reaction_emoji = None

    toast_msg = ""
    if not has_next:
        toast_msg = "🏆 Session Complete! Progress saved."
    elif error_events.get("newly_resolved"):
        toast_msg = "🎉 Habit Mastered!"
    elif grammar_bonus_used:
        toast_msg = "🔥 Grammar Bonus Applied!"
    elif got_easy:
        toast_msg = "🔥 Easy Recall!"
    elif any_passed:
        toast_msg = "✅ Step Passed!"

    srs.record_desktop_feedback(
        {
            "transcription": transcription or "",
            "feedback_html": feedback_message,
            "srs_updates": srs_updates_plain,
            "habit_events": habit_events,
            "completed": not has_next,
            "completion_html": completion_html,
            "passed": any_passed,
            "toast_msg": toast_msg,
            "c1_upgrade_text": c1_upgrade_text,
        },
        save_now=False,
    )
    srs.save(sync_cloud=False)
    await asyncio.to_thread(srs.flush_cloud)
    return {
        "parts": parts,
        "feedback_html": feedback_block_html,
        "next_step_html": "" if is_step6_checkpoint else (combined_next_html if has_next else ""),
        "next_audio": None if is_step6_checkpoint else (next_audio_spec if has_next else None),
        "awaiting_final_choice": is_step6_checkpoint,
        "final_choice_html": final_choice_html,
        "completion_html": completion_html,
        "has_next": has_next,
        "reaction_emoji": reaction_emoji,
        "toast_msg": toast_msg,
        "c1_upgrade_id": c1_upgrade_id,
    }


async def _send_practice_response_telegram(
    bot: Bot,
    chat_id: int,
    res: dict[str, Any],
    *,
    user_message_id: int | None = None,
) -> None:
    """Envía a Telegram feedback, audio C1, paso siguiente o celebración usando el resultado de evaluación."""
    if user_message_id and res.get("reaction_emoji"):
        await _react_to_message(bot, chat_id, user_message_id, res["reaction_emoji"])
    if res.get("invalid_attempt"):
        await send_long_message(
            bot,
            chat_id,
            "\n\n".join(res.get("parts") or []),
            reply_markup=get_challenge_keyboard() if res.get("has_next") else None,
        )
        return
    c1_uid = str(res.get("c1_upgrade_id") or "").strip()
    c1_markup = (
        InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("🔊 Audio C1 Upgrade", callback_data=f"c1audio:{c1_uid}"),
                    InlineKeyboardButton("🔊 Pronounce Terms", callback_data="action_pronounce"),
                ]
            ]
        )
        if c1_uid
        else None
    )
    fin_effect = _TG_FIRE_EFFECT_ID if res.get("reaction_emoji") == "🔥" else _TG_CELEBRATION_EFFECT_ID
    fb_html = str(res.get("feedback_html") or "").strip()
    nxt_html = str(res.get("next_step_html") or "").strip()
    joined_all = "\n\n".join(res.get("parts") or [])
    split_chunks = [c.strip() for c in joined_all.split("<!-- SPLIT -->") if c.strip()]
    if res.get("awaiting_final_choice"):
        if fb_html:
            await send_long_message(bot, chat_id, fb_html, reply_markup=c1_markup)
        await send_long_message(
            bot,
            chat_id,
            str(res.get("final_choice_html") or _build_final_step_choice_prompt()),
            reply_markup=_get_final_step_choice_keyboard(),
        )
    elif res.get("has_next"):
        if fb_html and nxt_html:
            await send_long_message(bot, chat_id, fb_html, reply_markup=c1_markup)
            await send_long_message(
                bot,
                chat_id,
                nxt_html,
                reply_markup=get_challenge_keyboard(),
            )
        elif len(split_chunks) >= 2 and c1_markup:
            await send_long_message(
                bot,
                chat_id,
                "\n<!-- SPLIT -->\n".join(split_chunks[:-1]),
                reply_markup=c1_markup,
            )
            await send_long_message(
                bot,
                chat_id,
                split_chunks[-1],
                reply_markup=get_challenge_keyboard(),
            )
        else:
            await send_long_message(
                bot,
                chat_id,
                joined_all,
                reply_markup=get_challenge_keyboard(),
            )
        await _send_deferred_audio(bot, chat_id, res.get("next_audio"))
    else:
        done_markup = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("⚡ Flash 5x", callback_data="flash_quick"),
                    InlineKeyboardButton("📊 Progress Chart", callback_data="chart_refresh"),
                ]
            ]
        )
        if len(split_chunks) >= 2:
            await send_long_message(
                bot,
                chat_id,
                "\n<!-- SPLIT -->\n".join(split_chunks[:-1]),
                reply_markup=c1_markup,
            )
            await _send_celebration_html(
                bot,
                chat_id,
                split_chunks[-1],
                effect_id=fin_effect,
                disable_notification=False,
                reply_markup=done_markup,
            )
        else:
            await _send_celebration_html(
                bot,
                chat_id,
                joined_all,
                effect_id=fin_effect,
                disable_notification=False,
                reply_markup=done_markup,
            )


async def handle_user_practice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    1. Si el usuario había tocado /add, /topic, /grammar o /lookup en el menú, procesa esa acción.
    2. De lo contrario, evalúa su respuesta y continúa la sesión activa hasta finalizar.
    """
    if not update.message:
        return

    user_text: str | None = update.message.text

    # Si estaba esperando que escribiera la palabra después de tocar /add en el menú:
    if user_text and context.user_data.get("awaiting_custom_word"):
        context.user_data["awaiting_custom_word"] = False
        await _enqueue_words_and_reply(update, context, user_text)
        return

    # Si estaba esperando que escribiera un tema después de tocar /topic en el menú:
    if user_text and context.user_data.get("awaiting_custom_topic"):
        context.user_data["awaiting_custom_topic"] = False
        await _enqueue_topics_and_reply(update, context, user_text)
        return

    # Si estaba esperando que escribiera una estructura gramatical después de tocar /grammar:
    if user_text and context.user_data.get("awaiting_grammar_topic"):
        context.user_data["awaiting_grammar_topic"] = False
        await _teach_and_save_grammar(update, context, user_text)
        return

    # Si estaba esperando una palabra para /lookup:
    if user_text and context.user_data.get("awaiting_lookup_word"):
        context.user_data["awaiting_lookup_word"] = False
        await _send_lookup_reply(update, context, user_text)
        return

    # Si terminó el Paso 6/7 de /new y está decidiendo si continuar con el Paso 7 combinado o finalizar:
    active_now = srs.get_active_challenge()
    if active_now and active_now.get("awaiting_final_choice"):
        clean_reply = re.sub(r"[^\wáéíóúüñ\s]", "", (user_text or "").strip().lower()).strip()
        yes_tokens = {"si", "sí", "yes", "y", "ok", "dale", "vamos", "claro", "continue", "continuar", "seguir", "step 7", "paso 7", "7", "go"}
        no_tokens = {"no", "n", "finish", "finalizar", "terminar", "done", "stop", "listo", "hasta ahi", "hasta ahí", "aqui", "aquí", "end"}
        if clean_reply in yes_tokens:
            await _deliver_pending_final_step(context.bot, update.effective_chat.id)
            return
        if clean_reply in no_tokens:
            await _finish_at_step6_checkpoint(context.bot, update.effective_chat.id)
            return
        await send_long_message(
            context.bot,
            update.effective_chat.id,
            _build_final_step_choice_prompt(active_now.get("target_terms")),
            reply_markup=_get_final_step_choice_keyboard(),
            disable_notification=True,
        )
        return

    audio_bytes: bytes | None = None
    voice_duration: int = 0
    is_audio_msg = bool(update.message.voice or update.message.audio)
    status_msg = await update.message.reply_text(
        "Analyzing your voice response..." if is_audio_msg else "Evaluating your response...",
        disable_notification=True,
    )

    try:
        if is_audio_msg:
            media = update.message.voice or update.message.audio
            voice_duration = int(getattr(media, "duration", 0) or 0)
            tg_file = await context.bot.get_file(media.file_id)
            raw_bytearray = await tg_file.download_as_bytearray()
            audio_bytes = bytes(raw_bytearray)

        res = await _evaluate_and_save_practice(
            user_text=user_text,
            audio_bytes=audio_bytes,
            voice_duration=voice_duration,
        )
        context.user_data.pop("pending_retry_eval", None)
        try:
            await status_msg.delete()
        except Exception:
            pass
        await _send_practice_response_telegram(
            context.bot,
            update.effective_chat.id,
            res,
            user_message_id=update.message.message_id,
        )
    except Exception as exc:
        logger.exception("Error evaluando respuesta del usuario: %s", exc)
        if audio_bytes is not None or user_text:
            context.user_data["pending_retry_eval"] = {
                "user_text": user_text,
                "audio_bytes": audio_bytes,
                "voice_duration": voice_duration,
            }
            retry_markup = InlineKeyboardMarkup([
                [InlineKeyboardButton("🔄 Reintentar evaluación", callback_data="retry_eval")]
            ])
            await status_msg.edit_text(
                "⚠️ <b>Los modelos de IA estuvieron ocupados durante los 5 min de reintentos.</b>\n\n"
                "<i>Tu respuesta quedó guardada intacta. Puedes pulsar abajo para reintentar la evaluación:</i>",
                parse_mode="HTML",
                reply_markup=retry_markup,
            )
        else:
            await status_msg.edit_text(
                "⚠️ No se pudo descargar tu nota de voz. Reenvíala de nuevo por favor."
            )


# -----------------------------------------------------------------------------
# Configuración de APScheduler y Menú Nativo de Telegram en post_init
# -----------------------------------------------------------------------------
async def post_init(application: Application) -> None:
    global MAIN_EVENT_LOOP, BOT_APP
    MAIN_EVENT_LOOP = asyncio.get_running_loop()
    BOT_APP = application
    await application.bot.set_my_commands(
        [
            BotCommand("new", "Start a 15-min session with 3 new words"),
            BotCommand("street", "Real-life native English (anger, dating, banter & slang)"),
            BotCommand("review", "Start a 4-step spaced review session"),
            BotCommand("flash", "Lightning 5-card quick review (Again/Hard/Good/Easy)"),
            BotCommand("weak", "5-question Rescue Drill for leeches & ES->EN traps"),
            BotCommand("hard", "Multi-select hard terms to study again with priority"),
            BotCommand("lookup", "Instant bank lookup (0 AI calls, with audio)"),
            BotCommand("chart", "Visual 4-panel performance dashboard"),
            BotCommand("words", "List all learned words (tap to reveal Spanish)"),
            BotCommand("read", "Generate reading article + neural audio + MCQ quiz"),
            BotCommand("listen", "Listening-First challenge (audio + quiz before text)"),
            BotCommand("fluent", "2-step 4-3-2 Fluency Sprint voice drill"),
            BotCommand("debate", "2-turn Hot Take Micro-Debate (voice/text)"),
            BotCommand("bugs", "Hunt Your Own Bug (fix your real ES->EN traps)"),
            BotCommand("shadow", "4-step ES->EN Shadowing & Tongue Twisters"),
            BotCommand("link", "Connected speech linking & reductions lab"),
            BotCommand("grammar", "Learn a grammar structure & save for readings"),
            BotCommand("topic", "Add/view/remove topics in your reading bank"),
            BotCommand("write", "Weekly rigorous writing challenge"),
            BotCommand("add", "Queue your own words to study progressively"),
            BotCommand("check", "Quick midday recall"),
            BotCommand("stats", "Intuitive performance overview & schedule"),
            BotCommand("rewrite", "Weekend rewrite practice (3 steps)"),
            BotCommand("quiz", "10-question daily contextual recall quiz (A-D)"),
            BotCommand("mix", "10-question adaptive mix (Context, Preps, Traps, C1)"),
            BotCommand("production", "Active recall practice (3 steps)"),
            BotCommand("schedule", "View & edit automated schedules"),
            BotCommand("dayoff", "Take a day off (protect streak & spread reviews)"),
            BotCommand("start", "Show bot status & schedule"),
        ]
    )

    _sync_dynamic_scheduler(application)

    scheduler.start()
    logger.info("APScheduler y menú de comandos iniciados en zona horaria America/Bogota (UTC-5).")


async def _global_error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    global LAST_BOT_ERROR
    err = context.error
    logger.exception("Error no capturado en Telegram handler: %s", err, exc_info=err)
    LAST_BOT_ERROR = {
        "error": f"{type(err).__name__}: {err}"[:250] if err else "unknown",
        "ts": datetime.now(BOGOTA_TZ).isoformat(),
    }


def _is_authorized_telegram_update(update: Update) -> bool:
    """Verifica que el mensaje/callback de Telegram pertenezca al usuario/chat propietario configurado."""
    if not TELEGRAM_CHAT_ID:
        return False
    chat = update.effective_chat
    user = update.effective_user
    chat_ok = chat is not None and str(chat.id) == TELEGRAM_CHAT_ID
    user_ok = user is not None and str(user.id) == TELEGRAM_CHAT_ID
    return chat_ok or user_ok


async def _enforce_telegram_auth(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if _is_authorized_telegram_update(update):
        return
    chat = update.effective_chat
    user = update.effective_user
    logger.warning(
        "Acceso Telegram no autorizado bloqueado (chat_id=%s, user_id=%s).",
        chat.id if chat else None,
        user.id if user else None,
    )
    if update.callback_query:
        try:
            await update.callback_query.answer("Unauthorized.", show_alert=False)
        except Exception:
            pass
    raise ApplicationHandlerStop


def main() -> None:
    if not TELEGRAM_BOT_TOKEN:
        raise RuntimeError("Falta TELEGRAM_BOT_TOKEN en el archivo .env o variables de entorno.")

    start_health_server_if_needed()

    app = (
        Application.builder()
        .token(TELEGRAM_BOT_TOKEN)
        .read_timeout(30)
        .write_timeout(30)
        .connect_timeout(20)
        .pool_timeout(20)
        .post_init(post_init)
        .build()
    )
    app.add_error_handler(_global_error_handler)
    app.add_handler(TypeHandler(Update, _enforce_telegram_auth), group=-1)

    app.add_handler(CommandHandler(["start", "help"], cmd_start))
    app.add_handler(CommandHandler("new", cmd_new))
    app.add_handler(CommandHandler(["street", "raw"], cmd_street))
    app.add_handler(CommandHandler("check", cmd_check))
    app.add_handler(CommandHandler("review", cmd_review))
    app.add_handler(CommandHandler(["flash", "cards", "flat"], cmd_flash))
    app.add_handler(CommandHandler("weak", cmd_weak))
    app.add_handler(CommandHandler(["hard", "checkin"], cmd_hard))
    app.add_handler(CommandHandler(["lookup", "find"], cmd_lookup))
    app.add_handler(CommandHandler("chart", cmd_chart))
    app.add_handler(CommandHandler("rewrite", cmd_rewrite))
    app.add_handler(CommandHandler("quiz", cmd_quiz))
    app.add_handler(CommandHandler(["mix", "preps"], cmd_mix))
    app.add_handler(CommandHandler("production", cmd_production))
    app.add_handler(CommandHandler("words", cmd_words))
    app.add_handler(CommandHandler("read", cmd_read))
    app.add_handler(CommandHandler("listen", cmd_listen))
    app.add_handler(CommandHandler("fluent", cmd_fluent))
    app.add_handler(CommandHandler("debate", cmd_debate))
    app.add_handler(CommandHandler("bugs", cmd_bugs))
    app.add_handler(CommandHandler("shadow", cmd_shadow))
    app.add_handler(CommandHandler("link", cmd_link))
    app.add_handler(CommandHandler("grammar", cmd_grammar))
    app.add_handler(CommandHandler("topic", cmd_topic))
    app.add_handler(CommandHandler("write", cmd_write))
    app.add_handler(CommandHandler("add", cmd_add))
    app.add_handler(CommandHandler("stats", cmd_stats))
    app.add_handler(CommandHandler("schedule", cmd_schedule))
    app.add_handler(CommandHandler(["dayoff", "freeze"], cmd_dayoff))

    app.add_handler(CallbackQueryHandler(handle_button_click))
    app.add_handler(MessageHandler((filters.TEXT & ~filters.COMMAND) | filters.VOICE | filters.AUDIO, handle_user_practice))

    logger.info("Bot de Inglés C1 SRS iniciado y escuchando mensajes...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
