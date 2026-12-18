"""
Integraciones especializadas de APIs de Inglés (REST puro, sin dependencias pesadas):
1. Free Dictionary API (dictionaryapi.dev) + Datamuse:
   - Validación ortográfica y sugerencias para /add.
   - IPA oficial y audio humano nativo real para /lookup y pronunciación.
2. Azure AI Speech — Pronunciation Assessment (capa gratuita Free F0):
   - Acepta directamente audio/ogg; codecs=opus nativo de Telegram (≤ 30s).
   - Evaluación matemática fonema por fonema (0–100): Accuracy, Fluency, Prosody, Completeness.
"""

from __future__ import annotations

import base64
import html
import io
import json
import logging
import re
from typing import Any
from urllib.parse import quote

import requests

logger = logging.getLogger(__name__)

_DICT_API_BASE = "https://api.dictionaryapi.dev/api/v2/entries/en"
_DATAMUSE_WORDS_URL = "https://api.datamuse.com/words"
_DATAMUSE_SUG_URL = "https://api.datamuse.com/sug"

# Correcciones frecuentes ES->EN en modismos que el usuario podría escribir con calco o typo
_COMMON_IDIOM_FIXES: dict[str, str] = {
    "a breathe of a fresh air": "a breath of fresh air",
    "a breathe of fresh air": "a breath of fresh air",
    "breath of a fresh air": "a breath of fresh air",
    "set in the stone": "set in stone",
    "set on stone": "set in stone",
    "take it for granite": "take it for granted",
    "take for granite": "take for granted",
    "by the skin of my tooth": "by the skin of my teeth",
    "hit the nail in the head": "hit the nail on the head",
    "under the whether": "under the weather",
    "piece of mind": "peace of mind",
    "break a leg": "break a leg",
    "burn the midnight oils": "burn the midnight oil",
    "tip of the ice berg": "tip of the iceberg",
    "a drop in the ocean": "a drop in the ocean",
    "grain of salts": "grain of salt",
}

_STOP_WORDS = {
    "a", "an", "the", "of", "in", "on", "at", "to", "for", "with", "by", "from", "up",
    "down", "out", "off", "over", "under", "into", "onto", "about", "as", "it", "one",
    "ones", "one's", "someone", "someone's", "something", "somebody", "your", "my",
    "his", "her", "their", "our", "be", "is", "are", "was", "were", "get", "go", "do",
    "make", "take", "put", "not", "no", "and", "or", "but", "so",
}


def _clean_token(val: str | None) -> str:
    if not val:
        return ""
    cleaned = str(val).strip().strip("\"'")
    cleaned = re.sub(r"[\s\r\n\t\x00-\x1f\x7f-\x9f\u200b-\u200f\ufeff]+", "", cleaned)
    return re.sub(r"[^\x21-\x7E]", "", cleaned)


# -----------------------------------------------------------------------------
# 1. Free Dictionary API (dictionaryapi.dev) + Datamuse
# -----------------------------------------------------------------------------
def lookup_dictionary_word(term: str, timeout: float = 4.0) -> dict[str, Any]:
    """
    Consulta dictionaryapi.dev para una palabra (o expresión simple) y devuelve
    IPA oficial, URL de audio humano nativo (priorizando US/UK), definición y ejemplo.
    """
    clean = str(term or "").strip()
    if not clean or len(clean) > 60:
        return {"found": False}
    try:
        resp = requests.get(f"{_DICT_API_BASE}/{quote(clean.lower())}", timeout=timeout)
        if resp.status_code != 200:
            return {"found": False}
        entries = resp.json()
        if not isinstance(entries, list) or not entries:
            return {"found": False}
        entry = entries[0] if isinstance(entries[0], dict) else {}

        ipa = str(entry.get("phonetic") or "").strip()
        audio_url = ""
        audio_accent = ""

        # Priorizar audio humano US -> UK -> AU -> cualquiera disponible
        phonetics = entry.get("phonetics") or []
        scored_audios: list[tuple[int, str, str]] = []
        for ph in phonetics:
            if not isinstance(ph, dict):
                continue
            p_text = str(ph.get("text") or "").strip()
            p_audio = str(ph.get("audio") or "").strip()
            if p_text and not ipa:
                ipa = p_text
            if p_audio.startswith("http"):
                low_a = p_audio.lower()
                if "-us." in low_a:
                    scored_audios.append((1, p_audio, "🇺🇸 Human US"))
                elif "-uk." in low_a:
                    scored_audios.append((2, p_audio, "🇬🇧 Human UK"))
                elif "-au." in low_a:
                    scored_audios.append((3, p_audio, "🇦🇺 Human AU"))
                else:
                    scored_audios.append((4, p_audio, "🎙️ Human Native"))
        if scored_audios:
            scored_audios.sort(key=lambda x: x[0])
            _, audio_url, audio_accent = scored_audios[0]

        part_of_speech = ""
        definition = ""
        example = ""
        for meaning in entry.get("meanings") or []:
            if not isinstance(meaning, dict):
                continue
            pos = str(meaning.get("partOfSpeech") or "").strip()
            for d_item in meaning.get("definitions") or []:
                if not isinstance(d_item, dict):
                    continue
                d_txt = str(d_item.get("definition") or "").strip()
                if d_txt and not definition:
                    part_of_speech = pos
                    definition = d_txt
                    example = str(d_item.get("example") or "").strip()
                    break
            if definition:
                break

        return {
            "found": True,
            "word": str(entry.get("word") or clean),
            "ipa": ipa.strip("/"),
            "audio_url": audio_url,
            "audio_accent": audio_accent,
            "part_of_speech": part_of_speech,
            "definition": definition,
            "example": example,
        }
    except Exception as exc:
        logger.debug("dictionaryapi.dev lookup omitido para '%s': %s", clean, exc)
        return {"found": False}


