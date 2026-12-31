"""
Motor de Repetición Espaciada (SRS) para Inglés C1.
Gestiona el ciclo de vida de cada término según la curva del olvido:
Intervalos: 1 -> 3 -> 7 -> 14 -> 30 -> 60 días.
Soporta persistencia en la nube con GitHub Gist privado, Google Sheets o JSON local.
"""

from __future__ import annotations

import base64
import difflib
import functools
import html
import json
import logging
import math
import os
import random
import re
import tempfile
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytz
import requests

logger = logging.getLogger(__name__)

BOGOTA_TZ = pytz.timezone("America/Bogota")
INTERVAL_LADDER = [1, 3, 7, 14, 30, 60]
ERROR_EXTINCTION_STREAK = 5
_EN_WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_EN_WEEKDAYS_SHORT = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_EN_MONTHS_SHORT = ("", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
CONNECTOR_SUBTYPES = (
    "Sentence Starter",
    "Linking / Transition Word",
    "Discourse Marker",
)
CONNECTED_SPEECH_RULES = (
    "cv_linking",
    "weak_forms",
    "flapping",
    "elision",
    "assimilation",
)
_DISCOURSE_CONNECTORS = (
    "although",
    "even though",
    "though",
    "however",
    "nevertheless",
    "nonetheless",
    "despite",
    "in spite of",
    "whereas",
    "while",
    "therefore",
    "consequently",
    "moreover",
    "furthermore",
    "meanwhile",
    "instead",
    "unless",
    "because",
    "since",
    "as a result",
    "on the other hand",
    "in contrast",
)
GIST_FILENAME = "srs_data.json"


def _synchronized(method):
    """Serializa el acceso a `SRSManager.data` con `RLock` entre hilos HTTP y corrutinas."""

    @functools.wraps(method)
    def _wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)

    return _wrapper