def fetch_human_pronunciation_audio(term: str, timeout: float = 5.0) -> tuple[io.BytesIO | None, str]:
    """
    Intenta descargar el MP3 real grabado por hablante nativo desde dictionaryapi.dev.
    Devuelve `(BytesIO, accent_label)` o `(None, "")` si no existe (ej. modismos multi-palabra).
    """
    clean = str(term or "").strip()
    if not clean or " " in clean:
        return None, ""
    info = lookup_dictionary_word(clean, timeout=timeout)
    audio_url = str(info.get("audio_url") or "").strip()
    if not audio_url:
        return None, ""
    try:
        r = requests.get(audio_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=timeout)
        ctype = str(r.headers.get("Content-Type") or "").lower()
        if r.status_code == 200 and "audio" in ctype and len(r.content) > 512:
            buf = io.BytesIO(r.content)
            buf.seek(0)
            buf.name = "human_pronunciation.mp3"
            label = str(info.get("audio_accent") or "🎙️ Human Native")
            buf.accent_label = label
            return buf, label
    except Exception as exc:
        logger.debug("No se pudo descargar audio humano para '%s': %s", clean, exc)
    return None, ""


def _datamuse_suggest_word(word: str, timeout: float = 3.0) -> tuple[bool, str | None]:
    """
    Verifica si una palabra individual existe en Datamuse; si no existe, propone
    la corrección más cercana por similitud ortográfica/fonética.
    """
    clean = re.sub(r"[^a-zA-Z'-]", "", word or "").lower()
    if not clean or len(clean) <= 2 or clean in _STOP_WORDS:
        return True, None
    try:
        # 1. Exact check
        r_exact = requests.get(_DATAMUSE_WORDS_URL, params={"sp": clean, "max": 1}, timeout=timeout)
        if r_exact.status_code == 200:
            rows = r_exact.json()
            if rows and str(rows[0].get("word", "")).lower() == clean:
                return True, None
        # 2. Fuzzy spelling suggestion ("sp" with wildcard or "sl" sounds-like + /sug)
        r_sug = requests.get(_DATAMUSE_SUG_URL, params={"s": clean, "max": 3}, timeout=timeout)
        if r_sug.status_code == 200:
            sugs = [str(x.get("word", "")).strip() for x in r_sug.json() if x.get("word")]
            if any(s.lower() == clean for s in sugs):
                return True, None
            if sugs:
                return False, sugs[0]
        r_sl = requests.get(_DATAMUSE_WORDS_URL, params={"sl": clean, "max": 3}, timeout=timeout)
        if r_sl.status_code == 200:
            sugs = [str(x.get("word", "")).strip() for x in r_sl.json() if x.get("word")]
            if sugs:
                return False, sugs[0]
    except Exception as exc:
        logger.debug("Datamuse check omitido para '%s': %s", clean, exc)
        return True, None
    return True, None


def validate_term_spelling(raw_term: str) -> dict[str, Any]:
    """
    Valida un término o expresión antes de agregarlo con /add:
    1. Detecta calcos/typos conocidos en modismos comunes.
    2. Para palabras sueltas consulta dictionaryapi.dev (+ Datamuse si da 404).
    3. Para expresiones multi-palabra verifica cada palabra clave contra Datamuse.
    Nunca falla ni bloquea: si hay duda o error de red, marca valid=True.
    """
    clean = " ".join(str(raw_term or "").strip().split())
    if not clean:
        return {"valid": False, "suggestion": None, "ipa": "", "audio_url": "", "reason": "Empty term"}

    low = clean.lower()
    if low in _COMMON_IDIOM_FIXES and _COMMON_IDIOM_FIXES[low] != low:
        return {
            "valid": False,
            "suggestion": _COMMON_IDIOM_FIXES[low],
            "ipa": "",
            "audio_url": "",
            "reason": "Common English idiom spelling/article fix",
        }

    tokens = clean.split()
    if len(tokens) == 1:
        dict_info = lookup_dictionary_word(clean, timeout=3.5)
        if dict_info.get("found"):
            return {
                "valid": True,
                "suggestion": None,
                "ipa": str(dict_info.get("ipa") or ""),
                "audio_url": str(dict_info.get("audio_url") or ""),
                "reason": "",
            }
        ok, sug = _datamuse_suggest_word(clean)
        if not ok and sug and sug.lower() != low:
            return {
                "valid": False,
                "suggestion": sug,
                "ipa": "",
                "audio_url": "",
                "reason": f"Not found in dictionary; closest English match is '{sug}'",
            }
        return {"valid": True, "suggestion": None, "ipa": "", "audio_url": "", "reason": ""}

    # Multi-word phrase: check content words for obvious typos
    fixed_tokens = list(tokens)
    changed = False
    bad_words: list[str] = []
    for idx, tok in enumerate(tokens[:6]):
        stripped = re.sub(r"[^a-zA-Z'-]", "", tok)
        if not stripped or len(stripped) <= 2 or stripped.lower() in _STOP_WORDS:
            continue
        ok, sug = _datamuse_suggest_word(stripped)
        if not ok and sug and sug.lower() != stripped.lower():
            # Evitar falsos positivos si la sugerencia es muy distinta (solo typos cercanos)
            if abs(len(sug) - len(stripped)) <= 2 and " " not in sug:
                fixed_tokens[idx] = sug
                bad_words.append(f"{stripped} ➔ {sug}")
                changed = True

    if changed:
        return {
            "valid": False,
            "suggestion": " ".join(fixed_tokens),
            "ipa": "",
            "audio_url": "",
            "reason": f"Possible spelling slip ({', '.join(bad_words)})",
        }
    return {"valid": True, "suggestion": None, "ipa": "", "audio_url": "", "reason": ""}


# -----------------------------------------------------------------------------
# 2. Azure AI Speech — Pronunciation Assessment (REST puro con OGG/Opus nativo)
# -----------------------------------------------------------------------------
def assess_pronunciation_azure(
    audio_bytes: bytes | None,
    *,
    reference_text: str = "",
    api_key: str = "",
    region: str = "eastus",
    duration_sec: int = 0,
    timeout: float = 12.0,
) -> dict[str, Any] | None:
    """
    Evalúa pronunciación real fonema por fonema vía Azure AI Speech REST API.
    - Acepta directamente `audio/ogg; codecs=opus` (formato nativo de notas de voz de Telegram).
    - Respeta el límite de 30s del endpoint REST (si `duration_sec > 29`, retorna None sin error).
    - Funciona tanto en modo Scripted (`reference_text` en /shadow y /link) como Unscripted
      (`reference_text=""` en notas de voz libres <= 29s).
    """
    clean_key = _clean_token(api_key)
    clean_region = _clean_token(region) or "eastus"
    if not clean_key or not audio_bytes or len(audio_bytes) < 1200:
        return None
    if duration_sec and duration_sec > 29:
        logger.info("Azure Speech REST omitido: audio de %ds supera el límite REST de 30s.", duration_sec)
        return None

    clean_ref = re.sub(r"<[^>]+>", " ", str(reference_text or ""))
    clean_ref = " ".join(clean_ref.split())[:600]
    is_scripted = bool(clean_ref)

    pa_config: dict[str, Any] = {
        "ReferenceText": clean_ref,
        "GradingSystem": "HundredMark",
        "Granularity": "Phoneme",
        "Dimension": "Comprehensive",
        "EnableMiscue": is_scripted,
        "EnableProsodyAssessment": True,
        "PhonemeAlphabet": "IPA",
    }
    pa_b64 = base64.b64encode(json.dumps(pa_config, ensure_ascii=False).encode("utf-8")).decode("ascii")
    url = (
        f"https://{clean_region}.stt.speech.microsoft.com"
        "/speech/recognition/conversation/cognitiveservices/v1"
        "?language=en-US&format=detailed"
    )
    headers = {
        "Ocp-Apim-Subscription-Key": clean_key,
        "Content-Type": (
            "audio/wav"
            if (len(audio_bytes) >= 12 and audio_bytes[:4] == b"RIFF" and audio_bytes[8:12] == b"WAVE")
            else "audio/ogg; codecs=opus"
        ),
        "Pronunciation-Assessment": pa_b64,
        "Accept": "application/json",
    }

    try:
        resp = requests.post(url, headers=headers, data=audio_bytes, timeout=timeout)
        if resp.status_code != 200:
            logger.warning("Azure Speech devolvió HTTP %d: %s", resp.status_code, resp.text[:180])
            return None
        data = resp.json()
        if data.get("RecognitionStatus") != "Success":
            logger.info("Azure Speech status=%s (sin evaluación usable).", data.get("RecognitionStatus"))
            return None
        nbest = data.get("NBest") or []
        if not nbest or not isinstance(nbest[0], dict):
            return None
        top = nbest[0]

        accuracy = round(float(top.get("AccuracyScore", 0.0) or 0.0))
        fluency = round(float(top.get("FluencyScore", 0.0) or 0.0))
        completeness = round(float(top.get("CompletenessScore", 0.0) or 0.0))
        prosody = round(float(top.get("ProsodyScore", 0.0) or 0.0))
        pron_score = round(float(top.get("PronScore", 0.0) or 0.0))

        weak_words: list[dict[str, Any]] = []
        weak_phonemes_flat: list[str] = []
        for w in top.get("Words") or []:
            if not isinstance(w, dict):
                continue
            word_str = str(w.get("Word") or "").strip()
            w_acc = round(float(w.get("AccuracyScore", 100.0) or 0.0))
            err_type = str(w.get("ErrorType") or "None")
            if not word_str:
                continue

            bad_phs: list[dict[str, Any]] = []
            for ph in w.get("Phonemes") or []:
                if not isinstance(ph, dict):
                    continue
                p_sym = str(ph.get("Phoneme") or "").strip()
                p_acc = round(float(ph.get("AccuracyScore", 100.0) or 0.0))
                if p_sym and p_acc < 75:
                    bad_phs.append({"phoneme": p_sym, "score": p_acc})
                    weak_phonemes_flat.append(p_sym)

            if err_type != "None" or w_acc < 80 or bad_phs:
                weak_words.append(
                    {
                        "word": word_str,
                        "accuracy": w_acc,
                        "error_type": err_type,
                        "weak_phonemes": bad_phs[:3],
                    }
                )

        # Ordenar de peor a menos grave y quedarnos con las 4 palabras más útiles
        weak_words.sort(key=lambda x: (x["error_type"] == "None", x["accuracy"]))
        return {
            "mode": "scripted" if is_scripted else "unscripted",
            "recognized_text": str(top.get("Display") or "").strip(),
            "accuracy": accuracy,
            "fluency": fluency,
            "prosody": prosody,
            "completeness": completeness,
            "pron_score": pron_score,
            "weak_words": weak_words[:4],
            "weak_phonemes": weak_phonemes_flat[:8],
        }
    except Exception as exc:
        logger.warning("Azure Speech Pronunciation Assessment omitido (%s).", exc)
        return None