class SRSManager:
    """Administra la memoria a largo plazo de términos C1 y el estado del reto activo."""

    @staticmethod
    def _sentence_case(text: Any) -> str:
        """Normaliza a mayúscula inicial conservando nombres propios, siglas y el pronombre inglés 'I'."""
        s = " ".join(str(text or "").split()).strip()
        if not s:
            return ""
        s = re.sub(r"(^|[\s(\"'“‘\[])i(?=$|[\s.,!?;:\)\"'”’\]])", r"\1I", s)
        s = re.sub(r"(^|[\s(\"'“‘\[])i('(m|ve|ll|d))\b", r"\1I\2", s, flags=re.IGNORECASE)
        if not re.match(r"^\[\s*_+\s*\]", s):
            m = re.search(r"[a-zA-ZáéíóúüñÁÉÍÓÚÜÑ]", s)
            if m:
                idx = m.start()
                s = s[:idx] + s[idx].upper() + s[idx + 1 :]
        return s

    @staticmethod
    def _default_skill_tracker() -> dict[str, Any]:
        return {
            "sessions": [],
            "ema": {
                "spelling": None,
                "naturalness": None,
                "cohesion": None,
                "guiraud_index": None,
                "error_rate_per_100w": None,
            },
            "grammar_bonus_attempts": 0,
            "grammar_bonus_hits": 0,
            "connected_speech": {rule: {"attempts": 0, "natural_hits": 0} for rule in CONNECTED_SPEECH_RULES},
        }

    def _ensure_skill_tracker(self) -> dict[str, Any]:
        tracker = self.data.get("skill_tracker")
        if not isinstance(tracker, dict):
            tracker = self._default_skill_tracker()
            self.data["skill_tracker"] = tracker
        if not isinstance(tracker.get("sessions"), list):
            tracker["sessions"] = []
        if not isinstance(tracker.get("ema"), dict):
            tracker["ema"] = self._default_skill_tracker()["ema"]
        for key in ("spelling", "naturalness", "cohesion", "guiraud_index", "error_rate_per_100w"):
            tracker["ema"].setdefault(key, None)
        tracker.setdefault("grammar_bonus_attempts", 0)
        tracker.setdefault("grammar_bonus_hits", 0)
        if not isinstance(tracker.get("connected_speech"), dict):
            tracker["connected_speech"] = {}
        for rule in CONNECTED_SPEECH_RULES:
            entry = tracker["connected_speech"].get(rule)
            if not isinstance(entry, dict):
                tracker["connected_speech"][rule] = {"attempts": 0, "natural_hits": 0}
            else:
                entry.setdefault("attempts", 0)
                entry.setdefault("natural_hits", 0)
        return tracker

    @staticmethod
    def _update_ema_map(ema: dict[str, Any], updates: dict[str, float | None], alpha: float = 0.25) -> None:
        for key, value in updates.items():
            if value is None:
                continue
            prev = ema.get(key)
            ema[key] = round(value if prev is None else (float(prev) * (1.0 - alpha) + value * alpha), 2)

    @classmethod
    def _default_data_template(cls) -> dict[str, Any]:
        return {
            "terms": {},  # key: term.lower() -> dict con metadatos SRS
            "custom_queue": [],  # palabras agregadas por el usuario para estudiar progresivamente
            "custom_topics": [],  # banco de temas agregados por el usuario para lecturas aleatorias (/topic)
            "grammar_bank": [],  # estructuras gramaticales estudiadas (/grammar) para usar en lecturas
            "active_challenge": None,  # reto actual esperando respuesta del usuario
            "reading_quiz": None,  # cuestionario activo de comprensión lectora (opción múltiple)
            "vocab_quiz": None,  # cuestionario contextual de vocabulario por botones (/quiz)
            "pending_reading_articles": {},  # textos completos de lecturas listening-first
            "last_reading_topic": "",  # último tema leído (para evitar repeticiones seguidas)
            "recent_reading_topics": [],  # últimos 18 temas leídos/escuchados (anti-repetición real)
            "last_reading_terms": [],  # términos usados en lecturas recientes (para rotación aleatoria)
            "recent_grammars": [],  # últimas 42 estructuras gramaticales B2/C1/C2 sugeridas (anti-repetición)
            "connector_subtype_idx": 0,  # sub-rotación interna: Sentence Starter -> Linking -> Discourse Marker
            "new_category_deck": [],  # mazo barajado persistente para /new (garantiza estudiar 100% de las 10 categorías)
            "street_category_deck": [],  # mazo barajado persistente para /street (garantiza 100% de categorías incl. 🟡 y 🔴)
            "daily_activity": {},  # conteo diario YYYY-MM-DD para /stats y /chart (últimos 60 días)
            "hard_checkin": None,  # sesión interactiva del check-in semanal de términos difíciles (/hard)
            "error_bank": {},  # banco contrastivo ES->EN de errores recurrentes detectados
            "skill_tracker": cls._default_skill_tracker(),  # métricas CAF, EMA y progreso longitudinal
            "history_log": [],  # resumen de sesiones recientes
            "streak": {"current": 0, "best": 0, "last_date": ""},
        }

    @classmethod
    def _normalize_loaded_data(cls, loaded: Any) -> dict[str, Any] | None:
        """Valida la estructura cargada, rellena claves faltantes y normaliza claves de términos a minúsculas."""
        if not isinstance(loaded, dict):
            return None
        raw_terms = loaded.get("terms")
        if not isinstance(raw_terms, dict):
            return None

        base = cls._default_data_template()
        for k, v in loaded.items():
            if k != "terms":
                base[k] = v

        norm_terms: dict[str, dict[str, Any]] = {}
        for raw_k, rec in raw_terms.items():
            if not isinstance(rec, dict):
                continue
            term_display = str(rec.get("term") or raw_k or "").strip()
            norm_k = term_display.lower()
            if not norm_k:
                continue
            rec_copy = dict(rec)
            rec_copy["term"] = term_display
            prev = norm_terms.get(norm_k)
            if prev is None:
                norm_terms[norm_k] = rec_copy
            else:
                prev_score = (int(prev.get("reviews_count", 0) or 0), str(prev.get("last_reviewed", "") or ""))
                new_score = (int(rec_copy.get("reviews_count", 0) or 0), str(rec_copy.get("last_reviewed", "") or ""))
                if new_score >= prev_score:
                    norm_terms[norm_k] = rec_copy

        base["terms"] = norm_terms
        if not isinstance(base.get("streak"), dict):
            base["streak"] = {"current": 0, "best": 0, "last_date": ""}
        return base

    def _has_cloud_backend(self) -> bool:
        return bool((self.gist_id and self.github_token) or self._gsheet is not None)

    def __init__(self, storage_path: str = "srs_data.json") -> None:
        self._lock = threading.RLock()
        self._cloud_lock = threading.Lock()
        self._save_seq = 0
        self._last_uploaded_seq = 0
        self._pending_cloud_payload: str | None = None
        self._pending_cloud_seq = 0
        self.storage_path = Path(storage_path)
        self.data: dict[str, Any] = self._default_data_template()
        self.gist_id = os.getenv("GITHUB_GIST_ID", "").strip()
        self.github_token = os.getenv("GITHUB_TOKEN", "").strip()
        self.last_sync_status = "init"
        self._gsheet = None
        self._init_google_sheets_if_configured()
        self.load()

    # -------------------------------------------------------------------------
    # Utilidades de Fechas en Inglés (Nombre del Día + Fecha Exacta)
    # -------------------------------------------------------------------------
    @staticmethod
    def format_review_date_en(
        date_str: str | None,
        *,
        include_relative: bool = False,
        short_weekday: bool = False,
    ) -> str:
        """Formatea 'YYYY-MM-DD' en inglés con día y fecha exacta (ej. 'Wednesday, Nov 25, 2026')."""
        raw = str(date_str or "").strip()
        if not raw:
            return "—"
        try:
            d = datetime.strptime(raw[:10], "%Y-%m-%d").date()
        except ValueError:
            return raw
        wday = _EN_WEEKDAYS_SHORT[d.weekday()] if short_weekday else _EN_WEEKDAYS[d.weekday()]
        base = f"{wday}, {_EN_MONTHS_SHORT[d.month]} {d.day}, {d.year}"
        if not include_relative:
            return base
        today = datetime.now(BOGOTA_TZ).date()
        diff = (d - today).days
        if diff < 0:
            return f"Overdue — {base} ({abs(diff)}d ago)"
        if diff == 0:
            return f"Today — {base}"
        if diff == 1:
            return f"Tomorrow — {base} (+1d)"
        return f"{base} (in {diff}d)"

    @classmethod
    def get_tomorrow_review_date_en(cls) -> str:
        """Devuelve la fecha exacta en inglés del próximo repaso (+1 día) para términos recién introducidos."""
        tomorrow = (datetime.now(BOGOTA_TZ).date() + timedelta(days=1)).strftime("%Y-%m-%d")
        return cls.format_review_date_en(tomorrow, include_relative=True)

    # -------------------------------------------------------------------------
    # Persistencia (GitHub Gist privado + Google Sheets + JSON local)
    # -------------------------------------------------------------------------
    def _init_google_sheets_if_configured(self) -> None:
        """Inicializa Google Sheets si GOOGLE_CREDENTIALS_JSON y GOOGLE_SHEET_ID existen."""
        creds_json = os.getenv("GOOGLE_CREDENTIALS_JSON")
        sheet_id = os.getenv("GOOGLE_SHEET_ID")
        if not creds_json or not sheet_id:
            return
        try:
            import gspread
            from google.oauth2.service_account import Credentials

            creds_dict = json.loads(creds_json)
            scopes = [
                "https://www.googleapis.com/auth/spreadsheets",
                "https://www.googleapis.com/auth/drive",
            ]
            credentials = Credentials.from_service_account_info(creds_dict, scopes=scopes)
            client = gspread.authorize(credentials)
            self._gsheet = client.open_by_key(sheet_id).sheet1
            logger.info("Conectado exitosamente a Google Sheets para persistencia en la nube.")
        except Exception as exc:
            logger.warning("No se pudo conectar a Google Sheets (%s). Usando alternativa.", exc)
            self._gsheet = None

    def _today_str(self) -> str:
        return datetime.now(BOGOTA_TZ).strftime("%Y-%m-%d")

    def _now_iso(self) -> str:
        return datetime.now(BOGOTA_TZ).isoformat()

    def _gist_headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.github_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def load(self) -> None:
        """Carga los datos desde GitHub Gist, Google Sheets o el archivo JSON local de forma segura y thread-safe."""
        with self._cloud_lock:
            gist_configured = bool(self.gist_id and self.github_token)
            gsheet_configured = self._gsheet is not None
            cloud_configured = gist_configured or gsheet_configured
            cloud_failed = False

            # 1. Intentar cargar desde GitHub Gist privado
            if gist_configured:
                try:
                    resp = requests.get(
                        f"https://api.github.com/gists/{self.gist_id}",
                        headers=self._gist_headers(),
                        timeout=15,
                    )
                    if resp.status_code == 200:
                        files = resp.json().get("files", {})
                        f_info = files.get(GIST_FILENAME)
                        if isinstance(f_info, dict):
                            content = f_info.get("content") or ""
                            if f_info.get("truncated") and f_info.get("raw_url"):
                                raw_resp = requests.get(
                                    str(f_info["raw_url"]),
                                    headers=self._gist_headers(),
                                    timeout=15,
                                )
                                if raw_resp.status_code == 200:
                                    content = raw_resp.text
                            if content:
                                loaded = self._normalize_loaded_data(json.loads(content))
                                if loaded is not None:
                                    with self._lock:
                                        self.data = loaded
                                        self.last_sync_status = f"OK (Gist loaded {self._now_iso()})"
                                    logger.info(
                                        "Datos SRS cargados desde GitHub Gist (%d términos).",
                                        len(loaded.get("terms", {})),
                                    )
                                    return
                    cloud_failed = True
                    with self._lock:
                        self.last_sync_status = f"WARN (Gist HTTP {resp.status_code} on load)"
                except Exception as exc:
                    cloud_failed = True
                    with self._lock:
                        self.last_sync_status = f"ERR (Gist load: {exc})"
                    logger.warning("Error leyendo GitHub Gist (%s). Intentando alternativa.", exc)

            # 2. Intentar cargar desde Google Sheets
            if gsheet_configured and self._gsheet is not None:
                try:
                    raw = self._gsheet.acell("A1").value
                    if raw:
                        loaded = self._normalize_loaded_data(json.loads(raw))
                        if loaded is not None:
                            with self._lock:
                                self.data = loaded
                                self.last_sync_status = f"OK (Sheets loaded {self._now_iso()})"
                            logger.info(
                                "Datos SRS cargados desde Google Sheets (%d términos).",
                                len(loaded.get("terms", {})),
                            )
                            return
                except Exception as exc:
                    cloud_failed = True
                    with self._lock:
                        self.last_sync_status = f"ERR (Sheets load: {exc})"
                    logger.warning("Error leyendo Google Sheets (%s). Intentando JSON local.", exc)

            # 3. Cargar desde JSON local
            if self.storage_path.exists():
                try:
                    with open(self.storage_path, "r", encoding="utf-8") as f:
                        loaded = self._normalize_loaded_data(json.load(f))
                        if loaded is not None:
                            with self._lock:
                                self.data = loaded
                                if not cloud_configured:
                                    self.last_sync_status = f"Local JSON ({self._now_iso()})"
                                elif cloud_failed:
                                    self.last_sync_status = f"WARN (local fallback {self._now_iso()})"
                    logger.info("Datos SRS cargados desde %s (%d términos).", self.storage_path, len(self.data["terms"]))
                except Exception as exc:
                    logger.error("Error cargando %s: %s", self.storage_path, exc)
            elif not (cloud_configured and cloud_failed):
                # Solo inicializa archivo/nube si no hubo fallo transitorio al leer nube remota
                self.save()

    def _write_local_atomic(self, payload_pretty: str) -> None:
        tmp_path: Path | None = None
        try:
            self.storage_path.parent.mkdir(parents=True, exist_ok=True)
            fd, raw_tmp = tempfile.mkstemp(
                dir=str(self.storage_path.parent),
                prefix=f".{self.storage_path.name}.",
                suffix=".tmp",
            )
            tmp_path = Path(raw_tmp)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(payload_pretty)
                f.flush()
                os.fsync(f.fileno())
            tmp_path.replace(self.storage_path)
            tmp_path = None
        except Exception as exc:
            logger.error("Error guardando JSON local: %s", exc)
        finally:
            if tmp_path is not None:
                tmp_path.unlink(missing_ok=True)

    def save(self, *, sync_cloud: bool = True) -> None:
        """Guarda los datos en JSON local atómicamente y opcionalmente sincroniza con la nube."""
        with self._lock:
            payload_pretty = json.dumps(self.data, ensure_ascii=False, indent=2)
            self._write_local_atomic(payload_pretty)
            self._save_seq += 1
            self._pending_cloud_payload = payload_pretty
            self._pending_cloud_seq = self._save_seq
            if not self._has_cloud_backend():
                self.last_sync_status = f"Local JSON ({self._now_iso()})"

        if sync_cloud and self._has_cloud_backend():
            self.flush_cloud()

    def flush_cloud(self) -> None:
        """Sube a GitHub Gist / Google Sheets el último snapshot pendiente sin mantener `_lock` durante la red."""
        if not self._has_cloud_backend():
            return
        with self._lock:
            if self._pending_cloud_payload is None:
                self._pending_cloud_payload = json.dumps(self.data, ensure_ascii=False, indent=2)
                self._save_seq += 1
                self._pending_cloud_seq = self._save_seq
            if self._last_uploaded_seq >= self._save_seq:
                return

        with self._cloud_lock:
            with self._lock:
                if self._last_uploaded_seq >= self._save_seq:
                    return
                latest_payload = self._pending_cloud_payload or json.dumps(self.data, ensure_ascii=False, indent=2)
                latest_seq = self._pending_cloud_seq or self._save_seq
            ok = self._sync_cloud(latest_payload)
            if ok:
                with self._lock:
                    self._last_uploaded_seq = max(self._last_uploaded_seq, latest_seq)

    def _sync_cloud(self, payload_pretty: str) -> bool:
        ok = True
        if self.gist_id and self.github_token:
            try:
                resp = requests.patch(
                    f"https://api.github.com/gists/{self.gist_id}",
                    headers=self._gist_headers(),
                    json={"files": {GIST_FILENAME: {"content": payload_pretty}}},
                    timeout=15,
                )
                if resp.status_code != 200:
                    ok = False
                    with self._lock:
                        self.last_sync_status = f"HTTP {resp.status_code}"
                    logger.warning("GitHub Gist devolvió HTTP %d al guardar.", resp.status_code)
                else:
                    with self._lock:
                        self.last_sync_status = f"OK ({self._now_iso()})"
            except Exception as exc:
                ok = False
                with self._lock:
                    self.last_sync_status = f"ERR: {exc}"
                logger.warning("No se pudo sincronizar con GitHub Gist: %s", exc)

        if self._gsheet is not None:
            try:
                self._gsheet.update_acell("A1", payload_pretty)
                if not (self.gist_id and self.github_token):
                    with self._lock:
                        self.last_sync_status = f"OK (Sheets {self._now_iso()})"
            except Exception as exc:
                ok = False
                if not (self.gist_id and self.github_token):
                    with self._lock:
                        self.last_sync_status = f"ERR (Sheets: {exc})"
                logger.warning("No se pudo sincronizar con Google Sheets: %s", exc)
        return ok

    # -------------------------------------------------------------------------
    # Operaciones del Algoritmo FSRS (Free Spaced Repetition Scheduler) + Leeches
    # -------------------------------------------------------------------------
    @staticmethod
    def _ensure_fsrs_fields(record: dict[str, Any]) -> None:
        """Migra sin pérdida cualquier tarjeta existente al esquema FSRS."""
        old_interval = max(1, int(record.get("interval_days", 1) or 1))
        if "stability" not in record or record.get("stability") is None:
            record["stability"] = float(old_interval)
        if "difficulty" not in record or record.get("difficulty") is None:
            fails = int(record.get("fail_count", 0) or 0)
            record["difficulty"] = min(10.0, max(1.0, 5.0 + fails * 0.6))
        if "lapses" not in record or record.get("lapses") is None:
            record["lapses"] = int(record.get("fail_count", 0) or 0)
        if "is_leech" not in record:
            record["is_leech"] = int(record.get("fail_count", 0) or 0) >= 3 or int(record.get("lapses", 0) or 0) >= 3
        if "practiced_in_intro" not in record:
            record["practiced_in_intro"] = True

    @staticmethod
    def _compute_fsrs_step(
        stability: float,
        difficulty: float,
        elapsed_days: int,
        rating: int,
    ) -> tuple[float, float, int]:
        """
        Calcula nuevos (stability, difficulty, next_interval_days) usando las ecuaciones
        estándar FSRS con target de retención del 90% y 4 grados (1=Again, 2=Hard, 3=Good, 4=Easy).
        """
        s = max(0.5, float(stability))
        d = min(10.0, max(1.0, float(difficulty)))
        r_grade = max(1, min(4, int(rating)))
        t = max(0, int(elapsed_days))

        # Curva de olvido FSRS (recuperabilidad actual R en [0, 1])
        retrievability = math.pow(1.0 + t / (9.0 * s), -1.0)

        # Actualización de dificultad acotada en [1.0, 10.0] con ligera reversión a la media
        d_next = d - 0.65 * (r_grade - 3)
        d_next = 0.92 * d_next + 0.08 * 5.0
        d_next = min(10.0, max(1.0, round(d_next, 2)))

        if r_grade == 1:
            # Lapse / fallo: reduce estabilidad sin rebote extremo en tarjetas maduras y reinicia a 1 día
            new_s = max(1.0, min(5.0, round(0.35 * math.pow(s, 0.55), 2)))
            return new_s, d_next, 1

        # Ganancia de estabilidad tras recuerdo exitoso (Hard/Good/Easy)
        hard_penalty = 0.75 if r_grade == 2 else 1.0
        easy_bonus = 1.35 if r_grade == 4 else 1.0
        eff_retrievability = min(0.96, retrievability) if t == 0 else retrievability
        factor = (
            math.exp(1.1)
            * (11.0 - d_next)
            * math.pow(s, -0.15)
            * (math.exp(0.95 * (1.0 - eff_retrievability)) - 1.0)
            * hard_penalty
            * easy_bonus
        )
        new_s = min(180.0, max(s + 1.0, round(s * (1.0 + factor), 2)))
        next_interval = max(1, min(180, round(new_s)))
        return new_s, d_next, next_interval

    @_synchronized
    def add_new_terms(self, terms_list: list[dict[str, str]]) -> list[dict[str, Any]]:
        """
        Registra nuevos términos introducidos en la sesión de la mañana.
        Se agendan para repaso a las 24h con parámetros iniciales FSRS y
        `practiced_in_intro=False` hasta que el usuario los produzca en la sesión.
        """
        today = datetime.now(BOGOTA_TZ).date()
        tomorrow_str = (today + timedelta(days=1)).strftime("%Y-%m-%d")
        today_str = today.strftime("%Y-%m-%d")

        added_records: list[dict[str, Any]] = []
        for item in terms_list:
            raw_term = item.get("term", "").strip()
            if not raw_term:
                continue
            key = raw_term.lower()
            examples: list[dict[str, str]] = []
            for ex_idx in (1, 2, 3):
                ex_sent = str(item.get(f"example_{ex_idx}_sentence") or "").strip()
                ex_form = str(item.get(f"example_{ex_idx}_form") or f"Example {ex_idx}").strip()
                if ex_sent:
                    examples.append({"form": ex_form, "sentence": ex_sent})
            record = {
                "term": raw_term,
                "type": item.get("type", "expression"),
                "pronunciation": item.get("pronunciation", ""),
                "syllable_guide": item.get("syllable_guide", ""),
                "meaning": item.get("meaning", ""),
                "definition": item.get("definition", ""),
                "primary_context": item.get("primary_context", ""),
                "other_context": item.get("other_context", ""),
                "regional_usage": str(item.get("regional_usage") or "").strip(),
                "social_register": str(item.get("social_register") or "").strip(),
                "synonyms": item.get("synonyms", ""),
                "usage": item.get("usage", ""),
                "context": item.get("context", ""),
                "collocations": item.get("collocations", ""),
                "examples": examples,
                "date_introduced": today_str,
                "last_reviewed": today_str,
                "interval_days": 1,
                "stability": 1.0,
                "difficulty": 5.0,
                "lapses": 0,
                "is_leech": False,
                "practiced_in_intro": False,
                "next_review_date": tomorrow_str,
                "status": "learning",
                "reviews_count": 0,
                "success_count": 0,
                "fail_count": 0,
                "user_flagged_hard": False,
            }
            existing_rec = self.data["terms"].get(key)
            if isinstance(existing_rec, dict):
                # Nunca borrar el historial FSRS existente si el LLM repitió un término tras los reintentos
                for preserve_k in (
                    "date_introduced",
                    "last_reviewed",
                    "interval_days",
                    "old_interval_days",
                    "stability",
                    "difficulty",
                    "lapses",
                    "is_leech",
                    "next_review_date",
                    "status",
                    "reviews_count",
                    "success_count",
                    "fail_count",
                    "weakness_streak",
                    "quiz_attempts",
                    "quiz_fails",
                    "user_flagged_hard",
                    "flagged_hard_date",
                ):
                    if preserve_k in existing_rec:
                        record[preserve_k] = existing_rec[preserve_k]
            else:
                added_records.append(record)
            self.data["terms"][key] = record

        if added_records:
            self.record_daily_activity("new_terms", count=len(added_records), save_now=False)
        self.save()
        return added_records

    @_synchronized
    def update_term_review(
        self,
        term: str,
        passed: bool,
        is_intraday: bool = False,
        rating: int | None = None,
        save_now: bool = True,
        log_activity: bool = True,
    ) -> dict[str, Any] | None:
        """
        Actualiza el intervalo FSRS de un término tras evaluar la respuesta del usuario:
        - Soporta rating graduado 1..4 (`1=Again, 2=Hard, 3=Good, 4=Easy`) o booleano `passed`.
        - Evita inflación doble/triple en el mismo día (`elapsed_days == 0`) y Día 0.
        - Registra `is_leech` cuando `fail_count >= 3` o `lapses >= 3`.
        """
        key = str(term or "").strip().lower()
        if not key:
            return None
        terms_map = self.data["terms"]

        if key not in terms_map:
            matched_k = None
            for k in terms_map:
                kl = k.lower()
                if kl == key or re.search(rf"\b{re.escape(kl)}\b", key) or re.search(rf"\b{re.escape(key)}\b", kl):
                    matched_k = k
                    break
            if matched_k is not None:
                key = matched_k
            else:
                today_init = datetime.now(BOGOTA_TZ).date().strftime("%Y-%m-%d")
                terms_map[key] = {
                    "term": term.strip(),
                    "type": "expression",
                    "meaning": "",
                    "collocations": "",
                    "date_introduced": today_init,
                    "last_reviewed": today_init,
                    "interval_days": 1,
                    "stability": 1.0,
                    "difficulty": 5.0,
                    "lapses": 0,
                    "is_leech": False,
                    "practiced_in_intro": True,
                    "next_review_date": today_init,
                    "status": "learning",
                    "reviews_count": 0,
                    "success_count": 0,
                    "fail_count": 0,
                }

        record = terms_map[key]
        self._ensure_fsrs_fields(record)
        today = datetime.now(BOGOTA_TZ).date()
        today_str = today.strftime("%Y-%m-%d")
        old_interval = int(record.get("interval_days", 1) or 1)

        effective_rating = (
            max(1, min(4, int(rating)))
            if rating is not None
            else (3 if passed else 1)
        )
        effective_passed = effective_rating >= 2

        try:
            raw_last_rev = str(record.get("last_reviewed") or "").strip()
            last_rev_date = datetime.strptime(raw_last_rev, "%Y-%m-%d").date() if raw_last_rev else today
            elapsed_days = max(0, (today - last_rev_date).days)
        except ValueError:
            elapsed_days = old_interval

        record["reviews_count"] = int(record.get("reviews_count", 0) or 0) + 1
        record["practiced_in_intro"] = True
        record["last_reviewed"] = today_str

        if effective_passed:
            record["success_count"] = int(record.get("success_count", 0) or 0) + 1
            record["weakness_streak"] = max(0, int(record.get("weakness_streak", 0) or 0) - 1)
            record["quiz_fails"] = max(0, int(record.get("quiz_fails", 0) or 0) - 1)
            if record["weakness_streak"] == 0 and effective_rating >= 3:
                record["fail_count"] = max(0, int(record.get("fail_count", 0) or 0) - 1)
                record["lapses"] = max(0, int(record.get("lapses", 0) or 0) - 1)
                record["user_flagged_hard"] = False

            cur_next = str(record.get("next_review_date") or "").strip()
            same_day_repeat = elapsed_days == 0
            day0_intro = (record.get("date_introduced") == today_str and old_interval == 1)

            if day0_intro or (same_day_repeat and cur_next > today_str):
                # Día 0 o repaso ya promovido hoy (p.ej. Ronda 2 del mismo /review): no inflar intervalo otra vez hoy
                cur_s = float(record.get("stability", 1.0) or 1.0)
                cur_d = float(record.get("difficulty", 5.0) or 5.0)
                d_adj = cur_d - 0.35 * (effective_rating - 3)
                new_d = min(10.0, max(1.0, round(0.95 * d_adj + 0.05 * 5.0, 2)))
                new_s = cur_s
                if day0_intro:
                    new_interval = 1
                    new_status = "learning"
                    next_date_str = (today + timedelta(days=1)).strftime("%Y-%m-%d")
                else:
                    new_interval = old_interval
                    next_date_str = cur_next
                    new_status = str(record.get("status") or ("mastered" if new_interval >= 21 else ("reviewing" if new_interval >= 3 else "learning")))
            else:
                new_s, new_d, new_interval = self._compute_fsrs_step(
                    record["stability"],
                    record["difficulty"],
                    elapsed_days,
                    effective_rating,
                )
                next_date_str = (today + timedelta(days=new_interval)).strftime("%Y-%m-%d")
                if new_interval >= 21:
                    new_status = "mastered"
                elif new_interval >= 3:
                    new_status = "reviewing"
                else:
                    new_status = "learning"
        else:
            record["fail_count"] = int(record.get("fail_count", 0) or 0) + 1
            record["lapses"] = int(record.get("lapses", 0) or 0) + 1
            record["weakness_streak"] = int(record.get("weakness_streak", 0) or 0) + 1
            new_s, new_d, new_interval = self._compute_fsrs_step(
                record["stability"],
                record["difficulty"],
                elapsed_days,
                1,
            )
            new_status = "learning"
            next_date_str = (today + timedelta(days=new_interval)).strftime("%Y-%m-%d")

        record["stability"] = new_s
        record["difficulty"] = new_d
        record["last_rating"] = effective_rating
        record["is_leech"] = (
            new_status != "mastered"
            and (int(record.get("fail_count", 0) or 0) >= 3 or int(record.get("lapses", 0) or 0) >= 3)
        )
        record["old_interval_days"] = old_interval
        record["interval_days"] = new_interval
        record["next_review_date"] = next_date_str
        record["status"] = new_status
        record.pop("deferred_backlog", None)

        if log_activity:
            self.record_daily_activity("reviews", count=1, save_now=False)
        if save_now:
            self.save()
        return record

    @staticmethod
    def _term_weakness_score(rec: dict[str, Any]) -> int:
        """
        Calcula puntaje de debilidad activa:
        - Si el usuario marcó el término como difícil en el check-in semanal (/hard), recibe prioridad alta (+4).
        - Si `weakness_streak == 0` y el término ya fue repasado después del fallo (su fecha de próximo
          repaso es futura), no bloquea la cola como débil permanente.
        """
        weak_streak = int(rec.get("weakness_streak", 0) or 0)
        quiz_fails = int(rec.get("quiz_fails", 0) or 0)
        is_leech = bool(rec.get("is_leech", False))
        user_hard = bool(rec.get("user_flagged_hard", False))
        today_str = datetime.now(BOGOTA_TZ).date().strftime("%Y-%m-%d")
        is_due = rec.get("next_review_date", "9999-12-31") <= today_str
        if weak_streak == 0 and not is_due and not user_hard:
            return 0
        return (weak_streak * 3) + (4 if user_hard else 0) + (2 if is_leech else 0) + min(3, quiz_fails)

    # -------------------------------------------------------------------------
    # Consultas de Selección de Términos para Sesiones Programadas
    # -------------------------------------------------------------------------
    @_synchronized
    def get_all_existing_terms(self) -> list[str]:
        return [rec["term"] for rec in self.data["terms"].values()]

    def _get_weekend_seen_counts(self) -> dict[str, int]:
        now = datetime.now(BOGOTA_TZ)
        iso_year, iso_week, _ = now.isocalendar()
        week_key = f"{iso_year}-W{iso_week:02d}"
        cov = self.data.get("weekend_coverage")
        if not isinstance(cov, dict) or cov.get("week") != week_key:
            return {}
        counts = cov.get("counts", {})
        return counts if isinstance(counts, dict) else {}

    def _record_weekend_coverage(self, target_terms: list[str]) -> None:
        now = datetime.now(BOGOTA_TZ)
        iso_year, iso_week, _ = now.isocalendar()
        week_key = f"{iso_year}-W{iso_week:02d}"
        cov = self.data.get("weekend_coverage")
        if not isinstance(cov, dict) or cov.get("week") != week_key:
            cov = {"week": week_key, "counts": {}}
        counts = cov.setdefault("counts", {})
        for term in target_terms:
            key = str(term or "").strip().lower()
            if key:
                counts[key] = int(counts.get(key, 0) or 0) + 1
        self.data["weekend_coverage"] = cov

    def _pick_balanced_terms(
        self,
        pool: list[dict[str, Any]],
        limit: int,
        prefer_due: bool = False,
    ) -> list[dict[str, Any]]:
        """Ordena aleatoriamente respetando cobertura semanal sin repeticiones ni choque con repasos de hoy."""
        if not pool or limit <= 0:
            return []
        today_str = self._today_str()
        seen_counts = self._get_weekend_seen_counts()
        candidates = list(pool)
        random.shuffle(candidates)

        def _priority_key(rec: dict[str, Any]) -> tuple[Any, ...]:
            key = str(rec.get("term", "")).strip().lower()
            seen = int(seen_counts.get(key, 0) or 0)
            weakness = self._term_weakness_score(rec)
            is_weak = weakness > 0
            reviewed_today = 0 if is_weak else (1 if rec.get("last_reviewed") == today_str else 0)
            if prefer_due:
                is_not_due = 0 if rec.get("next_review_date", "9999-12-31") <= today_str else 1
                return (seen, reviewed_today, -weakness, is_not_due)
            return (seen, reviewed_today, -weakness)

        candidates.sort(key=_priority_key)
        return candidates[:limit]

    @_synchronized
    def get_today_morning_terms(self, limit: int = 3) -> list[dict[str, Any]]:
        today_str = self._today_str()
        all_terms = list(self.data["terms"].values())
        today_terms = [t for t in all_terms if t.get("date_introduced") == today_str]
        if today_terms:
            # Mezcla primero para variar empates, manteniendo prioridad a los no practicados en /new
            random.shuffle(today_terms)
            today_terms.sort(key=lambda t: bool(t.get("practiced_in_intro", True)))
            return today_terms[:limit]
        all_terms.sort(key=lambda x: x.get("date_introduced", ""), reverse=True)
        recent_pool = all_terms[: max(limit * 3, 6)]
        return self._pick_balanced_terms(recent_pool, limit)

    @_synchronized
    def get_fluency_terms(self, limit: int = 3) -> list[dict[str, Any]]:
        """Selecciona términos ya conocidos (reviewing/mastered) para el entrenamiento de fluidez."""
        all_terms = list(self.data["terms"].values())
        if not all_terms:
            return []
        familiar = [t for t in all_terms if t.get("status") in ("reviewing", "mastered") and not t.get("is_leech")]
        pool = familiar if len(familiar) >= limit else all_terms
        return self._pick_balanced_terms(pool, limit)

    @_synchronized
    def get_due_or_interleaved_terms(self, count: int = 2) -> list[dict[str, Any]]:
        today_str = self._today_str()
        all_terms = list(self.data["terms"].values())
        if not all_terms:
            return []

        # 1. Prioridad absoluta: términos realmente vencidos (due) no repasados hoy
        due_not_today = [
            t for t in all_terms
            if t.get("next_review_date", "9999-12-31") <= today_str
            and t.get("last_reviewed") != today_str
        ]
        # 2. Términos vencidos aunque ya hayan tenido actividad hoy
        due_today_done = [
            t for t in all_terms
            if t.get("next_review_date", "9999-12-31") <= today_str
            and t.get("last_reviewed") == today_str
        ]
        # 3. Términos con racha de fallo activa (weakness_streak > 0) no repasados hoy
        weak_active = [
            t for t in all_terms
            if int(t.get("weakness_streak", 0) or 0) > 0
            and t.get("last_reviewed") != today_str
            and t.get("next_review_date", "9999-12-31") > today_str
        ]

        for group in (due_not_today, due_today_done, weak_active):
            random.shuffle(group)
            group.sort(
                key=lambda r: (
                    -self._term_weakness_score(r),
                    r.get("next_review_date", "9999-12-31"),
                )
            )

        selected: list[dict[str, Any]] = []
        seen_sel: set[str] = set()
        for t in (due_not_today + due_today_done + weak_active):
            tk = str(t.get("term", "")).lower()
            if tk and tk not in seen_sel:
                seen_sel.add(tk)
                selected.append(t)
            if len(selected) >= count:
                break

        if len(selected) < count:
            remaining = [t for t in all_terms if str(t.get("term", "")).lower() not in seen_sel]
            random.shuffle(remaining)
            remaining.sort(
                key=lambda rec: (
                    1 if rec.get("last_reviewed") == today_str else 0,
                    -self._term_weakness_score(rec),
                    rec.get("last_reviewed", "0000-00-00"),
                )
            )
            needed = count - len(selected)
            selected.extend(remaining[:needed])

        return selected

    @_synchronized
    def get_weekly_terms(self, limit: int = 5) -> list[dict[str, Any]]:
        today = datetime.now(BOGOTA_TZ).date()
        week_ago_str = (today - timedelta(days=6)).strftime("%Y-%m-%d")
        all_terms = list(self.data["terms"].values())
        weekly = [t for t in all_terms if t.get("date_introduced", "") >= week_ago_str]
        selected = self._pick_balanced_terms(weekly, limit, prefer_due=True)
        if len(selected) < limit:
            selected_keys = {str(t.get("term", "")).lower() for t in selected}
            others = [t for t in all_terms if str(t.get("term", "")).lower() not in selected_keys]
            selected.extend(self._pick_balanced_terms(others, limit - len(selected), prefer_due=True))
        return selected[:limit]

    @_synchronized
    def get_accumulated_terms(self, limit: int = 6) -> list[dict[str, Any]]:
        today = datetime.now(BOGOTA_TZ).date()
        ten_days_ago_str = (today - timedelta(days=10)).strftime("%Y-%m-%d")
        all_terms = list(self.data["terms"].values())
        if len(all_terms) <= limit:
            return self._pick_balanced_terms(all_terms, limit, prefer_due=True)
        # En consolidación (2:00 PM) prioriza los vistos recientemente/semana + learning sin repetir fin de semana
        recent_or_active = [
            t for t in all_terms
            if t.get("date_introduced", "") >= ten_days_ago_str
            or t.get("status") in ("learning", "reviewing")
        ]
        selected = self._pick_balanced_terms(recent_or_active, limit, prefer_due=True)
        if len(selected) < limit:
            selected_keys = {str(t.get("term", "")).lower() for t in selected}
            others = [t for t in all_terms if str(t.get("term", "")).lower() not in selected_keys]
            selected.extend(self._pick_balanced_terms(others, limit - len(selected), prefer_due=True))
        return selected[:limit]

    @_synchronized
    def get_old_interleaving_terms(self, limit: int = 4) -> list[dict[str, Any]]:
        today = datetime.now(BOGOTA_TZ).date()
        week_ago_str = (today - timedelta(days=6)).strftime("%Y-%m-%d")
        all_terms = list(self.data["terms"].values())
        if not all_terms:
            return []
        older = [t for t in all_terms if t.get("date_introduced", "") < week_ago_str]
        pool = older if len(older) >= limit else all_terms
        return self._pick_balanced_terms(pool, limit, prefer_due=True)

    # -------------------------------------------------------------------------
    # Cola Progresiva de Palabras del Usuario (/add)
    # -------------------------------------------------------------------------
    @_synchronized
    def enqueue_custom_term(self, term: str) -> tuple[bool, str, int]:
        """
        Agrega una palabra a la cola progresiva con restricción estricta de duplicados
        (case-insensitive, ignora espacios extra y puntuación).
        Comprueba tanto si ya existe en la cola como si ya fue aprendida en `terms`.
        Devuelve (added: bool, reason: str, queue_len: int).
        """
        if "custom_queue" not in self.data or not isinstance(self.data["custom_queue"], list):
            self.data["custom_queue"] = []

        clean = term.strip()
        if not clean:
            return False, "empty", len(self.data["custom_queue"])

        norm = clean.lower()

        # 1. Comprobar si ya fue aprendida en terms (case-insensitive)
        existing_terms = {t.lower() for t in self.data.get("terms", {})}
        if norm in existing_terms:
            return False, "already_learned", len(self.data["custom_queue"])

        # 2. Comprobar si ya está en la cola pendiente (case-insensitive)
        queue_norms = {w.lower() for w in self.data["custom_queue"]}
        if norm in queue_norms:
            return False, "already_in_queue", len(self.data["custom_queue"])

        # Si es totalmente nueva, la añade
        self.data["custom_queue"].append(clean)
        self.save()
        return True, "added", len(self.data["custom_queue"])

    @_synchronized
    def pop_random_custom_terms(self, count: int) -> list[str]:
        """
        Extrae hasta `count` palabras de forma aleatoria de `custom_queue`
        para ser estudiadas.
        """
        queue = self.data.get("custom_queue")
        if not isinstance(queue, list) or not queue or count <= 0:
            return []

        actual_count = min(count, len(queue))
        selected: list[str] = []
        for _ in range(actual_count):
            idx = random.randrange(len(queue))
            selected.append(queue.pop(idx))

        self.save()
        return selected

    def pop_next_custom_term(self) -> str | None:
        """Extrae 1 palabra aleatoria de la cola progresiva del usuario si existe."""
        words = self.pop_random_custom_terms(1)
        return words[0] if words else None

    @_synchronized
    def get_custom_queue(self) -> list[str]:
        queue = self.data.get("custom_queue")
        return queue if isinstance(queue, list) else []

    # -------------------------------------------------------------------------
    # Banco de Temas de Lectura del Usuario (/topic) + Rotación y Quiz Lector
    # -------------------------------------------------------------------------
    @_synchronized
    def enqueue_custom_topic(self, topic: str) -> int:
        """
        Guarda un tema propuesto por el usuario en el banco `custom_topics`.
        No fuerza que se lea de inmediato; al momento del reading se elige aleatoriamente del banco.
        """
        if "custom_topics" not in self.data or not isinstance(self.data["custom_topics"], list):
            self.data["custom_topics"] = []
        clean = topic.strip()
        if clean and clean.lower() not in [t.lower() for t in self.data["custom_topics"]]:
            self.data["custom_topics"].append(clean)
            self.save()
        return len(self.data["custom_topics"])

    @_synchronized
    def get_custom_topics(self) -> list[str]:
        topics = self.data.get("custom_topics")
        return topics if isinstance(topics, list) else []

    @_synchronized
    def remove_custom_topic(self, query: str) -> tuple[bool, str]:
        """Elimina un tema guardado de `custom_topics` (coincidencia exacta o parcial case-insensitive)."""
        topics = self.get_custom_topics()
        clean = str(query or "").strip().lower()
        if not clean or not topics:
            return False, ""
        for idx, t in enumerate(topics):
            if str(t).strip().lower() == clean:
                removed = topics.pop(idx)
                self.data["custom_topics"] = topics
                self.save()
                return True, str(removed)
        for idx, t in enumerate(topics):
            if clean in str(t).strip().lower():
                removed = topics.pop(idx)
                self.data["custom_topics"] = topics
                self.save()
                return True, str(removed)
        return False, ""

    @_synchronized
    def get_disabled_reading_topics(self) -> list[str]:
        raw = self.data.get("disabled_reading_topics")
        if not isinstance(raw, list):
            return []
        return [str(x).strip() for x in raw if str(x).strip()]

    @_synchronized
    def disable_reading_topic(self, topic: str) -> bool:
        clean = str(topic or "").strip()
        if not clean:
            return False
        cur = self.get_disabled_reading_topics()
        if clean.lower() not in {t.lower() for t in cur}:
            cur.append(clean)
            self.data["disabled_reading_topics"] = cur
            feed = self._ensure_desktop_feed()
            feed["state_version"] = int(feed.get("state_version", 0) or 0) + 1
            self.save()
            return True
        return False

    @_synchronized
    def restore_reading_topic(self, topic: str) -> bool:
        clean = str(topic or "").strip().lower()
        if not clean:
            return False
        cur = self.get_disabled_reading_topics()
        nxt = [t for t in cur if t.lower() != clean]
        if len(nxt) != len(cur):
            self.data["disabled_reading_topics"] = nxt
            feed = self._ensure_desktop_feed()
            feed["state_version"] = int(feed.get("state_version", 0) or 0) + 1
            self.save()
            return True
        return False

    @_synchronized
    def get_schedule_entries(self) -> list[dict[str, Any]]:
        raw = self.data.get("schedule_entries")
        if not isinstance(raw, list):
            return []
        return [dict(item) for item in raw if isinstance(item, dict)]

    @_synchronized
    def set_schedule_entries(
        self,
        entries: list[dict[str, Any]],
        *,
        save_now: bool = True,
        sync_cloud: bool = True,
    ) -> list[dict[str, Any]]:
        clean = [dict(item) for item in entries if isinstance(item, dict)]
        self.data["schedule_entries"] = clean
        feed = self._ensure_desktop_feed()
        feed["state_version"] = int(feed.get("state_version", 0) or 0) + 1
        if save_now:
            self.save(sync_cloud=sync_cloud)
        return clean

    @_synchronized
    def get_last_reading_topic(self) -> str:
        topic = self.data.get("last_reading_topic")
        return topic if isinstance(topic, str) else ""

    @_synchronized
    def get_recent_reading_topics(self) -> list[str]:
        raw = self.data.get("recent_reading_topics")
        items = [str(t).strip() for t in raw if str(t).strip()] if isinstance(raw, list) else []
        last_t = self.get_last_reading_topic().strip()
        if last_t and last_t.lower() not in {x.lower() for x in items}:
            items.append(last_t)
        return items[-18:]

    @_synchronized
    def get_recent_reading_terms(self) -> list[str]:
        terms = self.data.get("last_reading_terms")
        return [t for t in terms if isinstance(t, str)] if isinstance(terms, list) else []

    @_synchronized
    def record_reading_history(self, topic: str, used_terms: list[str]) -> None:
        """Registra el tema (en ventana anti-repetición de 18) y términos usados en lecturas/listenings."""
        clean_topic = str(topic or "").strip()
        self.data["last_reading_topic"] = clean_topic
        recent_topics = self.get_recent_reading_topics()
        if clean_topic:
            recent_topics = [t for t in recent_topics if t.lower() != clean_topic.lower()]
            recent_topics.append(clean_topic)
            self.data["recent_reading_topics"] = recent_topics[-18:]
        existing = self.get_recent_reading_terms()
        combined = existing + [t for t in used_terms if t and t.lower() not in {x.lower() for x in existing}]
        self.data["last_reading_terms"] = combined[-12:]
        self.record_daily_activity("readings", count=1, save_now=False)
        self.save()

    # -------------------------------------------------------------------------
    # Anti-Repetición de Gramática B2/C1 y Rotación de Conectores (/new)
    # -------------------------------------------------------------------------
    @_synchronized
    def get_recent_grammars(self) -> list[str]:
        raw = self.data.get("recent_grammars")
        return [str(g).strip() for g in raw if str(g).strip()] if isinstance(raw, list) else []

    @_synchronized
    def record_used_grammar(self, grammar_label: str, save_now: bool = False) -> None:
        clean = str(grammar_label or "").strip()
        if not clean:
            return
        hist = self.get_recent_grammars()
        hist = [g for g in hist if g.lower() != clean.lower()]
        hist.append(clean)
        self.data["recent_grammars"] = hist[-42:]
        if save_now:
            self.save()

    @_synchronized
    def get_next_connector_subtype(self, *, advance: bool = False, save_now: bool = False) -> str:
        """Devuelve el siguiente subtipo rotativo: Sentence Starter -> Linking / Transition Word -> Discourse Marker."""
        idx = int(self.data.get("connector_subtype_idx", 0) or 0)
        subtype = CONNECTOR_SUBTYPES[idx % len(CONNECTOR_SUBTYPES)]
        if advance:
            self.data["connector_subtype_idx"] = (idx + 1) % len(CONNECTOR_SUBTYPES)
            if save_now:
                self.save()
        return subtype

    def advance_connector_subtype(self, save_now: bool = True) -> str:
        return self.get_next_connector_subtype(advance=True, save_now=save_now)

    # -------------------------------------------------------------------------
    # Mazo Barajado Persistente de Categorías (Shuffle-Bag para /new y /street)
    # -------------------------------------------------------------------------
    @staticmethod
    def _deck_key_for_mode(mode: str) -> str:
        return "street_category_deck" if str(mode or "").strip().lower() in ("street", "raw") else "new_category_deck"

    @_synchronized
    def peek_category_deck(self, mode: str, total_categories: int, count: int) -> list[int]:
        """
        Devuelve los próximos `count` índices únicos de categoría de forma aleatoria tipo shuffle-bag,
        sin consumirlos todavía. Garantiza que TODAS las categorías (incluyendo 🟡 y 🔴 en /street)
        se estudien exactamente una vez por ciclo incluso tras reinicios de Render.
        """
        if total_categories <= 0 or count <= 0:
            return []
        key = self._deck_key_for_mode(mode)
        raw = self.data.get(key)
        deck = [int(i) for i in raw if isinstance(i, int) and 0 <= i < total_categories] if isinstance(raw, list) else []

        needed = min(count, total_categories)
        # Limpiar duplicados consecutivos al frente antes de completar bolsas para garantizar terminación
        while len(set(deck)) < needed:
            tail_in_use = list(deck)
            next_bag = list(range(total_categories))
            random.shuffle(next_bag)
            # Evita repetir una categoría justo en la frontera entre dos ciclos dentro de la misma sesión
            boundary = set(tail_in_use[-needed:])
            safe_front = [i for i in next_bag if i not in boundary]
            safe_back = [i for i in next_bag if i in boundary]
            deck.extend(safe_front + safe_back)

        # Seleccionar `needed` únicos respetando estrictamente el orden del frente del mazo
        picked: list[int] = []
        seen: set[int] = set()
        for idx in deck:
            if idx not in seen:
                picked.append(idx)
                seen.add(idx)
            if len(picked) == needed:
                break
        # Normaliza el frente si había duplicados residuales para que consume_category_indices funcione determinísticamente
        dedup_deck: list[int] = []
        for idx in deck:
            if idx not in dedup_deck or len(dedup_deck) >= total_categories:
                dedup_deck.append(idx)
        self.data[key] = dedup_deck
        return picked

    @_synchronized
    def consume_category_indices(
        self,
        mode: str,
        total_categories: int,
        used_indices: list[int],
        *,
        save_now: bool = False,
    ) -> None:
        """Consume del mazo persistente las categorías ya entregadas en una sesión real."""
        if total_categories <= 0 or not used_indices:
            return
        key = self._deck_key_for_mode(mode)
        raw = self.data.get(key)
        deck = [int(i) for i in raw if isinstance(i, int) and 0 <= i < total_categories] if isinstance(raw, list) else []
        for idx in used_indices:
            if idx in deck:
                deck.remove(idx)
        if not deck:
            deck = list(range(total_categories))
            random.shuffle(deck)
        self.data[key] = deck
        if save_now:
            self.save()

    # -------------------------------------------------------------------------
    # Registro de Actividad Diaria (Últimos 60 Días para /stats y /chart)
    # -------------------------------------------------------------------------
    @_synchronized
    def record_daily_activity(self, kind: str, count: int = 1, save_now: bool = False) -> None:
        if count <= 0:
            return
        act = self.data.get("daily_activity")
        if not isinstance(act, dict):
            act = {}
            self.data["daily_activity"] = act
        today_str = self._today_str()
        entry = act.get(today_str)
        if not isinstance(entry, dict):
            entry = {"reviews": 0, "new_terms": 0, "quizzes": 0, "flashcards": 0, "readings": 0, "total": 0}
            act[today_str] = entry
        clean_kind = kind if kind in ("reviews", "new_terms", "quizzes", "flashcards", "readings") else "reviews"
        entry[clean_kind] = int(entry.get(clean_kind, 0) or 0) + int(count)
        entry["total"] = int(entry.get("total", 0) or 0) + int(count)
        if len(act) > 65:
            for old_k in sorted(act.keys())[:-60]:
                act.pop(old_k, None)
        if save_now:
            self.save()

    @_synchronized
    def get_activity_last_n_days(self, days: int = 14) -> list[dict[str, Any]]:
        """Devuelve la serie diaria de los últimos `days` días (con backfill automático si `daily_activity` está recién creado)."""
        today = datetime.now(BOGOTA_TZ).date()
        act_raw = self.data.get("daily_activity")
        act_map = act_raw if isinstance(act_raw, dict) else {}

        # Backfill suave desde historial/términos para fechas sin registro explícito en daily_activity
        fallback_counts: dict[str, int] = {}
        for rec in self.data.get("terms", {}).values():
            lr = str(rec.get("last_reviewed", "")).strip()
            di = str(rec.get("date_introduced", "")).strip()
            if lr:
                fallback_counts[lr] = fallback_counts.get(lr, 0) + 1
            if di and di != lr:
                fallback_counts[di] = fallback_counts.get(di, 0) + 1
        for sess in (self.data.get("skill_tracker") or {}).get("sessions") or []:
            if isinstance(sess, dict):
                sd = str(sess.get("date", "")).strip()
                if sd:
                    fallback_counts[sd] = fallback_counts.get(sd, 0) + 1

        series: list[dict[str, Any]] = []
        for offset in range(days - 1, -1, -1):
            d = today - timedelta(days=offset)
            d_str = d.strftime("%Y-%m-%d")
            stored = act_map.get(d_str)
            if isinstance(stored, dict):
                tot = int(stored.get("total", 0) or 0)
                reviews = int(stored.get("reviews", 0) or 0)
                new_t = int(stored.get("new_terms", 0) or 0)
                quizzes = int(stored.get("quizzes", 0) or 0)
                readings = int(stored.get("readings", 0) or 0)
                flashcards = int(stored.get("flashcards", 0) or 0)
            else:
                tot = int(fallback_counts.get(d_str, 0) or 0)
                reviews = tot
                new_t = 0
                quizzes = 0
                readings = 0
                flashcards = 0
            label = "Today" if offset == 0 else f"{_EN_WEEKDAYS_SHORT[d.weekday()]} {d.day}"
            series.append(
                {
                    "date": d_str,
                    "label": label,
                    "total": tot,
                    "reviews": reviews,
                    "new_terms": new_t,
                    "quizzes": quizzes,
                    "flashcards": flashcards,
                    "readings": readings,
                }
            )
        return series

    # -------------------------------------------------------------------------
    # Check-in Semanal de Términos Difíciles (/hard — Viernes 07:40 PM, Multi-Select)
    # -------------------------------------------------------------------------
    @_synchronized
    def start_hard_checkin_session(self, scope: str = "week", *, sync_cloud: bool = True) -> dict[str, Any] | None:
        """Crea una sesión multi-selección con los términos estudiados para marcar los difíciles sin escribir."""
        terms_map = self.data.get("terms", {})
        if not terms_map:
            return None

        today = datetime.now(BOGOTA_TZ).date()
        week_cutoff = (today - timedelta(days=7)).strftime("%Y-%m-%d")

        all_recs = sorted(
            terms_map.values(),
            key=lambda r: (
                str(r.get("last_reviewed") or r.get("date_introduced") or ""),
                str(r.get("date_introduced") or ""),
            ),
            reverse=True,
        )
        all_keys = [str(r.get("term", "")).strip().lower() for r in all_recs if str(r.get("term", "")).strip()]

        week_recs = [
            r
            for r in all_recs
            if str(r.get("date_introduced", "")) >= week_cutoff
            or str(r.get("last_reviewed", "")) >= week_cutoff
        ]
        week_keys = [str(r.get("term", "")).strip().lower() for r in week_recs if str(r.get("term", "")).strip()]

        effective_scope = "week" if (scope == "week" and week_keys) else "all"
        session = {
            "session_id": uuid4().hex[:8],
            "scope": effective_scope,
            "page": 0,
            "week_keys": week_keys,
            "all_keys": all_keys,
            "selected": [],
            "created_at": self._now_iso(),
        }
        self.data["hard_checkin"] = session
        self.save(sync_cloud=sync_cloud)
        return session

    @_synchronized
    def get_hard_checkin_session(self) -> dict[str, Any] | None:
        sess = self.data.get("hard_checkin")
        return sess if isinstance(sess, dict) else None

    @_synchronized
    def toggle_hard_checkin_term(self, session_id: str, term_key: str, *, sync_cloud: bool = True) -> dict[str, Any] | None:
        sess = self.get_hard_checkin_session()
        if not sess or sess.get("session_id") != session_id:
            return None
        clean_k = str(term_key or "").strip().lower()
        selected = list(sess.get("selected") or [])
        if clean_k in selected:
            selected.remove(clean_k)
        elif clean_k in self.data.get("terms", {}):
            selected.append(clean_k)
        sess["selected"] = selected
        self.data["hard_checkin"] = sess
        self.save(sync_cloud=sync_cloud)
        return sess

    @_synchronized
    def set_hard_checkin_view(
        self,
        session_id: str,
        *,
        scope: str | None = None,
        page: int | None = None,
        sync_cloud: bool = True,
    ) -> dict[str, Any] | None:
        sess = self.get_hard_checkin_session()
        if not sess or sess.get("session_id") != session_id:
            return None
        if scope in ("week", "all"):
            if scope == "week" and not sess.get("week_keys"):
                sess["scope"] = "all"
            else:
                sess["scope"] = scope
            sess["page"] = 0
        if page is not None:
            sess["page"] = max(0, int(page))
        self.data["hard_checkin"] = sess
        self.save(sync_cloud=sync_cloud)
        return sess

    @_synchronized
    def apply_hard_terms_boost(self, term_keys: list[str], *, sync_cloud: bool = True) -> list[dict[str, Any]]:
        """
        Prioriza inmediatamente los términos marcados como difíciles por el usuario:
        - `next_review_date = hoy`, `interval_days = 1`, `status = learning`
        - Refuerza `weakness_streak`, aumenta ligeramente `difficulty` y activa `user_flagged_hard = True`.
        """
        today_str = self._today_str()
        terms_map = self.data.get("terms", {})
        boosted: list[dict[str, Any]] = []
        for raw_k in term_keys:
            k = str(raw_k or "").strip().lower()
            rec = terms_map.get(k)
            if not isinstance(rec, dict):
                continue
            self._ensure_fsrs_fields(rec)
            rec["old_interval_days"] = int(rec.get("interval_days", 1) or 1)
            rec["interval_days"] = 1
            rec["next_review_date"] = today_str
            rec["stability"] = max(1.0, round(min(float(rec.get("stability", 1.0) or 1.0), 1.5), 2))
            rec["difficulty"] = min(10.0, round(float(rec.get("difficulty", 5.0) or 5.0) + 0.8, 2))
            rec["weakness_streak"] = max(2, int(rec.get("weakness_streak", 0) or 0) + 2)
            rec["user_flagged_hard"] = True
            rec["flagged_hard_date"] = today_str
            rec["status"] = "learning"
            boosted.append(rec)

        self.data["hard_checkin"] = None
        if boosted:
            feed = self._ensure_desktop_feed()
            feed["state_version"] = int(feed.get("state_version", 0) or 0) + 1
        self.save(sync_cloud=sync_cloud)
        return boosted

    @_synchronized
    def clear_hard_checkin_session(self, *, sync_cloud: bool = True) -> None:
        self.data["hard_checkin"] = None
        self.save(sync_cloud=sync_cloud)

    @_synchronized
    def set_reading_quiz(
        self,
        topic: str,
        title: str,
        questions: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Guarda un quiz de comprensión lectora de opción múltiple (3 preguntas) independiente del SRS."""
        quiz = {
            "quiz_id": uuid4().hex[:8],
            "topic": topic,
            "title": title,
            "questions": questions,
            "current_index": 0,
            "score": 0,
            "answers": [],
            "created_at": self._now_iso(),
        }
        self.data["reading_quiz"] = quiz
        self.save()
        return quiz

    @_synchronized
    def get_reading_quiz(self) -> dict[str, Any] | None:
        quiz = self.data.get("reading_quiz")
        return quiz if isinstance(quiz, dict) else None

    @_synchronized
    def record_reading_quiz_answer(
        self,
        quiz_id: str,
        q_index: int,
        selected_index: int,
        *,
        save_now: bool = True,
        sync_cloud: bool = True,
    ) -> dict[str, Any] | None:
        """
        Registra la respuesta de una pregunta del quiz lector, valida que corresponda
        al índice actual y avanza al siguiente paso.
        """
        quiz = self.get_reading_quiz()
        if not quiz or quiz.get("quiz_id") != quiz_id:
            return None

        questions = quiz.get("questions", [])
        current_idx = int(quiz.get("current_index", 0) or 0)
        if q_index != current_idx or current_idx < 0 or current_idx >= len(questions):
            return {"stale": True, "quiz": quiz}

        q_obj = questions[current_idx]
        correct_idx = int(q_obj.get("correct_index", 0) or 0)
        is_correct = selected_index == correct_idx
        if is_correct:
            quiz["score"] = int(quiz.get("score", 0) or 0) + 1

        quiz.setdefault("answers", []).append(
            {
                "q_index": current_idx,
                "selected_index": selected_index,
                "correct_index": correct_idx,
                "is_correct": is_correct,
            }
        )
        quiz["current_index"] = current_idx + 1
        finished = quiz["current_index"] >= len(questions)
        self.data["reading_quiz"] = None if finished else quiz
        feed = self._ensure_desktop_feed()
        feed["state_version"] = int(feed.get("state_version", 0) or 0) + 1
        if finished:
            total = len(questions)
            score = int(quiz.get("score", 0) or 0)
            pct = round((score / total) * 100) if total else 0
            self.append_desktop_chat(
                role="bot",
                kind="summary",
                title="Reading Quiz Complete",
                html=f"📖 <b>READING QUIZ COMPLETE ({score}/{total} — {pct}%)</b>",
                save_now=False,
            )
        if save_now:
            self.save(sync_cloud=sync_cloud)

        return {
            "stale": False,
            "quiz": quiz,
            "question": q_obj,
            "q_index": current_idx,
            "selected_index": selected_index,
            "correct_index": correct_idx,
            "is_correct": is_correct,
            "finished": finished,
            "score": quiz["score"],
            "total": len(questions),
        }

    # -------------------------------------------------------------------------
    # Quiz Contextual de Vocabulario (/quiz — Selección Múltiple A-D + FSRS)
    # -------------------------------------------------------------------------
    @_synchronized
    def get_vocab_quiz_terms(self, count: int = 10, distractor_count: int = 14) -> tuple[list[dict[str, Any]], list[str]]:
        """Selecciona hasta `count` términos variando entre vencidos (due), débiles activos y rotación fresca del banco."""
        terms = list(self.data.get("terms", {}).values())
        if not terms:
            return [], []

        today_str = self._today_str()
        due = [t for t in terms if t.get("next_review_date", "9999-12-31") <= today_str]
        weak = [t for t in terms if t not in due and self._term_weakness_score(t) > 0]
        fresh_active = [
            t for t in terms
            if t not in due and t not in weak
            and t.get("last_reviewed") != today_str
            and t.get("status") in ("learning", "reviewing")
        ]
        rest_not_today = [
            t for t in terms
            if t not in due and t not in weak and t not in fresh_active
            and t.get("last_reviewed") != today_str
        ]
        reviewed_today = [
            t for t in terms
            if t not in due and t not in weak and t not in fresh_active and t not in rest_not_today
        ]

        for bucket in (due, weak, fresh_active, rest_not_today, reviewed_today):
            random.shuffle(bucket)
        weak.sort(key=self._term_weakness_score, reverse=True)

        ordered = due + weak + fresh_active + rest_not_today + reviewed_today
        chosen: list[dict[str, Any]] = []
        seen_keys: set[str] = set()
        for t in ordered:
            k = str(t.get("term", "")).strip().lower()
            if k and k not in seen_keys:
                seen_keys.add(k)
                chosen.append(t)
            if len(chosen) >= count:
                break

        distractors: list[str] = []
        shuffled_all = list(terms)
        random.shuffle(shuffled_all)
        for t in shuffled_all:
            name = str(t.get("term", "")).strip()
            if name and name.lower() not in seen_keys:
                distractors.append(name)
            if len(distractors) >= distractor_count:
                break

        return chosen, distractors

    @_synchronized
    def get_weak_rescue_terms(
        self,
        count: int = 5,
        distractor_count: int = 12,
    ) -> tuple[list[dict[str, Any]], list[str]]:
        """Selecciona términos débiles/leeches priorizando fallos, rachas negativas y alta dificultad FSRS."""
        terms = list(self.data.get("terms", {}).values())
        if not terms:
            return [], []

        today_str = self._today_str()

        def _rescue_rank(rec: dict[str, Any]) -> tuple[Any, ...]:
            is_leech = 1 if rec.get("is_leech") else 0
            weak_score = self._term_weakness_score(rec)
            fails = int(rec.get("fail_count", 0) or 0) + int(rec.get("quiz_fails", 0) or 0) + int(rec.get("lapses", 0) or 0)
            diff = float(rec.get("difficulty", 5.0) or 5.0)
            is_due = 1 if rec.get("next_review_date", "9999-12-31") <= today_str else 0
            is_learning = 1 if rec.get("status") == "learning" else 0
            return (is_leech, weak_score, fails, is_due, is_learning, diff)

        shuffled = list(terms)
        random.shuffle(shuffled)
        shuffled.sort(key=_rescue_rank, reverse=True)

        chosen = shuffled[: min(count, len(shuffled))]
        chosen_keys = {str(t.get("term", "")).strip().lower() for t in chosen}

        distractors: list[str] = []
        rest = list(terms)
        random.shuffle(rest)
        for t in rest:
            name = str(t.get("term", "")).strip()
            if name and name.lower() not in chosen_keys:
                distractors.append(name)
            if len(distractors) >= distractor_count:
                break

        return chosen, distractors

    @_synchronized
    def set_vocab_quiz(self, questions: list[dict[str, Any]], quiz_mode: str = "quiz") -> dict[str, Any]:
        """Guarda un quiz contextual, mixto o de rescate (/quiz, /mix, /weak) sincronizado con desktop."""
        if quiz_mode == "mix":
            clean_mode = "mix"
            title = "Adaptive Mix Quiz"
        elif quiz_mode == "weak":
            clean_mode = "weak"
            title = "Weakness & Error Rescue Drill"
        else:
            clean_mode = "quiz"
            title = "Contextual Recall Quiz"
        quiz = {
            "quiz_id": uuid4().hex[:8],
            "mode": clean_mode,
            "title": title,
            "questions": questions,
            "current_index": 0,
            "score": 0,
            "answers": [],
            "created_at": self._now_iso(),
        }
        self.data["vocab_quiz"] = quiz
        feed = self._ensure_desktop_feed()
        feed["state_version"] = int(feed.get("state_version", 0) or 0) + 1
        self.save()
        return quiz

    @_synchronized
    def get_vocab_quiz(self) -> dict[str, Any] | None:
        quiz = self.data.get("vocab_quiz")
        return quiz if isinstance(quiz, dict) else None

    @_synchronized
    def record_vocab_quiz_answer(
        self,
        quiz_id: str,
        q_index: int,
        selected_index: int,
        *,
        save_now: bool = True,
        sync_cloud: bool = True,
    ) -> dict[str, Any] | None:
        """Evalúa una respuesta del quiz contextual, actualiza FSRS + racha y registra en desktop chat."""
        quiz = self.get_vocab_quiz()
        if not quiz or quiz.get("quiz_id") != quiz_id:
            return None

        questions = quiz.get("questions", [])
        current_idx = int(quiz.get("current_index", 0) or 0)
        if q_index != current_idx or current_idx < 0 or current_idx >= len(questions):
            return {"stale": True, "quiz": quiz}

        q_obj = questions[current_idx]
        correct_idx = int(q_obj.get("correct_index", 0) or 0)
        options = list(q_obj.get("options", []))
        is_correct = selected_index == correct_idx
        if is_correct:
            quiz["score"] = int(quiz.get("score", 0) or 0) + 1

        target_term = str(q_obj.get("target_term", "")).strip()
        q_kind = str(q_obj.get("question_kind", "context")).strip().lower()
        raw_err_cat = str(q_obj.get("error_category") or "").strip().lower()
        error_cat = self._normalize_error_category(raw_err_cat) if raw_err_cat else ""
        terms_map = self.data.get("terms", {})
        matched_key = ""
        if target_term:
            t_low = target_term.lower()
            if t_low in terms_map:
                matched_key = t_low
            else:
                for k in terms_map:
                    kl = k.lower()
                    if kl == t_low or re.search(rf"\b{re.escape(kl)}\b", t_low) or re.search(rf"\b{re.escape(t_low)}\b", kl):
                        matched_key = k
                        break

        srs_updates_plain: list[str] = []
        srs_updates_html: list[str] = []
        if matched_key and (q_kind != "spot_trap"):
            rec = terms_map.get(matched_key)
            if is_correct and isinstance(rec, dict):
                # En /quiz (reconocimiento A-D), acertar NUNCA empuja el término a fechas lejanas
                # ni penaliza con lapses/leech: si vencía hoy, lo deja a +1d esperando un /review real;
                # si aún no vencía, conserva su fecha, intervalo, status y last_reviewed intactos.
                self._ensure_fsrs_fields(rec)
                today = datetime.now(BOGOTA_TZ).date()
                today_str = today.strftime("%Y-%m-%d")
                old_i = int(rec.get("interval_days", 1) or 1)
                cur_next = str(rec.get("next_review_date") or today_str)
                rec["quiz_attempts"] = int(rec.get("quiz_attempts", 0) or 0) + 1
                rec["reviews_count"] = int(rec.get("reviews_count", 0) or 0) + 1
                rec["success_count"] = int(rec.get("success_count", 0) or 0) + 1
                rec["weakness_streak"] = max(0, int(rec.get("weakness_streak", 0) or 0) - 1)
                rec["quiz_fails"] = max(0, int(rec.get("quiz_fails", 0) or 0) - 1)
                term_upper = rec["term"].upper()
                leech_tag = " ⚠️Leech" if rec.get("is_leech") else ""
                if cur_next <= today_str:
                    tomorrow_str = (today + timedelta(days=1)).strftime("%Y-%m-%d")
                    rec["last_reviewed"] = today_str
                    rec["next_review_date"] = tomorrow_str
                    rec["interval_days"] = 1
                    rec["old_interval_days"] = old_i
                    rec["status"] = "learning"
                    rec.pop("deferred_backlog", None)
                    next_pretty = self.format_review_date_en(tomorrow_str)
                    srs_updates_plain.append(f"• {term_upper}: {old_i}d -> 1d (Next: {next_pretty} · Quiz cap){leech_tag}")
                    srs_updates_html.append(f"• <b><u>{term_upper}</u></b>: <code>{old_i}d</code> ➔ <code>1d</code> (Next: <code>{next_pretty}</code> · pending /review){leech_tag}")
                else:
                    next_pretty = self.format_review_date_en(cur_next)
                    srs_updates_plain.append(f"• {term_upper}: kept {old_i}d (Next: {next_pretty} · Quiz){leech_tag}")
                    srs_updates_html.append(f"• <b><u>{term_upper}</u></b>: kept <code>{old_i}d</code> (Next: <code>{next_pretty}</code>){leech_tag}")
            else:
                updated_rec = self.update_term_review(
                    matched_key,
                    passed=False,
                    is_intraday=True,
                    rating=1,
                    save_now=False,
                    log_activity=False,
                )
                if updated_rec:
                    updated_rec["quiz_attempts"] = int(updated_rec.get("quiz_attempts", 0) or 0) + 1
                    updated_rec["quiz_fails"] = int(updated_rec.get("quiz_fails", 0) or 0) + 1
                    new_i = int(updated_rec.get("interval_days", 1) or 1)
                    next_d = str(updated_rec.get("next_review_date") or "")
                    next_pretty = self.format_review_date_en(next_d)
                    term_upper = updated_rec["term"].upper()
                    leech_tag = " ⚠️Leech" if updated_rec.get("is_leech") else ""
                    srs_updates_plain.append(f"• {term_upper}: short cycle {new_i}d (Next: {next_pretty}) 🎯Reinforce{leech_tag}")
                    srs_updates_html.append(f"• <b><u>{term_upper}</u></b>: short cycle <code>{new_i}d</code> (Next: <code>{next_pretty}</code>) 🎯Reinforce{leech_tag}")
        self.record_daily_activity("quizzes", count=1, save_now=False)

        chosen_label = options[selected_index] if 0 <= selected_index < len(options) else "?"
        if q_kind == "spot_trap" and error_cat:
            if not is_correct:
                self.record_error_patterns(
                    [{"category": error_cat, "example": chosen_label}],
                    update_streaks=False,
                    save_now=False,
                )
            else:
                ebank = self.data.get("error_bank", {})
                if isinstance(ebank, dict) and error_cat in ebank and not ebank[error_cat].get("resolved"):
                    ebank[error_cat]["clean_streak"] = int(ebank[error_cat].get("clean_streak", 0) or 0) + 1
                    if ebank[error_cat]["clean_streak"] >= ERROR_EXTINCTION_STREAK:
                        ebank[error_cat]["resolved"] = True
                        ebank[error_cat]["relapsed"] = False
                        ebank[error_cat]["resolved_at"] = self._today_str()

        streak_days = self.update_daily_streak()

        quiz.setdefault("answers", []).append(
            {
                "q_index": current_idx,
                "target_term": target_term,
                "selected_index": selected_index,
                "correct_index": correct_idx,
                "is_correct": is_correct,
            }
        )
        quiz["current_index"] = current_idx + 1
        finished = quiz["current_index"] >= len(questions)
        self.data["vocab_quiz"] = None if finished else quiz

        correct_label = self._sentence_case(options[correct_idx] if 0 <= correct_idx < len(options) else target_term)
        chosen_sc = self._sentence_case(chosen_label)
        letters = ["A", "B", "C", "D"]
        sel_letter = letters[selected_index] if 0 <= selected_index < len(letters) else "?"
        cor_letter = letters[correct_idx] if 0 <= correct_idx < len(letters) else "?"

        quiz_title = str(quiz.get("title", "Contextual Recall Quiz"))
        kind_tag = q_kind.replace("_", " ").title() if quiz.get("mode") in ("mix", "weak") else ""
        prefix_title = f"{quiz_title} · {kind_tag}" if kind_tag else quiz_title

        self.append_desktop_chat(
            role="user",
            kind="user",
            title=prefix_title,
            text=f"Q{current_idx + 1}/{len(questions)}: {sel_letter}) {chosen_sc}",
            save_now=False,
        )
        verdict_html = (
            f"✅ <b>CORRECT!</b> ({sel_letter}) <b>{html.escape(self._sentence_case(self._clean_widget_text(correct_label)))}</b>"
            if is_correct
            else f"❌ <b>INCORRECT</b> — Correct: <b>{cor_letter})</b> <b>{html.escape(self._sentence_case(self._clean_widget_text(correct_label)))}</b>"
        )
        expl = html.escape(self._clean_widget_text(q_obj.get("explanation", "")))
        q_clean = html.escape(self._sentence_case(self._clean_widget_text(q_obj.get("question", ""))))
        self.append_desktop_chat(
            role="bot",
            kind="feedback",
            title=f"{prefix_title} (Q{current_idx + 1}/{len(questions)})",
            html=f"{verdict_html}\n\n<blockquote>{q_clean}</blockquote>\n\n💡 <i>{expl}</i>",
            srs_updates=srs_updates_plain,
            save_now=False,
        )
        missed_terms: list[str] = []
        if finished:
            seen_missed: set[str] = set()
            for ans in quiz.get("answers", []):
                if not ans.get("is_correct"):
                    mt = str(ans.get("target_term", "")).strip()
                    if mt and mt.lower() not in seen_missed and mt.lower() in terms_map:
                        seen_missed.add(mt.lower())
                        missed_terms.append(mt.upper())
            total = len(questions)
            score = int(quiz.get("score", 0) or 0)
            pct = round((score / total) * 100) if total else 0
            reinforce_line = (
                f"\n\n🎯 <b>REINFORCE:</b> <code>{', '.join(missed_terms)}</code>"
                if missed_terms
                else "\n\n✅ <i>Clean sweep!</i>"
            )
            self.append_desktop_chat(
                role="bot",
                kind="summary",
                title=f"{quiz_title} Complete",
                html=(
                    f"🏆 <b>{html.escape(quiz_title.upper())} ({score}/{total} — {pct}%)</b>  •  🔥 <b>{streak_days}d streak</b>"
                    f"{reinforce_line}"
                ),
                save_now=False,
            )

        if save_now:
            self.save(sync_cloud=sync_cloud)

        return {
            "stale": False,
            "quiz": quiz,
            "question": q_obj,
            "q_index": current_idx,
            "selected_index": selected_index,
            "correct_index": correct_idx,
            "is_correct": is_correct,
            "finished": finished,
            "score": quiz["score"],
            "total": len(questions),
            "streak_days": streak_days,
            "missed_terms": missed_terms,
            "srs_updates_plain": srs_updates_plain,
            "srs_updates_html": srs_updates_html,
        }

    # -------------------------------------------------------------------------
    # Banco de Estructuras Gramaticales (/grammar)
    # -------------------------------------------------------------------------
    @_synchronized
    def add_grammar_structure(self, name: str, formula: str = "", summary: str = "") -> None:
        """
        Registra una estructura gramatical estudiada por el usuario en `grammar_bank`
        para que luego sea integrada en las lecturas diarias (/read).
        """
        if "grammar_bank" not in self.data or not isinstance(self.data["grammar_bank"], list):
            self.data["grammar_bank"] = []

        clean_name = name.strip()
        if not clean_name:
            return

        for item in self.data["grammar_bank"]:
            if isinstance(item, dict) and item.get("name", "").lower() == clean_name.lower():
                item["formula"] = formula or item.get("formula", "")
                item["summary"] = summary or item.get("summary", "")
                self.save()
                return

        self.data["grammar_bank"].append(
            {
                "name": clean_name,
                "formula": formula,
                "summary": summary,
                "date_added": self._today_str(),
            }
        )
        self.save()

    @_synchronized
    def get_grammar_bank(self) -> list[dict[str, str]]:
        bank = self.data.get("grammar_bank")
        return bank if isinstance(bank, list) else []

    # -------------------------------------------------------------------------
    # Gestión del Reto Activo (Sesiones interactivas en 4 pasos por defecto)
    # -------------------------------------------------------------------------
    @_synchronized
    def set_active_challenge(
        self,
        session_type: str,
        target_terms: list[str],
        challenge_text: str,
        is_intraday: bool = False,
        step: int = 1,
        total_steps: int = 4,
        reference_text: str | None = None,
        extra: dict[str, Any] | None = None,
    ) -> None:
        challenge_payload: dict[str, Any] = {
            "session_type": session_type,
            "target_terms": target_terms,
            "challenge_text": challenge_text,
            "is_intraday": is_intraday,
            "step": step,
            "total_steps": total_steps,
            "timestamp": self._now_iso(),
        }
        if reference_text:
            challenge_payload["reference_text"] = reference_text
        if isinstance(extra, dict):
            challenge_payload.update(extra)
        if session_type in ("weekend_rewrite", "weekend_prepositions", "weekend_production"):
            self._record_weekend_coverage(target_terms)
        self.data["active_challenge"] = challenge_payload
        feed = self._ensure_desktop_feed()
        feed["last_feedback"] = None
        self.append_desktop_chat(
            role="bot",
            kind="challenge",
            title=session_type.replace("_", " ").title(),
            html=challenge_text,
            step=step,
            total_steps=total_steps,
            session_type=session_type,
            target_terms=target_terms,
            has_audio=bool(reference_text or target_terms),
            audio_kind="challenge" if reference_text else ("pronounce" if target_terms else ""),
            save_now=False,
        )
        self.save()

    @_synchronized
    def advance_challenge_step(
        self,
        next_prompt: str,
        *,
        used_grammar: str | None = None,
        used_archetype: str | None = None,
        next_reference_text: str | None = None,
        save_now: bool = True,
        sync_cloud: bool = True,
    ) -> dict[str, Any] | None:
        """Avanza al siguiente paso de la sesión activa o la cierra si terminó."""
        challenge = self.data.get("active_challenge")
        if not challenge:
            return None
        current_step = int(challenge.get("step", 1) or 1)
        total_steps = int(challenge.get("total_steps", 4) or 4)
        feed = self._ensure_desktop_feed()
        feed["state_version"] = int(feed.get("state_version", 0) or 0) + 1
        if current_step < total_steps:
            next_step = current_step + 1
            step_key = str(next_step)
            challenge["step"] = next_step
            challenge["challenge_text"] = next_prompt
            if next_reference_text is not None:
                challenge["reference_text"] = next_reference_text
            for defer_field in ("deferred_cards", "deferred_audios", "deferred_references"):
                if isinstance(challenge.get(defer_field), dict):
                    challenge[defer_field].pop(step_key, None)
            if used_grammar:
                ug = list(challenge.get("used_grammars") or [])
                if used_grammar not in ug:
                    ug.append(used_grammar)
                challenge["used_grammars"] = ug[-12:]
            if used_archetype:
                ua = list(challenge.get("used_archetypes") or [])
                if used_archetype not in ua:
                    ua.append(used_archetype)
                challenge["used_archetypes"] = ua[-12:]
            challenge.pop("awaiting_final_choice", None)
            challenge.pop("pending_final_step", None)
            challenge.pop("pending_final_grammar", None)
            challenge.pop("pending_final_archetype", None)
            self.append_desktop_chat(
                role="bot",
                kind="challenge",
                title=str(challenge.get("session_type", "practice")).replace("_", " ").title(),
                html=next_prompt,
                step=next_step,
                total_steps=total_steps,
                session_type=str(challenge.get("session_type", "")),
                target_terms=list(challenge.get("target_terms", [])),
                has_audio=bool(challenge.get("reference_text") or challenge.get("target_terms")),
                audio_kind="challenge" if challenge.get("reference_text") else ("pronounce" if challenge.get("target_terms") else ""),
                save_now=False,
            )
            if save_now:
                self.save(sync_cloud=sync_cloud)
            return challenge
        else:
            self.data["active_challenge"] = None
            if save_now:
                self.save(sync_cloud=sync_cloud)
            return None

    @_synchronized
    def stage_pending_final_step(
        self,
        pending_prompt: str,
        *,
        pending_grammar: str | None = None,
        pending_archetype: str | None = None,
        save_now: bool = True,
        sync_cloud: bool = True,
    ) -> dict[str, Any] | None:
        """Pausa la sesión tras completar el penúltimo paso (Paso 6 de 7) guardando el Paso 7 listo por si el usuario decide continuar."""
        challenge = self.data.get("active_challenge")
        if not challenge:
            return None
        challenge["awaiting_final_choice"] = True
        challenge["pending_final_step"] = pending_prompt
        if pending_grammar:
            challenge["pending_final_grammar"] = pending_grammar
        if pending_archetype:
            challenge["pending_final_archetype"] = pending_archetype
        feed = self._ensure_desktop_feed()
        feed["state_version"] = int(feed.get("state_version", 0) or 0) + 1
        if save_now:
            self.save(sync_cloud=sync_cloud)
        return challenge

    @_synchronized
    def clear_active_challenge(self, *, save_now: bool = True, sync_cloud: bool = True) -> None:
        self.data["active_challenge"] = None
        feed = self._ensure_desktop_feed()
        feed["state_version"] = int(feed.get("state_version", 0) or 0) + 1
        if save_now:
            self.save(sync_cloud=sync_cloud)

    @_synchronized
    def get_active_challenge(self) -> dict[str, Any] | None:
        return self.data.get("active_challenge")

    def _ensure_desktop_feed(self) -> dict[str, Any]:
        feed = self.data.get("desktop_feed")
        if not isinstance(feed, dict):
            feed = {
                "state_version": 1,
                "notify_event_id": 0,
                "notify_event": None,
                "reading": None,
                "last_feedback": None,
                "last_grammar_lesson": None,
                "chat_history": [],
                "chat_seq": 0,
            }
            self.data["desktop_feed"] = feed
        feed.setdefault("last_grammar_lesson", None)
        if not isinstance(feed.get("chat_history"), list):
            feed["chat_history"] = []
        feed.setdefault("chat_seq", len(feed["chat_history"]))
        return feed

    @_synchronized
    def append_desktop_chat(
        self,
        role: str,
        kind: str,
        title: str = "",
        html: str = "",
        text: str = "",
        transcription: str = "",
        step: int = 0,
        total_steps: int = 0,
        session_type: str = "",
        target_terms: list[str] | None = None,
        srs_updates: list[str] | None = None,
        habit_events: list[str] | None = None,
        has_audio: bool = False,
        audio_kind: str = "",
        c1_upgrade_text: str = "",
        save_now: bool = False,
    ) -> dict[str, Any]:
        """Agrega un mensaje cronológico al historial tipo chat del plugin Omarchy."""
        feed = self._ensure_desktop_feed()
        seq = int(feed.get("chat_seq", 0) or 0) + 1
        feed["chat_seq"] = seq
        entry = {
            "id": seq,
            "role": role,
            "kind": kind,
            "title": title,
            "html": html,
            "text": text,
            "transcription": transcription,
            "step": int(step or 0),
            "total_steps": int(total_steps or 0),
            "session_type": session_type,
            "target_terms": list(target_terms or []),
            "srs_updates": list(srs_updates or []),
            "habit_events": list(habit_events or []),
            "has_audio": bool(has_audio),
            "audio_kind": audio_kind,
            "c1_upgrade_text": str(c1_upgrade_text or "").strip(),
            "time_label": datetime.now(BOGOTA_TZ).strftime("%H:%M"),
            "timestamp": self._now_iso(),
        }
        history = feed["chat_history"]
        history.append(entry)
        if len(history) > 36:
            feed["chat_history"] = history[-36:]
        feed["state_version"] = int(feed.get("state_version", 0) or 0) + 1
        if save_now:
            self.save()
        return entry

    @_synchronized
    def clear_desktop_chat(self, save_now: bool = True) -> None:
        feed = self._ensure_desktop_feed()
        feed["chat_history"] = []
        feed["last_feedback"] = None
        feed["state_version"] = int(feed.get("state_version", 0) or 0) + 1
        if save_now:
            self.save()

    @_synchronized
    def record_desktop_event(
        self,
        kind: str,
        title: str,
        body: str,
        notify_pc: bool = True,
        save_now: bool = False,
    ) -> int:
        """Registra un evento para sincronizar el plugin Omarchy (notifica si `notify_pc=True`)."""
        feed = self._ensure_desktop_feed()
        feed["state_version"] = int(feed.get("state_version", 0) or 0) + 1
        event_id = int(feed.get("notify_event_id", 0) or 0)
        if notify_pc:
            event_id += 1
            feed["notify_event_id"] = event_id
            feed["notify_event"] = {
                "event_id": event_id,
                "kind": kind,
                "title": self._truncate_widget_text(title, 90),
                "body": self._truncate_widget_text(body, 220),
                "timestamp": self._now_iso(),
            }
        if save_now:
            self.save()
        return event_id

    @_synchronized
    def record_desktop_reading(
        self,
        topic: str,
        title: str,
        formatted_html: str,
        plain_text: str,
        listening_first: bool,
        notify_pc: bool = True,
    ) -> None:
        """Guarda la lectura más reciente para que pueda leerse/escucharse desde el plugin del PC."""
        feed = self._ensure_desktop_feed()
        feed["reading"] = {
            "topic": topic,
            "title": title,
            "formatted_html": formatted_html,
            "plain_text": plain_text,
            "listening_first": bool(listening_first),
            "revealed": not bool(listening_first),
            "timestamp": self._now_iso(),
        }
        kind = "listen" if listening_first else "read"
        prefix = "🎧 Listening-First" if listening_first else "📖 Daily Reading"
        self.record_desktop_event(
            kind=kind,
            title=f"{prefix}: {title}",
            body=f"Topic: {topic}",
            notify_pc=notify_pc,
            save_now=True,
        )

    @_synchronized
    def reveal_desktop_reading(self) -> dict[str, Any] | None:
        feed = self._ensure_desktop_feed()
        reading = feed.get("reading")
        if not isinstance(reading, dict):
            return None
        reading["revealed"] = True
        feed["state_version"] = int(feed.get("state_version", 0) or 0) + 1
        self.save()
        return reading

    @_synchronized
    def record_desktop_feedback(self, payload: dict[str, Any], save_now: bool = False) -> None:
        feed = self._ensure_desktop_feed()
        feed["last_feedback"] = {**payload, "timestamp": self._now_iso()}
        feed["state_version"] = int(feed.get("state_version", 0) or 0) + 1
        if save_now:
            self.save()

    @_synchronized
    def record_desktop_grammar_lesson(
        self,
        topic: str,
        structure_name: str,
        formula: str,
        formatted_html: str,
        save_now: bool = True,
    ) -> None:
        feed = self._ensure_desktop_feed()
        feed["last_grammar_lesson"] = {
            "topic": topic,
            "structure_name": structure_name,
            "formula": formula,
            "formatted_html": formatted_html,
            "timestamp": self._now_iso(),
        }
        feed["state_version"] = int(feed.get("state_version", 0) or 0) + 1
        if save_now:
            self.save()

    def build_notification_banner(self, term_names: list[str]) -> str:
        """
        Construye el texto limpio de notificación con ÚNICAMENTE la palabra y su definición.
        """
        lines: list[str] = []
        terms_map = self.data.get("terms", {})
        for name in term_names:
            rec = terms_map.get(name.strip().lower())
            if rec:
                meaning = rec.get("meaning", "").strip()
                lines.append(f"🔥 <b>{rec['term'].upper()}</b> — {meaning}")
            else:
                lines.append(f"🔥 <b>{name.upper()}</b>")
        return "\n".join(lines) if lines else "🔥 <b>C1 English Practice Ready</b>"

    def _ensure_daily_pacing(self) -> dict[str, Any]:
        raw = self.data.get("daily_pacing")
        if not isinstance(raw, dict):
            raw = {}
        pacing = {
            "daily_review_cap": max(3, min(30, int(raw.get("daily_review_cap", 8) or 8))),
            "last_rebalance_date": str(raw.get("last_rebalance_date", "") or ""),
            "last_moved_count": int(raw.get("last_moved_count", 0) or 0),
            "day_off_date": str(raw.get("day_off_date", "") or ""),
            "day_off_dates": [str(d) for d in (raw.get("day_off_dates") or []) if d][-30:],
        }
        self.data["daily_pacing"] = pacing
        return pacing

    @_synchronized
    def is_day_off_today(self) -> bool:
        pacing = self._ensure_daily_pacing()
        return pacing["day_off_date"] == self._today_str()

    @_synchronized
    def get_pacing_state(self) -> dict[str, Any]:
        pacing = self._ensure_daily_pacing()
        today_str = self._today_str()
        terms = list(self.data.get("terms", {}).values())
        due_today = sum(1 for t in terms if str(t.get("next_review_date") or "9999-12-31") <= today_str)
        deferred_count = sum(1 for t in terms if t.get("deferred_backlog"))
        return {
            "daily_cap": pacing["daily_review_cap"],
            "day_off_active": pacing["day_off_date"] == today_str,
            "day_off_date": pacing["day_off_date"],
            "deferred_count": deferred_count,
            "last_moved_count": pacing["last_moved_count"] if pacing["last_rebalance_date"] == today_str else 0,
            "last_rebalance_date": pacing["last_rebalance_date"],
            "due_today": due_today,
        }

    @_synchronized
    def rebalance_overdue_terms(
        self,
        daily_cap: int | None = None,
        *,
        force: bool = False,
        include_today: bool = False,
        save_now: bool = True,
        sync_cloud: bool = True,
    ) -> dict[str, Any]:
        """
        Reparte suavemente los términos vencidos que exceden `daily_cap` entre los próximos 3–7+ días
        sin perder ni un solo término ni sus parámetros FSRS (stability/difficulty/reviews).
        Prioriza hoy los leeches, marcados difíciles y más débiles.
        """
        pacing = self._ensure_daily_pacing()
        cap = max(3, min(30, int(daily_cap or pacing["daily_review_cap"] or 8)))
        today = datetime.now(BOGOTA_TZ).date()
        today_str = today.strftime("%Y-%m-%d")
        terms_map = self.data.get("terms", {})
        if not isinstance(terms_map, dict) or not terms_map:
            return {"moved_count": 0, "kept_today": 0, "daily_cap": cap}

        due_items = [
            rec
            for rec in terms_map.values()
            if isinstance(rec, dict) and str(rec.get("next_review_date") or "9999-12-31") <= today_str
        ]

        # Avoid silently wiping normal same-day 'Again' retries unless it's a new day, forced, or a large spike
        if not force and pacing["last_rebalance_date"] == today_str and len(due_items) <= cap + 4:
            return {"moved_count": 0, "kept_today": len(due_items), "daily_cap": cap}

        keep_limit = 0 if include_today else cap
        if len(due_items) <= keep_limit:
            pacing["last_rebalance_date"] = today_str
            pacing["last_moved_count"] = 0
            if save_now:
                self.save(sync_cloud=sync_cloud)
            return {"moved_count": 0, "kept_today": len(due_items), "daily_cap": cap}

        def _urgency_rank(rec: dict[str, Any]) -> tuple[Any, ...]:
            raw_d = str(rec.get("next_review_date") or "9999-12-31").replace("-", "")[:8]
            date_num = int(raw_d) if raw_d.isdigit() else 99991231
            return (
                1 if rec.get("user_flagged_hard") else 0,
                1 if rec.get("is_leech") else 0,
                self._term_weakness_score(rec),
                int(rec.get("fail_count", 0) or 0) + int(rec.get("quiz_fails", 0) or 0),
                -float(rec.get("stability", 1.0) or 1.0),
                -date_num,
            )

        # Ordenar por urgencia: los más críticos se quedan hoy
        due_items.sort(key=_urgency_rank, reverse=True)
        # Re-ordenar empate por fecha más vieja primero para mantener equidad
        keep_today = due_items[:keep_limit]
        overflow = due_items[keep_limit:]

        # Contar carga ya agendada en cada día futuro
        day_loads: dict[str, int] = {}
        overflow_ids = {id(r) for r in overflow}
        for rec in terms_map.values():
            if not isinstance(rec, dict) or id(rec) in overflow_ids:
                continue
            d_str = str(rec.get("next_review_date") or "")
            if d_str > today_str:
                day_loads[d_str] = day_loads.get(d_str, 0) + 1

        moved = 0
        for rec in overflow:
            # Buscar el primer día desde mañana hasta +30d que aún tenga cupo < cap
            chosen_date_str = ""
            for offset in range(1, 31):
                cand = (today + timedelta(days=offset)).strftime("%Y-%m-%d")
                if day_loads.get(cand, 0) < cap:
                    chosen_date_str = cand
                    break
            if not chosen_date_str:
                chosen_date_str = (today + timedelta(days=7)).strftime("%Y-%m-%d")
            rec["next_review_date"] = chosen_date_str
            rec["deferred_backlog"] = True
            day_loads[chosen_date_str] = day_loads.get(chosen_date_str, 0) + 1
            moved += 1

        for rec in keep_today:
            rec.pop("deferred_backlog", None)

        pacing["last_rebalance_date"] = today_str
        pacing["last_moved_count"] = moved
        if save_now:
            self.save(sync_cloud=sync_cloud)
        return {"moved_count": moved, "kept_today": len(keep_today), "daily_cap": cap}

    @_synchronized
    def ensure_daily_rebalance(self, *, save_now: bool = True, sync_cloud: bool = True) -> dict[str, Any]:
        if self.is_day_off_today():
            return {"moved_count": 0, "kept_today": 0, "daily_cap": self._ensure_daily_pacing()["daily_review_cap"]}
        return self.rebalance_overdue_terms(force=False, include_today=False, save_now=save_now, sync_cloud=sync_cloud)

    @_synchronized
    def activate_day_off(self, *, save_now: bool = True, sync_cloud: bool = True) -> dict[str, Any]:
        """Activa Día Libre hoy: protege la racha, reparte todos los pendientes de hoy desde mañana (<= cap/día)."""
        pacing = self._ensure_daily_pacing()
        today_str = self._today_str()
        pacing["day_off_date"] = today_str
        if today_str not in pacing["day_off_dates"]:
            pacing["day_off_dates"].append(today_str)
            pacing["day_off_dates"] = pacing["day_off_dates"][-30:]
        res = self.rebalance_overdue_terms(
            daily_cap=pacing["daily_review_cap"],
            force=True,
            include_today=True,
            save_now=save_now,
            sync_cloud=sync_cloud,
        )
        streak_raw = self.data.get("streak")
        cur_streak = int((streak_raw or {}).get("current", 0) or 0) if isinstance(streak_raw, dict) else 0
        return {
            **res,
            "day_off_date": today_str,
            "streak_protected": cur_streak,
        }

    @_synchronized
    def update_daily_streak(self, *, save_now: bool = False, sync_cloud: bool = True) -> int:
        """Actualiza y devuelve la racha de días consecutivos practicando (respetando días libres / freeze)."""
        today = datetime.now(BOGOTA_TZ).date()
        today_str = today.strftime("%Y-%m-%d")
        yesterday_str = (today - timedelta(days=1)).strftime("%Y-%m-%d")
        day_off_set = set(self._ensure_daily_pacing().get("day_off_dates") or [])

        streak = self.data.get("streak")
        if not isinstance(streak, dict):
            streak = {"current": 0, "best": 0, "last_date": ""}

        last_date = streak.get("last_date", "")
        current = int(streak.get("current", 0) or 0)
        best = int(streak.get("best", 0) or 0)

        # Caminar hacia atrás desde ayer saltando días libres protegidos
        bridged = False
        probe = today - timedelta(days=1)
        for _ in range(30):
            probe_str = probe.strftime("%Y-%m-%d")
            if last_date == probe_str:
                bridged = True
                break
            if probe_str in day_off_set:
                probe -= timedelta(days=1)
                continue
            break

        if last_date == today_str:
            pass  # Ya practicó hoy, mantiene racha
        elif last_date == yesterday_str or bridged:
            current += 1
        else:
            current = 1

        if current > best:
            best = current

        self.data["streak"] = {
            "current": current,
            "best": best,
            "last_date": today_str,
        }
        if save_now:
            self.save(sync_cloud=sync_cloud)
        return current

    @_synchronized
    def record_practice_interaction(
        self,
        user_text: str | None,
        transcription: str | None,
        evaluations: list[dict[str, Any]],
        feedback_message: str,
        *,
        save_now: bool = True,
    ) -> None:
        """Guarda en history_log la respuesta exacta del usuario y la retroalimentación recibida."""
        if "history_log" not in self.data or not isinstance(self.data["history_log"], list):
            self.data["history_log"] = []

        entry = {
            "timestamp": self._now_iso(),
            "user_text": user_text,
            "voice_transcription": transcription,
            "evaluations": evaluations,
            "feedback_message": feedback_message,
        }
        self.data["history_log"].append(entry)
        # Mantener las últimas 100 interacciones para no saturar el archivo
        self.data["history_log"] = self.data["history_log"][-100:]
        if save_now:
            self.save()

    # -------------------------------------------------------------------------
    # Banco Contrastivo ES->EN de Errores Fosilizados + Narrow Reading + Bosses
    # -------------------------------------------------------------------------
    _CANONICAL_ERROR_CATS = (
        "syntax_calque",
        "verb_collocation",
        "article_usage",
        "preposition_transfer",
        "false_friend",
        "tense_aspect",
    )

    @classmethod
    def _normalize_error_category(cls, raw_cat: str) -> str:
        """Mapea cualquier etiqueta libre del LLM a una de las 6 categorías canónicas ES->EN."""
        clean = re.sub(r"[\s\-/+]+", "_", str(raw_cat or "").strip().lower()).strip("_")
        if not clean:
            return ""
        if clean in cls._CANONICAL_ERROR_CATS:
            return clean
        if any(k in clean for k in ("prep",)):
            return "preposition_transfer"
        if any(k in clean for k in ("article", "determiner")):
            return "article_usage"
        if any(k in clean for k in ("false_friend", "cognate")):
            return "false_friend"
        if any(k in clean for k in ("tense", "aspect", "conditional", "modal", "passive")):
            return "tense_aspect"
        if any(k in clean for k in ("syntax", "calque", "word_order", "order", "clause", "indirect")):
            return "syntax_calque"
        if any(k in clean for k in ("colloc", "verb", "word_choice", "phrase", "plural", "uncount", "adverb", "adjective")):
            return "verb_collocation"
        return ""

    def cleanup_error_bank(self, save_now: bool = False) -> bool:
        """Fusiona categorías duplicadas/sucias del error_bank en las 6 categorías canónicas."""
        raw_bank = self.data.get("error_bank")
        if not isinstance(raw_bank, dict) or not raw_bank:
            return False
        cleaned: dict[str, dict[str, Any]] = {}
        changed = False
        for raw_cat, info in raw_bank.items():
            if not isinstance(info, dict):
                changed = True
                continue
            canon = self._normalize_error_category(raw_cat)
            if not canon:
                changed = True
                continue
            if canon != raw_cat:
                changed = True
            if canon not in cleaned:
                cleaned[canon] = {
                    "count": int(info.get("count", 0) or 0),
                    "examples": list(info.get("examples") or [])[-5:],
                    "clean_streak": int(info.get("clean_streak", 0) or 0),
                    "resolved": bool(info.get("resolved", False)),
                    "last_seen": str(info.get("last_seen", "")),
                }
                if info.get("resolved") and info.get("resolved_at"):
                    cleaned[canon]["resolved_at"] = info["resolved_at"]
            else:
                changed = True
                dst = cleaned[canon]
                dst["count"] = int(dst.get("count", 0) or 0) + int(info.get("count", 0) or 0)
                if not info.get("resolved", False):
                    dst["resolved"] = False
                    dst.pop("resolved_at", None)
                    dst["clean_streak"] = min(
                        int(dst.get("clean_streak", 0) or 0),
                        int(info.get("clean_streak", 0) or 0),
                    )
                ex_list = list(dst.get("examples") or [])
                for ex in info.get("examples") or []:
                    if ex and ex not in ex_list:
                        ex_list.append(ex)
                dst["examples"] = ex_list[-5:]
                if str(info.get("last_seen", "")) > str(dst.get("last_seen", "")):
                    dst["last_seen"] = str(info.get("last_seen", ""))
        if changed:
            self.data["error_bank"] = cleaned
            if save_now:
                self.save()
        return changed

    @_synchronized
    def get_terms_snapshot(self) -> list[dict[str, Any]]:
        """Devuelve una copia segura de los registros de términos bajo RLock."""
        return [dict(v) for v in self.data.get("terms", {}).values() if isinstance(v, dict)]

    @_synchronized
    def record_error_patterns(
        self,
        error_patterns: list[dict[str, Any]],
        update_streaks: bool = True,
        save_now: bool = True,
    ) -> dict[str, list[str]]:
        """
        Registra categorías de error L1 ES->L2 EN normalizadas a 6 categorías canónicas
        y actualiza rachas de extinción (`clean_streak`).
        """
        if "error_bank" not in self.data or not isinstance(self.data["error_bank"], dict):
            self.data["error_bank"] = {}

        self.cleanup_error_bank(save_now=False)
        bank = self.data["error_bank"]
        detected_cats: set[str] = set()
        newly_resolved: list[str] = []
        relapsed: list[str] = []
        updated = False
        today = self._today_str()

        for item in error_patterns or []:
            if not isinstance(item, dict):
                continue
            cat = self._normalize_error_category(str(item.get("category", "")))
            ex = str(item.get("example", "")).strip()
            if not cat:
                continue
            detected_cats.add(cat)
            entry = bank.setdefault(cat, {"count": 0, "examples": [], "clean_streak": 0, "resolved": False})
            was_resolved = bool(entry.get("resolved", False))
            entry["count"] = int(entry.get("count", 0) or 0) + 1
            entry["clean_streak"] = 0
            entry["last_seen"] = today
            if was_resolved:
                entry["resolved"] = False
                entry["relapsed"] = True
                entry.pop("resolved_at", None)
                relapsed.append(cat)
            if ex:
                examples = entry.setdefault("examples", [])
                if ex not in examples:
                    examples.append(ex)
                entry["examples"] = examples[-5:]
            updated = True

        if update_streaks:
            for cat, entry in bank.items():
                if not isinstance(entry, dict) or cat in detected_cats:
                    continue
                if entry.get("resolved"):
                    continue
                streak = int(entry.get("clean_streak", 0) or 0) + 1
                entry["clean_streak"] = streak
                updated = True
                if streak >= ERROR_EXTINCTION_STREAK:
                    entry["resolved"] = True
                    entry["relapsed"] = False
                    entry["resolved_at"] = today
                    newly_resolved.append(cat)

        if updated and save_now:
            self.save()
        return {"newly_resolved": newly_resolved, "relapsed": relapsed}

    @_synchronized
    def get_recent_user_mistakes(self, limit: int = 6) -> list[dict[str, str]]:
        """
        Extrae frases reales recientes del usuario que tuvieron correcciones concretas (`➔`)
        en `history_log` + ejemplos del `error_bank` para alimentar el juego /bugs (Hunt Your Own Bug).
        """
        mistakes: list[dict[str, str]] = []
        seen_inputs: set[str] = set()
        hist = self.data.get("history_log") or []
        for entry in reversed(hist[-40:]):
            if not isinstance(entry, dict):
                continue
            utterance = str(entry.get("user_text") or entry.get("voice_transcription") or "").strip()
            fb = str(entry.get("feedback_message") or "")
            if not utterance or len(utterance.split()) < 5:
                continue
            fb_low = fb.lower()
            if (
                "➔" not in fb
                or "no errors detected" in fb_low
                or "no major errors" in fb_low
                or "no grammar errors detected" in fb_low
                or "sharp, error-free delivery" in fb_low
                or "bug hunt verdict" in fb_low
            ):
                continue
            key = utterance.lower()[:60]
            if key in seen_inputs:
                continue
            seen_inputs.add(key)
            # Extraer hasta 2 líneas con `➔`
            fix_lines = [
                re.sub(r"<[^>]+>", "", ln).strip("• \t")
                for ln in fb.splitlines()
                if "➔" in ln
            ][:2]
            mistakes.append(
                {
                    "user_sentence": utterance[:260],
                    "fixes": " | ".join(fix_lines)[:260],
                    "date": str(entry.get("timestamp", ""))[:10],
                }
            )
            if len(mistakes) >= limit:
                break
        return mistakes

    @_synchronized
    def get_boss_terms(self, limit: int = 3) -> list[dict[str, Any]]:
        """Devuelve términos 'Boss' (leeches, marcados como difíciles o con >= 2 fallos)."""
        terms = list(self.data.get("terms", {}).values())
        bosses = [
            t
            for t in terms
            if isinstance(t, dict)
            and (t.get("is_leech") or t.get("user_flagged_hard") or int(t.get("lapses", 0) or 0) >= 2)
        ]
        bosses.sort(
            key=lambda x: (
                bool(x.get("user_flagged_hard")),
                bool(x.get("is_leech")),
                int(x.get("lapses", 0) or 0),
                int(x.get("fail_count", 0) or 0),
            ),
            reverse=True,
        )
        return bosses[:limit]

    @_synchronized
    def set_narrow_reading_topic(self, topic: str, sessions: int = 2) -> dict[str, Any]:
        """Activa Narrow Reading (Krashen): repite el mismo tema en las próximas N lecturas con ángulos nuevos."""
        clean = str(topic or "").strip()
        if not clean or sessions <= 0:
            self.data["narrow_reading"] = None
            self.save()
            return {}
        state = {"topic": clean, "remaining": int(sessions)}
        self.data["narrow_reading"] = state
        self.save()
        return state

    @_synchronized
    def get_narrow_reading_state(self) -> dict[str, Any] | None:
        nr = self.data.get("narrow_reading")
        if isinstance(nr, dict) and nr.get("topic") and int(nr.get("remaining", 0) or 0) > 0:
            return nr
        return None

    @_synchronized
    def consume_narrow_reading_topic(self) -> str | None:
        """Devuelve el tema activo de Narrow Reading y descuenta 1 sesión restante."""
        nr = self.get_narrow_reading_state()
        if not nr:
            return None
        topic = str(nr["topic"]).strip()
        rem = int(nr.get("remaining", 0) or 0) - 1
        if rem > 0:
            self.data["narrow_reading"] = {"topic": topic, "remaining": rem}
        else:
            self.data["narrow_reading"] = None
        self.save()
        return topic

    @_synchronized
    def get_top_error_patterns(self, limit: int = 3, include_resolved: bool = False) -> list[dict[str, Any]]:
        bank = self.data.get("error_bank")
        if not isinstance(bank, dict):
            return []
        items = []
        for cat, info in bank.items():
            if not isinstance(info, dict):
                continue
            is_resolved = bool(info.get("resolved", False))
            if not include_resolved and is_resolved:
                continue
            items.append(
                {
                    "category": cat,
                    "count": int(info.get("count", 0) or 0),
                    "clean_streak": int(info.get("clean_streak", 0) or 0),
                    "resolved": is_resolved,
                    "examples": info.get("examples", []) if isinstance(info.get("examples"), list) else [],
                }
            )
        ranked = sorted(items, key=lambda x: (not x["resolved"], x["count"]), reverse=True)
        return ranked[:limit]

    @staticmethod
    def analyze_written_text(text: str, error_count: int = 0) -> dict[str, Any]:
        """Calcula métricas lingüísticas deterministas (SLA CAF) en Python puro."""
        clean_text = (text or "").strip()
        if not clean_text:
            return {
                "word_count": 0,
                "unique_words": 0,
                "guiraud_index": 0.0,
                "ttr": 0.0,
                "avg_sentence_len": 0.0,
                "connector_hits": 0,
                "error_rate_per_100w": 0.0,
            }

        words = re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", clean_text.lower())
        word_count = len(words)
        if word_count == 0:
            return {
                "word_count": 0,
                "unique_words": 0,
                "guiraud_index": 0.0,
                "ttr": 0.0,
                "avg_sentence_len": 0.0,
                "connector_hits": 0,
                "error_rate_per_100w": 0.0,
            }

        unique_words = len(set(words))
        sentences = [s.strip() for s in re.split(r"[.!?]+", clean_text) if re.search(r"[A-Za-z]", s)]
        sentence_count = max(1, len(sentences))
        lowered = clean_text.lower()
        connector_hits = sum(
            1 for conn in _DISCOURSE_CONNECTORS
            if re.search(rf"\b{re.escape(conn)}\b", lowered)
        )
        return {
            "word_count": word_count,
            "unique_words": unique_words,
            "guiraud_index": round(unique_words / math.sqrt(word_count), 2),
            "ttr": round(unique_words / word_count, 3),
            "avg_sentence_len": round(word_count / sentence_count, 1),
            "connector_hits": connector_hits,
            "error_rate_per_100w": round((max(0, error_count) / word_count) * 100.0, 1),
        }

    @_synchronized
    def record_pronunciation_telemetry(
        self,
        azure_result: dict[str, Any] | None,
        *,
        save_now: bool = False,
    ) -> dict[str, Any] | None:
        """Registra EMA de pronunciación objetiva (Azure Phoneme Assessment) y banco de fonemas débiles."""
        if not isinstance(azure_result, dict) or azure_result.get("pron_score") is None:
            return None
        tracker = self._ensure_skill_tracker()
        p_ema = tracker.get("pronunciation_ema")
        if not isinstance(p_ema, dict):
            p_ema = {
                "accuracy": 0.0,
                "fluency": 0.0,
                "prosody": 0.0,
                "pron_score": 0.0,
                "sessions": 0,
            }
            tracker["pronunciation_ema"] = p_ema

        alpha = 0.25
        sessions = int(p_ema.get("sessions", 0) or 0)
        for field in ("accuracy", "fluency", "prosody", "pron_score"):
            val = float(azure_result.get(field, 0.0) or 0.0)
            prev = float(p_ema.get(field, 0.0) or 0.0)
            p_ema[field] = round(val if sessions == 0 else (alpha * val + (1.0 - alpha) * prev), 1)
        p_ema["sessions"] = sessions + 1
        p_ema["last_date"] = self._today_str()

        weak_bank = tracker.get("weak_phonemes")
        if not isinstance(weak_bank, dict):
            weak_bank = {}
            tracker["weak_phonemes"] = weak_bank
        for ph in azure_result.get("weak_phonemes") or []:
            sym = str(ph).strip()
            if sym:
                weak_bank[sym] = int(weak_bank.get(sym, 0) or 0) + 1

        if save_now:
            self.save()
        return p_ema

    @_synchronized
    def record_writing_telemetry(
        self,
        *,
        text_for_analysis: str,
        writing_metrics: dict[str, Any] | None,
        error_count: int = 0,
        grammar_suggested: bool = False,
        grammar_bonus_used: bool | None = None,
        save_now: bool = True,
    ) -> dict[str, Any]:
        """Actualiza métricas CAF, EMA y tasa de gramática opcional sin penalizar FSRS."""
        tracker = self._ensure_skill_tracker()
        text_stats = self.analyze_written_text(text_for_analysis, error_count=error_count)

        def _clamp_score(val: Any) -> float | None:
            if val is None:
                return None
            try:
                return round(max(1.0, min(10.0, float(val))), 1)
            except (TypeError, ValueError):
                return None

        wm = writing_metrics if isinstance(writing_metrics, dict) else {}
        spelling = _clamp_score(wm.get("spelling_mechanics"))
        naturalness = _clamp_score(wm.get("naturalness"))
        cohesion = _clamp_score(wm.get("cohesion_flow"))

        scored_dims = [v for v in (spelling, naturalness, cohesion) if v is not None]
        overall_writing = round(sum(scored_dims) / len(scored_dims), 1) if scored_dims else None

        session_entry = {
            "date": self._today_str(),
            "spelling": spelling,
            "naturalness": naturalness,
            "cohesion": cohesion,
            "overall_writing": overall_writing,
            "guiraud_index": text_stats["guiraud_index"],
            "avg_sentence_len": text_stats["avg_sentence_len"],
            "connector_hits": text_stats["connector_hits"],
            "word_count": text_stats["word_count"],
            "error_rate_per_100w": text_stats["error_rate_per_100w"],
            "grammar_bonus_used": grammar_bonus_used if grammar_suggested else None,
        }

        if text_stats["word_count"] > 0 or scored_dims:
            tracker["sessions"].append(session_entry)
            tracker["sessions"] = tracker["sessions"][-30:]

            updates = {
                "spelling": spelling,
                "naturalness": naturalness,
                "cohesion": cohesion,
                "guiraud_index": text_stats["guiraud_index"] if text_stats["word_count"] >= 4 else None,
                "error_rate_per_100w": text_stats["error_rate_per_100w"] if text_stats["word_count"] >= 4 else None,
            }
            self._update_ema_map(tracker["ema"], updates)

        if grammar_suggested:
            tracker["grammar_bonus_attempts"] = int(tracker.get("grammar_bonus_attempts", 0) or 0) + 1
            if grammar_bonus_used:
                tracker["grammar_bonus_hits"] = int(tracker.get("grammar_bonus_hits", 0) or 0) + 1

        if save_now:
            self.save()
        return session_entry

    @_synchronized
    def pick_next_connected_speech_focus(self) -> str:
        """Elige la regla de connected speech con menor dominio o menor número de intentos."""
        tracker = self._ensure_skill_tracker()
        cs = tracker["connected_speech"]
        candidates = []
        for rule in CONNECTED_SPEECH_RULES:
            info = cs.get(rule, {})
            attempts = int(info.get("attempts", 0) or 0)
            hits = int(info.get("natural_hits", 0) or 0)
            ratio = (hits / attempts) if attempts > 0 else -1.0
            candidates.append((attempts == 0, -ratio if attempts > 0 else 999.0, -attempts, rule))
        candidates.sort(reverse=True)
        return candidates[0][3]

    @_synchronized
    def record_connected_speech_result(
        self,
        focus_rule: str,
        natural_connected: bool,
        save_now: bool = True,
    ) -> dict[str, Any]:
        """Registra resultado de Connected Speech (/link) por categoría fonológica."""
        tracker = self._ensure_skill_tracker()
        cs = tracker["connected_speech"]
        clean_rule = (focus_rule or "").strip().lower()
        if clean_rule not in cs:
            clean_rule = CONNECTED_SPEECH_RULES[0]
        entry = cs.setdefault(clean_rule, {"attempts": 0, "natural_hits": 0})
        entry["attempts"] = int(entry.get("attempts", 0) or 0) + 1
        if natural_connected:
            entry["natural_hits"] = int(entry.get("natural_hits", 0) or 0) + 1
        if save_now:
            self.save()
        return dict(entry)

    @staticmethod
    def _compute_window_trend(
        sessions: list[dict[str, Any]],
        key: str,
        lower_is_better: bool = False,
        min_delta: float = 0.25,
    ) -> dict[str, Any]:
        vals = [float(s[key]) for s in sessions if s.get(key) is not None]
        if not vals:
            return {"latest": None, "avg_recent": None, "delta": 0.0, "trend": "no_data", "samples": 0}
        recent = vals[-5:]
        avg_recent = round(sum(recent) / len(recent), 2)
        prior = vals[-10:-5]
        if not prior:
            return {"latest": vals[-1], "avg_recent": avg_recent, "delta": 0.0, "trend": "baseline", "samples": len(vals)}
        avg_prior = sum(prior) / len(prior)
        raw_delta = avg_recent - avg_prior
        effective_delta = -raw_delta if lower_is_better else raw_delta
        if effective_delta >= min_delta:
            trend = "improving"
        elif effective_delta <= -min_delta:
            trend = "needs_focus"
        else:
            trend = "stable"
        return {
            "latest": vals[-1],
            "avg_recent": avg_recent,
            "delta": round(raw_delta, 2),
            "trend": trend,
            "samples": len(vals),
        }

    @_synchronized
    def get_improvement_report(self) -> dict[str, Any]:
        """Genera un diagnóstico longitudinal (EMA, ventanas CAF, extinción ES->EN y retención FSRS)."""
        tracker = self._ensure_skill_tracker()
        sessions = tracker.get("sessions", [])
        ema = tracker.get("ema", {})

        dimensions = {
            "spelling": self._compute_window_trend(sessions, "spelling", min_delta=0.35),
            "naturalness": self._compute_window_trend(sessions, "naturalness", min_delta=0.35),
            "cohesion": self._compute_window_trend(sessions, "cohesion", min_delta=0.35),
            "lexical_richness": self._compute_window_trend(sessions, "guiraud_index", min_delta=0.2),
            "error_density": self._compute_window_trend(sessions, "error_rate_per_100w", lower_is_better=True, min_delta=1.0),
        }

        bank = self.data.get("error_bank") or {}
        resolved_errors: list[str] = []
        active_errors: list[dict[str, Any]] = []
        if isinstance(bank, dict):
            for cat, info in bank.items():
                if not isinstance(info, dict):
                    continue
                if info.get("resolved"):
                    resolved_errors.append(cat)
                else:
                    active_errors.append(
                        {
                            "category": cat,
                            "count": int(info.get("count", 0) or 0),
                            "clean_streak": int(info.get("clean_streak", 0) or 0),
                        }
                    )
        active_errors.sort(key=lambda x: x["count"], reverse=True)

        terms = list(self.data.get("terms", {}).values())
        total_reviews = sum(int(t.get("reviews_count", 0) or 0) for t in terms)
        total_success = sum(int(t.get("success_count", 0) or 0) for t in terms)
        retention_pct = round((total_success / total_reviews) * 100.0, 1) if total_reviews > 0 else None
        reviewed_diffs = [float(t.get("difficulty", 5.0) or 5.0) for t in terms if int(t.get("reviews_count", 0) or 0) > 0]
        avg_difficulty = round(sum(reviewed_diffs) / len(reviewed_diffs), 2) if reviewed_diffs else None

        attempts = int(tracker.get("grammar_bonus_attempts", 0) or 0)
        hits = int(tracker.get("grammar_bonus_hits", 0) or 0)
        bonus_rate = round((hits / attempts) * 100.0, 1) if attempts > 0 else None

        cs_map = tracker.get("connected_speech", {})
        cs_attempts = sum(int(v.get("attempts", 0) or 0) for v in cs_map.values() if isinstance(v, dict))
        cs_hits = sum(int(v.get("natural_hits", 0) or 0) for v in cs_map.values() if isinstance(v, dict))
        cs_rate = round((cs_hits / cs_attempts) * 100.0, 1) if cs_attempts > 0 else None

        p_ema = tracker.get("pronunciation_ema") if isinstance(tracker.get("pronunciation_ema"), dict) else {}
        weak_ph_raw = tracker.get("weak_phonemes") if isinstance(tracker.get("weak_phonemes"), dict) else {}
        weak_phonemes = sorted(
            ((str(ph), int(cnt or 0)) for ph, cnt in weak_ph_raw.items() if int(cnt or 0) > 0),
            key=lambda kv: kv[1],
            reverse=True,
        )[:5]

        return {
            "samples": len(sessions),
            "ema": dict(ema),
            "dimensions": dimensions,
            "resolved_errors": sorted(resolved_errors),
            "active_errors": active_errors[:3],
            "grammar_bonus_attempts": attempts,
            "grammar_bonus_hits": hits,
            "grammar_bonus_rate": bonus_rate,
            "connected_speech_attempts": cs_attempts,
            "connected_speech_hits": cs_hits,
            "connected_speech_rate": cs_rate,
            "pronunciation_ema": dict(p_ema),
            "weak_phonemes": weak_phonemes,
            "fsrs_retention_pct": retention_pct,
            "fsrs_avg_difficulty": avg_difficulty,
        }

    @_synchronized
    def get_intuitive_stats_report(self) -> dict[str, Any]:
        """Genera métricas intuitivas y accionables de rendimiento para /stats y /chart."""
        terms = list(self.data.get("terms", {}).values())
        today = datetime.now(BOGOTA_TZ).date()
        today_str = today.strftime("%Y-%m-%d")
        tomorrow_str = (today + timedelta(days=1)).strftime("%Y-%m-%d")
        next_7d_str = (today + timedelta(days=7)).strftime("%Y-%m-%d")
        week_ago_str = (today - timedelta(days=6)).strftime("%Y-%m-%d")

        imp = self.get_improvement_report()
        ret_pct = imp.get("fsrs_retention_pct")
        if ret_pct is None:
            health_label = "Calibrating"
        elif ret_pct >= 88:
            health_label = "Excellent"
        elif ret_pct >= 75:
            health_label = "Solid"
        elif ret_pct >= 60:
            health_label = "Building"
        else:
            health_label = "Needs Focus"

        activity_14d = self.get_activity_last_n_days(14)
        act_7d = activity_14d[-7:]
        active_days_7d = sum(1 for d in act_7d if int(d.get("total", 0) or 0) > 0)
        total_actions_7d = sum(int(d.get("total", 0) or 0) for d in act_7d)
        reviews_7d = sum(int(d.get("reviews", 0) or 0) for d in act_7d)
        readings_7d = sum(int(d.get("readings", 0) or 0) for d in act_7d)
        new_terms_7d = sum(1 for t in terms if str(t.get("date_introduced", "")) >= week_ago_str)

        quiz_attempts = sum(int(t.get("quiz_attempts", 0) or 0) for t in terms)
        quiz_fails = sum(int(t.get("quiz_fails", 0) or 0) for t in terms)
        quiz_acc_pct = (
            round(((quiz_attempts - quiz_fails) / quiz_attempts) * 100.0, 1)
            if quiz_attempts > 0
            else None
        )

        due_today_cnt = sum(1 for t in terms if str(t.get("next_review_date", "9999-12-31")) <= today_str)
        due_tomorrow_cnt = sum(1 for t in terms if str(t.get("next_review_date", "")) == tomorrow_str)
        due_week_cnt = sum(
            1
            for t in terms
            if today_str < str(t.get("next_review_date", "9999-12-31")) <= next_7d_str
        )

        # Top 5 términos más difíciles / en riesgo
        def _hard_rank(rec: dict[str, Any]) -> tuple[Any, ...]:
            user_hard = 1 if rec.get("user_flagged_hard") else 0
            is_leech = 1 if rec.get("is_leech") else 0
            weak_s = self._term_weakness_score(rec)
            fails = int(rec.get("fail_count", 0) or 0) + int(rec.get("quiz_fails", 0) or 0)
            diff = float(rec.get("difficulty", 5.0) or 5.0)
            rev_c = int(rec.get("reviews_count", 0) or 0)
            ok_c = int(rec.get("success_count", 0) or 0)
            miss_rate = (1.0 - (ok_c / rev_c)) if rev_c > 0 else 0.0
            return (user_hard, is_leech, weak_s, fails, round(miss_rate, 3), diff)

        hard_candidates = [
            t
            for t in terms
            if t.get("user_flagged_hard")
            or t.get("is_leech")
            or int(t.get("fail_count", 0) or 0) > 0
            or int(t.get("quiz_fails", 0) or 0) > 0
            or float(t.get("difficulty", 5.0) or 5.0) >= 6.0
        ]
        hard_candidates.sort(key=_hard_rank, reverse=True)
        hardest_terms: list[dict[str, Any]] = []
        for rec in hard_candidates[:5]:
            rev_c = int(rec.get("reviews_count", 0) or 0)
            ok_c = int(rec.get("success_count", 0) or 0)
            acc = round((ok_c / rev_c) * 100) if rev_c > 0 else None
            hardest_terms.append(
                {
                    "term": str(rec.get("term", "")),
                    "accuracy_pct": acc,
                    "fails": int(rec.get("fail_count", 0) or 0) + int(rec.get("quiz_fails", 0) or 0),
                    "user_flagged_hard": bool(rec.get("user_flagged_hard")),
                    "is_leech": bool(rec.get("is_leech")),
                    "next_review_pretty": self.format_review_date_en(rec.get("next_review_date"), short_weekday=True),
                }
            )

        # Top 3 términos más sólidos (excluyendo leeches o marcados como difíciles)
        solid_candidates = [
            t
            for t in terms
            if int(t.get("reviews_count", 0) or 0) >= 1
            and not t.get("user_flagged_hard")
            and not t.get("is_leech")
        ]
        solid_candidates.sort(
            key=lambda r: (int(r.get("interval_days", 1) or 1), float(r.get("stability", 1.0) or 1.0), int(r.get("success_count", 0) or 0)),
            reverse=True,
        )
        strongest_terms = [
            {
                "term": str(r.get("term", "")),
                "interval_days": int(r.get("interval_days", 1) or 1),
                "next_review_pretty": self.format_review_date_en(r.get("next_review_date"), short_weekday=True),
            }
            for r in solid_candidates[:3]
        ]

        # Desglose intuitivo por categoría de vocabulario
        cat_counts: dict[str, int] = {}
        for rec in terms:
            raw_t = str(rec.get("type", "")).strip().lower()
            if "idiom" in raw_t:
                bucket = "Idioms"
            elif "phrasal" in raw_t:
                bucket = "Phrasal Verbs"
            elif any(k in raw_t for k in ("starter", "linking", "transition", "discourse", "connector")):
                bucket = "Connectors & Starters"
            elif any(k in raw_t for k in ("slang", "dating", "anger", "venting", "banter", "insult", "gut", "street")):
                bucket = "Street & Real-Life"
            elif "collocation" in raw_t:
                bucket = "Collocations"
            elif "chunk" in raw_t or "expression" in raw_t:
                bucket = "Spoken Chunks"
            else:
                bucket = "C1 Vocabulary"
            cat_counts[bucket] = cat_counts.get(bucket, 0) + 1
        category_breakdown = sorted(cat_counts.items(), key=lambda kv: kv[1], reverse=True)

        # Traducción intuitiva de Guiraud a nivel descriptivo
        ema = imp.get("ema") or {}
        guiraud = ema.get("guiraud_index")
        if guiraud is None:
            vocab_variety_label = "Calibrating"
        elif float(guiraud) >= 6.5:
            vocab_variety_label = "Rich C1"
        elif float(guiraud) >= 5.2:
            vocab_variety_label = "Solid B2+"
        else:
            vocab_variety_label = "Growing"

        return {
            "memory_health_pct": ret_pct,
            "memory_health_label": health_label,
            "active_days_7d": active_days_7d,
            "total_actions_7d": total_actions_7d,
            "reviews_7d": reviews_7d,
            "readings_7d": readings_7d,
            "new_terms_7d": new_terms_7d,
            "quiz_attempts": quiz_attempts,
            "quiz_accuracy_pct": quiz_acc_pct,
            "due_today": due_today_cnt,
            "due_tomorrow": due_tomorrow_cnt,
            "tomorrow_label": self.format_review_date_en(tomorrow_str, short_weekday=True),
            "due_next_7d": due_week_cnt,
            "hardest_terms": hardest_terms,
            "strongest_terms": strongest_terms,
            "category_breakdown": category_breakdown,
            "vocab_variety_label": vocab_variety_label,
            "flagged_hard_count": sum(1 for t in terms if t.get("user_flagged_hard")),
            "activity_14d": activity_14d,
            "improvement": imp,
        }

    @_synchronized
    def format_improvement_summary_html(self, compact: bool = True) -> str:
        """Formatea las métricas de progreso en lenguaje intuitivo y claro para Telegram HTML."""
        report = self.get_improvement_report()
        dims = report["dimensions"]
        ema = report["ema"]
        trend_icons = {
            "improving": "↗️ Improving",
            "stable": "→ Steady",
            "needs_focus": "🎯 Focus",
            "baseline": "🧪 Calibrating",
            "no_data": "—",
        }

        lines: list[str] = ["📈 <b>EXPRESSION &amp; FLUENCY SKILLS</b>"]
        if report["samples"] == 0:
            lines.append("<i>Complete a few text or voice replies to unlock your skill trends.</i>")
        else:
            def _fmt_score(key: str, label: str, suffix: str = "/10") -> str:
                d = dims[key]
                val = ema.get(key) if key in ema and ema.get(key) is not None else d["avg_recent"]
                icon = trend_icons.get(d["trend"], "")
                val_str = f"{val}{suffix}" if val is not None else "—"
                return f"• <b>{label}:</b> <code>{val_str}</code> <i>({icon})</i>"

            lines.append(_fmt_score("spelling", "Spelling &amp; Grammar"))
            lines.append(_fmt_score("naturalness", "Natural Phrasing"))
            lines.append(_fmt_score("cohesion", "Flow &amp; Connectors"))
            if not compact:
                guiraud = ema.get("guiraud_index")
                if guiraud is not None:
                    v_tier = "Rich C1" if float(guiraud) >= 6.5 else ("Solid B2+" if float(guiraud) >= 5.2 else "Growing")
                    lines.append(f"• <b>Vocabulary Variety:</b> <code>{v_tier}</code> <i>({trend_icons.get(dims['lexical_richness']['trend'], '')})</i>")

        if report["grammar_bonus_attempts"] > 0:
            lines.append(
                f"• <b>Optional B2/C1 Grammar Applied:</b> <code>{report['grammar_bonus_hits']}/{report['grammar_bonus_attempts']}</code> "
                f"(<code>{report['grammar_bonus_rate']}%</code>)"
            )
        if report["connected_speech_attempts"] > 0:
            lines.append(
                f"• <b>Connected Speech (/link):</b> <code>{report['connected_speech_hits']}/{report['connected_speech_attempts']}</code> "
                f"(<code>{report['connected_speech_rate']}%</code> natural)"
            )
        p_ema = report.get("pronunciation_ema") or {}
        if int(p_ema.get("sessions", 0) or 0) > 0:
            lines.append(
                f"• <b>Azure Pronunciation (EMA):</b> <code>{p_ema.get('pron_score', 0)}/100</code> "
                f"<i>(Acc {p_ema.get('accuracy', 0)} · Flu {p_ema.get('fluency', 0)} · Pro {p_ema.get('prosody', 0)})</i>"
            )
            weak_ph = report.get("weak_phonemes") or []
            if weak_ph and not compact:
                ph_str = ", ".join(f"/{ph}/×{cnt}" for ph, cnt in weak_ph[:4])
                lines.append(f"• <b>Focus Phonemes:</b> <code>{ph_str}</code>")
        if report["fsrs_retention_pct"] is not None:
            lines.append(f"• <b>Memory Recall Rate:</b> <code>{report['fsrs_retention_pct']}%</code>")

        if report["resolved_errors"]:
            lines.append(f"• <b>Mastered ES➔EN Habits:</b> <code>{', '.join(report['resolved_errors'])}</code>")
        if report["active_errors"]:
            active_str = ", ".join(
                f"{e['category']} ({e['clean_streak']}/{ERROR_EXTINCTION_STREAK} clean)"
                for e in report["active_errors"]
            )
            lines.append(f"• <b>Habits In Progress:</b> <code>{active_str}</code>")

        return "\n".join(lines)

    @_synchronized
    def save_pending_reading_article(self, title: str, topic: str, formatted_html: str) -> str:
        """Guarda el HTML completo de una lectura Listening-First para revelarla al pulsar botón."""
        if "pending_reading_articles" not in self.data or not isinstance(self.data["pending_reading_articles"], dict):
            self.data["pending_reading_articles"] = {}

        article_id = uuid4().hex[:8]
        store = self.data["pending_reading_articles"]
        store[article_id] = {
            "title": title,
            "topic": topic,
            "formatted_html": formatted_html,
            "created_at": self._now_iso(),
        }
        # Mantener solo los últimos 5 artículos en caché
        if len(store) > 5:
            oldest_keys = list(store.keys())[:-5]
            for old_k in oldest_keys:
                store.pop(old_k, None)
        self.save()
        return article_id

    @_synchronized
    def get_pending_reading_article(self, article_id: str) -> dict[str, Any] | None:
        store = self.data.get("pending_reading_articles")
        if not isinstance(store, dict):
            return None
        art = store.get(article_id)
        return art if isinstance(art, dict) else None

    # -------------------------------------------------------------------------
    # Caché de C1 Upgrade Audio, Búsqueda Instantánea (/lookup) y Flashcards (/flash)
    # -------------------------------------------------------------------------
    @_synchronized
    def save_c1_upgrade(self, text: str, save_now: bool = False) -> str:
        """Guarda el texto limpio de un C1 Upgrade para reproducirlo luego con edge-tts."""
        clean = " ".join(str(text or "").split()).strip()
        if not clean:
            return ""
        store = self.data.get("c1_upgrades")
        if not isinstance(store, dict):
            store = {}
            self.data["c1_upgrades"] = store
        uid = uuid4().hex[:8]
        store[uid] = {"text": clean[:1200], "created_at": self._now_iso()}
        if len(store) > 12:
            for old_k in list(store.keys())[:-12]:
                store.pop(old_k, None)
        if save_now:
            self.save()
        return uid

    @_synchronized
    def get_c1_upgrade(self, upgrade_id: str = "latest") -> str | None:
        store = self.data.get("c1_upgrades")
        if isinstance(store, dict) and store:
            if upgrade_id and upgrade_id != "latest":
                item = store.get(upgrade_id)
                if isinstance(item, dict) and item.get("text"):
                    return str(item["text"])
            last_item = list(store.values())[-1]
            if isinstance(last_item, dict) and last_item.get("text"):
                return str(last_item["text"])
        fb = (self._ensure_desktop_feed()).get("last_feedback") or {}
        if isinstance(fb, dict) and fb.get("c1_upgrade_text"):
            return str(fb["c1_upgrade_text"])
        return None

    @_synchronized
    def lookup_terms(self, query: str, limit: int = 6) -> list[dict[str, Any]]:
        """Búsqueda instantánea sin IA sobre el banco local (exacta, prefijo, subcadena y fuzzy)."""
        q = " ".join(str(query or "").strip().lower().split())
        if not q:
            return []
        terms_map = self.data.get("terms", {})
        if not terms_map:
            return []

        if q in terms_map:
            return [terms_map[q]]

        prefix_hits: list[dict[str, Any]] = []
        substr_hits: list[dict[str, Any]] = []
        meta_hits: list[dict[str, Any]] = []
        for k, rec in terms_map.items():
            term_l = str(rec.get("term", k)).lower()
            if term_l.startswith(q):
                prefix_hits.append(rec)
            elif q in term_l:
                substr_hits.append(rec)
            else:
                hay = f"{rec.get('meaning', '')} {rec.get('synonyms', '')} {rec.get('collocations', '')}".lower()
                if q in hay:
                    meta_hits.append(rec)

        combined: list[dict[str, Any]] = []
        seen: set[str] = set()
        for bucket in (prefix_hits, substr_hits, meta_hits):
            bucket.sort(key=lambda r: str(r.get("term", "")).lower())
            for rec in bucket:
                tk = str(rec.get("term", "")).lower()
                if tk not in seen:
                    seen.add(tk)
                    combined.append(rec)
                if len(combined) >= limit:
                    return combined

        if not combined:
            close_keys = difflib.get_close_matches(q, list(terms_map.keys()), n=limit, cutoff=0.55)
            for ck in close_keys:
                combined.append(terms_map[ck])

        return combined[:limit]

    @_synchronized
    def get_flashcard_terms(self, limit: int = 5) -> list[dict[str, Any]]:
        """Prioriza términos vencidos, leeches/débiles y en aprendizaje para sesión relámpago /flash."""
        terms = list(self.data.get("terms", {}).values())
        if not terms:
            return []
        today_str = self._today_str()

        due_not_today = [
            t for t in terms
            if t.get("next_review_date", "9999-12-31") <= today_str and t.get("last_reviewed") != today_str
        ]
        weak_or_leech = [
            t for t in terms
            if t not in due_not_today and (t.get("is_leech") or self._term_weakness_score(t) > 0)
        ]
        due_today_done = [
            t for t in terms
            if t not in due_not_today and t not in weak_or_leech and t.get("next_review_date", "9999-12-31") <= today_str
        ]
        learning_reviewing = [
            t for t in terms
            if t not in due_not_today and t not in weak_or_leech and t not in due_today_done
            and t.get("status") in ("learning", "reviewing")
            and t.get("last_reviewed") != today_str
        ]
        rest = [
            t for t in terms
            if t not in due_not_today and t not in weak_or_leech and t not in due_today_done and t not in learning_reviewing
        ]

        for grp in (due_not_today, weak_or_leech, due_today_done, learning_reviewing, rest):
            random.shuffle(grp)
        weak_or_leech.sort(key=self._term_weakness_score, reverse=True)
        rest.sort(key=lambda r: (1 if r.get("last_reviewed") == today_str else 0, r.get("next_review_date", "9999-12-31")))

        chosen: list[dict[str, Any]] = []
        seen: set[str] = set()
        for t in due_not_today + weak_or_leech + due_today_done + learning_reviewing + rest:
            k = str(t.get("term", "")).strip().lower()
            if k and k not in seen:
                seen.add(k)
                chosen.append(t)
            if len(chosen) >= limit:
                break
        return chosen

    @_synchronized
    def start_flash_session(self, limit: int = 5, *, sync_cloud: bool = True) -> dict[str, Any] | None:
        """Crea y persiste una sesión relámpago de hasta `limit` flashcards FSRS."""
        selected = self.get_flashcard_terms(limit=limit)
        if not selected:
            return None

        cards: list[dict[str, Any]] = []
        for rec in selected:
            cards.append(
                {
                    "term": str(rec.get("term", "")).strip(),
                    "type": str(rec.get("type", "expression")).strip(),
                    "pronunciation": str(rec.get("pronunciation", "")).strip(),
                    "syllable_guide": str(rec.get("syllable_guide", "")).strip(),
                    "meaning": self._clean_widget_text(rec.get("meaning", "")),
                    "definition": self._clean_widget_text(rec.get("definition", "")),
                    "primary_context": self._clean_widget_text(rec.get("primary_context", "")),
                    "other_context": self._clean_widget_text(rec.get("other_context", "")),
                    "regional_usage": self._clean_widget_text(rec.get("regional_usage", "")),
                    "social_register": self._clean_widget_text(rec.get("social_register", "")),
                    "context": self._clean_widget_text(rec.get("context", "")),
                    "collocations": self._clean_widget_text(rec.get("collocations", "")),
                    "synonyms": self._clean_widget_text(rec.get("synonyms", "")),
                    "examples": list(rec.get("examples") or [])[:3],
                    "interval_days": int(rec.get("interval_days", 1) or 1),
                    "next_review_date": str(rec.get("next_review_date", "")).strip(),
                    "status": str(rec.get("status", "learning")).strip(),
                    "is_leech": bool(rec.get("is_leech", False)),
                    "user_flagged_hard": bool(rec.get("user_flagged_hard", False)),
                }
            )

        session = {
            "session_id": uuid4().hex[:8],
            "cards": cards,
            "current_index": 0,
            "results": [],
            "created_at": self._now_iso(),
        }
        self.data["flash_session"] = session
        feed = self._ensure_desktop_feed()
        feed["state_version"] = int(feed.get("state_version", 0) or 0) + 1
        self.save(sync_cloud=sync_cloud)
        return session

    @_synchronized
    def get_flash_session(self) -> dict[str, Any] | None:
        sess = self.data.get("flash_session")
        return sess if isinstance(sess, dict) else None

    @_synchronized
    def record_flash_rating(
        self,
        session_id: str,
        card_index: int,
        rating: int,
        *,
        save_now: bool = True,
        sync_cloud: bool = True,
    ) -> dict[str, Any] | None:
        """Registra la calificación FSRS (1=Again, 2=Hard, 3=Good, 4=Easy) en modo /flash."""
        sess = self.get_flash_session()
        if not sess or sess.get("session_id") != session_id:
            return None

        cards = sess.get("cards", [])
        current_idx = int(sess.get("current_index", 0) or 0)
        if card_index != current_idx or current_idx < 0 or current_idx >= len(cards):
            return {"stale": True, "session": sess}

        r_val = max(1, min(4, int(rating)))
        rating_meta = {
            1: ("🔴", "Again"),
            2: ("🟡", "Hard"),
            3: ("🟢", "Good"),
            4: ("🔵", "Easy"),
        }
        r_emoji, r_label = rating_meta[r_val]
        card = cards[current_idx]
        term_name = str(card.get("term", "")).strip()
        passed = r_val >= 2

        updated_rec = self.update_term_review(
            term_name,
            passed=passed,
            is_intraday=False,
            rating=r_val,
            save_now=False,
            log_activity=False,
        )
        old_i = int(updated_rec.get("old_interval_days", 1) or 1) if updated_rec else 1
        new_i = int(updated_rec.get("interval_days", 1) or 1) if updated_rec else 1
        next_d = str(updated_rec.get("next_review_date", "")) if updated_rec else ""
        next_pretty = self.format_review_date_en(next_d)
        term_upper = term_name.upper()
        leech_tag = " ⚠️Leech" if (updated_rec and updated_rec.get("is_leech")) else ""
        if passed:
            srs_html = f"<b><u>{term_upper}</u></b>: <code>{old_i}d</code> ➔ <code>{new_i}d</code> (Next: <code>{next_pretty}</code>){leech_tag}"
            srs_plain = f"{term_upper}: {old_i}d -> {new_i}d (Next: {next_pretty}){leech_tag}"
        else:
            srs_html = f"<b><u>{term_upper}</u></b>: reset <code>{new_i}d</code> (Next: <code>{next_pretty}</code>){leech_tag}"
            srs_plain = f"{term_upper}: reset {new_i}d (Next: {next_pretty}){leech_tag}"

        self.record_daily_activity("flashcards", count=1, save_now=False)
        streak_days = self.update_daily_streak()
        sess.setdefault("results", []).append(
            {
                "card_index": current_idx,
                "term": term_name,
                "rating": r_val,
                "emoji": r_emoji,
                "label": r_label,
                "old_interval": old_i,
                "new_interval": new_i,
                "next_review_date": next_d,
                "next_review_pretty": next_pretty,
            }
        )
        sess["current_index"] = current_idx + 1
        finished = sess["current_index"] >= len(cards)
        self.data["flash_session"] = None if finished else sess

        feed = self._ensure_desktop_feed()
        feed["state_version"] = int(feed.get("state_version", 0) or 0) + 1

        if finished:
            breakdown = "  ".join(f"{r['card_index'] + 1}:{r['emoji']}" for r in sess["results"])
            self.append_desktop_chat(
                role="bot",
                kind="summary",
                title="Flash Review Complete",
                html=(
                    f"⚡ <b>FLASH REVIEW COMPLETE ({len(cards)}/{len(cards)})</b>  •  🔥 <b>{streak_days}d streak</b>\n\n"
                    f"📊 <b>RATINGS:</b> {breakdown}"
                ),
                save_now=False,
            )

        if save_now:
            self.save(sync_cloud=sync_cloud)
        return {
            "stale": False,
            "session": sess,
            "card": card,
            "card_index": current_idx,
            "rating": r_val,
            "rating_emoji": r_emoji,
            "rating_label": r_label,
            "passed": passed,
            "srs_update_html": srs_html,
            "srs_update_plain": srs_plain,
            "finished": finished,
            "total": len(cards),
            "streak_days": streak_days,
        }

    @_synchronized
    def get_stats_summary(self) -> dict[str, Any]:
        terms = list(self.data["terms"].values())
        today_str = self._today_str()
        streak_raw = self.data.get("streak")
        streak_info = streak_raw if isinstance(streak_raw, dict) else {"current": 0, "best": 0}
        return {
            "total": len(terms),
            "learning": sum(1 for t in terms if t.get("status") == "learning"),
            "reviewing": sum(1 for t in terms if t.get("status") == "reviewing"),
            "mastered": sum(1 for t in terms if t.get("status") == "mastered"),
            "due_today": sum(1 for t in terms if str(t.get("next_review_date") or "9999-12-31") <= today_str),
            "leeches_count": sum(1 for t in terms if t.get("is_leech") or t.get("user_flagged_hard")),
            "streak_current": int(streak_info.get("current", 0) or 0),
            "streak_best": int(streak_info.get("best", 0) or 0),
            "custom_queue": self.get_custom_queue(),
            "custom_topics": self.get_custom_topics(),
            "grammar_bank": self.get_grammar_bank(),
            "top_errors": self.get_top_error_patterns(limit=3),
            "improvement": self.get_improvement_report(),
            "activity_14d": self.get_activity_last_n_days(14),
            "terms": sorted(terms, key=lambda x: str(x.get("next_review_date") or "")),
        }

    @staticmethod
    def _clean_widget_text(text: str) -> str:
        raw = html.unescape(str(text or ""))
        stripped = re.sub(r"<[^>]+>", "", raw)
        return " ".join(stripped.split())

    @classmethod
    def _truncate_widget_text(cls, text: str, max_len: int) -> str:
        clean = cls._clean_widget_text(text)
        if len(clean) <= max_len:
            return clean
        cut = clean[: max_len - 1].rsplit(" ", 1)[0].rstrip(",;:")
        return f"{cut or clean[: max_len - 1]}…"

    @_synchronized
    def get_widget_payload(
        self,
        mode: str = "smart",
        rotate_minutes: int = 30,
        pick_random: bool = False,
    ) -> dict[str, Any]:
        """Devuelve una tarjeta compacta de vocabulario lista para widgets de iOS (Scriptable/Widgy)."""
        terms = list(self.data.get("terms", {}).values())
        now_bogota = datetime.now(BOGOTA_TZ)
        today_str = now_bogota.strftime("%Y-%m-%d")
        streak_raw = self.data.get("streak")
        streak_info = streak_raw if isinstance(streak_raw, dict) else {"current": 0, "best": 0}
        due_terms = [t for t in terms if str(t.get("next_review_date") or "9999-12-31") <= today_str]
        mastered_count = sum(1 for t in terms if t.get("status") == "mastered")

        base_stats = {
            "ok": True,
            "due_today": len(due_terms),
            "total_terms": len(terms),
            "mastered_count": mastered_count,
            "streak_current": int(streak_info.get("current", 0) or 0),
            "updated_at": now_bogota.strftime("%H:%M"),
            "mode": mode,
        }

        if not terms:
            return {
                **base_stats,
                "term": "English C1 SRS",
                "type": "ready",
                "pronunciation": "",
                "meaning": "Usa /new en Telegram para generar tus primeros términos.",
                "meaning_short": "Usa /new en Telegram para empezar.",
                "collocations": "",
                "collocations_short": "",
                "synonyms": "",
                "context": "",
                "status": "learning",
                "is_leech": False,
                "priority_reason": "Empty bank",
                "pool_size": 0,
            }

        priority_terms = sorted(
            [t for t in terms if t.get("is_leech") or t.get("user_flagged_hard")],
            key=lambda x: (x.get("user_flagged_hard", False), x.get("term", "")),
        )
        due_non_priority = sorted(
            [t for t in due_terms if not (t.get("is_leech") or t.get("user_flagged_hard"))],
            key=lambda x: (x.get("next_review_date", ""), x.get("term", "")),
        )
        learning = sorted(
            [t for t in terms if t.get("status") == "learning"],
            key=lambda x: (x.get("date_introduced", ""), x.get("term", "")),
            reverse=True,
        )
        newest = sorted(
            terms,
            key=lambda x: (x.get("date_introduced", ""), x.get("term", "")),
            reverse=True,
        )

        normalized_mode = (mode or "smart").strip().lower()
        if normalized_mode == "new":
            pool = newest[: max(3, min(12, len(newest)))]
            reason = "Recent vocabulary"
        elif normalized_mode == "all":
            pool = sorted(terms, key=lambda x: x.get("term", ""))
            reason = "Full bank"
        else:
            if priority_terms or due_non_priority:
                # Repite términos difíciles/leech x2 para darles mayor exposición pasiva en pantalla
                pool = (priority_terms * 2) + due_non_priority
                reason = "Priority rescue" if priority_terms and not due_non_priority else "Due / priority"
            elif learning:
                pool = learning
                reason = "Active learning"
            else:
                pool = newest
                reason = "Review pool"

        if pick_random:
            chosen = random.choice(pool)
        else:
            slot_seconds = max(60, int(rotate_minutes) * 60)
            slot_idx = int(now_bogota.timestamp() // slot_seconds)
            epoch_idx = slot_idx // len(pool)
            pos = slot_idx % len(pool)
            shuffled = list(pool)
            random.Random(f"{normalized_mode}:{len(pool)}:{epoch_idx}").shuffle(shuffled)
            chosen = shuffled[pos]

        if chosen.get("user_flagged_hard"):
            reason = "Hard priority"
        elif chosen.get("is_leech"):
            reason = "Leech rescue"
        elif chosen.get("next_review_date", "9999-12-31") <= today_str:
            reason = "Due today"

        meaning = self._clean_widget_text(chosen.get("meaning", ""))
        collocations = self._clean_widget_text(chosen.get("collocations", ""))
        raw_context = chosen.get("context") or chosen.get("primary_context") or ""
        return {
            **base_stats,
            "term": self._clean_widget_text(chosen.get("term", "")),
            "type": self._clean_widget_text(chosen.get("type", "expression")),
            "pronunciation": self._clean_widget_text(chosen.get("pronunciation", "")),
            "meaning": meaning,
            "meaning_short": self._truncate_widget_text(meaning, 92),
            "collocations": collocations,
            "collocations_short": self._truncate_widget_text(collocations, 68),
            "synonyms": self._clean_widget_text(chosen.get("synonyms", "")),
            "context": self._clean_widget_text(raw_context),
            "status": str(chosen.get("status", "learning")).strip(),
            "is_leech": bool(chosen.get("is_leech", False)),
            "priority_reason": reason,
            "pool_size": len(pool),
        }