def format_azure_pronunciation_html(assessment: dict[str, Any] | None) -> str:
    """Formatea las métricas objetivas fonema por fonema de Azure en Telegram HTML limpio."""
    if not isinstance(assessment, dict) or assessment.get("pron_score") is None:
        return ""

    acc = int(assessment.get("accuracy", 0) or 0)
    flu = int(assessment.get("fluency", 0) or 0)
    pro = int(assessment.get("prosody", 0) or 0)
    comp = int(assessment.get("completeness", 0) or 0)
    overall = int(assessment.get("pron_score", 0) or 0)

    badge = "🟢" if overall >= 85 else ("🟡" if overall >= 70 else "🔴")
    chips = [
        f"<code>🎯 Accuracy {acc}/100</code>",
        f"<code>🌊 Fluency {flu}/100</code>",
        f"<code>🎵 Prosody {pro}/100</code>",
    ]
    if assessment.get("mode") == "scripted":
        chips.append(f"<code>✅ Complete {comp}/100</code>")

    lines = [
        f"🔬 <b>AZURE PHONEME SCORE:</b> {badge} <code>{overall}/100</code>",
        " • ".join(chips),
    ]

    weak_words = assessment.get("weak_words") or []
    if weak_words:
        word_bullets: list[str] = []
        for ww in weak_words[:4]:
            w_txt = html.escape(str(ww.get("word", "")))
            w_acc = int(ww.get("accuracy", 0))
            err_t = str(ww.get("error_type") or "None")
            phs = ww.get("weak_phonemes") or []
            if err_t in ("Omission", "Insertion"):
                word_bullets.append(f"• <code>{w_txt}</code> — <i>{html.escape(err_t)}</i>")
            elif phs:
                ph_str = ", ".join(f"<code>/{html.escape(str(p['phoneme']))}/ {p['score']}</code>" for p in phs[:3])
                word_bullets.append(f"• <code>{w_txt}</code> (<code>{w_acc}/100</code>) ➔ weak phonemes: {ph_str}")
            else:
                word_bullets.append(f"• <code>{w_txt}</code> (<code>{w_acc}/100</code>)")
        lines.append("\n".join(word_bullets))
    else:
        lines.append("• <i>Crisp phoneme articulation across all words!</i>")

    return "\n\n".join(lines)
