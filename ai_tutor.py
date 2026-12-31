"""
Tutor IA de Inglés C1 impulsado por Google Gemini.
Diseño minimalista y limpio con NEGRITAS y MAYÚSCULAS, pocos emojis,
retos naturales sin gramática forzada, sesiones interactivas de repaso/práctica en 5 pasos
y soporte para cola progresiva de palabras del usuario.
"""

from __future__ import annotations

import base64
import html
from datetime import datetime, timedelta, timezone
import json
import logging
import os
import random
import re
import threading
import time
import xml.etree.ElementTree as ET
from typing import Any
from urllib.parse import quote_plus

import requests

from grammar_catalog import (
    B2_C1_GRAMMAR_CATALOG,
    B2_C1_GRAMMAR_EXAMPLES,
    B2_C1_GRAMMAR_STRUCTURES,
)

logger = logging.getLogger(__name__)

# Modelos Gemini para tareas pesadas / multimodales (audio nativo, lecturas de 600 palabras, tarjetas nuevas)
HEAVY_GEMINI_MODELS = [
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-flash-lite-latest",
]

# Modelos Gemini para tareas frecuentes / rápidas (~80% del tráfico: evaluaciones de texto, quizzes, checks)
# Prioriza -lite (~1.4s y cuota amplia) para no quemar el tope diario de 20 RPD de gemini-3.5-flash
FAST_GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-3.5-flash",
]

DEFAULT_MODELS = HEAVY_GEMINI_MODELS

# Segunda nube gratuita de alta velocidad (Groq Cloud: ~500 tok/s + JSON estructurado)
GROQ_TEXT_MODELS = [
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
]

GROQ_STT_MODELS = [
    "whisper-large-v3-turbo",
    "whisper-large-v3",
]

_KEY_PREFIX_RE = re.compile(r"^(?:AQ\.|AIza|gsk_|sk-|ghp_|gho_)", re.IGNORECASE)


def _clean_secret_key(raw_key: str | None) -> str:
    """
    Elimina agresivamente cualquier espacio, salto de línea (\\r, \\n), tabulación (\\t),
    caracteres de control invisibles (\\u200b, \\ufeff, etc.) o comillas alrededor/dentro
    de una clave API copiada por error.
    Garantiza que la cadena contenga únicamente caracteres ASCII imprimibles sin espacios.
    """
    if not raw_key:
        return ""
    cleaned = str(raw_key).strip().strip("\"'")
    cleaned = re.sub(r"[\s\r\n\t\x00-\x1f\x7f-\x9f\u200b-\u200f\ufeff]+", "", cleaned)
    return re.sub(r"[^\x21-\x7E]", "", cleaned)


def _split_chunk_smart(chunk: str) -> list[str]:
    """
    Divide inteligentemente un bloque ya separado por comas/punto y coma:
    - Si contiene varias llaves separadas por saltos de línea/espacios, las mantiene separadas.
    - Si es una sola llave partida por accidente con Enter en el medio, la vuelve a unir.
    """
    tokens = [t.strip().strip("\"'") for t in re.split(r"[\s\r\n\t]+", chunk) if t.strip().strip("\"'")]
    if not tokens:
        return []
    if len(tokens) == 1:
        cleaned = _clean_secret_key(tokens[0])
        return [cleaned] if cleaned else []

    grouped: list[str] = [tokens[0]]
    for tok in tokens[1:]:
        if _KEY_PREFIX_RE.match(tok) or (len(grouped[-1]) >= 25 and len(tok) >= 25):
            grouped.append(tok)
        else:
            grouped[-1] = grouped[-1] + tok
    return [c for c in (_clean_secret_key(g) for g in grouped) if c]


def _parse_secret_pool(raw: str | list[str] | tuple[str, ...] | None) -> list[str]:
    """Extrae y desinfecta una lista de claves desde cadenas (coma/punto y coma/saltos) o iterables."""
    if not raw:
        return []
    raw_items: list[str] = [str(x) for x in raw] if isinstance(raw, (list, tuple)) else [str(raw)]
    result: list[str] = []
    seen: set[str] = set()
    for entry in raw_items:
        if not entry:
            continue
        for chunk in re.split(r"[,;]+", entry):
            for cleaned in _split_chunk_smart(chunk):
                if cleaned and cleaned not in seen:
                    seen.add(cleaned)
                    result.append(cleaned)
    return result


def _mask_key(key: str) -> str:
    if not key:
        return "empty"
    if len(key) <= 10:
        return f"{key[:3]}... (len={len(key)})"
    return f"{key[:6]}...{key[-3:]} (len={len(key)})"


class _ProviderHTTPError(RuntimeError):
    """Excepción enriquecida con código HTTP y cuerpo para que el Circuit Breaker clasifique cuotas."""

    def __init__(self, provider: str, model: str, status_code: int, body: str) -> None:
        self.provider = provider
        self.model = model
        self.status_code = status_code
        self.body = body or ""
        super().__init__(f"{provider} HTTP {status_code} ({model}): {self.body[:200]}")

CORE_NEW_TERM_CATEGORIES = [
    "Full Idiom (Neutral / Everyday / Positive / Strategic) — a complete, widely understood figurative idiom in generalized English covering decisions, luck, communication, work, or life (e.g., 'bite the bullet', 'take it with a grain of salt', 'hit the nail on the head', 'silver lining', 'play it by ear') — NOT anger/irritation idioms",
    "Natural Spoken Chunk / Fixed Expression — a high-frequency conversational phrase native speakers use daily (e.g., 'for what it's worth', 'long story short', 'it goes without saying', 'on the same page', 'fair play')",
    "3-Word Phrasal Verb (B2+/C1) — a natural 3-word phrasal verb used across everyday English (e.g., 'live up to', 'get away with', 'fall back on', 'come up against', 'look forward to', 'make up for')",
    "Strong Collocation — a natural high-frequency word pairing natives always say together (e.g., 'jump to conclusions', 'bear in mind', 'make ends meet', 'raise a point', 'striking resemblance', 'wildly popular')",
    "Everyday Expression / General Slang — a widely understood casual expression from everyday talk, movies, or podcasts (e.g., 'fair enough', 'it's a no-brainer', 'beats me', 'hang tight', 'off the charts')",
    "High-Impact C1 Vocabulary — a versatile, modern, high-frequency general-English verb, adjective, or noun natives actually use in contemporary conversation, podcasts, news, or work (e.g., 'hindsight', 'reluctant', 'subtle', 'overwhelming', 'underestimate', 'scrutinize', 'backfire') — NEVER obscure archaic, medieval, or hyper-niche literary words (like 'unsheathed' or 'halberd')",
    "Precision Thinking, Persuasion & Debate — sharp expressions for arguing a point, weighing pros/cons, spotting nuance, or challenging assumptions (e.g., 'play devil's advocate', 'double-edged sword', 'food for thought', 'miss the mark', 'compelling', 'plausible')",
    "Ambition, Strategy, Momentum & Problem-Solving — high-impact phrases for big moves, breakthroughs, clever shortcuts, or turning things around (e.g., 'game-changer', 'turn the tide', 'pull strings', 'cut corners', 'pay off', 'break new ground')",
    "Storytelling, Plot Twists & Vivid Descriptions — expressive language for narrating surprising turns, atmosphere, or memorable experiences (e.g., 'out of the blue', 'bittersweet', 'catch someone off guard', 'uncanny', 'stick in one's mind', 'twist of fate')",
    "People, Culture, Social Dynamics & Connection — natural phrases for bonding, impressions, fitting in, persuasion, or travel/culture (e.g., 'hit it off', 'warm up to', 'win someone over', 'off the beaten path', 'break the ice', 'rub off on')",
]

# Super-categoría rotativa para /new (Opción A: máximo 1 por sesión, ~40% de las sesiones)
CONNECTOR_DISCOURSE_SUBTYPES: dict[str, str] = {
    "Sentence Starter": (
        "B2–C1 Sentence Starter — a natural spoken or written opening phrase natives use to frame an opinion, "
        "reaction, concession, or personal point (e.g., 'As far as I'm concerned', 'Truth be told', "
        "'Come to think of it', 'What strikes me most is', 'To put it mildly', 'Off the top of my head', "
        "'Believe it or not', 'Strictly speaking')"
    ),
    "Linking / Transition Word": (
        "B2–C1 Linking / Transition Word — a high-impact connector for contrast, cause/effect, concession, "
        "condition, or addition in natural speech and writing (e.g., 'nonetheless', 'whereas', 'by contrast', "
        "'consequently', 'in light of', 'on top of that', 'provided that', 'even so', 'all the same', 'thereby')"
    ),
    "Discourse Marker": (
        "B2–C1 Discourse Marker — a natural conversational signpost natives use to shift gears, qualify a point, "
        "or organize spoken/written flow smoothly (e.g., 'having said that', 'oddly enough', 'needless to say', "
        "'by the same token', 'that being said', 'for the record', 'as a matter of fact', 'in any case')"
    ),
}

STREET_RAW_CATEGORIES = [
    "Hype, Excitement, Celebration & Pure Joy — energetic modern English expressions (mixing 🟢🟢🟢 casual and sharper 🟡🟡🟡 adult spoken energy) used when thrilled, celebrating a win, hyped up, or impressed (e.g., 'stoked', 'pumped', 'over the moon', 'crush it', 'go all out', 'badass', 'hell yeah', 'holy shit', 'live it up')",
    "Chill, Cool Confidence & Staying Unfazed — authentic spoken phrases for staying calm under pressure, keeping things relaxed, or reading the vibe (e.g., 'laid-back', 'play it cool', 'roll with the punches', 'no sweat', 'unfazed', 'take it in stride', 'read the room')",
    "Dating, Romance & Modern Relationships — authentic modern expressions (🟢🟢🟢 to 🟡🟡🟡) for dating, chemistry, crushes, signals, commitment, and breakups (e.g., 'hit on someone', 'hit it off', 'head over heels', 'lead someone on', 'ghost someone', 'mixed signals', 'rebound', 'vibe with', 'down bad')",
    "Spicy Dating, Intimacy & Adult Flirting (🟡🟡🟡 / 🔴🔴🔴 Adult Slang) — authentic adult slang for attraction, flirting, hookups, and intimacy heard in modern dating, movies, and series (e.g., 'hook up with', 'make out', 'turn someone on', 'one-night stand', 'friends with benefits', 'booty call', 'get lucky', 'hot and bothered', 'have the hots for', 'horny', 'naughty') — educational adult sociolinguistic mastery with clear prudence traffic light; NEVER non-consensual content",
    "Loyalty, Praise, Respect & Real Talk — authentic street/everyday phrases for backing friends up, giving genuine respect, or speaking candidly (e.g., 'have someone's back', 'give props', 'stand-up guy', 'keep it real', 'shoot straight', 'go to bat for', 'solid move')",
    "Socializing, Nightlife, Plans & Real-Life Slang — everyday casual expressions for hanging out, spontaneous plans, gossip, and social life (e.g., 'spill the tea', 'wing it', 'pull an all-nighter', 'hit someone up', 'crash a party', 'flake out', 'click with someone')",
    "Money, Hustle, Street Smarts & Deals — sharp informal expressions for bargains, scams, spending, grinding, or knowing the game (e.g., 'rip-off', 'fork over', 'break the bank', 'score a deal', 'cut your losses', 'pay through the nose', 'street-smart')",
    "Skepticism, Realization & Mind-Blown Moments — natural spoken expressions (🟢🟢🟢 to 🟡🟡🟡) for doubting a claim, calling out nonsense, catching on late, or being stunned (e.g., 'not buy it', 'call bullshit', 'smell a rat', 'dawn on someone', 'catch on', 'ring a bell', 'do a double take')",
    "Playful Banter, Roasting, Teasing & Sarcasm — widely understood friendly ribbing, wit, roasting, and sharper 🟡🟡🟡 banter with close friends (e.g., 'pull someone's leg', 'take the piss', 'bust someone's balls', 'pain in the ass', 'full of crap', 'buzzkill', 'deadpan', 'roast someone')",
    "Surprise, Relief, Shock & Social Awkwardness — vivid instinctive reactions for narrow escapes, cringe moments, embarrassment, or shock (e.g., 'dodged a bullet', 'cringe', 'mortified', 'give someone the creeps', 'jaw-dropping', 'breathe a sigh of relief')",
    "Frustration, Anger & Setting Hard Boundaries — authentic raw expressions for confronting someone or setting firm limits (e.g., 'pissed off', 'call someone out', 'draw the line', 'have a bone to pick', 'fed up', 'stand your ground')",
    "Raw Profanity, Harsh Insults & Taboo Street Slang (🔴🔴🔴 Comprehension) — real-world adult profanity, blunt insults, and heated confrontation expressions heard in movies, series, and arguments so the learner understands them 100% with full prudence warnings (e.g., 'full of shit', 'fuck off', 'dickhead', 'asshole', 'bitch about', 'kiss my ass', 'go to hell', 'screwed up', 'cut the crap') — NEVER hateful slurs against protected groups",
]

NEW_TERM_CATEGORIES = CORE_NEW_TERM_CATEGORIES

EXAMPLE_TENSE_FORMS = [
    "Past Simple / Narrative",
    "Future (will / going to)",
    "Continuous or Gerund (-ing form)",
    "Present Perfect (have/has + V3)",
    "Modal / Advice (could / should / might)",
    "Conditional (If / Would)",
    "Passive or Causative form",
    "Present Everyday / Habitual",
]

CHALLENGE_ARCHETYPES = [
    "Direct Quick Question — Ask 1 super simple, clear, immediate question rooted in the term's real context that the user can answer in 1–2 sentences using the target term (NO complex backstory to invent!).",
    "Finish the Thought — Give a short, natural 4–7 word sentence starter (aligned with the optional grammar if present) and ask the user to finish it in 1 simple sentence using the target term.",
    "Simple Upgrade (Plain ➔ Natural) — Show 1 short, basic English sentence (6–10 words) matching the term's real context and ask them to rewrite it naturally using the target term.",
    "1-Line Friend Text — Show a super short, casual 1-line text message from a friend (under 12 words) and ask for a quick 1-sentence reply using the target term.",
    "Quick Yes / No + Why — Ask 1 easy 'Have you ever... / Would you... / Do you...' question tied to the term's real context so they reply yes/no + 1 simple sentence using the target term.",
    "Simple Either / Or — Offer 2 quick, obvious choices ('A or B?') matching the term's domain and ask which one they pick in 1 sentence using the target term.",
    "Quick Real Example — Ask for 1 simple real-life example (from their own life, a friend, or a movie/match) in 1 sentence using the target term — zero plot invention required.",
    "Quick Advice to a Friend — State a tiny 1-line everyday problem (under 12 words) and ask for 1 sentence of simple advice using the target term.",
    "Short Reaction — Describe a simple 1-line situation (under 12 words) fitting the term and ask 'What would you say?' in 1 sentence using the target term.",
    "Simple Contrast — Ask for 1 quick sentence comparing two simple things (e.g., before vs now, or good vs bad) using the target term.",
]

# Catálogo B2/C1/C2 importado desde grammar_catalog.py (59 estructuras con explicación y 6 ejemplos cada una)

# Temas de interés personal base configurados para el usuario
CORE_INTEREST_READING_TOPICS = [
    "Modern Software Architecture, Distributed Systems & Cloud Engineering",
    "Useful, Real Open-Source GitHub Repositories for Systems & Software Engineers",
    "Cutting-Edge Artificial Intelligence, LLM Agents & Machine Learning Engineering",
    "Cybersecurity, Zero-Day Vulnerabilities, Cryptography & Network Defense",
    "Linux Kernel, Arch Linux, Hyprland & Power-User Terminal Workflows",
    "Apple Ecosystem, iPhone Hardware Internals & Next-Gen Gadgets",
    "Millonarios Fútbol Club (Bogotá), Colombian Football & Tactical Analysis",
    "UEFA Champions League: Iconic Matches, Tactics & Elite European Football",
    "Colombian Culture, Economy, History & Current Events",
    "Video Games, Game Engines, Graphics Programming & Esports",
    "Motorcycles & Cars: Engine Mechanics, Aerodynamics & Riding Culture",
    "Weightlifting, Hypertrophy Science, Biomechanics & High-Performance Fitness",
    "Deep Work, Focus Psychology & Technical Leadership",
    "Real-Life Relationship Dilemmas, Modern Dating Culture & Honest Advice Columns",
    "Heated Everyday Debates & Social Etiquette Stories (AITA-Style Moral & Friendship Dilemmas)",
    "Authentic Street English, Humor, Sarcasm & Unspoken Social Rules in Native Culture",
]

# Banco amplio y variado ("de cualquier cosa literalmente") para evitar monotonía en /read y /listen
OPEN_WORLD_READING_TOPICS = [
    "Unsolved Historical Mysteries & Surprising Archaeological Discoveries",
    "Cognitive Biases, Behavioral Psychology & Why Humans Make Irrational Decisions",
    "Space Exploration, Exoplanets, Black Holes & Mind-Bending Astronomy",
    "World Street Food, Culinary Origins & The Hidden Stories Behind Famous Dishes",
    "True Crime Investigations, Famous Heists & Forensic Science Breakthroughs",
    "Cinema Deep-Dives, Iconic Directors & What Makes Great Storytelling Work",
    "Music History, Legendary Albums & How Sound Hijacks Human Emotion",
    "Extreme Nature, Deep-Sea Creatures & Surprising Animal Intelligence",
    "Urban Architecture, Mega-Engineering Projects & How Cities Shape Mood",
    "Fascinating Everyday Economics, Hidden Supply Chains & Surprising Money Myths",
    "Ancient Civilizations, Forgotten Empires & Weird Turning Points in World History",
    "Sleep Science, Neuroscience of Memory & How the Human Brain Actually Learns",
    "Travel Chronicles, Unexpected Culture Shocks & Off-the-Beaten-Path Places",
    "Practical Philosophy, Stoicism, Modern Ethics & Famous Thought Experiments",
    "Formula 1, Endurance Racing, Aviation & High-Speed Engineering",
    "Wild Weather Phenomena, Volcanoes, Oceans & Extreme Earth Science",
    "Biographies of Eccentric Inventors, Explorers & Unlikely Underdogs",
    "Internet Culture, Viral Trends, Memes & How Ideas Spread Worldwide",
    "Art Forgeries, Museum Heists & The Psychology of Visual Design",
    "Longevity Blue Zones, Nutrition Myths & Surprising Human Biology",
    "World Sports Drama (Tennis Rivalries, NBA, Boxing, Cycling, Olympic Miracles)",
    "How Languages Evolve, Untranslatable Words & Why Slang Travels So Fast",
    "The Science of Coffee, Fermentation, Chocolate & Everyday Kitchen Chemistry",
    "Subcultures, Secret Societies & Unusual Traditions Around the Globe",
    "Human Survival Stories: Shipwrecks, Mountains & Incredible Escapes",
    "Psychology of Habits, Procrastination, Motivation & Risk-Taking",
    "The Future of Energy, Robotics, Biotech & Everyday Inventions",
    "Famous Hoaxes, Optical Illusions & Why Our Senses Trick Us",
    "Wildcard Global Curiosity: Pick ANY fascinating, unexpected real-world topic (science, culture, strange history, human behavior, mystery, or modern life) NOT recently covered",
]

READING_TOPICS = CORE_INTEREST_READING_TOPICS + OPEN_WORLD_READING_TOPICS

RAW_EMOTIONAL_CONTEXTS = [
    "🎉 Hype, Big Wins & Celebrations (nailing a hard goal, wild nights out, celebrating a comeback, or hyping up a friend)",
    "😎 Keeping Your Cool & Street-Smart Confidence (handling chaos calmly, reading the room, negotiating like a pro, or winging it)",
    "❤️ Dating, Romance & Modern Relationships (first dates, flirting, mixed signals, chemistry, crushes, or breakups)",
    "🤝 Loyalty, Real Talk & Group Dynamics (having a friend's back, giving props, honest feedback, or calling out excuses)",
    "💰 Hustle, Bargains & Street Smarts (spotting a rip-off, scoring a killer deal, bold financial bets, or learning the game)",
    "🎭 Friendly Banter, Sarcasm & Storytelling (roasting close friends, playful teasing, hilarious twists, or lively debates)",
    "⚡ Surprise, Relief & Social Awkwardness (dodging a bullet, jaw-dropping news, cringey encounters, or wild coincidences)",
    "🔥 Frustration & Setting Boundaries (flaky friends, broken promises, rude behavior, or standing your ground)",
]

# Semillas variadas de contextos del mundo real (SOLO para términos versátiles; NUNCA forzadas sobre términos de dominio específico)
GENERAL_PRACTICE_CONTEXTS = [
    "⚽ Football & High-Stakes Sports Drama (last-minute goals, controversial referee calls, comebacks, locker-room tension, or rivalries)",
    "🎬 Cinema, Thrillers, Sci-Fi & Fantasy (plot twists, iconic duel scenes, morally gray villains, overrated remakes, or tense climaxes)",
    "📰 Breaking News, World Events & Public Debates (bold policies, media spin, viral controversies, or surprising global shifts)",
    "🤖 AI, Gadgets & Modern Tech Dilemmas (smart algorithms, privacy trade-offs, software glitches, or overhyped launches)",
    "✈️ Travel Chaos & Culture Shock (missed connections, customs surprises, getting stranded abroad, or wild local customs)",
    "💰 Money, Career Moves & Bold Bets (salary negotiations, quitting a dead-end path, scams, big financial gambles, or side hustles)",
    "🕵️ Crime, Mystery, Detectives & Courtroom Drama (alibi cracks, unexpected suspects, high-stakes trials, or investigative twists)",
    "🎮 Competitive Gaming, Strategy & Worldbuilding (boss fights, clutch plays, squad teamwork, esports upsets, or lore)",
    "🏋️ Discipline, Performance & Mental Toughness (pushing past burnout, injury setbacks, high-pressure exams, or athletic goals)",
    "🎵 Music, Live Festivals & Creative Risks (sold-out shows, controversial album shifts, stage fright, or artistic rivalries)",
    "🏛️ Wild History, True Stories & Pop Culture (famous blunders, rivalries, historical turning points, or bizarre real events)",
    "🧠 Psychology, Human Nature & Social Dilemmas (white lies, peer pressure, first impressions, moral gray areas, or ego)",
    "🏙️ Street & City Encounters (unpredictable nights out, street-smart instincts, bizarre coincidences, or urban chaos)",
    "🍽️ Culinary Adventures & Hospitality Drama (overpriced fine dining, kitchen disasters, bold street food, or restaurant reviews)",
    "🌋 Nature Extremes, Wildlife & Survival (storms, wild animal instincts, solo expeditions, or surviving tough conditions)",
    "📈 Hard Lessons, Failure & Turning Points (learning the hard way, admitting you were wrong, or bouncing back from a mistake)",
    "🤝 Loyalty, Trust & Group Dynamics (backing a friend up, broken alliances, office/team politics, or calling out hypocrisy)",
    "📱 Viral Trends, Internet Culture & Digital Drama (cancel culture, influencer hype, heated comment sections, or misinformation)",
] + RAW_EMOTIONAL_CONTEXTS

# Temas variados y dinámicos para /write (Domingos) — sin clichés repetitivos de fines de semana o descanso
WRITING_TOPICS = [
    "A bold risk or turning point that completely changed how you see something",
    "An unforgettable travel disaster, culture shock, or unexpected detour",
    "A movie, series, book, or match whose plot twist or ending still sticks with you",
    "A time you learned a tough lesson the hard way — and what you'd do differently now",
    "An unpopular opinion or hot take you strongly defend even when friends disagree",
    "How AI, modern tech, or social media quietly changed everyday human behavior",
    "A high-pressure moment in sports, exams, or life where discipline made the difference",
    "A spontaneous gamble or last-minute decision that turned out far better (or worse) than expected",
    "Friendship loyalty, broken trust, or how your circle evolved over the years",
    "A time someone pushed your buttons or crossed a boundary — and how you handled it",
    "Modern dating, mixed signals, or friendship red flags: what actually matters to you",
    "A brutally awkward, bizarre, or hilarious social moment where you either cringed or dodged a bullet",
    "A debate or news story from the past year that sparked fierce disagreement",
    "Money habits, scams, or an expensive mistake that taught you real street smarts",
]

READING_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "title": {"type": "STRING"},
        "topic": {"type": "STRING"},
        "formatted_html": {"type": "STRING"},
        "plain_text_for_audio": {"type": "STRING"},
        "comprehension_questions": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "question": {"type": "STRING"},
                    "options": {
                        "type": "ARRAY",
                        "items": {"type": "STRING"},
                    },
                    "correct_index": {"type": "INTEGER"},
                    "explanation": {"type": "STRING"},
                },
                "required": ["question", "options", "correct_index", "explanation"],
            },
        },
    },
    "required": [
        "title",
        "topic",
        "formatted_html",
        "plain_text_for_audio",
        "comprehension_questions",
    ],
}

GRAMMAR_LESSON_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "structure_name": {"type": "STRING"},
        "formula": {"type": "STRING"},
        "summary": {"type": "STRING"},
        "formatted_html": {"type": "STRING"},
    },
    "required": ["structure_name", "formula", "summary", "formatted_html"],
}

MORNING_TERMS_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "terms": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "term": {"type": "STRING"},
                    "type": {"type": "STRING"},
                    "pronunciation": {"type": "STRING"},
                    "syllable_guide": {"type": "STRING"},
                    "meaning": {"type": "STRING"},
                    "definition": {"type": "STRING"},
                    "primary_context": {"type": "STRING"},
                    "other_context": {"type": "STRING"},
                    "regional_usage": {"type": "STRING", "nullable": True},
                    "social_register": {"type": "STRING", "nullable": True},
                    "synonyms": {"type": "STRING"},
                    "usage": {"type": "STRING"},
                    "collocations": {"type": "STRING"},
                    "example_1_form": {"type": "STRING"},
                    "example_1_sentence": {"type": "STRING"},
                    "example_2_form": {"type": "STRING"},
                    "example_2_sentence": {"type": "STRING"},
                    "example_3_form": {"type": "STRING"},
                    "example_3_sentence": {"type": "STRING"},
                },
                "required": [
                    "term",
                    "type",
                    "pronunciation",
                    "syllable_guide",
                    "meaning",
                    "definition",
                    "primary_context",
                    "other_context",
                    "synonyms",
                    "usage",
                    "collocations",
                    "example_1_form",
                    "example_1_sentence",
                    "example_2_form",
                    "example_2_sentence",
                    "example_3_form",
                    "example_3_sentence",
                ],
            },
        },
        "step1_topic_context": {"type": "STRING"},
        "step1_challenge_prompt": {"type": "STRING"},
    },
    "required": [
        "terms",
        "step1_topic_context",
        "step1_challenge_prompt",
    ],
}

WEEKLY_WRITING_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "formatted_html": {"type": "STRING"},
        "suggested_terms": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["formatted_html", "suggested_terms"],
}

EVALUATION_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "is_valid_attempt": {"type": "BOOLEAN"},
        "transcription": {"type": "STRING", "nullable": True},
        "evaluations": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "term": {"type": "STRING"},
                    "passed": {"type": "BOOLEAN"},
                    "rating": {"type": "INTEGER"},
                },
                "required": ["term", "passed"],
            },
        },
        "error_patterns": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "category": {"type": "STRING"},
                    "example": {"type": "STRING"},
                },
                "required": ["category", "example"],
            },
        },
        "pronunciation_notes": {"type": "STRING", "nullable": True},
        "grammar_bonus_used": {"type": "BOOLEAN", "nullable": True},
        "connected_flow_natural": {"type": "BOOLEAN", "nullable": True},
        "writing_metrics": {
            "type": "OBJECT",
            "nullable": True,
            "properties": {
                "spelling_mechanics": {"type": "INTEGER"},
                "naturalness": {"type": "INTEGER"},
                "cohesion_flow": {"type": "INTEGER"},
            },
            "required": ["spelling_mechanics", "naturalness", "cohesion_flow"],
        },
        "feedback_message": {"type": "STRING"},
        "next_step_prompt": {"type": "STRING", "nullable": True},
    },
    "required": ["is_valid_attempt", "evaluations", "feedback_message", "next_step_prompt"],
}


class AITutor:
    """Interfaz con Google Gemini, Groq Whisper (STT fallback) y DeepSeek para retos y evaluación SRS."""

    def __init__(
        self,
        api_key: str,
        model_name: str | None = None,
        deepseek_api_key: str | None = None,
        groq_api_key: str | None = None,
        gemini_api_keys: list[str] | str | None = None,
        groq_api_keys: list[str] | str | None = None,
    ) -> None:
        raw_pool: list[str] = []
        if api_key:
            raw_pool.append(api_key)
        extra_keys = gemini_api_keys if gemini_api_keys is not None else os.getenv("GEMINI_API_KEYS", "")
        if extra_keys:
            if isinstance(extra_keys, (list, tuple)):
                raw_pool.extend(str(k) for k in extra_keys)
            else:
                raw_pool.append(str(extra_keys))
        env_single_gemini = os.getenv("GEMINI_API_KEY", "")
        if env_single_gemini:
            raw_pool.append(env_single_gemini)
        self.gemini_keys = _parse_secret_pool(raw_pool)
        self.api_key = self.gemini_keys[0] if self.gemini_keys else ""

        # Pool de claves Groq (soporta múltiples llaves en GROQ_API_KEYS o GROQ_API_KEY)
        raw_groq: list[str] = []
        if groq_api_key:
            raw_groq.append(groq_api_key)
        extra_groq = groq_api_keys if groq_api_keys is not None else os.getenv("GROQ_API_KEYS", "")
        if extra_groq:
            if isinstance(extra_groq, (list, tuple)):
                raw_groq.extend(str(k) for k in extra_groq)
            else:
                raw_groq.append(str(extra_groq))
        env_single_groq = os.getenv("GROQ_API_KEY", "")
        if env_single_groq:
            raw_groq.append(env_single_groq)
        self.groq_keys = _parse_secret_pool(raw_groq)
        self.groq_api_key = self.groq_keys[0] if self.groq_keys else ""

        self.deepseek_api_key = _clean_secret_key(deepseek_api_key or os.getenv("DEEPSEEK_API_KEY", ""))
        self.languagetool_api_url = os.getenv(
            "LANGUAGETOOL_API_URL", "https://api.languagetool.org/v2/check"
        ).strip()
        self._tls = threading.local()
        self._cb_lock = threading.Lock()
        self._cooldowns: dict[str, tuple[float, float]] = {}  # endpoint_id -> (until_monotonic, duration_sec)
        self._last_success: dict[str, Any] | None = None
        self._last_error: dict[str, Any] | None = None
        self._rr_cursor: int = 0
        self._recent_grammars: list[str] = []
        self._last_picked_grammar: str = ""
        self._recent_archetypes: list[str] = []
        self._last_picked_archetype: str = ""
        self._recent_contexts: list[str] = []
        self._recent_new_categories: list[str] = []
        self._recent_street_categories: list[str] = []

        preferred = (model_name or os.getenv("GEMINI_MODEL", "gemini-3.5-flash")).strip()
        self.heavy_models = [preferred] + [m for m in HEAVY_GEMINI_MODELS if m != preferred]
        self.fast_models = list(FAST_GEMINI_MODELS)
        if preferred not in self.fast_models:
            self.fast_models.append(preferred)
        self.models = self.heavy_models
        self.system_instruction = (
            "You are a clear, supportive English Coach specialized in Spaced Repetition (SRS).\n"
            "IMPORTANT STYLE & PEDAGOGY RULES:\n"
            "1. Write everything in ENGLISH except the direct Spanish meaning of the target term (and Spanish grammar glosses when explicitly requested).\n"
            "2. Keep the visual design ultra-clean, breathable, and organized: use BOLD UPPERCASE section titles with 1 clean emoji per section, ALWAYS leave a blank line (`\\n\\n`) between every section, field, and `<blockquote>` box so text never looks cramped or glued together.\n"
            "3. SPOILER RULE: On vocabulary cards, wrap ONLY the concise Spanish meaning inside `<tg-spoiler>...</tg-spoiler>`. NEVER hide the English definition, Primary Context, or Other Context inside `<tg-spoiler>`.\n"
            "4. OPTIONAL GRAMMAR RULE: Suggested B2/C1 grammar in challenges is NEVER graded for FSRS. If the user applies it well, recognize it warmly; if they try it and make a mistake, point out and fix that grammar slip constructively (without failing FSRS vocabulary recall); if they don't use it at all, ignore it completely and do NOT mention it.\n"
            "5. Use ONLY valid Telegram HTML tags: <b>, <u>, <i>, <code>, <tg-spoiler>, <blockquote>, and <blockquote expandable>. NEVER use Markdown (** or __).\n"
            "6. ALWAYS-VISIBLE GEOGRAPHIC SCOPE & COUNTRY FLAGS: On EVERY vocabulary card BEFORE the challenge, ALWAYS clearly state whether the term is generalized international English or regionally specific:\n"
            "   - If standard generalized international English understood across the English-speaking world, label it: `🌐 <b>GLOBAL ENGLISH:</b> Widely used &amp; understood worldwide (🇺🇸 🇬🇧 🇨🇦 🇦🇺).`\n"
            "   - If notably more common in or specific to certain countries (🇺🇸 US, 🇬🇧 UK, 🇦🇺 Australia, 🇨🇦 Canada, 🇮🇪 Ireland, 🇳🇿 New Zealand), start with the exact country flag emoji(s) + `<b>REGIONAL USAGE:</b>` explaining concisely where it is common vs less common.\n"
            "7. LOW-FRICTION, TERM-FIRST & GRAMMAR-SYNCED CHALLENGE RULE: Keep EVERY challenge effortless, short (1 crisp line), and immediately answerable in 1–2 simple sentences!\n"
            "   - NEVER force complicated worldbuilding, elaborate fictional backstories, or hard-to-imagine scenarios — the user should be able to answer naturally in 10 seconds without overthinking the setup.\n"
            "   - ALWAYS stay true to the target term's REAL meaning and domain (`primary_context` / `other_context`): e.g., if a term is specialized ('unsheathed' -> movies/swords/claws; 'offside' -> football), keep the simple question inside that authentic domain; if a term has a distinct `other_context`, explicitly mark Round 2 with `🔄 CONTEXT SHIFT`.\n"
            "   - GRAMMAR SYNC: Whenever a step includes an optional `SUGGESTED GRAMMAR`, shape the 1-line challenge question so it NATURALLY invites BOTH the target term AND that grammar structure (e.g., asking a past-regret question for 'I wish I had...', a back-to-back question for 'No sooner had... than...', or an obstacle question for 'Despite + -ing') — while ALWAYS making it clear the user can just write any simple sentence of their own!\n"
            "8. AUTHENTIC NATIVE REGISTER & SOCIAL PRUDENCE CALIBRATION: Real-life native English spans the FULL spectrum of human life — excitement/hype, cool confidence, humor/banter, dating/romance, street smarts, loyalty, curiosity/skepticism, surprise, AND occasionally frustration/venting or taboo expressions (educational sociolinguistic competence; NEVER hateful slurs or harassment, and NEVER over-index on anger/irritation!). Whenever a term carries casual slang, playful banter, romantic/intimate, raw venting, or taboo/offensive register, label its prudence traffic light clearly with TRIPLE emojis (🟢🟢🟢 Casual / Safe Slang | 🟡🟡🟡 Raw / Strong Informal — Friends Only, Not at Work | 🔴🔴🔴 Offensive / Direct Insult / Taboo — Understand 100%, Use with Extreme Caution). Omit this label for neutral terms. In evaluations, keep linguistic accuracy separate from social register: ONLY add a concise `🚦 SOCIAL NUANCE & PRUDENCE` note when tone/register calibration actually matters for what the user wrote or said."
        )

    def _pick_practice_context(self, k: int = 1, recent_contexts: list[str] | None = None) -> list[str]:
        pool = list(GENERAL_PRACTICE_CONTEXTS)
        recent = list(getattr(self, "_recent_contexts", [])) + [str(c) for c in (recent_contexts or []) if c]
        recent_tail = set(recent[-12:])
        fresh = [c for c in pool if c not in recent_tail]
        if len(fresh) < k:
            fresh = pool
        random.shuffle(fresh)
        picked = fresh[: max(1, min(k, len(fresh)))]
        if hasattr(self, "_recent_contexts"):
            self._recent_contexts = (self._recent_contexts + picked)[-16:]
        return picked

    @staticmethod
    def _pick_random_tense_forms(k: int = 3) -> list[str]:
        pool = list(EXAMPLE_TENSE_FORMS)
        random.shuffle(pool)
        return pool[: max(1, min(k, len(pool)))]

    def _pick_challenge_archetype(self, recent_archetypes: list[str] | None = None) -> str:
        pool = list(CHALLENGE_ARCHETYPES)
        recent = list(getattr(self, "_recent_archetypes", [])) + [str(a) for a in (recent_archetypes or []) if a]
        recent_labels = {r.split(" — ", 1)[0].strip().lower() for r in recent[-10:] if r}
        fresh = [a for a in pool if a.split(" — ", 1)[0].strip().lower() not in recent_labels]
        chosen = random.choice(fresh or pool)
        label = chosen.split(" — ", 1)[0].strip()
        if hasattr(self, "_recent_archetypes"):
            self._recent_archetypes = (self._recent_archetypes + [label])[-14:]
        self._last_picked_archetype = label
        return chosen

    @staticmethod
    def _get_term_profile(
        term_name: str,
        known_terms: list[dict[str, Any]] | dict[str, dict[str, Any]] | None,
    ) -> dict[str, Any]:
        """Busca el perfil semántico completo (definición, primary_context, other_context, etc.) de un término."""
        target = str(term_name or "").strip().lower()
        if not target or not known_terms:
            return {"term": str(term_name or "").strip()}
        records: list[dict[str, Any]] = []
        if isinstance(known_terms, dict):
            direct = known_terms.get(target)
            if isinstance(direct, dict):
                records = [direct]
            else:
                records = [v for v in known_terms.values() if isinstance(v, dict)]
        else:
            records = [v for v in known_terms if isinstance(v, dict)]
        matched: dict[str, Any] | None = None
        for rec in records:
            if str(rec.get("term", "")).strip().lower() == target:
                matched = rec
                break
        if not matched:
            return {"term": str(term_name or "").strip()}
        profile: dict[str, Any] = {"term": str(matched.get("term", term_name)).strip()}
        for field in (
            "type",
            "meaning",
            "definition",
            "primary_context",
            "other_context",
            "context",
            "usage",
            "collocations",
            "social_register",
            "regional_usage",
        ):
            val = str(matched.get(field) or "").strip()
            if val:
                profile[field] = val
        return profile

    @staticmethod
    def _normalize_grammar_key(label: str) -> str:
        base = re.sub(r"\([^)]*\)", "", str(label or "")).strip().lower()
        return re.sub(r"[^a-z0-9]+", " ", base).strip()

    def _pick_grammar_suggestion(
        self,
        grammar_bank: list[dict[str, str]] | None = None,
        recent_grammars: list[str] | None = None,
    ) -> str:
        """
        Elige una estructura B2/C1 sin repetir recientemente (rotación tipo mazo con historial
        combinado de sesión + memoria persistente + caché en memoria).
        """
        pool = list(B2_C1_GRAMMAR_STRUCTURES)
        existing_keys = {self._normalize_grammar_key(g) for g in pool}
        for item in grammar_bank or []:
            if isinstance(item, dict) and item.get("name"):
                name = str(item["name"]).strip()
                formula = str(item.get("formula", "")).strip()
                label = f"{name} ({formula})" if formula else name
                norm = self._normalize_grammar_key(label)
                if label and norm and norm not in existing_keys:
                    pool.append(label)
                    existing_keys.add(norm)

        combined_recent = list(self._recent_grammars) + [str(g) for g in (recent_grammars or []) if g]
        # Mantener ventana de enfriamiento amplia para recorrer casi todo el catálogo antes de repetir
        cooldown_window = max(1, min(len(pool) - 6, 42))
        recent_tail = combined_recent[-cooldown_window:]
        recent_keys = {self._normalize_grammar_key(g) for g in recent_tail if g}

        fresh = [g for g in pool if self._normalize_grammar_key(g) not in recent_keys]
        if not fresh:
            # Si por algún motivo todas están en cooldown, al menos evita las últimas 8
            last_few = {self._normalize_grammar_key(g) for g in combined_recent[-8:] if g}
            fresh = [g for g in pool if self._normalize_grammar_key(g) not in last_few] or pool

        chosen = random.choice(fresh)
        self._last_picked_grammar = chosen
        self._recent_grammars.append(chosen)
        self._recent_grammars = self._recent_grammars[-48:]
        return chosen

    @staticmethod
    def _clean_plain_field(val: Any) -> str:
        text = html.unescape(str(val or ""))
        text = re.sub(r"<[^>]+>", "", text)
        return re.sub(r"\s+", " ", text).strip()

    @staticmethod
    def _step_dots(current: int, total: int) -> str:
        total_clamped = max(1, min(12, int(total or 1)))
        cur_clamped = max(1, min(total_clamped, int(current or 1)))
        return " ".join("●" if i <= cur_clamped else "○" for i in range(1, total_clamped + 1))

    @classmethod
    def _lookup_grammar_entry(cls, grammar_name: str) -> tuple[str, dict[str, Any] | None]:
        """Busca una estructura gramatical por nombre exacto o clave normalizada en el catálogo B2/C1/C2."""
        if not grammar_name:
            return "", None
        exact = B2_C1_GRAMMAR_CATALOG.get(grammar_name)
        if exact:
            return grammar_name, exact
        norm_target = cls._normalize_grammar_key(grammar_name)
        if norm_target:
            for key, entry in B2_C1_GRAMMAR_CATALOG.items():
                if cls._normalize_grammar_key(key) == norm_target:
                    return key, entry
        return grammar_name, None

    @classmethod
    def _get_grammar_sync_info(cls, grammar_name: str) -> tuple[str, str]:
        """Devuelve (prompt_cue, easy_starter) para encaminar el reto hacia la gramática sugerida."""
        _, entry = cls._lookup_grammar_entry(grammar_name)
        if not entry:
            return "", ""
        return str(entry.get("prompt_cue") or "").strip(), str(entry.get("starter") or "").strip()

    @staticmethod
    def _split_grammar_title_and_formula(label: str) -> tuple[str, str]:
        """Separa 'Third Conditional (If + Past Perfect, would have + V3)' en título limpio y fórmula."""
        raw = str(label or "").strip()
        m = re.match(r"^(.*?)\s*\(([^()]+)\)\s*$", raw)
        if m and m.group(1).strip():
            return m.group(1).strip(), m.group(2).strip()
        return raw, ""

    @classmethod
    def _format_grammar_examples_block(cls, grammar_name: str, count: int = 6) -> str:
        """Formatea el bloque de explicación + starter + 6 ejemplos numerados limpios (sin cajitas verdes)."""
        canonical_name, entry = cls._lookup_grammar_entry(grammar_name)
        if not entry:
            return ""
        title, formula = cls._split_grammar_title_and_formula(canonical_name or grammar_name)
        explanation_es = str(entry.get("explanation_es") or "").strip()
        explanation = str(entry.get("explanation") or "").strip()
        starter = str(entry.get("starter") or "").strip()
        pool = [str(x).strip() for x in (entry.get("examples") or ()) if str(x).strip()]
        if len(pool) > count:
            chosen = random.sample(pool, count)
        else:
            chosen = list(pool)
            random.shuffle(chosen)

        meta_lines: list[str] = []
        if title:
            meta_lines.append(f"<b>• Structure:</b> {html.escape(title)}")
        if formula:
            meta_lines.append(f"<b>• Formula:</b> <code>{html.escape(formula)}</code>")
        if explanation_es:
            meta_lines.append(f"<b>• De qué trata:</b> {html.escape(explanation_es)}")
        if explanation:
            meta_lines.append(f"<b>• Key rule:</b> <i>{html.escape(explanation)}</i>")
        if starter:
            meta_lines.append(f"<b>• Starter:</b> <code>{html.escape(starter)}</code>")

        parts: list[str] = []
        if meta_lines:
            parts.append("\n\n".join(meta_lines))
        if chosen:
            ex_lines = [f"<b>{i}.</b> {html.escape(ex)}" for i, ex in enumerate(chosen, start=1)]
            parts.append(f"💬 <b>EXAMPLES ({len(chosen)})</b>\n\n" + "\n\n".join(ex_lines))
        return "\n\n".join(parts)

    @classmethod
    def _format_grammar_section(cls, grammar_name: str, count: int = 6) -> str:
        """Devuelve la sección completa de GRAMMAR BONUS limpia, con separador visual, lista para Telegram."""
        canonical_name, entry = cls._lookup_grammar_entry(grammar_name)
        divider = "<code>────────────────────</code>"
        header = "🧩 <b>GRAMMAR BONUS</b>  <i>(optional • not graded)</i>"
        if not entry:
            title, formula = cls._split_grammar_title_and_formula(grammar_name)
            line = f"<b>• Structure:</b> {html.escape(title)}"
            if formula:
                line += f"\n<b>• Formula:</b> <code>{html.escape(formula)}</code>"
            return f"{divider}\n\n{header}\n\n{line}"
        body = cls._format_grammar_examples_block(canonical_name or grammar_name, count=count)
        return f"{divider}\n\n{header}\n\n{body}" if body else f"{divider}\n\n{header}"

    @classmethod
    def _ensure_grammar_examples(cls, prompt_html: str, grammar_name: str) -> str:
        """
        Normaliza SIEMPRE el bloque de gramática sugerida (SUGGESTED GRAMMAR / GRAMMAR BONUS)
        al diseño limpio y organizado (separador + Structure/Formula/Use/Starter + 6 ejemplos numerados sin cajitas).
        """
        if not prompt_html or not grammar_name:
            return prompt_html
        upper = prompt_html.upper()
        if "SUGGESTED GRAMMAR" not in upper and "GRAMMAR BONUS" not in upper:
            return prompt_html
        canonical_name, entry = cls._lookup_grammar_entry(grammar_name)
        if not entry:
            return prompt_html

        m = re.search(
            r"(?:<code>─+</code>\s*)?(?:🧩\s*)?<b>\s*(?:SUGGESTED GRAMMAR|GRAMMAR BONUS)\b[^\n]*",
            prompt_html,
            re.IGNORECASE,
        )
        if not m:
            return prompt_html

        tail = prompt_html[m.start() :]
        if (
            "🧩 <b>GRAMMAR BONUS</b>" in tail
            and "<b>• Structure:</b>" in tail
            and "<b>• De qué trata:</b>" in tail
            and "<b>6.</b>" in tail
            and "<blockquote>" not in tail.lower()
        ):
            return prompt_html

        prefix = prompt_html[: m.start()].rstrip()
        trailing_split = ""
        split_idx = tail.find("<!-- SPLIT -->")
        if split_idx != -1:
            trailing_split = "\n" + tail[split_idx:].lstrip()

        rebuilt = cls._format_grammar_section(canonical_name or grammar_name, count=6)
        if prefix:
            return f"{prefix}\n\n{rebuilt}{trailing_split}"
        return f"{rebuilt}{trailing_split}"

    def build_skip_step_prompt(
        self,
        active_challenge: dict[str, Any],
        recent_grammars: list[str] | None = None,
        term_records: dict[str, dict[str, Any]] | list[dict[str, Any]] | None = None,
        *,
        grammar_bank: list[dict[str, str]] | None = None,
    ) -> str:
        """Construye instantáneamente el siguiente paso simple, directo y sincronizado con la gramática al pulsar [⏭️ Next]."""
        current_step = int(active_challenge.get("step", 1) or 1)
        total_steps = int(active_challenge.get("total_steps", 1) or 1)
        session_type = str(active_challenge.get("session_type", "")).strip()
        target_terms = [str(t).strip() for t in (active_challenge.get("target_terms") or []) if str(t).strip()]
        next_step_num = min(total_steps, current_step + 1)
        dots = self._step_dots(next_step_num, total_steps)
        session_used = list(active_challenge.get("used_grammars") or [])
        session_used_arch = list(active_challenge.get("used_archetypes") or [])

        if session_type == "fluency_sprint" and next_step_num == 2:
            self._last_picked_grammar = ""
            self._last_picked_archetype = ""
            focus_term = target_terms[0].upper() if target_terms else ""
            term_line = (
                f"\n\n📌 <b>OPTIONAL WORD TARGET:</b> <b><u>{html.escape(focus_term)}</u></b>"
                if focus_term
                else ""
            )
            return (
                f"🔄 <b>4-3-2 RE-DELIVERY — STEP 2 OF 2</b>  <code>[{dots}]</code>\n"
                f"<code>───────────────</code>{term_line}\n\n"
                f"⏱️ <b>RE-DELIVERY RULE (45–60s):</b> <i>Tell the EXACT SAME story/idea again, this time smoother, faster, and with zero long pauses!</i>\n\n"
                f"🎙️ <i>Record your second voice note below.</i>"
            )

        if session_type == "micro_debate" and next_step_num == 2:
            self._last_picked_grammar = ""
            self._last_picked_archetype = ""
            focus_term = (target_terms[1] if len(target_terms) >= 2 else (target_terms[0] if target_terms else "")).upper()
            term_line = (
                f"\n\n📌 <b>BONUS TARGET TERM:</b> <b><u>{html.escape(focus_term)}</u></b>"
                if focus_term
                else ""
            )
            return (
                f"⚡ <b>CLOSING SHOT — TURN 2 OF 2</b>  <code>[{dots}]</code>\n"
                f"<code>───────────────</code>{term_line}\n\n"
                f"✍️ <b>FINAL COUNTER-POINT:</b> <i>Give your sharp 2–3 sentence closing response in text or voice.</i>"
            )

        is_final_synth = (
            next_step_num == total_steps
            and len(target_terms) >= 2
            and total_steps not in (2, 4)
            and session_type not in ("fluency_sprint", "micro_debate")
        )
        if is_final_synth:
            self._pick_challenge_archetype(recent_archetypes=session_used_arch)
            next_grammar = self._pick_grammar_suggestion(
                grammar_bank=grammar_bank,
                recent_grammars=list(recent_grammars or []) + session_used,
            )
            grammar_cue, grammar_starter = self._get_grammar_sync_info(next_grammar)
            grammar_section = self._format_grammar_section(next_grammar)
            all_terms_html = " + ".join(f"<b><u>{html.escape(t.upper())}</u></b>" for t in target_terms)
            ctx_hints: list[str] = []
            for t_name in target_terms:
                prof = self._get_term_profile(t_name, term_records)
                pc = str(prof.get("primary_context") or "").strip()
                if pc:
                    ctx_hints.append(f"{t_name.upper()}: {pc}")
            if ctx_hints:
                context_line = f"🎯 <b>CONTEXT:</b> <i>{html.escape(' · '.join(ctx_hints[:3]))}</i>"
            else:
                context_line = "🎯 <b>CONTEXT:</b> <b>Any simple real-life situation</b>"
            starter_nudge = (
                f" (Easy way to try the grammar below: start with <code>{html.escape(grammar_starter)}</code> — or write freely!)"
                if grammar_starter
                else ""
            )
            parts = [
                f"🎯 <b>PRACTICE — STEP {next_step_num} OF {total_steps} (FINAL SYNTHESIS)</b>  <code>[{dots}]</code>\n<code>───────────────</code>",
                f"📌 <b>COMBINE TERMS:</b> {all_terms_html}\n{context_line}",
                f"✍️ <b>CHALLENGE</b>\n<i>Write or record 2 simple sentences combining {all_terms_html} about anything that comes to mind.{starter_nudge}</i>",
                grammar_section,
            ]
            return "\n\n".join(parts)

        if total_steps <= 3:
            term_index = next_step_num - 1
            round_for_term = 1
            round_chip = ""
        else:
            term_index = (next_step_num - 1) // 2
            round_for_term = 2 if next_step_num % 2 == 0 else 1
            round_chip = f"  •  <code>ROUND {round_for_term}/2</code>"
        next_term_raw = (
            target_terms[term_index]
            if len(target_terms) > term_index
            else (target_terms[-1] if target_terms else "TARGET TERM")
        )
        next_term = next_term_raw.upper()
        term_profile = self._get_term_profile(next_term_raw, term_records)
        primary_ctx = str(term_profile.get("primary_context") or "").strip()
        other_ctx = str(term_profile.get("other_context") or "").strip()
        fallback_ctx = str(term_profile.get("context") or "").strip()
        include_grammar_here = (total_steps <= 3) or (round_for_term == 2)
        self._pick_challenge_archetype(recent_archetypes=session_used_arch)
        if include_grammar_here:
            next_grammar = self._pick_grammar_suggestion(
                grammar_bank=grammar_bank,
                recent_grammars=list(recent_grammars or []) + session_used,
            )
            _grammar_cue, grammar_starter = self._get_grammar_sync_info(next_grammar)
            grammar_section = self._format_grammar_section(next_grammar)
        else:
            self._last_picked_grammar = ""
            next_grammar = ""
            grammar_starter = ""
            grammar_section = ""
        grammar_nudge = (
            f" Optional grammar launchpad: <code>{html.escape(grammar_starter)}</code> — or write any simple sentence!"
            if (include_grammar_here and grammar_starter)
            else " Keep it quick and simple — 1 natural sentence is plenty!"
        )

        if round_for_term == 2 and other_ctx and other_ctx.lower() != primary_ctx.lower():
            context_line = f"🔄 <b>CONTEXT SHIFT:</b> {html.escape(other_ctx)}"
            challenge_line = (
                f"✍️ <b>CHALLENGE:</b> <i>Quick 1-sentence use of <b><u>{html.escape(next_term)}</u></b> in this second context!{grammar_nudge}</i>"
            )
        elif primary_ctx:
            context_line = f"🎯 <b>CONTEXT (Primary):</b> {html.escape(primary_ctx)}"
            challenge_line = (
                f"✍️ <b>CHALLENGE:</b> <i>Write or say 1 simple everyday sentence using <b><u>{html.escape(next_term)}</u></b>.{grammar_nudge}</i>"
            )
        elif fallback_ctx:
            context_line = f"🎯 <b>CONTEXT:</b> {html.escape(fallback_ctx)}"
            challenge_line = (
                f"✍️ <b>CHALLENGE:</b> <i>Write or say 1 simple sentence using <b><u>{html.escape(next_term)}</u></b>.{grammar_nudge}</i>"
            )
        else:
            context_line = "🎯 <b>CONTEXT:</b> <b>Everyday natural use</b>"
            challenge_line = (
                f"✍️ <b>CHALLENGE:</b> <i>Write or say 1 quick, natural sentence using <b><u>{html.escape(next_term)}</u></b>.{grammar_nudge}</i>"
            )

        parts = [
            f"🎯 <b>PRACTICE — STEP {next_step_num} OF {total_steps}</b>  <code>[{dots}]</code>\n<code>───────────────</code>",
            f"📌 <b>TARGET TERM:</b> <b><u>{html.escape(next_term)}</u></b>{round_chip}\n{context_line}",
            challenge_line,
        ]
        if include_grammar_here and grammar_section:
            parts.append(grammar_section)
        return "\n\n".join(parts)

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

    @property
    def session(self) -> requests.Session:
        """Sesión HTTP aislada por hilo para seguridad total bajo asyncio.to_thread."""
        sess = getattr(self._tls, "session", None)
        if sess is None:
            sess = requests.Session()
            self._tls.session = sess
        return sess

    def _is_cooled_down(self, endpoint_id: str, *, ignore_short: bool = False) -> bool:
        now = time.monotonic()
        with self._cb_lock:
            entry = self._cooldowns.get(endpoint_id)
            if not entry:
                return False
            until_ts, dur = entry
            if now >= until_ts:
                self._cooldowns.pop(endpoint_id, None)
                return False
            # Solo permite omitir enfriamientos transitorios breves (<= 25s: 5xx/timeouts),
            # respetando siempre enfriamientos de cuota/RPM (>= 30s, p. ej. 429).
            if ignore_short and dur <= 25.0:
                return False
            return True

    def _trip_circuit(self, endpoint_id: str, seconds: float, reason: str) -> None:
        if seconds <= 0:
            return
        until_ts = time.monotonic() + seconds
        with self._cb_lock:
            self._last_error = {
                "endpoint": endpoint_id,
                "reason": reason[:200],
                "ts": datetime.now(timezone.utc).isoformat(),
            }
            prev = self._cooldowns.get(endpoint_id)
            if prev and prev[0] > until_ts:
                return
            self._cooldowns[endpoint_id] = (until_ts, seconds)
        logger.warning(
            "Circuit Breaker activado para [%s] durante %.0fs (%s)",
            endpoint_id,
            seconds,
            reason[:140],
        )

    def _record_success(self, endpoint_id: str) -> None:
        with self._cb_lock:
            self._last_success = {
                "endpoint": endpoint_id,
                "ts": datetime.now(timezone.utc).isoformat(),
            }

    def get_diagnostics(self) -> dict[str, Any]:
        """Devuelve telemetría segura (sin exponer claves) para el endpoint /status."""
        now = time.monotonic()
        with self._cb_lock:
            active_cd = {
                ep: round(until_ts - now, 1)
                for ep, (until_ts, _) in self._cooldowns.items()
                if until_ts > now
            }
            last_ok = dict(self._last_success) if self._last_success else None
            last_err = dict(self._last_error) if self._last_error else None
        return {
            "gemini_keys_count": len(self.gemini_keys),
            "groq_keys_count": len(self.groq_keys),
            "deepseek_configured": bool(self.deepseek_api_key),
            "groq_models": list(GROQ_TEXT_MODELS),
            "active_cooldowns_sec": active_cd,
            "last_success": last_ok,
            "last_error": last_err,
        }

    @staticmethod
    def _classify_cooldown_seconds(status_code: int | None, err_text: str) -> float:
        lower = (err_text or "").lower()
        if status_code == 402 or any(
            k in lower
            for k in (
                "credit_balance_exhausted",
                "insufficient_balance",
                "insufficient_quota",
                "no credits remaining",
                "billing",
            )
        ):
            if "free_tier" not in lower:
                return 21600.0  # 6 horas (sin saldo)
        if status_code in (401, 403, 404) or "api key not valid" in lower or "invalid_api_key" in lower or "no longer available" in lower:
            return 43200.0  # 12 horas
        if status_code == 429:
            if any(k in lower for k in ("per_day", "perday", "requests per day", "free_tier_requests")):
                return 7200.0  # 2 horas (tope diario agotado en ese modelo/llave)
            return 35.0  # Límite por minuto (RPM)
        if status_code in (500, 502, 503, 504):
            return 22.0
        return 18.0

    def _validate_and_normalize_output(
        self,
        raw_text: str,
        response_schema: dict[str, Any] | None,
    ) -> str:
        """
        Valida la salida DENTRO del bucle del orquestador (incluyendo extracción y campos JSON requeridos).
        Si un modelo devuelve JSON roto, truncado o vacío, lanza ValueError para que salte al siguiente modelo.
        """
        cleaned = (raw_text or "").strip()
        if "<think>" in cleaned:
            cleaned = re.sub(r"<think>.*?</think>", "", cleaned, flags=re.DOTALL).strip()
        if not cleaned:
            raise ValueError("Respuesta vacía del modelo.")
        if response_schema is None:
            return cleaned

        parsed = self._extract_json(cleaned)
        if not isinstance(parsed, dict):
            raise ValueError("El JSON extraído no es un objeto diccionario.")

        req_keys = response_schema.get("required") or []
        props = response_schema.get("properties") or {}
        for rk in req_keys:
            prop_def = props.get(rk) or {}
            if rk not in parsed:
                if prop_def.get("nullable"):
                    parsed[rk] = None
                else:
                    raise ValueError(f"Falta campo JSON obligatorio: '{rk}'")
            elif prop_def.get("type") == "ARRAY" and not prop_def.get("nullable"):
                val = parsed.get(rk)
                if not isinstance(val, list):
                    raise ValueError(f"Campo '{rk}' no es una lista válida.")
                if rk in ("terms", "comprehension_questions", "questions") and len(val) == 0:
                    raise ValueError(f"Lista obligatoria '{rk}' vino vacía.")

        return json.dumps(parsed, ensure_ascii=False)

    def _call_groq(
        self,
        prompt: str,
        response_schema: dict[str, Any] | None = None,
        model: str = "openai/gpt-oss-120b",
        timeout: int = 28,
        api_key: str | None = None,
    ) -> str:
        """Llamada ultrarrápida a Groq Cloud (segunda nube gratuita independiente)."""
        key = _clean_secret_key(api_key or self.groq_api_key)
        if not key:
            raise RuntimeError("GROQ_API_KEY no configurada.")

        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        }

        system_content = self.system_instruction
        if response_schema is not None:
            system_content += (
                "\n\nIMPORTANT: Respond ONLY with a single valid JSON data object containing real values "
                "for the fields described in this schema. NEVER return or echo the schema definition itself "
                "(no 'type'/'properties' wrapper), no markdown fences, no commentary outside JSON:\n"
                f"{json.dumps(response_schema, ensure_ascii=False)}"
            )

        payload: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_content},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.65,
            "max_tokens": 6000,
        }
        if response_schema is not None:
            payload["response_format"] = {"type": "json_object"}

        resp = self.session.post(url, headers=headers, json=payload, timeout=timeout)
        if resp.status_code == 200:
            data = resp.json()
            choice = data["choices"][0]
            msg = choice.get("message", {})
            content = (msg.get("content") or "").strip()
            if not content and msg.get("reasoning"):
                content = str(msg.get("reasoning")).strip()
            return content

        raise _ProviderHTTPError("Groq", model, resp.status_code, resp.text)

    def _call_deepseek_fallback(
        self,
        prompt: str,
        response_schema: dict[str, Any] | None = None,
        timeout: int = 35,
    ) -> str:
        """Llamada de respaldo de alta disponibilidad a DeepSeek cuando Gemini no responde."""
        key = _clean_secret_key(self.deepseek_api_key)
        if not key:
            raise RuntimeError("DeepSeek API key no configurada.")

        url = "https://api.deepseek.com/chat/completions"
        headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        }

        system_content = self.system_instruction
        if response_schema is not None:
            system_content += (
                f"\nIMPORTANT: You MUST respond ONLY with valid JSON matching this schema:\n"
                f"{json.dumps(response_schema, ensure_ascii=False)}"
            )

        payload: dict[str, Any] = {
            "model": "deepseek-chat",
            "messages": [
                {"role": "system", "content": system_content},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.7,
        }

        if response_schema is not None:
            payload["response_format"] = {"type": "json_object"}

        resp = self.session.post(url, headers=headers, json=payload, timeout=timeout)
        if resp.status_code == 200:
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip()

        raise _ProviderHTTPError("DeepSeek", "deepseek-chat", resp.status_code, resp.text)

    def _transcribe_audio_groq(self, audio_bytes: bytes, api_key: str | None = None) -> str:
        """Transcripción STT ultrarrápida vía Groq Whisper (con fallback entre turbo y v3 completo)."""
        key = _clean_secret_key(api_key or self.groq_api_key)
        if not key:
            raise RuntimeError("GROQ_API_KEY no configurada para respaldo de audio.")

        url = "https://api.groq.com/openai/v1/audio/transcriptions"
        headers = {"Authorization": f"Bearer {key}"}
        last_err: Exception | None = None
        for stt_model in GROQ_STT_MODELS:
            try:
                files = {"file": ("voice.ogg", audio_bytes, "audio/ogg")}
                data = {"model": stt_model, "language": "en"}
                resp = self.session.post(url, headers=headers, files=files, data=data, timeout=25)
                if resp.status_code == 200:
                    transcript = resp.json().get("text", "").strip()
                    if transcript:
                        return transcript
                last_err = _ProviderHTTPError("Groq-Whisper", stt_model, resp.status_code, resp.text)
            except Exception as exc:
                last_err = exc
        raise RuntimeError(f"Groq Whisper STT falló: {last_err}")

    def _check_with_languagetool(self, text: str) -> list[dict[str, Any]]:
        """Análisis determinista de ortografía, gramática y falsos amigos ES->EN vía LanguageTool."""
        clean = (text or "").strip()
        if not self.languagetool_api_url or len(clean.split()) < 2:
            return []
        try:
            resp = self.session.post(
                self.languagetool_api_url,
                data={
                    "text": clean[:4000],
                    "language": "en-US",
                    "motherTongue": "es",
                    "disabledRules": "WHITESPACE_RULE,EN_QUOTES",
                },
                timeout=4,
            )
            if resp.status_code != 200:
                return []
            findings: list[dict[str, Any]] = []
            for m in resp.json().get("matches", [])[:8]:
                offset = int(m.get("offset", 0))
                length = int(m.get("length", 0))
                span = clean[offset : offset + length] if length > 0 else ""
                repls = [r.get("value", "") for r in m.get("replacements", [])[:3] if r.get("value")]
                findings.append(
                    {
                        "category": m.get("rule", {}).get("category", {}).get("id", "GRAMMAR"),
                        "rule_id": m.get("rule", {}).get("id", ""),
                        "span": span,
                        "message": m.get("message", ""),
                        "suggestions": repls,
                    }
                )
            return findings[:6]
        except Exception as exc:
            logger.debug("LanguageTool check omitido (%s).", exc)
            return []

    def _fetch_google_news_rss(
        self,
        query: str,
        *,
        hl: str = "en-US",
        gl: str = "US",
        ceid: str = "US:en",
        limit: int = 4,
    ) -> list[str]:
        """Obtiene titulares recientes reales desde Google News RSS."""
        url = f"https://news.google.com/rss/search?q={quote_plus(query)}&hl={hl}&gl={gl}&ceid={ceid}"
        try:
            resp = self.session.get(url, timeout=5, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code != 200:
                return []
            root = ET.fromstring(resp.text)
            items: list[str] = []
            for item in root.findall("./channel/item")[:limit]:
                title = (item.findtext("title") or "").strip()
                pub = (item.findtext("pubDate") or "").strip()[:16]
                if title:
                    items.append(f"• [{pub}] {title}" if pub else f"• {title}")
            return items
        except Exception:
            return []

    def _fetch_realtime_topic_context(self, topic: str) -> str:
        """
        Consulta fuentes vivas gratuitas (Google News RSS, Hacker News Algolia, GitHub Search API)
        para anclar la lectura en noticias, resultados deportivos o lanzamientos reales recientes.
        """
        lower = (topic or "").lower()
        stripped = re.sub(r"\([^)]*\)", "", topic or "")
        for noise in ("useful", "real", "modern", "cutting-edge", "high-performance", "power-user"):
            stripped = re.sub(rf"\b{re.escape(noise)}\b", "", stripped, flags=re.IGNORECASE)
        segments = [seg.strip(" ,&") for seg in re.split(r"[,&]", stripped) if seg.strip(" ,&")]
        clean_query = " ".join(segments[:2]).strip() or topic
        if "github" in lower:
            clean_query = "open source GitHub developer tool"
        elif "ai" in lower or "llm" in lower:
            clean_query = "Artificial Intelligence LLM"
        elif "hyprland" in lower or "arch linux" in lower:
            clean_query = "Hyprland OR Arch Linux OR Linux Kernel"
        elif "millonarios" in lower:
            clean_query = "Millonarios FC"
        elif "colombian" in lower:
            clean_query = "Colombia economía actualidad"

        bullets: list[str] = []

        if "github" in lower or "open-source" in lower or "open source" in lower:
            try:
                since_str = (datetime.now(timezone.utc) - timedelta(days=45)).strftime("%Y-%m-%d")
                gh = self.session.get(
                    "https://api.github.com/search/repositories",
                    params={
                        "q": f"stars:>2500 pushed:>{since_str}",
                        "sort": "updated",
                        "order": "desc",
                        "per_page": 8,
                    },
                    timeout=5,
                    headers={"Accept": "application/vnd.github+json", "User-Agent": "english-srs-bot"},
                )
                if gh.status_code == 200:
                    for repo in gh.json().get("items", []):
                        name = repo.get("full_name", "")
                        stars = repo.get("stargazers_count", 0)
                        desc = (repo.get("description") or "").strip()[:120]
                        lang = repo.get("language") or "Code"
                        if name and desc and desc.isascii():
                            bullets.append(f"• [GitHub {stars}★ | {lang}] {name}: {desc}")
                        if len(bullets) >= 4:
                            break
            except Exception:
                pass

        is_colombian = any(k in lower for k in ("millonarios", "colombia", "bogot", "betplay", "nacional"))
        if is_colombian:
            co_query = "Millonarios FC" if "millonarios" in lower else clean_query
            bullets.extend(
                self._fetch_google_news_rss(co_query, hl="es-419", gl="CO", ceid="CO:es-419", limit=4)
            )

        is_tech = any(k in lower for k in ("ai", "llm", "software", "cybersecurity", "linux", "hyprland", "arch", "cloud", "apple", "github"))
        if is_tech and len(bullets) < 5:
            try:
                hn = self.session.get(
                    "https://hn.algolia.com/api/v1/search_by_date",
                    params={"query": clean_query, "tags": "story", "hitsPerPage": 3},
                    timeout=5,
                )
                if hn.status_code == 200:
                    for hit in hn.json().get("hits", [])[:3]:
                        title = (hit.get("title") or "").strip()
                        dt = (hit.get("created_at") or "")[:10]
                        if title:
                            bullets.append(f"• [HN {dt}] {title}")
            except Exception:
                pass

        if len(bullets) < 4 and not is_colombian:
            bullets.extend(
                self._fetch_google_news_rss(clean_query, hl="en-US", gl="US", ceid="US:en", limit=5 - len(bullets))
            )

        return "\n".join(bullets[:6])

    def _call_gemini(
        self,
        prompt: str,
        audio_bytes: bytes | None = None,
        response_schema: dict[str, Any] | None = None,
        *,
        task_tier: str | None = None,
    ) -> str:
        """
        Orquestador unificado Cero-Caídas a 3 nubes con Circuit Breaker, Pool Multi-Key y Validación JSON:
        1. Google Gemini Pool (GEMINI_API_KEYS × enrutamiento inteligente Heavy vs Fast)
        2. Groq Cloud Pool (GROQ_API_KEYS × qwen/qwen3.8-27b, gpt-oss + Whisper STT gratuito)
        3. DeepSeek (deepseek-chat)

        Opera hasta 5 minutos (300s) rotando circularmente sin inanición de modelos,
        enfriando automáticamente cuotas agotadas (429/402) y validando esquemas JSON antes de retornar.
        """
        effective_tier = task_tier or (
            "heavy"
            if (
                audio_bytes is not None
                or response_schema in (READING_SCHEMA, MORNING_TERMS_SCHEMA, GRAMMAR_LESSON_SCHEMA)
            )
            else "fast"
        )
        gemini_model_order = self.heavy_models if effective_tier == "heavy" else self.fast_models
        base_timeout = 34 if effective_tier == "heavy" else 22

        start_time = time.monotonic()
        max_duration = 300.0  # 5 minutos totales de margen
        last_error: Exception | None = None
        cycle = 0
        cached_transcript: str | None = None

        parts: list[dict[str, Any]] = [{"text": prompt}]
        if audio_bytes is not None:
            b64_audio = base64.b64encode(audio_bytes).decode("ascii")
            parts.append({"inline_data": {"mime_type": "audio/ogg", "data": b64_audio}})

        force_short_retry = False
        while (time.monotonic() - start_time) < max_duration:
            cycle += 1
            ignore_short_cb = force_short_retry
            any_attempted_in_cycle = False

            # -----------------------------------------------------------------
            # 1. POOL DE GOOGLE GEMINI (Multi-Key × Modelos según complejidad, Round-Robin)
            # -----------------------------------------------------------------
            gemini_candidates: list[tuple[int, str, str]] = [
                (k_idx, g_key, g_model)
                for g_model in gemini_model_order
                for k_idx, g_key in enumerate(self.gemini_keys)
            ]
            if gemini_candidates and cycle > 1:
                with self._cb_lock:
                    self._rr_cursor = (self._rr_cursor + 1) % len(gemini_candidates)
                    offset = self._rr_cursor
                gemini_candidates = gemini_candidates[offset:] + gemini_candidates[:offset]

            for k_idx, g_key, model in gemini_candidates:
                if (time.monotonic() - start_time) >= max_duration:
                    break
                ep_id = f"gemini:k{k_idx + 1}:{model}"
                if self._is_cooled_down(ep_id, ignore_short=ignore_short_cb):
                    continue

                any_attempted_in_cycle = True
                gen_config: dict[str, Any] = {"maxOutputTokens": 8192}
                if "lite" not in model.lower() and "gemma" not in model.lower():
                    gen_config["thinkingConfig"] = {"thinkingBudget": 0}
                if response_schema is not None:
                    gen_config["responseMimeType"] = "application/json"
                    gen_config["responseSchema"] = response_schema

                payload = {
                    "system_instruction": {"parts": [{"text": self.system_instruction}]},
                    "contents": [{"parts": parts}],
                    "generationConfig": gen_config,
                }
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={g_key}"
                timeout_call = max(8, min(base_timeout, int(max_duration - (time.monotonic() - start_time))))
                try:
                    resp = self.session.post(url, json=payload, timeout=timeout_call)
                    if resp.status_code == 200:
                        candidates = resp.json().get("candidates", [])
                        if candidates:
                            finish_reason = candidates[0].get("finishReason", "")
                            content_parts = candidates[0].get("content", {}).get("parts", [])
                            texts = [p.get("text", "") for p in content_parts if "text" in p and not p.get("thought")]
                            if not texts:
                                texts = [p.get("text", "") for p in content_parts if "text" in p]
                            joined = "\n".join(texts).strip()
                            if finish_reason == "MAX_TOKENS":
                                last_error = RuntimeError(f"Truncado por MAX_TOKENS en {ep_id}")
                                self._trip_circuit(ep_id, 25.0, "MAX_TOKENS")
                                continue
                            out_val = self._validate_and_normalize_output(joined, response_schema)
                            self._record_success(ep_id)
                            return out_val
                        raise ValueError(f"Respuesta sin candidates en {ep_id}")

                    cd_sec = self._classify_cooldown_seconds(resp.status_code, resp.text)
                    self._trip_circuit(ep_id, cd_sec, f"HTTP {resp.status_code}: {resp.text[:100]}")
                    last_error = _ProviderHTTPError(f"Gemini[k{k_idx + 1}]", model, resp.status_code, resp.text)
                except ValueError as val_exc:
                    logger.warning("Validación JSON falló en %s (%s). Probando siguiente modelo...", ep_id, val_exc)
                    self._trip_circuit(ep_id, 20.0, str(val_exc))
                    last_error = val_exc
                except Exception as exc:
                    logger.warning("Fallo en %s (%s). Conmutando de inmediato...", ep_id, exc)
                    self._trip_circuit(ep_id, 22.0, str(exc))
                    last_error = exc

            # -----------------------------------------------------------------
            # Puente STT para Notas de Voz cuando Gemini nativo no estuvo disponible
            # (Usa Groq Whisper gratuito con soporte multi-clave)
            # -----------------------------------------------------------------
            fallback_prompt = prompt
            if audio_bytes is not None:
                if not cached_transcript:
                    if self.groq_keys and not self._is_cooled_down("groq:stt", ignore_short=ignore_short_cb):
                        for k_idx, gq_k in enumerate(self.groq_keys):
                            stt_ep = f"groq:stt:k{k_idx + 1}"
                            if self._is_cooled_down(stt_ep, ignore_short=ignore_short_cb):
                                continue
                            any_attempted_in_cycle = True
                            try:
                                cached_transcript = self._transcribe_audio_groq(audio_bytes, api_key=gq_k)
                                if cached_transcript:
                                    self._record_success(stt_ep)
                                    break
                            except Exception as groq_stt_err:
                                logger.warning("Groq Whisper STT (k%d) falló: %s", k_idx + 1, groq_stt_err)
                                self._trip_circuit(stt_ep, 25.0, str(groq_stt_err))
                        if not cached_transcript:
                            self._trip_circuit("groq:stt", 25.0, "Todos los endpoints de Groq STT fallaron")

                if cached_transcript:
                    fallback_prompt = (
                        f"{prompt}\n\n"
                        f"VOICE AUDIO TRANSCRIPT (transcribed via Whisper STT):\n{cached_transcript}\n"
                        "Use this transcript in `transcription` and evaluate vocabulary/grammar normally."
                    )

            can_use_text_providers = (audio_bytes is None) or bool(cached_transcript)

            # -----------------------------------------------------------------
            # 2. GROQ CLOUD (Segunda nube gratuita de alta velocidad ~500 tok/s)
            # -----------------------------------------------------------------
            if self.groq_keys and can_use_text_providers and (time.monotonic() - start_time) < max_duration:
                for gq_model in GROQ_TEXT_MODELS:
                    for k_idx, gq_key in enumerate(self.groq_keys):
                        if (time.monotonic() - start_time) >= max_duration:
                            break
                        ep_id = f"groq:k{k_idx + 1}:{gq_model}"
                        if self._is_cooled_down(ep_id, ignore_short=ignore_short_cb):
                            continue
                        any_attempted_in_cycle = True
                        timeout_gq = max(8, min(28, int(max_duration - (time.monotonic() - start_time))))
                        try:
                            res = self._call_groq(
                                fallback_prompt,
                                response_schema=response_schema,
                                model=gq_model,
                                timeout=timeout_gq,
                                api_key=gq_key,
                            )
                            out_val = self._validate_and_normalize_output(res, response_schema)
                            self._record_success(ep_id)
                            return out_val
                        except _ProviderHTTPError as gq_http:
                            self._trip_circuit(
                                ep_id,
                                self._classify_cooldown_seconds(gq_http.status_code, gq_http.body),
                                str(gq_http),
                            )
                            last_error = gq_http
                        except Exception as gq_exc:
                            logger.warning("Groq [%s] falló (%s).", ep_id, gq_exc)
                            cd_sec = 43200.0 if any(k in str(gq_exc).lower() for k in ("invalid", "whitespace", "header")) else 20.0
                            self._trip_circuit(ep_id, cd_sec, str(gq_exc))
                            last_error = gq_exc

            # -----------------------------------------------------------------
            # 3. DEEPSEEK (deepseek-chat — se omite en 0ms si está sin saldo)
            # -----------------------------------------------------------------
            if self.deepseek_api_key and can_use_text_providers and (time.monotonic() - start_time) < max_duration:
                ep_id = "deepseek:deepseek-chat"
                if not self._is_cooled_down(ep_id, ignore_short=ignore_short_cb):
                    any_attempted_in_cycle = True
                    timeout_ds = max(8, min(32, int(max_duration - (time.monotonic() - start_time))))
                    try:
                        res = self._call_deepseek_fallback(
                            fallback_prompt,
                            response_schema=response_schema,
                            timeout=timeout_ds,
                        )
                        out_val = self._validate_and_normalize_output(res, response_schema)
                        self._record_success(ep_id)
                        return out_val
                    except _ProviderHTTPError as ds_http:
                        self._trip_circuit(
                            ep_id,
                            self._classify_cooldown_seconds(ds_http.status_code, ds_http.body),
                            str(ds_http),
                        )
                        last_error = ds_http
                    except Exception as ds_exc:
                        exc_msg = str(ds_exc).lower()
                        cd_sec = 86400.0 if any(k in exc_msg for k in ("invalidheader", "whitespace", "header", "reserved character")) else 22.0
                        self._trip_circuit(ep_id, cd_sec, str(ds_exc))
                        last_error = ds_exc

            elapsed = time.monotonic() - start_time
            force_short_retry = not any_attempted_in_cycle
            if elapsed < max_duration:
                sleep_s = min(4.0 if any_attempted_in_cycle else 8.0, max_duration - elapsed)
                logger.info(
                    "Ronda %d completada sin respuesta válida. Reintentando en %.1fs (restante: %.1fs)...",
                    cycle,
                    sleep_s,
                    max_duration - elapsed,
                )
                time.sleep(sleep_s)

        raise RuntimeError(
            f"Se agotaron los 5 minutos intentando en el pool multi-nube (Gemini Pool, Groq, DeepSeek). Último error: {last_error}"
        )

    @staticmethod
    def _extract_json(text: str) -> dict[str, Any]:
        cleaned = text.strip()
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
            if fence_match:
                cleaned = fence_match.group(1)
            else:
                brace_match = re.search(r"(\{.*\})", cleaned, re.DOTALL)
                if brace_match:
                    cleaned = brace_match.group(1)
            return json.loads(cleaned)

    @staticmethod
    def _format_chip_list(raw_text: str) -> str:
        """Convierte listas separadas por coma o viñeta en chips `<code>item</code> • ...`."""
        cleaned = re.sub(r"</?(?:code|b|u|i)[^>]*>", "", raw_text or "")
        parts = [p.strip() for p in re.split(r"[,•|]+", cleaned) if p.strip()]
        if not parts:
            return f"<code>{cleaned.strip()}</code>" if cleaned.strip() else "<code>—</code>"
        return " • ".join(f"<code>{p}</code>" for p in parts[:4])

    @staticmethod
    def _clean_sentence_html(sentence: str) -> str:
        """Limpia comillas exteriores sobrantes manteniendo etiquetas <b>/<u>."""
        s = (sentence or "").strip()
        if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
            s = s[1:-1].strip()
        return s

    @staticmethod
    def _format_regional_usage_line(raw_note: Any) -> str:
        """
        Devuelve SIEMPRE una línea clara de alcance geográfico:
        - Si es inglés generalizado internacional -> 🌐 GLOBAL ENGLISH (🇺🇸 🇬🇧 🇨🇦 🇦🇺)
        - Si tiene sesgo o uso propio de país(es) -> banderitas de país (🇺🇸/🇬🇧/🇦🇺/🇨🇦...) + REGIONAL USAGE
        """
        default_global = "🌐 <b>GLOBAL ENGLISH:</b> Widely used &amp; understood worldwide (🇺🇸 🇬🇧 🇨🇦 🇦🇺)."
        note = str(raw_note or "").strip()
        if not note:
            return default_global

        lowered = re.sub(r"[^\w\s]", " ", note.lower()).strip()
        if lowered in {
            "none",
            "n a",
            "na",
            "null",
            "general",
            "global",
            "global english",
            "general english",
            "generalized english",
            "international",
            "international english",
            "universal",
            "worldwide",
            "standard",
            "standard english",
            "not regional",
            "no regional bias",
            "no regional note",
        }:
            return default_global

        if note.startswith(("🌐", "🌍", "🌎", "🌏")):
            rest = note.lstrip("🌐🌍🌎🌏 ").lstrip(" :-–—")
            if not rest or any(
                k in rest.lower()
                for k in ("worldwide", "generalized", "international", "global english", "all english-speaking")
            ):
                return f"🌐 <b>GLOBAL ENGLISH:</b> {rest}" if rest else default_global
            return f"🌍 <b>REGIONAL USAGE:</b> {rest}"

        flag_match = re.match(r"^((?:[\U0001F1E6-\U0001F1FF]{2}\s*)+)(.*)$", note)
        if flag_match:
            flags = re.sub(r"\s+", "", flag_match.group(1))
            rest = flag_match.group(2).lstrip(" :-–—")
            if rest:
                return f"{flags} <b>REGIONAL USAGE:</b> {rest}"
            return f"{flags} <b>REGIONAL USAGE:</b> Regional preference."

        # Si el modelo describió países en texto sin poner las banderas al inicio, las inferimos automáticamente
        low = note.lower()
        inferred_flags: list[str] = []
        if re.search(r"\b(us|u\.s\.|american|united states|north american)\b", low):
            inferred_flags.append("🇺🇸")
        if re.search(r"\b(uk|u\.k\.|british|britain|england|scotland)\b", low):
            inferred_flags.append("🇬🇧")
        if re.search(r"\b(aus|australian|australia|aussie)\b", low):
            inferred_flags.append("🇦🇺")
        if re.search(r"\b(canadian|canada)\b", low):
            inferred_flags.append("🇨🇦")
        if re.search(r"\b(irish|ireland)\b", low):
            inferred_flags.append("🇮🇪")
        if re.search(r"\b(new zealand|kiwi)\b", low):
            inferred_flags.append("🇳🇿")

        if any(k in low for k in ("worldwide", "understood globally", "generalized english", "international english", "all major english")) and not inferred_flags:
            return f"🌐 <b>GLOBAL ENGLISH:</b> {note}"
        if inferred_flags:
            return f"{''.join(inferred_flags)} <b>REGIONAL USAGE:</b> {note}"
        return f"🌐 <b>GLOBAL ENGLISH:</b> {note}"

    @staticmethod
    def _format_social_register_line(raw_note: Any) -> str:
        """Devuelve el semáforo triple de registro social y prudencia (🟢🟢🟢/🟡🟡🟡/🔴🔴🔴) solo si el término no es neutro."""
        note = str(raw_note or "").strip()
        if not note:
            return ""
        lowered = re.sub(r"[^\w\s]", " ", note.lower()).strip()
        if lowered in {
            "none",
            "n a",
            "na",
            "null",
            "neutral",
            "standard",
            "standard neutral",
            "neutral register",
            "general",
            "all contexts",
            "everyday neutral",
            "no warning",
            "not applicable",
        }:
            return ""
        light_match = re.match(r"^(🟢+|🟡+|🔴+)\s*(.*)$", note)
        if light_match:
            base_emoji = light_match.group(1)[0]
            light = base_emoji * 3
            rest = light_match.group(2).lstrip(" :-–—")
            if rest:
                return f"{light} <b>SOCIAL REGISTER &amp; PRUDENCE:</b> {rest}"
        low = note.lower()
        if any(k in low for k in ("offensive", "insult", "taboo", "explicit", "profanity", "vulgar", "extreme caution", "rude", "confrontational")):
            light = "🔴🔴🔴"
        elif any(k in low for k in ("raw", "venting", "friends only", "not at work", "avoid at work", "strong informal", "cursing", "swear", "mildly vulgar", "heated", "anger", "frustration")):
            light = "🟡🟡🟡"
        else:
            light = "🟢🟢🟢"
        return f"{light} <b>SOCIAL REGISTER &amp; PRUDENCE:</b> {note}"

    @classmethod
    def _build_morning_message(
        cls,
        data: dict[str, Any],
        mode: str = "standard",
        next_review_label: str = "",
    ) -> str:
        """Construye determinísticamente el HTML limpio con saltos de línea claros, banderas/alcance y fecha exacta de repaso."""
        terms = data.get("terms", [])
        blocks: list[str] = []

        for idx, item in enumerate(terms, start=1):
            term_raw = str(item.get("term", "")).strip()
            term_upper = term_raw.upper()
            term_type = str(item.get("type", "expression")).strip()
            ipa = str(item.get("pronunciation", "")).strip().strip("/")
            stress = str(item.get("syllable_guide", "")).strip().strip("()")
            meaning = str(item.get("meaning", "")).strip()
            definition = str(item.get("definition", "")).strip()
            primary_ctx = str(item.get("primary_context") or item.get("context") or "").strip()
            other_ctx = str(item.get("other_context") or "").strip()
            regional_line = cls._format_regional_usage_line(item.get("regional_usage"))
            social_line = cls._format_social_register_line(item.get("social_register"))
            synonyms_html = cls._format_chip_list(str(item.get("synonyms", "")))
            usage = str(item.get("usage", "")).strip()
            collocations_html = cls._format_chip_list(str(item.get("collocations", "")))

            ex1_form = str(item.get("example_1_form") or "Example 1").strip()
            ex1_sent = cls._clean_sentence_html(
                str(item.get("example_1_sentence") or item.get("example_present") or "")
            )
            ex2_form = str(item.get("example_2_form") or "Example 2").strip()
            ex2_sent = cls._clean_sentence_html(
                str(item.get("example_2_sentence") or item.get("example_past") or "")
            )
            ex3_form = str(item.get("example_3_form") or "Example 3").strip()
            ex3_sent = cls._clean_sentence_html(
                str(item.get("example_3_sentence") or item.get("example_future") or "")
            )

            if idx == 1:
                t_count = len(terms)
                t_unit = "TERM" if t_count == 1 else "TERMS"
                t_mins = max(5, t_count * 5)
                header_prefix = (
                    f"🔥 <b>STREET &amp; REAL-LIFE ENGLISH</b>  •  <code>[{t_count} {t_unit} • {t_mins}-MIN]</code>\n<code>───────────────</code>\n\n"
                    if mode == "street"
                    else f"📘 <b>DAILY VOCABULARY</b>  •  <code>[{t_count} {t_unit} • {t_mins}-MIN]</code>\n<code>───────────────</code>\n\n"
                )
            else:
                header_prefix = ""
            stress_part = f"  <i>({stress})</i>" if stress else ""
            card_parts = [
                f"{header_prefix}<b>{idx}. <u>{term_upper}</u></b>  •  <code>[{term_type.upper()}]</code>",
                f"🔊 <b>PRONUNCIATION:</b> <code>/{ipa}/</code>{stress_part}",
                f"🇪🇸 <b>SPANISH MEANING:</b> <tg-spoiler><b>{meaning}</b></tg-spoiler>",
            ]
            if definition:
                card_parts.append(f"📖 <b>DEFINITION:</b> {definition}")
            if primary_ctx:
                card_parts.append(f"🎯 <b>PRIMARY CONTEXT:</b> {primary_ctx}")
            if other_ctx:
                card_parts.append(f"🔄 <b>OTHER CONTEXT:</b> {other_ctx}")
            if regional_line:
                card_parts.append(regional_line)
            if social_line:
                card_parts.append(social_line)
            if next_review_label:
                card_parts.append(f"📅 <b>NEXT REVIEW:</b> <code>{html.escape(next_review_label)}</code>")
            card_parts.extend(
                [
                    f"🔗 <b>SYNONYMS:</b> {synonyms_html}",
                    f"⚙️ <b>USAGE:</b> {usage}",
                    f"🧩 <b>COLLOCATIONS:</b> {collocations_html}",
                    "💬 <b>EXAMPLES (3 VARIED FORMS):</b>",
                    f'<blockquote><b>{ex1_form}:</b> "{ex1_sent}"</blockquote>',
                    f'<blockquote><b>{ex2_form}:</b> "{ex2_sent}"</blockquote>',
                    f'<blockquote><b>{ex3_form}:</b> "{ex3_sent}"</blockquote>',
                ]
            )
            blocks.append("\n\n".join(card_parts))

        first_term_upper = str(terms[0].get("term", "")).strip().upper() if terms else "TERM 1"
        step1_topic = str(data.get("step1_topic_context") or "").strip()
        step1_prompt = str(data.get("step1_challenge_prompt") or "").strip()
        if not step1_prompt:
            step1_prompt = f"Write or record 1–2 natural sentences using <b><u>{first_term_upper}</u></b> around this topic (or any everyday life moment)."

        step1_dots = cls._step_dots(1, 7)
        practice_parts = [
            f"🎯 <b>PRACTICE — STEP 1 OF 7</b>  <code>[{step1_dots}]</code>\n<code>───────────────</code>",
            f"📌 <b>TARGET TERM:</b> <b><u>{first_term_upper}</u></b>  •  <code>ROUND 1/2</code>",
        ]
        if step1_topic:
            practice_parts.append(f"🌍 <b>CONTEXT &amp; SCENARIO:</b> {step1_topic}")
        practice_parts.append(f"✍️ <b>CHALLENGE:</b> <i>{step1_prompt}</i>")
        if mode == "street":
            practice_parts.append(
                "🎭 <b>TONE FLIP BONUS:</b> <i>If recording voice, lean into the real emotion (playful, sarcastic, or venting — not flat textbook voice!).</i>"
            )
        blocks.append("\n\n".join(practice_parts))
        return "\n<!-- SPLIT -->\n".join(blocks)

    # -------------------------------------------------------------------------
    # 1. Lunes a Viernes 09:20 AM - Nuevos Términos (3 palabras, 15 min, 7 pasos)
    _IRREGULAR_VERB_STEMS: dict[str, str] = {
        "ran": "run", "running": "run", "drawn": "draw", "drew": "draw", "bitten": "bite", "bit": "bite",
        "caught": "catch", "bought": "buy", "gone": "go", "went": "go", "taken": "take", "took": "take",
        "broken": "break", "broke": "break", "given": "give", "gave": "give", "made": "make", "said": "say",
        "told": "tell", "felt": "feel", "kept": "keep", "left": "leave", "lost": "lose", "paid": "pay",
        "got": "get", "gotten": "get", "getting": "get", "blown": "blow", "blew": "blow", "thrown": "throw",
        "threw": "throw", "fallen": "fall", "fell": "fall", "driven": "drive", "drove": "drive",
        "spoken": "speak", "spoke": "speak", "seen": "see", "saw": "see", "came": "come", "found": "find",
        "heard": "hear", "held": "hold", "stood": "stand", "brought": "bring", "thought": "think",
        "worn": "wear", "wore": "wear", "torn": "tear", "tore": "tear", "won": "win", "hung": "hang",
        "stuck": "stick", "struck": "strike", "burnt": "burn", "learnt": "learn", "spent": "spend",
        "sent": "send", "built": "build", "bent": "bend", "dug": "dig", "led": "lead", "fed": "feed",
        "met": "meet", "shot": "shoot", "slept": "sleep", "swept": "sweep", "woken": "wake", "woke": "wake",
        "written": "write", "wrote": "write", "ridden": "ride", "rode": "ride", "risen": "rise",
        "rose": "rise", "shaken": "shake", "shook": "shake", "sunk": "sink", "sank": "sink",
        "swung": "swing", "flew": "fly", "flown": "fly", "knew": "know", "known": "know", "grew": "grow",
        "grown": "grow", "chose": "choose", "chosen": "choose", "stole": "steal", "stolen": "steal",
        "hid": "hide", "hidden": "hide", "forgave": "forgive", "forgiven": "forgive", "forgot": "forget",
        "forgotten": "forget", "dropp": "drop", "dropped": "drop", "dropping": "drop", "stopped": "stop",
        "stopping": "stop", "cutting": "cut", "hitting": "hit", "putting": "put", "setting": "set",
        "letting": "let", "sitting": "sit", "sat": "sit",
    }
    _TERM_PLACEHOLDERS: set[str] = {
        "someone", "somebody", "something", "oneself", "yourself", "myself", "himself", "herself",
        "themselves", "ourselves", "one", "ones", "sb", "sth", "your", "my", "his", "her", "their", "our",
    }
    _TRAILING_OPTIONAL_PREPS: set[str] = {
        "at", "on", "in", "to", "of", "for", "with", "from", "about", "into", "over", "by", "onto", "upon", "around",
    }

    @classmethod
    def _light_stem_token(cls, token: str) -> str:
        t = re.sub(r"[^a-z0-9]", "", token.lower())
        if not t:
            return ""
        if t in cls._IRREGULAR_VERB_STEMS:
            return cls._IRREGULAR_VERB_STEMS[t]
        if len(t) > 5 and t.endswith("ing"):
            base = t[:-3]
            if len(base) >= 3 and base[-1] == base[-2] and base[-1] not in "lsz":
                base = base[:-1]
            return base
        if len(t) > 4 and t.endswith("ied"):
            return t[:-3] + "y"
        if len(t) > 4 and t.endswith("ed"):
            base = t[:-2]
            if len(base) >= 3 and base[-1] == base[-2] and base[-1] not in "lsz":
                base = base[:-1]
            return base
        if len(t) > 4 and t.endswith("ies"):
            return t[:-3] + "y"
        if len(t) > 4 and t.endswith(("ches", "shes", "xes", "zes", "ses")):
            return t[:-2]
        if len(t) > 3 and t.endswith("s") and not t.endswith(("ss", "us", "is")):
            t = t[:-1]
        if len(t) > 3 and t.endswith("e") and not t.endswith(("ee", "ye", "oe")):
            return t[:-1]
        return t

    @classmethod
    def _canonical_term_tokens(cls, term: str) -> tuple[str, ...]:
        raw = str(term or "").lower().replace("’", "'").replace("'", " ")
        raw = re.sub(r"[^a-z0-9\s]", " ", raw)
        raw_tokens = [tok for tok in raw.split() if tok and tok not in cls._TERM_PLACEHOLDERS]
        # Quitar preposición final opcional solo si quedan >= 2 palabras (evita confundir 'put off' con 'put on')
        while len(raw_tokens) >= 3 and raw_tokens[-1] in cls._TRAILING_OPTIONAL_PREPS:
            raw_tokens.pop()
        return tuple(cls._light_stem_token(tok) for tok in raw_tokens if cls._light_stem_token(tok))

    @classmethod
    def _is_term_duplicate_variant(cls, candidate: str, existing: str) -> bool:
        c_raw = " ".join(str(candidate or "").lower().split())
        e_raw = " ".join(str(existing or "").lower().split())
        if not c_raw or not e_raw:
            return False
        if c_raw == e_raw:
            return True
        ct = cls._canonical_term_tokens(c_raw)
        et = cls._canonical_term_tokens(e_raw)
        if not ct or not et:
            return False
        if ct == et:
            return True
        # Para expresiones largas (>= 3 tokens), detectar si una es prefijo/extensión de la otra (ej. 'draw the line' vs 'draw the line at')
        if len(ct) >= 3 and len(et) >= 3:
            shorter, longer = (ct, et) if len(ct) <= len(et) else (et, ct)
            if longer[: len(shorter)] == shorter:
                return True
        return False

    @classmethod
    def _find_duplicate_term(cls, candidate: str, existing_terms: list[str]) -> str | None:
        for ex in existing_terms:
            if cls._is_term_duplicate_variant(candidate, ex):
                return ex
        return None

    @classmethod
    def _strip_known_examples_from_category(cls, cat_desc: str, existing_terms: list[str]) -> str:
        """Elimina dinámicamente de '(e.g., ...)' cualquier ejemplo que el usuario ya conozca para que la IA no lo copie."""
        if not cat_desc or not existing_terms:
            return cat_desc

        def _repl(match: re.Match) -> str:
            inner = match.group(1)
            quoted = re.findall(r"'([^']+)'", inner)
            if not quoted:
                return match.group(0)
            fresh = [q for q in quoted if not cls._find_duplicate_term(q, existing_terms)]
            if not fresh:
                return "(pick any fresh authentic expression fitting this category)"
            return "(e.g., " + ", ".join(f"'{q}'" for q in fresh) + ")"

        return re.sub(r"\(e\.g\.,\s*([^)]+)\)", _repl, cat_desc)

    # -------------------------------------------------------------------------
    def generate_morning_new_terms(
        self,
        existing_terms: list[str],
        queued_custom_terms: list[str] | None = None,
        grammar_bank: list[dict[str, str]] | None = None,
        mode: str = "standard",
        *,
        recent_grammars: list[str] | None = None,
        next_review_label: str = "",
        connector_subtype: str | None = None,
        include_connector_slot: bool | None = None,
        assigned_category_indices: list[int] | None = None,
        target_count: int = 3,
    ) -> dict[str, Any]:
        """
        Genera `target_count` (1–3) términos nuevos mezclando aleatoriamente las categorías existentes junto con la cola del usuario (/add).
        Opción A para Conectores/Marcadores: en ~40% de las sesiones estándar (y máximo 1 slot por sesión),
        asigna 1 espacio rotativo entre Sentence Starter -> Linking/Transition Word -> Discourse Marker (B2-C1),
        dejando los demás slots para vocabulario sustantivo.
        Si `mode="street"`, dedica los espacios exclusivamente a expresiones reales de /street con semáforo de prudencia.
        """
        clean_mode = "street" if str(mode or "").strip().lower() in ("street", "raw") else "standard"
        goal_n = max(1, min(3, int(target_count or 3)))
        all_existing = sorted({str(t).strip() for t in (existing_terms or []) if str(t).strip()}, key=str.lower)
        excluded_str = ", ".join(all_existing) if all_existing else "None yet"
        custom_list = (
            []
            if clean_mode == "street"
            else [w.strip() for w in (queued_custom_terms or []) if w.strip()][:goal_n]
        )

        ai_needed = max(0, goal_n - len(custom_list))
        used_connector_slot = False
        picked_categories: list[str] = []
        used_category_indices: list[int] = []

        def _sample_fresh_categories(pool: list[str], k: int, recent_attr: str) -> tuple[list[str], list[int]]:
            if k <= 0 or not pool:
                return [], []
            if assigned_category_indices is not None:
                valid_assigned = [
                    int(i) for i in assigned_category_indices if isinstance(i, int) and 0 <= i < len(pool)
                ]
                chosen_idx: list[int] = []
                for idx in valid_assigned:
                    if idx not in chosen_idx:
                        chosen_idx.append(idx)
                    if len(chosen_idx) == min(k, len(pool)):
                        break
                if len(chosen_idx) < min(k, len(pool)):
                    rest_idx = [i for i in range(len(pool)) if i not in chosen_idx]
                    random.shuffle(rest_idx)
                    chosen_idx.extend(rest_idx[: min(k, len(pool)) - len(chosen_idx)])
                return [pool[i] for i in chosen_idx], chosen_idx

            recent = list(getattr(self, recent_attr, []))
            recent_labels = {r.split(" — ", 1)[0].strip().lower() for r in recent[-6:] if r}
            fresh_idx = [
                i for i, c in enumerate(pool) if c.split(" — ", 1)[0].strip().lower() not in recent_labels
            ]
            if len(fresh_idx) < k:
                rest_idx = [i for i in range(len(pool)) if i not in fresh_idx]
                random.shuffle(rest_idx)
                random.shuffle(fresh_idx)
                chosen_idx = (fresh_idx + rest_idx)[: min(k, len(pool))]
            else:
                chosen_idx = random.sample(fresh_idx, k)
            chosen = [pool[i] for i in chosen_idx]
            if hasattr(self, recent_attr):
                labels = [c.split(" — ", 1)[0].strip() for c in chosen]
                setattr(self, recent_attr, (recent + labels)[-8:])
            return chosen, chosen_idx

        if clean_mode == "street":
            picked_categories, used_category_indices = _sample_fresh_categories(
                STREET_RAW_CATEGORIES,
                ai_needed,
                "_recent_street_categories",
            )
        else:
            want_connector = (
                bool(include_connector_slot)
                if include_connector_slot is not None
                else (ai_needed >= 1 and random.random() < 0.40)
            )
            if want_connector and ai_needed >= 1:
                subtype_name = (
                    connector_subtype
                    if connector_subtype in CONNECTOR_DISCOURSE_SUBTYPES
                    else random.choice(list(CONNECTOR_DISCOURSE_SUBTYPES.keys()))
                )
                picked_categories.append(CONNECTOR_DISCOURSE_SUBTYPES[subtype_name])
                used_connector_slot = True
            remaining_ai = max(0, ai_needed - len(picked_categories))
            # /new toma 100% aleatoriamente del mazo persistente de las 10 categorías C1 principales (/street tiene Mar/Jue/Sáb)
            if remaining_ai > 0:
                cats, cat_idxs = _sample_fresh_categories(
                    CORE_NEW_TERM_CATEGORIES, remaining_ai, "_recent_new_categories"
                )
                picked_categories.extend(cats)
                used_category_indices.extend(cat_idxs)

        slots: list[dict[str, str]] = (
            [{"source": "queue", "value": w} for w in custom_list]
            + [{"source": "category", "value": c} for c in picked_categories]
        )
        random.shuffle(slots)

        slot_lines: list[str] = []
        for s_idx, slot in enumerate(slots, start=1):
            if slot["source"] == "queue":
                slot_lines.append(
                    f'- TERM {s_idx} MUST BE from the user\'s personal study queue: "{slot["value"]}".'
                )
            else:
                cleaned_cat = self._strip_known_examples_from_category(slot["value"], all_existing)
                slot_lines.append(
                    f"- TERM {s_idx} MUST BE a fresh, genuinely useful, HIGH-FREQUENCY modern **GENERALIZED INTERNATIONAL ENGLISH** item from this category: **{cleaned_cat}** (NEVER pick obscure archaic, medieval, or hyper-niche literary words; treat `(e.g., ...)` ONLY as vibe inspiration — prefer a fresh expression not listed there!)."
                )
        selection_instruction = (
            f"Generate EXACTLY {goal_n} term(s) following these randomized slot assignments "
            "(prioritizing high-frequency, widely used modern international English across all AI-selected slots; "
            "if a slot comes from the user's personal study queue, teach it faithfully in its authentic real-world context).\n"
            f"COMPLETE EXCLUSION LIST — DO NOT REPEAT ANY OF THESE {len(all_existing)} TERMS, NOR ANY CONJUGATION, TENSE, PLURAL, OR PREPOSITION VARIANT "
            f"(e.g., if 'dodge a bullet' is listed, do NOT output 'dodged a bullet'; if 'draw the line at' is listed, do NOT output 'draw the line'):\n"
            f"[{excluded_str}]\n"
            "STRICT CATEGORY FIDELITY RULE: Honor EVERY assigned category faithfully — DO NOT water down, censor, or replace "
            "'Frustration, Anger & Setting Hard Boundaries' (🟡🟡🟡), 'Spicy Dating, Intimacy & Adult Flirting' (🟡🟡🟡/🔴🔴🔴), "
            "or 'Raw Profanity, Harsh Insults & Taboo Street Slang' (🔴🔴🔴) "
            "with a mild or polite phrase when that slot is assigned (educational adult comprehension; no hateful slurs against protected groups or non-consensual content). "
            "Conversely, NEVER pick anger/frustration/irritation idioms for slots that do NOT explicitly assign that category!\n"
            + "\n".join(slot_lines)
        )

        if clean_mode == "street":
            raw_pool = list(RAW_EMOTIONAL_CONTEXTS)
            random.shuffle(raw_pool)
            contexts = raw_pool[:3]
            step1_life_topic = random.choice(RAW_EMOTIONAL_CONTEXTS)
        else:
            contexts = self._pick_practice_context(3)
            step1_life_topic = self._pick_practice_context(1)[0]
        tenses_t1 = self._pick_random_tense_forms(3)
        tenses_t2 = self._pick_random_tense_forms(3)
        tenses_t3 = self._pick_random_tense_forms(3)
        step1_archetype = self._pick_challenge_archetype()
        self._last_picked_grammar = ""
        prompt = f"""
{selection_instruction}

OPTIONAL INSPIRATION SPARKS (ONLY use these for versatile general-purpose terms — IGNORE them whenever a term has its own specific domain like cinema/fantasy/combat, law/crime, sports, medicine, finance, dating, etc.!):
- For examples if versatile: {json.dumps(contexts, ensure_ascii=False)}
- For Step 1 ONLY if TERM 1 is versatile across general life: {step1_life_topic}

CRITICAL TERM-FIRST CONTEXT MATCHING RULE:
- FIRST analyze what each term ACTUALLY means and where native speakers REALLY use it (`primary_context` and `other_context`).
- Every example sentence MUST live inside a domain where a native speaker would genuinely say that term! (e.g., if a term is 'unsheathed', use cinema/fantasy swords, historical drama, or figurative claws/sharp tension — NEVER absurdly force it into 'getting around', 'commuting', or 'relaxing on weekends'!).
- For Step 1 (`step1_topic_context` & `step1_challenge_prompt`), match TERM 1's REAL `primary_context` 100%! If TERM 1 has multiple contexts, explicitly state which context Step 1 is targeting (its Primary Context).

RANDOMLY ASSIGNED TENSES/FORMS FOR EACH TERM'S 3 EXAMPLE BOXES (so the user reads each term conjugated/used in 3 different ways, including -ing/gerund, past, future, modal, etc. where natural):
- TERM 1 examples must use: {json.dumps(tenses_t1)}
- TERM 2 examples must use: {json.dumps(tenses_t2)}
- TERM 3 examples must use: {json.dumps(tenses_t3)}

DYNAMIC CHALLENGE FORMAT FOR STEP 1 (TERM 1):
{step1_archetype}

Fill the structured JSON accurately for all {goal_n} term(s):
- `terms`: array of EXACTLY {goal_n} object(s). For each object:
  * `term`: the English full idiom, spoken chunk, phrasal verb, collocation, sentence starter, linking/transition word, discourse marker, slang, emotional/dating/banter expression, or C1 word.
  * `type`: exact category label (e.g., `full idiom`, `spoken chunk`, `phrasal verb`, `collocation`, `sentence starter`, `linking word`, `discourse marker`, `everyday slang`, `dating slang`, `anger / venting`, `banter / insult`, `gut reaction`, `adjective`, `verb`, `noun`).
  * `pronunciation`: clean IPA transcription (without outer slashes, e.g., `pæs baɪ`).
  * `syllable_guide`: easy readable syllable stress guide in plain English letters (e.g., `PASS-by`, `SKROO-tuh-nize`).
  * `meaning`: **STRICTLY ONLY the concise Spanish meaning/translation** (e.g., `"mitigar, atenuar, reducir el impacto"` — NO English definition here!).
  * `definition`: concise 1–2 sentence general definition & key characteristics of the term in English.
  * `primary_context`: clearly state the EXACT main/primary context and register where natives naturally use this term (e.g., `"Cinema, fantasy, historical fiction & martial arts (drawing a sword or blade)"`, `"Casual venting to friends"`, `"Sports commentary & competitive rivalry"`, `"Everyday conversation & debate"`).
  * `other_context`: clearly state any genuine secondary context, figurative sense, or tone shift where this term is also used (e.g., `"Figurative / nature: animals unsheathing their claws, or revealing sharp criticism/hostility"`; if it truly has only ONE natural domain, say so honestly instead of inventing a fake everyday usage!).
  * `regional_usage`: **ALWAYS REQUIRED FIELD (IN ENGLISH — NEVER NULL OR EMPTY)!**
    - If the term is standard **generalized international English** understood across the English-speaking world (US, UK, Canada, Australia), write: `"🌐 Widely used & understood worldwide (🇺🇸 🇬🇧 🇨🇦 🇦🇺)."`
    - If the term is notably common in or specific to certain countries (🇺🇸 US, 🇬🇧 UK, 🇦🇺 Australia, 🇨🇦 Canada, 🇮🇪 Ireland, 🇳🇿 New Zealand), write 1 crisp English sentence STARTING with the relevant country flag emoji(s) stating clearly where it is common vs less common (e.g., `"🇺🇸 Very common in the US; understood in 🇬🇧 UK & 🇦🇺 Australia, though less frequently used there."` or `"🇬🇧🇦🇺 Common in the UK and Australia; rare in 🇺🇸 the US (where '…' is preferred)."`).
  * `social_register`: **CONDITIONAL PRUDENCE TRAFFIC LIGHT (IN ENGLISH — ALWAYS TRIPLE EMOJI)!**
    - If the term is neutral standard English safe in any setting (including work/formal talk), set `social_register` to `null` (or `""`).
    - ALWAYS tag casual slang, hype/excitement slang (e.g., 'stoked', 'crush it'), chill/street-smart slang (e.g., 'wing it', 'rip-off', 'play it cool'), dating/romance/intimacy talk, playful teasing/banter, raw venting/anger, colloquial swearing, or an insult/taboo expression with 1 crisp English sentence starting with the EXACT TRIPLE traffic-light emoji:
      - `🟢🟢🟢` Casual / Safe Slang — e.g., `"🟢🟢🟢 Casual slang — safe with friends, dates, and relaxed everyday talk (too informal for formal reports)."`
      - `🟡🟡🟡` Raw / Venting / Strong Informal — e.g., `"🟡🟡🟡 Raw emotional venting / mild swearing — very natural with close friends; avoid at work or with strangers."`
      - `🔴🔴🔴` Offensive / Direct Insult / Taboo — e.g., `"🔴🔴🔴 Direct insult / taboo — essential to recognize when natives use it; use with extreme caution (confrontational or offensive)."`
  * `synonyms`: 2–3 similar English synonyms/phrases separated by commas.
  * `usage`: clear 1–2 sentence explanation in English of how to use it naturally (grammar pattern, required prepositions, punctuation/position in sentence for starters/connectors, or whether it is followed by `-ing`/noun).
  * `collocations`: 2–3 natural collocations separated by commas.
  * `example_1_form`, `example_2_form`, `example_3_form`: the 3 tense/form labels assigned above for this term (e.g., `Past Narrative`, `Continuous / -ing`, `Future`).
  * `example_1_sentence`, `example_2_sentence`, `example_3_sentence`: 3 distinct, natural English sentences matching those 3 forms/tenses AND authentically matching THIS term's real `primary_context` / `other_context`! Wrap the target term inside `<b><u>...</u></b>` in UPPERCASE in each sentence. NO outer quotes.
- `step1_topic_context`: **SIMPLE & TERM-FIRST!** Keep it short and clear from TERM 1's authentic `primary_context` (ONLY use `{step1_life_topic}` lightly if TERM 1 is general-purpose). Format: `<b>[Short Clear Context for TERM 1] (Primary Context)</b>` — NO heavy worldbuilding!
- `step1_challenge_prompt`: a **SUPER SIMPLE, 1-LINE, EASY-TO-ANSWER** Step 1 challenge for TERM 1 following `{step1_archetype}` so the user can reply effortlessly in **1 natural sentence** in 10 seconds (NO complicated plot or dramatic scene to invent! Feel free to end with `(or write any simple sentence of your own!)` — if TERM 1 is a 🔴 taboo/insult, ask for 1 quick reaction or quote safely).
"""
        custom_lower_set = {w.lower() for w in custom_list}
        parsed: dict[str, Any] = {}
        rejected_notes: list[str] = []
        for attempt in range(3):
            attempt_prompt = prompt
            if rejected_notes:
                attempt_prompt += (
                    "\n\nCRITICAL RETRY — YOUR PREVIOUS OUTPUT CONTAINED DUPLICATES OR VARIANTS OF ALREADY-KNOWN TERMS! "
                    "REPLACE THOSE WITH 100% BRAND-NEW EXPRESSIONS:\n- "
                    + "\n- ".join(rejected_notes)
                )
            raw = self._call_gemini(attempt_prompt, response_schema=MORNING_TERMS_SCHEMA)
            parsed = self._extract_json(raw)
            terms_out = parsed.get("terms", []) if isinstance(parsed, dict) else []
            conflicts: list[str] = []
            seen_in_batch: list[str] = []
            for item in terms_out:
                if not isinstance(item, dict):
                    continue
                cand = str(item.get("term") or "").strip()
                if not cand:
                    continue
                if cand.lower() in custom_lower_set or any(
                    self._is_term_duplicate_variant(cand, cw) for cw in custom_list
                ):
                    seen_in_batch.append(cand)
                    continue
                dup = self._find_duplicate_term(cand, all_existing)
                if dup:
                    conflicts.append(f"REJECTED '{cand}' (already studied as '{dup}')")
                    continue
                batch_dup = self._find_duplicate_term(cand, seen_in_batch)
                if batch_dup:
                    conflicts.append(f"REJECTED '{cand}' (duplicates '{batch_dup}' in this same batch)")
                    continue
                seen_in_batch.append(cand)
            if not conflicts:
                break
            logger.warning("Intento %d/3 de generate_morning_new_terms tuvo duplicados/variantes: %s", attempt + 1, conflicts)
            rejected_notes.extend(conflicts)
        for item in parsed.get("terms", []) if isinstance(parsed, dict) else []:
            if isinstance(item, dict) and not item.get("context"):
                p_ctx = str(item.get("primary_context", "")).strip()
                o_ctx = str(item.get("other_context", "")).strip()
                item["context"] = f"Primary: {p_ctx} | Other: {o_ctx}" if (p_ctx and o_ctx) else (p_ctx or o_ctx)
        parsed["suggested_grammar"] = ""
        parsed["picked_archetype"] = getattr(self, "_last_picked_archetype", "")
        parsed["used_connector_slot"] = used_connector_slot
        parsed["used_category_indices"] = used_category_indices
        parsed["message"] = self._build_morning_message(
            parsed,
            mode=clean_mode,
            next_review_label=next_review_label,
        )
        return parsed

    # -------------------------------------------------------------------------
    # 2. Lunes a Viernes 12:05 PM - Check Intradía (4 pasos)
    # -------------------------------------------------------------------------
    def generate_intraday_check(
        self,
        morning_terms: list[dict[str, Any]],
        *,
        recent_grammars: list[str] | None = None,
    ) -> str:
        terms_info = json.dumps(morning_terms, ensure_ascii=False)
        ctx = self._pick_practice_context(1)[0]
        tenses_a = ", ".join(self._pick_random_tense_forms(3))
        tenses_b = ", ".join(self._pick_random_tense_forms(3))
        archetype = self._pick_challenge_archetype()
        grammar_sug = self._pick_grammar_suggestion(recent_grammars=recent_grammars)
        grammar_cue, grammar_starter = self._get_grammar_sync_info(grammar_sug)
        prompt = f"""
Create a clean, spacious "⚡ <b>MIDDAY RECALL — STEP 1 OF 4</b>" in Telegram HTML for these 2 terms:
{terms_info}

OPTIONAL TOPIC SPARK (ONLY if Term 1 is versatile across general life — IGNORE if Term 1 has its own specific domain like cinema/fantasy, sports, law, dating, venting, tech, etc.!): {ctx}
LOW-FRICTION CHALLENGE FORMAT FOR STEP 1: {archetype}
ASSIGNED OPTIONAL B2/C1 GRAMMAR SUGGESTION (USE THIS EXACT STRUCTURE): {grammar_sug}
GRAMMAR SYNC CUE (shape the 1-line challenge so it NATURALLY invites BOTH Term 1 AND this grammar effortlessly!): {grammar_cue} (optional starter: `{grammar_starter}`)

CRITICAL FORMATTING RULES:
- Put `<!-- SPLIT -->` between Term 1's card, Term 2's card, and the Step 1 practice block.
- ALWAYS leave a blank line (`\\n\\n`) between EVERY section/field and EVERY `<blockquote>` box so lines are NEVER glued together!
- SPOILER RULE: Wrap **ONLY** the concise Spanish meaning/translation inside `<tg-spoiler><b>...</b></tg-spoiler>` (extract ONLY the Spanish translation if `terms_info` contains English notes). NEVER put Definition, Primary Context, or Other Context inside `<tg-spoiler>`!
- Follow this EXACT card layout for EACH of the 2 terms (using `{tenses_a}` for Term 1 and `{tenses_b}` for Term 2):

<b><u>TERM IN CAPS</u></b>  <code>/[IPA]/</code>  <i>([syllable-STRESS])</i>

🇪🇸 <b>SPANISH MEANING:</b> <tg-spoiler><b>[ONLY the concise Spanish meaning]</b></tg-spoiler>

📖 <b>DEFINITION:</b> [Concise general definition &amp; characteristics in English — NOT hidden]

🎯 <b>PRIMARY CONTEXT:</b> [Specific primary context &amp; register — NOT hidden]

🔄 <b>OTHER CONTEXT:</b> [Secondary context, domain, or alternative nuance — NOT hidden]

[ALWAYS INCLUDE THIS GEOGRAPHIC SCOPE LINE — NEVER OMIT:
- If generalized international English: `🌐 <b>GLOBAL ENGLISH:</b> Widely used &amp; understood worldwide (🇺🇸 🇬🇧 🇨🇦 🇦🇺).`
- If notably regional in 🇺🇸 US, 🇬🇧 UK, 🇦🇺 Australia, 🇨🇦 Canada, etc.: `🇺🇸🇬🇧 <b>REGIONAL USAGE:</b> [1 crisp English sentence starting with country flag emoji(s) saying where it is common vs less common]`]

[ONLY IF this term carries casual slang, dating/intimacy, raw venting/anger, banter, or taboo/offensive register (OMIT completely for neutral terms!):
🟢🟢🟢/🟡🟡🟡/🔴🔴🔴 <b>SOCIAL REGISTER &amp; PRUDENCE:</b> [1 crisp English sentence starting with the TRIPLE traffic light: 🟢🟢🟢 safe casual slang | 🟡🟡🟡 raw/venting — friends only, not at work | 🔴🔴🔴 direct insult/taboo — understand 100%, use with extreme caution]]

[IF `next_review_pretty` is present for this term in `terms_info`, include: `📅 <b>NEXT REVIEW:</b> <code>[exact value of next_review_pretty]</code>`]

💬 <b>EXAMPLES (3 VARIED FORMS):</b>

<blockquote><b>[Form 1]:</b> "[Sentence 1 with <b><u>TERM</u></b>]"</blockquote>

<blockquote><b>[Form 2]:</b> "[Sentence 2 with <b><u>TERM</u></b>]"</blockquote>

<blockquote><b>[Form 3]:</b> "[Sentence 3 with <b><u>TERM</u></b>]"</blockquote>

- Then after `<!-- SPLIT -->`, create the <b>STEP 1 OF 4</b> block targeting ONLY the <b>first term</b> (<code>Round 1 of 2</code>) with this EXACT clean layout — adapt the scenario 100% to Term 1's authentic `primary_context` (NEVER force an unrelated mundane/weekend topic!):

🎯 <b>MIDDAY RECALL — STEP 1 OF 4</b>  <code>[● ○ ○ ○]</code>
<code>───────────────</code>

📌 <b>TARGET TERM:</b> <b><u>[TERM 1 IN CAPS]</u></b>  •  <code>ROUND 1/2</code>

🌍 <b>CONTEXT:</b> <b>[Short Clear Context matching Term 1's primary_context (Primary Context)]</b>

✍️ <b>CHALLENGE:</b> <i>[SUPER SIMPLE 1-line prompt following `{archetype}` that naturally invites BOTH <b><u>[TERM 1]</u></b> AND `{grammar_sug}` ({grammar_cue}) — answerable in 1 easy sentence without inventing a complicated scenario! Mention they can also write any simple sentence of their own.]</i>

🧩 <b>SUGGESTED GRAMMAR (OPTIONAL — NOT GRADED):</b> <code>{grammar_sug}</code>

📐 <b>HOW IT WORKS:</b> <i>[1 crisp sentence explaining how to build `{grammar_sug}` and when natives use it]</i>

💬 <b>GRAMMAR EXAMPLES (6 varied uses — without target terms):</b>

<blockquote>"[Example 1 of {grammar_sug} using OTHER everyday words — MUST NOT contain either target term]"</blockquote>

<blockquote>"[Example 2 of {grammar_sug} using OTHER everyday words — MUST NOT contain either target term]"</blockquote>

<blockquote>"[Example 3 of {grammar_sug} using OTHER everyday words — MUST NOT contain either target term]"</blockquote>

- Use ONLY Telegram HTML (`<b>`, `<u>`, `<i>`, `<code>`, `<tg-spoiler>`, `<blockquote>`).
"""
        return self._ensure_grammar_examples(self._call_gemini(prompt), grammar_sug)

    # -------------------------------------------------------------------------
    # 3. Lunes a Viernes - Repaso Espaciado (4 pasos)
    # -------------------------------------------------------------------------
    def generate_nightly_review(
        self,
        due_terms: list[dict[str, Any]],
        session_title: str = "SPACED REVIEW",
        top_errors: list[dict[str, Any]] | None = None,
        *,
        recent_grammars: list[str] | None = None,
    ) -> str:
        terms_info = json.dumps(due_terms, ensure_ascii=False)
        errors_info = json.dumps(top_errors or [], ensure_ascii=False)
        ctx = self._pick_practice_context(1)[0]
        tenses_a = ", ".join(self._pick_random_tense_forms(3))
        tenses_b = ", ".join(self._pick_random_tense_forms(3))
        archetype = self._pick_challenge_archetype()
        self._last_picked_grammar = ""
        prompt = f"""
Create a clean, spacious "🔁 <b>{session_title.upper()} — STEP 1 OF 4</b>" in Telegram HTML for these 2 terms:
{terms_info}

OPTIONAL TOPIC SPARK (ONLY if Term 1 is versatile across general life — IGNORE if Term 1 has its own specific domain like blades/cinema/fantasy, crime, sports, finance, dating, venting, etc.!): {ctx}
DYNAMIC CHALLENGE FORMAT FOR STEP 1: {archetype}
USER'S RECURRING L1-SPANISH TO L2-ENGLISH ERROR PATTERNS: {errors_info}

CRITICAL FORMATTING RULES:
- Put `<!-- SPLIT -->` between Term 1's card, Term 2's card, and the Step 1 practice block.
- ALWAYS leave a blank line (`\\n\\n`) between EVERY section/field and EVERY `<blockquote>` box so text NEVER looks glued together!
- SPOILER RULE: Wrap **ONLY** the concise Spanish meaning/translation inside `<tg-spoiler><b>...</b></tg-spoiler>` (extract ONLY the Spanish translation if `terms_info` includes English notes). NEVER hide Definition, Primary Context, or Other Context inside `<tg-spoiler>`!
- Follow this EXACT review card layout for EACH of the 2 terms (using `{tenses_a}` for Term 1 and `{tenses_b}` for Term 2):

<b><u>TERM IN CAPS</u></b>  •  <code>[⚡ FSRS: Xd]</code> • <code>/[IPA]/</code>  <i>([syllable-STRESS])</i>

🇪🇸 <b>SPANISH MEANING:</b> <tg-spoiler><b>[ONLY the concise Spanish meaning]</b></tg-spoiler>

📖 <b>DEFINITION:</b> [Concise general definition &amp; characteristics in English — NOT hidden]

🎯 <b>PRIMARY CONTEXT:</b> [Specific primary context &amp; register — NOT hidden]

🔄 <b>OTHER CONTEXT:</b> [Other context(s) or secondary meaning/nuance — NOT hidden]

[ALWAYS INCLUDE THIS GEOGRAPHIC SCOPE LINE — NEVER OMIT:
- If generalized international English: `🌐 <b>GLOBAL ENGLISH:</b> Widely used &amp; understood worldwide (🇺🇸 🇬🇧 🇨🇦 🇦🇺).`
- If notably regional in 🇺🇸 US, 🇬🇧 UK, 🇦🇺 Australia, 🇨🇦 Canada, etc.: `🇺🇸🇬🇧 <b>REGIONAL USAGE:</b> [1 crisp English sentence starting with country flag emoji(s) saying where it is common vs less common]`]

[ONLY IF this term carries casual slang, dating/intimacy, raw venting/anger, banter, or taboo/offensive register (OMIT completely for neutral terms!):
🟢🟢🟢/🟡🟡🟡/🔴🔴🔴 <b>SOCIAL REGISTER &amp; PRUDENCE:</b> [1 crisp English sentence starting with the TRIPLE traffic light: 🟢🟢🟢 safe casual slang | 🟡🟡🟡 raw/venting — friends only, not at work | 🔴🔴🔴 direct insult/taboo — understand 100%, use with extreme caution]]

[IF `next_review_pretty` is present for this term in `terms_info`, include: `📅 <b>SCHEDULED REVIEW:</b> <code>[exact value of next_review_pretty]</code>`]

[ONLY IF `"is_leech": true` OR `"user_flagged_hard": true` OR `lapses >= 2`, include this blank-line-separated Boss alert: `⚔️ <b>BOSS TERM:</b> [brief memory cue / ES➔EN watch + <code>collocation</code> — defeat it with clean active recall!]`]

💬 <b>EXAMPLES (3 VARIED FORMS):</b>

<blockquote><b>[Form 1]:</b> "[Sentence 1 with <b><u>TERM</u></b>]"</blockquote>

<blockquote><b>[Form 2]:</b> "[Sentence 2 with <b><u>TERM</u></b>]"</blockquote>

<blockquote><b>[Form 3]:</b> "[Sentence 3 with <b><u>TERM</u></b>]"</blockquote>

- Then after `<!-- SPLIT -->`, create the <b>STEP 1 OF 4</b> challenge targeting ONLY the <b>first term</b> (<code>Round 1 of 2</code> — pure active recall, NO optional grammar clutter on Round 1!) adapted 100% to Term 1's REAL `primary_context` (NEVER force an unrelated mundane/weekend topic!):

🎯 <b>{session_title.upper()} — STEP 1 OF 4</b>  <code>[● ○ ○ ○]</code>
<code>───────────────</code>

📌 <b>TARGET TERM:</b> <b><u>[TERM 1 IN CAPS]</u></b>  •  <code>ROUND 1/2</code>[IF Term 1 is a leech/hard term, append `  •  ⚔️ <b>BOSS</b>`]

🌍 <b>CONTEXT:</b> <b>[Short Clear Context matching Term 1's primary_context (Primary Context)]</b>

✍️ <b>CHALLENGE:</b> <i>[SUPER SIMPLE, 1-line easy-to-answer prompt following `{archetype}` rooted in Term 1's real context so they can reply in 1 natural sentence with <b><u>[TERM 1]</u></b> — NO complicated plot or backstory to imagine!]</i>

🧠 <i>Retrieval-First: try producing it from memory first! Tap <b>👁️ Peek Card</b> below only if you get stuck.</i>

- Use ONLY Telegram HTML (`<b>`, `<u>`, `<i>`, `<code>`, `<tg-spoiler>`, `<blockquote>`).
"""
        return self._call_gemini(prompt)

    # -------------------------------------------------------------------------
    # 4. Sábados, Domingos y Festivos - Consolidación (con Anti-Calco ES -> EN)
    # -------------------------------------------------------------------------
    def generate_weekend_rewrite(
        self,
        weekly_terms: list[dict[str, Any]],
        top_errors: list[dict[str, Any]] | None = None,
        *,
        recent_grammars: list[str] | None = None,
    ) -> str:
        terms_info = json.dumps(weekly_terms, ensure_ascii=False)
        errors_info = json.dumps(top_errors or [], ensure_ascii=False)
        ctx = self._pick_practice_context(1)[0]
        tenses_a = ", ".join(self._pick_random_tense_forms(3))
        tenses_b = ", ".join(self._pick_random_tense_forms(3))
        grammar_sug = self._pick_grammar_suggestion(recent_grammars=recent_grammars)
        grammar_cue, grammar_starter = self._get_grammar_sync_info(grammar_sug)
        prompt = f"""
Create a clean, spacious "✏️ <b>WEEKEND PRACTICE — STEP 1 OF 3</b>" in Telegram HTML using these 2 weekly terms:
{terms_info}

OPTIONAL TOPIC SPARK (ONLY if Term 1 is versatile — otherwise match Term 1's authentic primary_context!): {ctx}
ASSIGNED OPTIONAL B2/C1 GRAMMAR SUGGESTION (USE THIS EXACT STRUCTURE): {grammar_sug}
GRAMMAR SYNC CUE (craft the short Spanish sentence so translating it into natural English NATURALLY invites BOTH Term 1 AND `{grammar_sug}`!): {grammar_cue} (optional starter: `{grammar_starter}`)
USER'S RECURRING L1-SPANISH TO L2-ENGLISH ERRORS TO ATTACK: {errors_info}

CRITICAL FORMATTING RULES:
- Put `<!-- SPLIT -->` between Term 1's card, Term 2's card, and the Step 1 challenge.
- ALWAYS leave a blank line (`\\n\\n`) between EVERY section/field and EVERY `<blockquote>` box!
- SPOILER RULE: Wrap **ONLY** the concise Spanish meaning inside `<tg-spoiler><b>...</b></tg-spoiler>`. NEVER hide Definition, Primary Context, or Other Context!
- For EACH of the 2 terms, follow this EXACT layout (using `{tenses_a}` for Term 1 and `{tenses_b}` for Term 2):

<b><u>TERM IN CAPS</u></b>  <code>/[IPA]/</code>  <i>([syllable-STRESS])</i>

🇪🇸 <b>SPANISH MEANING:</b> <tg-spoiler><b>[ONLY the concise Spanish meaning]</b></tg-spoiler>

📖 <b>DEFINITION:</b> [Concise English definition — NOT hidden]

🎯 <b>PRIMARY CONTEXT:</b> [Specific primary context &amp; register — NOT hidden]

🔄 <b>OTHER CONTEXT:</b> [Other context(s) or secondary meaning/nuance — NOT hidden]

[ALWAYS INCLUDE THIS GEOGRAPHIC SCOPE LINE — NEVER OMIT:
- If generalized international English: `🌐 <b>GLOBAL ENGLISH:</b> Widely used &amp; understood worldwide (🇺🇸 🇬🇧 🇨🇦 🇦🇺).`
- If notably regional in 🇺🇸 US, 🇬🇧 UK, 🇦🇺 AU, 🇨🇦 CA, etc.: `🇺🇸🇬🇧 <b>REGIONAL USAGE:</b> [1 crisp English sentence starting with country flag emoji(s) explaining where it is common vs less common]`]

[ONLY IF this term carries casual slang, dating/intimacy, raw venting/anger, banter, or taboo/offensive register (OMIT completely for neutral terms!):
🟢🟢🟢/🟡🟡🟡/🔴🔴🔴 <b>SOCIAL REGISTER &amp; PRUDENCE:</b> [1 crisp English sentence starting with TRIPLE emoji: 🟢🟢🟢 safe casual slang | 🟡🟡🟡 raw/venting — friends only, not at work | 🔴🔴🔴 direct insult/taboo — understand 100%, use with extreme caution]]

💬 <b>EXAMPLES (3 VARIED FORMS):</b>

<blockquote><b>[Form 1]:</b> "[Sentence 1 with <b><u>TERM</u></b>]"</blockquote>

<blockquote><b>[Form 2]:</b> "[Sentence 2 with <b><u>TERM</u></b>]"</blockquote>

<blockquote><b>[Form 3]:</b> "[Sentence 3 with <b><u>TERM</u></b>]"</blockquote>

- Then after `<!-- SPLIT -->`, build <b>STEP 1 OF 3</b> targeting the <b>first term</b> with blank lines between every section:

🎯 <b>WEEKEND PRACTICE — STEP 1 OF 3 (ANTI-CALQUE)</b>  <code>[● ○ ○]</code>
<code>───────────────</code>

📌 <b>TARGET TERM:</b> <b><u>[TERM 1 IN CAPS]</u></b>

🌍 <b>CONTEXT &amp; SCENARIO:</b> <b>[Authentic Context matching Term 1's primary_context]</b>

✍️ <b>CHALLENGE:</b> Express this vivid Spanish idea in natural English using <b><u>[TERM 1]</u></b> (watch out for literal ES➔EN traps — match Term 1's authentic domain &amp; tone so it sounds like real native English):

<blockquote>"[1 vivid, natural SPANISH sentence rooted 100% in Term 1's authentic context]"</blockquote>

🧩 <b>SUGGESTED GRAMMAR (OPTIONAL — NOT GRADED):</b> <code>{grammar_sug}</code>

📐 <b>HOW IT WORKS:</b> <i>[1 crisp sentence explaining how `{grammar_sug}` works and its nuance]</i>

💬 <b>GRAMMAR EXAMPLES (6 varied uses — without target terms):</b>

<blockquote>"[Example 1 of {grammar_sug} WITHOUT target terms]"</blockquote>

<blockquote>"[Example 2 of {grammar_sug} WITHOUT target terms]"</blockquote>

<blockquote>"[Example 3 of {grammar_sug} WITHOUT target terms]"</blockquote>

- Use ONLY Telegram HTML (`<b>`, `<u>`, `<i>`, `<code>`, `<tg-spoiler>`, `<blockquote>`).
"""
        return self._ensure_grammar_examples(self._call_gemini(prompt), grammar_sug)

    def generate_weekend_free_production(
        self,
        old_terms: list[dict[str, Any]],
        *,
        recent_grammars: list[str] | None = None,
    ) -> str:
        terms_info = json.dumps(old_terms, ensure_ascii=False)
        ctx = self._pick_practice_context(1)[0]
        tenses_a = ", ".join(self._pick_random_tense_forms(3))
        tenses_b = ", ".join(self._pick_random_tense_forms(3))
        archetype = self._pick_challenge_archetype()
        grammar_sug = self._pick_grammar_suggestion(recent_grammars=recent_grammars)
        grammar_cue, grammar_starter = self._get_grammar_sync_info(grammar_sug)
        prompt = f"""
Create a clean, spacious "🚀 <b>ACTIVE RECALL SESSION — STEP 1 OF 3</b>" in Telegram HTML rescuing these 2 terms:
{terms_info}

OPTIONAL TOPIC SPARK (ONLY if Term 1 is versatile — otherwise match Term 1's authentic primary_context!): {ctx}
LOW-FRICTION CHALLENGE FORMAT: {archetype}
ASSIGNED OPTIONAL B2/C1 GRAMMAR SUGGESTION (USE THIS EXACT STRUCTURE): {grammar_sug}
GRAMMAR SYNC CUE (shape the 1-line challenge so it NATURALLY invites BOTH Term 1 AND `{grammar_sug}` effortlessly!): {grammar_cue} (optional starter: `{grammar_starter}`)

CRITICAL FORMATTING RULES:
- Put `<!-- SPLIT -->` between Term 1's card, Term 2's card, and the Step 1 challenge.
- ALWAYS leave a blank line (`\\n\\n`) between EVERY section/field and EVERY `<blockquote>` box!
- SPOILER RULE: Wrap **ONLY** the concise Spanish meaning inside `<tg-spoiler><b>...</b></tg-spoiler>`. NEVER hide Definition, Primary Context, or Other Context!
- For EACH of the 2 terms show this EXACT card layout (using `{tenses_a}` for Term 1 and `{tenses_b}` for Term 2):

<b><u>TERM IN CAPS</u></b>  <code>/[IPA]/</code>  <i>([syllable-STRESS])</i>

🇪🇸 <b>SPANISH MEANING:</b> <tg-spoiler><b>[ONLY the concise Spanish meaning]</b></tg-spoiler>

📖 <b>DEFINITION:</b> [Concise English definition — NOT hidden]

🎯 <b>PRIMARY CONTEXT:</b> [Primary context — NOT hidden]

🔄 <b>OTHER CONTEXT:</b> [Other context/nuance — NOT hidden]

[ALWAYS INCLUDE THIS GEOGRAPHIC SCOPE LINE — NEVER OMIT:
- If generalized international English: `🌐 <b>GLOBAL ENGLISH:</b> Widely used &amp; understood worldwide (🇺🇸 🇬🇧 🇨🇦 🇦🇺).`
- If notably regional in 🇺🇸 US, 🇬🇧 UK, 🇦🇺 AU, 🇨🇦 CA, etc.: `🇺🇸🇬🇧 <b>REGIONAL USAGE:</b> [1 crisp English sentence starting with country flag emoji(s) explaining where it is common vs less common]`]

[ONLY IF this term carries casual slang, dating/intimacy, raw venting/anger, banter, or taboo/offensive register (OMIT completely for neutral terms!):
🟢🟢🟢/🟡🟡🟡/🔴🔴🔴 <b>SOCIAL REGISTER &amp; PRUDENCE:</b> [1 crisp English sentence starting with TRIPLE emoji: 🟢🟢🟢 safe casual slang | 🟡🟡🟡 raw/venting — friends only, not at work | 🔴🔴🔴 direct insult/taboo — understand 100%, use with extreme caution]]

💬 <b>EXAMPLES (3 VARIED FORMS):</b>

<blockquote><b>[Form 1]:</b> "[Sentence 1 with <b><u>TERM</u></b>]"</blockquote>

<blockquote><b>[Form 2]:</b> "[Sentence 2 with <b><u>TERM</u></b>]"</blockquote>

<blockquote><b>[Form 3]:</b> "[Sentence 3 with <b><u>TERM</u></b>]"</blockquote>

- Then after `<!-- SPLIT -->`, create <b>STEP 1 OF 3</b> targeting the <b>first term</b> adapted 100% to Term 1's authentic `primary_context` (NEVER generic 'weekend plans / relaxing' filler!):

🎯 <b>ACTIVE RECALL — STEP 1 OF 3</b>  <code>[● ○ ○]</code>
<code>───────────────</code>

📌 <b>TARGET TERM:</b> <b><u>[TERM 1 IN CAPS]</u></b>

🌍 <b>CONTEXT:</b> <b>[Short Clear Context matching Term 1's primary_context (Primary Context)]</b>

✍️ <b>CHALLENGE:</b> <i>[SUPER SIMPLE 1-line prompt following `{archetype}` that naturally invites BOTH <b><u>[TERM 1]</u></b> AND `{grammar_sug}` ({grammar_cue}) — easy to answer in 1 sentence with zero complicated setup!]</i>

🧩 <b>SUGGESTED GRAMMAR (OPTIONAL — NOT GRADED):</b> <code>{grammar_sug}</code>

📐 <b>HOW IT WORKS:</b> <i>[1 crisp sentence explaining how `{grammar_sug}` works and its nuance]</i>

💬 <b>GRAMMAR EXAMPLES (6 varied uses — without target terms):</b>

<blockquote>"[Example 1 of {grammar_sug} WITHOUT target terms]"</blockquote>

<blockquote>"[Example 2 of {grammar_sug} WITHOUT target terms]"</blockquote>

<blockquote>"[Example 3 of {grammar_sug} WITHOUT target terms]"</blockquote>

- Use ONLY Telegram HTML (`<b>`, `<u>`, `<i>`, `<code>`, `<tg-spoiler>`, `<blockquote>`).
"""
        return self._ensure_grammar_examples(self._call_gemini(prompt), grammar_sug)

    # -------------------------------------------------------------------------
    # 5. Evaluación Multi-Paso (Daily Vocabulary: 15 min / 7 pasos | Reviews: 4 pasos)
    # -------------------------------------------------------------------------
    def evaluate_user_response(
        self,
        user_text: str | None,
        audio_bytes: bytes | None,
        active_challenge: dict[str, Any] | None,
        known_terms: list[dict[str, Any]],
        top_errors: list[dict[str, Any]] | None = None,
        *,
        recent_grammars: list[str] | None = None,
        grammar_bank: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        """
        Evalúa la respuesta del usuario y guía la sesión interactiva:
        - Para `morning_new_terms` (15 minutos, 3 palabras, 7 pasos):
          * Paso 1 & 2 -> Término 1 (Ronda 1 y Ronda 2 con gramáticas distintas).
          * Paso 3 & 4 -> Término 2 (Ronda 1 y Ronda 2 con gramáticas distintas).
          * Paso 5 & 6 -> Término 3 (Ronda 1 y Ronda 2 con gramáticas distintas).
          * Paso 7 -> Síntesis final combinando los 3 términos juntos en un solo mensaje/nota de voz.
          * En cada paso exige una gramática apropiada y muestra 2 cajitas <blockquote> separadas (sin emojis de cuadritos).
          * Al completar el Paso 7 -> next_step_prompt = null.
        - Para repasos (`nightly_review`, `intraday_check`, 4 pasos con 2 términos):
          * Paso 1 & 2 -> Término 1 (Ronda 1 y Ronda 2 con distinto contexto/ángulo).
          * Paso 3 & 4 -> Término 2 (Ronda 1 y Ronda 2 con distinto contexto/ángulo).
          * Flujo ágil y natural sin combinar ambos términos ni gramática compleja forzada.
        """
        current_step = int(active_challenge.get("step", 1)) if active_challenge else 1
        total_steps = int(active_challenge.get("total_steps", 4)) if active_challenge else 1
        target_terms = active_challenge.get("target_terms", []) if active_challenge else []
        session_type = active_challenge.get("session_type", "") if active_challenge else ""
        is_daily_vocab = session_type == "morning_new_terms"

        safe_challenge = (
            {
                k: v
                for k, v in active_challenge.items()
                if k not in ("deferred_cards", "deferred_audios", "deferred_references", "hidden_cards")
            }
            if isinstance(active_challenge, dict)
            else None
        )
        challenge_context = (
            json.dumps(safe_challenge, ensure_ascii=False)
            if safe_challenge
            else "Free spontaneous practice."
        )
        session_term_profiles = [self._get_term_profile(t, known_terms) for t in target_terms if str(t).strip()]
        target_set_lower = {str(t).strip().lower() for t in target_terms if str(t).strip()}
        other_known = [
            {
                "term": t["term"],
                "meaning": t.get("meaning", ""),
                "collocations": t.get("collocations", ""),
            }
            for t in known_terms
            if str(t.get("term", "")).strip().lower() not in target_set_lower
        ][-15:]
        known_terms_summary = json.dumps(
            {
                "active_session_terms_full_profiles": session_term_profiles,
                "other_known_terms_sample": other_known,
            },
            ensure_ascii=False,
        )

        next_ctx, alt_ctx = (self._pick_practice_context(2) + ["Breaking news & public debates"])[:2]
        session_used_archetypes = list(active_challenge.get("used_archetypes") or []) if active_challenge else []
        session_used_grammars = list(active_challenge.get("used_grammars") or []) if active_challenge else []
        next_step_num = min(total_steps, current_step + 1) if current_step < total_steps else total_steps
        is_final_synth = (
            current_step < total_steps
            and next_step_num == total_steps
            and len(target_terms) >= 2
            and total_steps not in (2, 4)
            and session_type not in ("fluency_sprint", "micro_debate")
        )
        round_for_next = (
            1
            if total_steps <= 3
            else (2 if next_step_num % 2 == 0 else 1)
        )
        needs_next_grammar = (
            current_step < total_steps
            and session_type not in ("fluency_sprint", "micro_debate")
            and (is_final_synth or total_steps <= 3 or round_for_next == 2)
        )
        if current_step < total_steps:
            next_archetype = self._pick_challenge_archetype(recent_archetypes=session_used_archetypes)
            next_archetype_label = next_archetype.split(" — ", 1)[0].strip()
        else:
            next_archetype = ""
            next_archetype_label = ""
        if needs_next_grammar:
            next_grammar = self._pick_grammar_suggestion(
                grammar_bank=grammar_bank,
                recent_grammars=list(recent_grammars or []) + session_used_grammars,
            )
            next_grammar_cue, next_grammar_starter = self._get_grammar_sync_info(next_grammar)
        else:
            self._last_picked_grammar = ""
            next_grammar = ""
            next_grammar_cue, next_grammar_starter = "", ""
        all_terms_plain = ", ".join(t.strip().upper() for t in target_terms if t.strip())

        grammar_eval_rule = (
            "2. Evaluate VOCABULARY, WRITING QUALITY & OPTIONAL SUGGESTED GRAMMAR:\n"
            "   - Check target word meaning, prepositions, collocations, spelling, and natural English phrasing.\n"
            "   - Inspect whether the user attempted the optional grammar shown in `ACTIVE CHALLENGE CONTEXT` (`🧩 GRAMMAR BONUS` / `SUGGESTED GRAMMAR`):\n"
            "     a) **Used it WELL / naturally:** set `grammar_bonus_used: true` and INCLUDE a `🧩 <b>SUGGESTED GRAMMAR:</b>` block praising/recognizing their good use.\n"
            "     b) **Attempted it, but with a mistake:** set `grammar_bonus_used: false` and INCLUDE a `🧩 <b>SUGGESTED GRAMMAR:</b>` block highlighting what went wrong and showing the clean fix (`<code>...</code> ➔ <code>...</code>`).\n"
            "     c) **Did NOT attempt it at all:** set `grammar_bonus_used: false` and **SILENTLY IGNORE IT** — OMIT the `🧩 <b>SUGGESTED GRAMMAR:</b>` block completely and do NOT mention the suggested grammar anywhere in `feedback_message`!\n"
            "   - **NON-GRADED SRS RULE:** The optional suggested grammar NEVER affects Spaced Repetition (`passed` / `rating`). Even if they skipped it OR made a mistake trying it, grade `passed` and FSRS `rating` (1..4) strictly on the target vocabulary term and clear communication!"
        )

        if current_step < total_steps:
            next_step_num = current_step + 1
            next_dots = self._step_dots(next_step_num, total_steps)
            if is_final_synth:
                all_terms_html = " + ".join(
                    f"<b><u>{t.strip().upper()}</u></b>" for t in target_terms if t.strip()
                )
                all_profiles_json = json.dumps(session_term_profiles, ensure_ascii=False)
                step_instruction = f"""
NEXT STEP GENERATION (`next_step_prompt`):
The user just finished STEP {current_step} OF {total_steps}. Now generate the FINAL SYNTHESIS challenge (STEP {next_step_num} OF {total_steps}) where the user combines ALL target terms together ({all_terms_plain}) in 2 simple, natural sentences!
ALL TARGET TERMS PROFILES (INSPECT THEIR REAL CONTEXTS FIRST!):
{all_profiles_json}
OPTIONAL SPARK (ONLY if all terms are versatile): `{next_ctx}`
LOW-FRICTION CHALLENGE FORMAT: **{next_archetype}**
GRAMMAR SYNC CUE (shape the simple prompt so it NATURALLY invites `{next_grammar}` while keeping it super easy to answer!): {next_grammar_cue} (optional starter: `{next_grammar_starter}`)

CRITICAL LOW-FRICTION + GRAMMAR-SYNC RULE FOR FINAL SYNTHESIS:
- Keep it EASY and DIRECT! Give ONE simple, relatable 1-line prompt where ALL target terms ({all_terms_plain}) naturally fit together AND where `{next_grammar}` flows naturally (e.g., if `{next_grammar}` is past regret, ask about a past situation; if future perfect, ask about a goal; if double comparative, ask for a simple cause-effect thought!).
- NEVER require inventing an elaborate plot or complicated scene — let them answer in 2 simple sentences (or freely on any topic they prefer!).
- If ANY term is specialized (e.g., 'unsheathed' -> movies/swords/claws), pick a simple everyday angle where it fits naturally (like talking about a movie/game scene).
- Include the optional B2/C1 grammar suggestion (`{next_grammar}`), `📐 HOW IT WORKS`, `🚀 EASY STARTER`, and examples WITHOUT any target terms.
ALWAYS leave a blank line (`\\n\\n`) between EVERY section and EVERY `<blockquote>`:

🎯 <b>PRACTICE — STEP {next_step_num} OF {total_steps} (FINAL SYNTHESIS)</b>  <code>[{next_dots}]</code>
<code>───────────────</code>

📌 <b>COMBINE TERMS:</b> {all_terms_html}

🌍 <b>CONTEXT:</b> <b>[Short Clear Context where ALL target terms fit naturally]</b>

✍️ <b>CHALLENGE:</b> <i>[SUPER SIMPLE 1-line prompt following `{next_archetype}` that naturally leads into BOTH {all_terms_html} AND `{next_grammar}` ({next_grammar_cue}) — easy to answer in 2 sentences, or freely on any idea they like!]</i>

🧩 <b>SUGGESTED GRAMMAR (OPTIONAL — NOT GRADED):</b> <code>{next_grammar}</code>

📐 <b>HOW IT WORKS:</b> <i>[1 crisp sentence explaining how `{next_grammar}` works and when natives use it]</i>

💬 <b>GRAMMAR EXAMPLES (6 varied uses — without target terms):</b>

<blockquote>"[Example 1 of {next_grammar} using OTHER everyday words — DO NOT include {all_terms_plain}]"</blockquote>

<blockquote>"[Example 2 of {next_grammar} using OTHER everyday words — DO NOT include {all_terms_plain}]"</blockquote>

<blockquote>"[Example 3 of {next_grammar} using OTHER everyday words — DO NOT include {all_terms_plain}]"</blockquote>
"""
            else:
                if total_steps <= 3:
                    term_index = next_step_num - 1
                    round_for_term = 1
                    round_badge = ""
                else:
                    term_index = (next_step_num - 1) // 2
                    round_for_term = 2 if next_step_num % 2 == 0 else 1
                    round_badge = f"  •  <code>ROUND {round_for_term}/2</code>"
                next_term = (
                    target_terms[term_index]
                    if len(target_terms) > term_index
                    else (target_terms[-1] if target_terms else "the next term")
                )
                next_term_profile = self._get_term_profile(next_term, known_terms)
                next_term_profile_json = json.dumps(next_term_profile, ensure_ascii=False)
                has_other_ctx = bool(
                    next_term_profile.get("other_context")
                    and str(next_term_profile.get("other_context")).strip().lower()
                    != str(next_term_profile.get("primary_context", "")).strip().lower()
                )
                if round_for_term == 2:
                    if has_other_ctx:
                        context_adaptation_rule = (
                            f"- **ROUND 2/2 CONTEXT SHIFT RULE:** `{next_term.upper()}` has a distinct `other_context` in its profile (`{next_term_profile.get('other_context')}`). "
                            f"EXPLICITLY announce the context shift using `🔄 <b>CONTEXT SHIFT:</b>` so the user knows we are now practicing THAT specific secondary/figurative/alternative context (different from Round 1)! "
                            f"If `other_context` is figurative or specialized, stay 100% true to it — NEVER force an unrelated topic!"
                        )
                        context_line_template = (
                            "🔄 <b>CONTEXT SHIFT:</b> <b>[Short Clear Secondary Context from `other_context`]</b>"
                        )
                    else:
                        context_adaptation_rule = (
                            f"- **ROUND 2/2 SIMPLE FRESH ANGLE:** Inspect `{next_term.upper()}`'s profile first. "
                            f"Stay inside its authentic domain (if specialized) OR use a simple, direct everyday angle (different from Round 1) — NO complicated plot or backstory to imagine!"
                        )
                        context_line_template = (
                            "🔄 <b>CONTEXT SHIFT:</b> <b>[Short Clear Angle authentic to this term — different from Round 1]</b>"
                        )
                else:
                    context_adaptation_rule = (
                        f"- **ROUND 1/2 SIMPLE PRIMARY CONTEXT:** Inspect `{next_term.upper()}`'s `primary_context` & `definition` FIRST! "
                        f"Keep it SUPER EASY and direct inside `{next_term.upper()}`'s real `primary_context` (ONLY use `{next_ctx}` lightly if versatile) — answerable in 1 simple sentence in 10 seconds!"
                    )
                    context_line_template = (
                        "🌍 <b>CONTEXT:</b> <b>[Short Clear Context for this term (Primary Context)]</b>"
                    )

                include_grammar_here = (total_steps <= 3) or (round_for_term == 2)
                retrieval_hint_line = (
                    "\n\n🧠 <i>Retrieval-First: try producing it from memory first! Tap <b>👁️ Peek Card</b> below only if you get stuck.</i>"
                    if (session_type == "nightly_review" and round_for_term == 1)
                    else ""
                )
                if include_grammar_here:
                    grammar_block_spec = f"""
- **GRAMMAR-SYNCED LOW-FRICTION RULE (CRITICAL!):** Shape the 1-line `✍️ CHALLENGE` so it **NATURALLY leads the user into BOTH <b><u>{next_term.upper()}</u></b> AND `{next_grammar}`** effortlessly!
  * Grammar sync angle: `{next_grammar_cue}` (optional launchpad: `{next_grammar_starter}`).
  * Example of great sync: if grammar is `Third Conditional` and term is `PLAY IT BY EAR`, ask *"Think of a past plan that went wrong — what would have happened if you had just decided to **PLAY IT BY EAR**? (1 simple sentence!)"* — direct, effortless, zero complex scene to imagine!
  * Explicitly remind them it's totally fine to write any simple sentence of their own if they skip the grammar.
- MUST include `{next_grammar}` (explicitly optional, not graded) with `📐 <b>HOW IT WORKS:</b>`, `🚀 <b>EASY STARTER (optional):</b>`, and **6 `<blockquote>` varied example sentences of `{next_grammar}` that DO NOT contain `{next_term.upper()}` or `{all_terms_plain}` in any form**.
- ALWAYS leave a blank line (`\\n\\n`) between EVERY section and EVERY `<blockquote>`:

🎯 <b>PRACTICE — STEP {next_step_num} OF {total_steps}</b>  <code>[{next_dots}]</code>
<code>───────────────</code>

📌 <b>TARGET TERM:</b> <b><u>{next_term.upper()}</u></b>{round_badge}

{context_line_template}

✍️ <b>CHALLENGE:</b> <i>[SUPER SIMPLE 1-line prompt following `{next_archetype}` that naturally invites BOTH <b><u>{next_term.upper()}</u></b> AND `{next_grammar}` ({next_grammar_cue}) — answerable in 1 easy sentence, NO complex backstory!]</i>

🧩 <b>SUGGESTED GRAMMAR (OPTIONAL — NOT GRADED):</b> <code>{next_grammar}</code>

📐 <b>HOW IT WORKS:</b> <i>[1 crisp sentence explaining how `{next_grammar}` is built and its nuance]</i>

🚀 <b>EASY STARTER (optional):</b> <code>{next_grammar_starter}</code>

💬 <b>GRAMMAR EXAMPLES (6 varied uses — without target terms):</b>

<blockquote>"[Example 1 of {next_grammar} WITHOUT using {all_terms_plain}]"</blockquote>

<blockquote>"[Example 2 of {next_grammar} WITHOUT using {all_terms_plain}]"</blockquote>

<blockquote>"[Example 3 of {next_grammar} WITHOUT using {all_terms_plain}]"</blockquote>
"""
                else:
                    grammar_block_spec = f"""
- ROUND 1 FOCUS (LOW COGNITIVE LOAD & ULTRA-SIMPLE): Do NOT include a `SUGGESTED GRAMMAR` block on Round 1/2 — keep the prompt super direct and effortless so the user can use <b><u>{next_term.upper()}</u></b> naturally in 1 quick sentence!
- ALWAYS leave a blank line (`\\n\\n`) between EVERY section:

🎯 <b>PRACTICE — STEP {next_step_num} OF {total_steps}</b>  <code>[{next_dots}]</code>
<code>───────────────</code>

📌 <b>TARGET TERM:</b> <b><u>{next_term.upper()}</u></b>{round_badge}

{context_line_template}

✍️ <b>CHALLENGE:</b> <i>[SUPER SIMPLE 1-line prompt following `{next_archetype}` rooted in this context — answerable in 1 easy sentence using <b><u>{next_term.upper()}</u></b>, zero complicated scene to imagine!]</i>{retrieval_hint_line}
"""
                step_instruction = f"""
NEXT STEP GENERATION (`next_step_prompt`):
The user just finished STEP {current_step} OF {total_steps} (`{session_type}`).
Generate `next_step_prompt` in clean, spacious Telegram HTML targeting ONLY: <b><u>{next_term.upper()}</u></b>{round_badge}.
NEXT TARGET TERM SEMANTIC PROFILE (READ THIS CAREFULLY BEFORE CHOOSING THE SCENARIO!):
{next_term_profile_json}
OPTIONAL INSPIRATION SPARK (ONLY if term is versatile across everyday topics): `{next_ctx}` (alt: `{alt_ctx}`)
DYNAMIC CHALLENGE FORMAT (MUST USE THIS FORMAT — DO NOT REPEAT PREVIOUS FORMATS): **{next_archetype}**
{context_adaptation_rule}{grammar_block_spec}"""
        else:
            next_archetype_label = ""
            step_instruction = f"""
NEXT STEP GENERATION (`next_step_prompt`):
The user just completed the FINAL STEP (STEP {total_steps} OF {total_steps}) of their practice session!
Set `next_step_prompt` to null.
"""

        lt_matches = self._check_with_languagetool(user_text) if user_text else []

        user_input_section = f"\nUSER TEXT RESPONSE:\n{user_text}" if user_text else ""
        lt_section = (
            f"\nLANGUAGETOOL DETERMINISTIC CHECKS (en-US, motherTongue=es):\n{json.dumps(lt_matches, ensure_ascii=False)}\n"
            "Verify these deterministic catches cleanly (keep real spelling/grammar/collocation errors in `spelling_mechanics`, `Mistake ➔ Correction`, and `error_patterns`; ignore harmless proper nouns or uppercase target tags)."
            if lt_matches
            else ""
        )
        errors_context = json.dumps(top_errors or [], ensure_ascii=False)
        pronunciation_rule = (
            "6. VOICE PRONUNCIATION (AUDIO PROVIDED): if you hear a concrete L1-Spanish pronunciation issue, put a 1-line tip in `pronunciation_notes` and include a blank-line-separated `🎙️ <b>PRONUNCIATION:</b>` section in `feedback_message`; otherwise set `pronunciation_notes` to null and omit that section."
            if audio_bytes is not None
            else "6. Since text (not audio) was sent, set `pronunciation_notes` to null and omit `🎙️ PRONUNCIATION`."
        )
        cur_dots = self._step_dots(current_step, total_steps)
        evaluation_prompt = f"""
Evaluate the user's English response (Step {current_step} of {total_steps}).

ACTIVE CHALLENGE CONTEXT:
{challenge_context}

RELEVANT REGISTERED TERMS:
{known_terms_summary}

USER'S KNOWN RECURRING L1-SPANISH ERROR PATTERNS:
{errors_context}
{user_input_section}
{lt_section}

EVALUATION RULES:
0. VALID ATTEMPT CHECK (`is_valid_attempt`):
   - First check if the user's text or audio is a genuine attempt to answer the English challenge.
   - If audio is silent, background noise, unintelligible, a 1-word accidental mic tap, or unrelated filler (e.g. "hola", "test", "ok"), OR if text is unrelated/empty and does NOT attempt the exercise, you MUST set `is_valid_attempt: false`, `evaluations: []`, `writing_metrics: null`, `next_step_prompt: null`, and NEVER invent a transcript or give 10/10!
   - Set `is_valid_attempt: true` whenever the user genuinely tried to form an English answer (even if they made vocabulary or grammar mistakes).
1. If audio was provided, transcribe ONLY what the user actually said in `transcription` (if silent/empty, set `transcription` to `""`, NEVER hallucinate sentences!).
{grammar_eval_rule}
3. In `evaluations`, include ONLY the target term(s) attempted in this step with `passed` (`true`/`false`) and FSRS `rating` (`1=Again, 2=Hard, 3=Good, 4=Easy`).
4. In `writing_metrics`, give honest integer scores `1..10` (`spelling_mechanics`, `naturalness`, `cohesion_flow`).
5. In `error_patterns`, report any L1-Spanish → L2-English interference mistake (`preposition_transfer`, `false_friend`, `verb_collocation`, `syntax_calque`, `tense_aspect`, `article_usage`), or `[]`.
{pronunciation_rule}
7. Format `feedback_message` CLEAN, ORGANIZED WITH EMOJIS, CONCISE (NO fluff/bloat), AND WITH A BLANK LINE (`\\n\\n`) BETWEEN EVERY SECTION **AND BETWEEN EVERY SINGLE BULLET (`• ...`)** (ONLY Telegram HTML `<b>`, `<u>`, `<i>`, `<code>`, `<blockquote>`):

📊 <b>FEEDBACK — STEP {current_step}/{total_steps}</b>  <code>[{cur_dots}]</code>
<code>───────────────</code>

<code>✍️ Spelling X/10</code> • <code>🗣️ Naturalness Y/10</code> • <code>🌊 Flow Z/10</code>

✅ <b>WHAT YOU DID WELL:</b>

• [Crisp bullet 1 on what worked well]

• [Optional crisp bullet 2, separated by a blank line]

❌ <b>WHAT TO FIX:</b>

• [Crisp bullet 1 `<code>Mistake</code> ➔ <code>Correction</code> (brief reason)` — if error-free, write `• No errors detected!`]

• [Optional crisp bullet 2, separated by a blank line]

[ONLY INCLUDE THE `🧩` SECTION BELOW IF THE USER ACTUALLY ATTEMPTED THE SUGGESTED GRAMMAR STRUCTURE! If they did NOT use/attempt it, OMIT this entire section completely:]
🧩 <b>SUGGESTED GRAMMAR:</b>

• [If used well: praise/recognize how naturally they applied it. If used with an error: briefly note what went wrong and show the corrected structure.]

[ONLY INCLUDE IF AUDIO WAS SENT AND THERE IS A CONCRETE PRONUNCIATION NOTE:]
🎙️ <b>PRONUNCIATION:</b>

• [1 short ES➔EN pronunciation tip]

[ONLY INCLUDE THE `🚦` SECTION BELOW IF THE USER'S RESPONSE INVOLVES SLANG, VENTING/CURSING, DATING/INTIMACY, TEASING/INSULTS, OR A REGISTER/TONE MISMATCH (e.g., sounding accidentally rude or too stiff) — OTHERWISE OMIT COMPLETELY:]
🚦 <b>SOCIAL NUANCE &amp; PRUDENCE:</b>

• [1 concise register/prudence note: how strong or safe it sounds to natives, e.g., friends-only vs semi-formal alternative — keep linguistic accuracy separate and NEVER penalize FSRS recall for register advice!]

💡 <b>SUGGESTIONS &amp; C1 UPGRADE:</b>

• [1 concise, actionable tip to elevate phrasing or word choice]

<blockquote>"[1 polished, natural C1 sentence expressing their idea with the target term in <b><u>UPPERCASE</u></b>]"</blockquote>
{step_instruction}
"""
        raw = self._call_gemini(
            evaluation_prompt,
            audio_bytes=audio_bytes,
            response_schema=EVALUATION_SCHEMA,
        )
        parsed = self._extract_json(raw)
        if isinstance(parsed, dict):
            if audio_bytes is not None and not user_text and not lt_matches and parsed.get("is_valid_attempt", True):
                transcript_str = str(parsed.get("transcription") or "").strip()
                if transcript_str:
                    lt_matches = self._check_with_languagetool(transcript_str)
            parsed["languagetool_matches"] = lt_matches
            if current_step < total_steps:
                if next_grammar:
                    parsed["suggested_grammar"] = next_grammar
                if next_archetype_label:
                    parsed["challenge_archetype"] = next_archetype_label
                if parsed.get("next_step_prompt") and next_grammar:
                    parsed["next_step_prompt"] = self._ensure_grammar_examples(
                        str(parsed["next_step_prompt"]), next_grammar
                    )
        return parsed

    # -------------------------------------------------------------------------
    # 6. Pista Rápida (Botón [💡 Hint])
    # -------------------------------------------------------------------------
    def generate_hint(self, active_challenge: dict[str, Any] | None) -> str:
        if not active_challenge:
            return "💡 <b>HINT:</b> Use /new or /review to start a session first."
        challenge_info = json.dumps(active_challenge, ensure_ascii=False)
        prompt = f"""
Give a short, spacious "💡 <b>HINT</b>" in Telegram HTML for this current step:
{challenge_info}

Rules:
- ALWAYS leave a blank line (`\\n\\n`) between every section:
  💡 <b>HINT</b>

  🧩 <b>KEY COLLOCATION:</b> <code>[collocation]</code>

  💬 <b>STARTER (tap to reveal):</b>

  <blockquote><tg-spoiler>[Easy, natural everyday sentence starter matching the topic]</tg-spoiler></blockquote>
- Keep it concise, ONLY Telegram HTML (`<b>`, `<u>`, `<i>`, `<code>`, `<tg-spoiler>`, `<blockquote>`).
"""
        return self._call_gemini(prompt)

    # -------------------------------------------------------------------------
    # 7. Lectura Diaria en Contexto + Audio + Quiz de Comprensión
    # -------------------------------------------------------------------------
    def generate_contextual_reading(
        self,
        learned_terms: list[dict[str, Any]],
        custom_topic: str | None = None,
        custom_queued_words: list[str] | None = None,
        grammar_bank: list[dict[str, str]] | None = None,
        custom_topics_bank: list[str] | None = None,
        recent_topic: str = "",
        recent_terms: list[str] | None = None,
        recent_topics: list[str] | None = None,
        disabled_topics: list[str] | None = None,
    ) -> dict[str, Any]:
        """
        Genera una lectura larga (500-600 palabras) con variedad real y anti-repetición de 15 temas:
        - Garantiza alta visibilidad a los temas del usuario (`/topic`) y sus intereses base (~40-45%)
          rotándolos para que TODOS salgan y ninguno quede enterrado.
        - Mezcla ~55-60% con un banco abierto de temáticas variadas del mundo ("de cualquier cosa").
        - Selecciona aleatoriamente 4 términos del banco del usuario y crea 3 MCQs en inglés.
        """
        recent_list: list[str] = [str(t).strip() for t in (recent_topics or []) if str(t).strip()]
        if recent_topic and recent_topic.strip():
            if recent_topic.strip().lower() not in {x.lower() for x in recent_list}:
                recent_list.append(recent_topic.strip())
        recent_avoid_set = {t.lower() for t in recent_list[-15:]}

        if custom_topic:
            chosen_topic = custom_topic
        else:
            def _dedup(items: list[str]) -> list[str]:
                out: list[str] = []
                seen: set[str] = set()
                for x in items:
                    cx = str(x or "").strip()
                    if cx and cx.lower() not in seen:
                        out.append(cx)
                        seen.add(cx.lower())
                return out

            disabled_set = {str(x).strip().lower() for x in (disabled_topics or []) if str(x).strip()}
            user_topics = _dedup(list(custom_topics_bank or []))
            core_topics = [t for t in _dedup(list(CORE_INTEREST_READING_TOPICS)) if t.lower() not in disabled_set]
            world_topics = [t for t in _dedup(list(OPEN_WORLD_READING_TOPICS)) if t.lower() not in disabled_set]

            user_fresh = [t for t in user_topics if t.lower() not in recent_avoid_set]
            core_fresh = [t for t in core_topics if t.lower() not in recent_avoid_set]
            world_fresh = [t for t in world_topics if t.lower() not in recent_avoid_set]

            # Si el usuario tiene pocos temas guardados (/topic) y todos salieron en los últimos 15,
            # solo reciclamos los que NO hayan salido en las últimas 5 lecturas/listenings
            # (nunca el mismo tema el mismo día ni dos veces seguidas).
            if user_topics and not user_fresh:
                last_five = {t.lower() for t in recent_list[-5:]}
                user_fresh = [t for t in user_topics if t.lower() not in last_five]

            buckets: list[tuple[list[str], float]] = []
            if user_topics:
                if user_fresh:
                    buckets.append((user_fresh, 0.38))
                if core_fresh:
                    buckets.append((core_fresh, 0.20))
                if world_fresh:
                    buckets.append((world_fresh, 0.42))
            else:
                if core_fresh:
                    buckets.append((core_fresh, 0.35))
                if world_fresh:
                    buckets.append((world_fresh, 0.65))

            if buckets:
                pools, weights = zip(*buckets)
                picked_pool = random.choices(pools, weights=weights, k=1)[0]
                chosen_topic = random.choice(picked_pool)
            else:
                all_topics = _dedup(user_topics + core_topics + world_topics)
                last_one = recent_topic.strip().lower()
                fallback_cands = [t for t in all_topics if t.lower() != last_one] or all_topics
                chosen_topic = random.choice(fallback_cands)

        # Seleccionar aleatoriamente 4 términos de los que el usuario está aprendiendo,
        # evitando repetir los usados en las lecturas más recientes.
        learning_pool: list[dict[str, str]] = [
            {
                "term": t["term"],
                "type": t.get("type", ""),
                "meaning": t.get("meaning", ""),
            }
            for t in learned_terms
            if t.get("term")
        ]
        existing_lower = {item["term"].lower() for item in learning_pool}
        if len(learning_pool) < 4:
            for qw in custom_queued_words or []:
                clean_qw = qw.strip()
                if clean_qw and clean_qw.lower() not in existing_lower:
                    learning_pool.append({"term": clean_qw, "type": "user-added", "meaning": ""})
                    existing_lower.add(clean_qw.lower())

        recent_lower = {r.strip().lower() for r in (recent_terms or []) if r and r.strip()}
        fresh_pool = [item for item in learning_pool if item["term"].lower() not in recent_lower]
        random.shuffle(fresh_pool)

        target_count = min(4, len(learning_pool))
        selected_vocab = fresh_pool[:target_count]
        if len(selected_vocab) < target_count:
            chosen_keys = {item["term"].lower() for item in selected_vocab}
            remainder = [item for item in learning_pool if item["term"].lower() not in chosen_keys]
            random.shuffle(remainder)
            selected_vocab.extend(remainder[: target_count - len(selected_vocab)])

        selected_term_names = [item["term"] for item in selected_vocab]
        selected_vocab_json = json.dumps(selected_vocab, ensure_ascii=False)
        grammar_json = json.dumps(grammar_bank or [], ensure_ascii=False)
        is_wildcard_or_timeless = (
            chosen_topic.lower().startswith("wildcard")
            or chosen_topic in OPEN_WORLD_READING_TOPICS
        )
        realtime_news = "" if is_wildcard_or_timeless else self._fetch_realtime_topic_context(chosen_topic)
        recent_avoid_note = (
            f"\nRECENTLY COVERED TOPICS TO AVOID REPEATING (choose a completely fresh angle/subtopic): {', '.join(recent_list[-10:])}\n"
            if recent_list
            else ""
        )
        live_news_block = (
            f"\nREAL-TIME NEWS, SCORES, RELEASES & LIVE DEVELOPMENTS (retrieved today):\n{realtime_news}\n\n"
            "REAL-TIME GROUNDING RULE:\n"
            "- Weave 2–3 concrete recent events, match results, squad updates, software releases, breakthroughs, or repos from the live developments above naturally into your English article so it feels current and informative!\n"
            "- Translate Spanish headlines into natural C1 English when needed; NEVER invent fake scores, fictional dates, or nonexistent releases.\n"
            if realtime_news
            else ""
        )

        prompt = f"""
Write an engaging, deep, and insightful long-form article in English about this specific topic:
TOPIC: "{chosen_topic}"
{recent_avoid_note}{live_news_block}
RANDOMLY SELECTED VOCABULARY TERMS FROM THE USER'S LEARNING BANK (YOU MUST WEAVE ALL OF THESE NATURALLY INTO THE ARTICLE):
{selected_vocab_json}

LEARNED GRAMMAR STRUCTURES BANK OF THE USER (from /grammar):
{grammar_json}

CRITICAL TOPIC PURITY & CONTENT RULES:
1. STRICT TOPIC SEPARATION: Stay 100% faithful to the domain of `{chosen_topic}`. NEVER force, inject, or invent connections/metaphors about Systems Engineering, software, programming, or IT when the topic is unrelated (e.g., football, motorcycles, weightlifting, cars, history, culture, games, etc.). Only adopt a Systems/Software Engineering angle if `{chosen_topic}` ITSELF is explicitly technical/software/engineering!
2. REAL GITHUB REPOSITORIES RULE: If `{chosen_topic}` is about GitHub repositories or open-source software tools, you MUST discuss **REAL, existing, verifiable open-source GitHub repositories** useful to a Systems/Software Engineer (giving exact `owner/repo` names such as real tools for DevOps, CLI productivity, Linux, Python/Rust/Go tooling, observability, networking, or AI infrastructure — NEVER hallucinate or invent fictional repository names!). Explain the real-world engineering problem each repository solves and why it is valuable in practice.
2B. AUTHENTIC REAL-LIFE VOICE FOR SOCIAL / DATING / DILEMMA / STREET TOPICS: If `{chosen_topic}` is about relationship dilemmas, modern dating, AITA-style social etiquette debates, or authentic street English/sarcasm, write in a vivid, natural modern opinion-column or storytelling voice (including realistic spoken dialogue, emotional nuance, and everyday slang — never stiff textbook prose), and tag any casual/strong slang entry in the expandable glossary with its triple prudence light (`🟢🟢🟢`, `🟡🟡🟡`, or `🔴🔴🔴`).
3. MANDATORY RANDOM VOCABULARY INCLUSION: Naturally weave **ALL** of the {len(selected_vocab)} randomly selected terms listed above into the article (using their exact meaning and proper collocations). Do NOT swap them out for other words from outside the list!
4. Include ONLY 2 or 3 new bonus C1 expressions/words.
5. GRAMMAR STRUCTURES LIMIT: If `LEARNED GRAMMAR STRUCTURES BANK` has items, select 1 or 2 grammar structures from it and naturally apply each in a sentence within the article.
6. Highlight ONLY the {len(selected_vocab)} selected bank terms, the 2–3 bonus words, and the applied grammar structures using `<b><u>normal natural capitalization</u></b>` (bold and underlined — NEVER put them in ALL CAPS! Only capitalize the first letter if it begins a sentence or is a proper noun).
7. LENGTH REQUIREMENT: Write 500–600 words across 4–6 rich, well-developed paragraphs.
8. In `formatted_html`:
   - ALWAYS leave a blank line (`\\n\\n`) between the header fields, between every paragraph, and before the expandable glossary so text never looks glued together:
     📖 <b>DAILY CONTEXT READING</b>

     🌍 <b>TOPIC:</b> <code>[Short Topic Name]</code>

     📌 <b>TITLE:</b> <b>[Article Title in UPPERCASE]</b>

     [Paragraph 1]

     [Paragraph 2 ...]
   - Highlight target terms in `<b><u>bold and underlined</u></b>` keeping natural sentence capitalization (NEVER ALL CAPS inside the paragraphs!).
   - End with an expandable glossary separated by a blank line:
     `<blockquote expandable><b>STUDY NOTES IN THIS ARTICLE (tap to open):</b>\n\n<b>FROM YOUR VOCABULARY BANK:</b>\n• <b>TERM:</b> [Significado en español]\n\n<b>NEW IN THIS ARTICLE:</b>\n• <b>TERM:</b> [Significado en español]\n\n<b>GRAMMAR STRUCTURES APPLIED:</b>\n• <b>[Structure Name]:</b> "[Sentence from article]" — [Breve interpretación en español]</blockquote>`
   - Use ONLY valid Telegram HTML tags (`<b>`, `<u>`, `<i>`, `<code>`, `<blockquote>`, `<blockquote expandable>`). NO Markdown.
9. In `plain_text_for_audio`:
   - Provide clean plain text of the title and the paragraphs ONLY (no HTML tags, no emojis, no glossary) for Text-to-Speech.
10. In `comprehension_questions`:
   - Generate **3 multiple-choice reading comprehension questions in English** calibrated at a comfortable **B2+ / accessible C1 difficulty (~15% easier than dense C1/C2 exam traps)** testing understanding of the article's clear main ideas, stated reasons, and key facts.
   - DIFFICULTY & CLARITY RULES:
     * Ask direct, concise questions in natural English — avoid tricky phrasing, double negatives, obscure micro-details, or hyper-subtle academic traps.
     * Keep answer options shorter, clear, and meaningfully distinct so the 3 wrong options are plausible yet clearly separable from the right answer (avoid nearly identical look-alike distractors).
   - Each item must have:
     * `question`: clear, direct question in English.
     * `options`: array of **4 clear, distinct answer choices** (plain English text WITHOUT "A)", "B)" prefixes).
     * `correct_index`: integer `0`, `1`, `2`, or `3` — vary positions across the 3 questions so the right answer isn't always index 0!
     * `explanation`: concise 1–2 sentence English explanation citing the article detail that confirms the correct answer.
"""
        raw = self._call_gemini(prompt, response_schema=READING_SCHEMA)
        result = self._extract_json(raw)
        if not isinstance(result, dict):
            result = {}
        result["chosen_topic"] = chosen_topic
        result["selected_terms"] = selected_term_names
        return result

    # -------------------------------------------------------------------------
    # 7B. Lección Explicativa de Estructura Gramatical (/grammar — Sin evaluación)
    # -------------------------------------------------------------------------
    def generate_grammar_lesson(self, grammar_topic: str) -> dict[str, Any]:
        """
        Investiga y explica de forma clara y limpia una estructura gramatical solicitada
        por el usuario (/grammar), con ejemplos en inglés y su interpretación en español
        oculta con <tg-spoiler> en burbujas individuales para revelar al tocar.
        NO evalúa ni exige respuesta.
        """
        prompt = f"""
The user wants to learn this English grammar structure: "{grammar_topic}".

Create a clear, practical, minimalist masterclass in Telegram HTML (`formatted_html`).
RULES:
- Use BOLD and UPPERCASE for headings, minimal emojis, clean spacing.
- Explain how it works in clear English, and for each example provide its exact **SPANISH INTERPRETATION** wrapped inside `<tg-spoiler><b>...</b></tg-spoiler>`.
- Put `<!-- SPLIT -->` between the explanation and each example so that in Telegram each example's `<tg-spoiler>` Spanish interpretation unblurs individually when tapped!
- DO NOT ask any quiz or practice question at the end—this is 100% explanatory and will be reinforced in future Readings.

Follow this EXACT visual template for `formatted_html` (ALWAYS leaving blank lines `\\n\\n` between every section and box):

📐 <b>GRAMMAR MASTERCLASS</b>

📌 <b>STRUCTURE:</b> <b><u>[NAME OF STRUCTURE IN CAPS]</u></b>

⚙️ <b>1. FORMULA &amp; STRUCTURE:</b>

<code>[Clear step-by-step formula, e.g., If + Past Perfect , would + base verb]</code>

🎯 <b>2. WHEN &amp; HOW TO USE IT:</b>

[Clear, concise explanation in English of what it expresses and when native speakers use it]
<!-- SPLIT -->
💬 <b>EXAMPLE 1 (EVERYDAY LIFE CONTEXT):</b>

<blockquote>"[Natural English sentence with the <b><u>KEY GRAMMAR PART</u></b> bolded and underlined]"</blockquote>

🇪🇸 <b>SPANISH INTERPRETATION (tap to reveal):</b>

<tg-spoiler><b>"[Traducción exacta en español]"</b> — [1 línea explicando por qué se interpreta así en español]</tg-spoiler>
<!-- SPLIT -->
💬 <b>EXAMPLE 2 (REAL-LIFE / STORYTELLING CONTEXT):</b>

<blockquote>"[Second natural English sentence with the <b><u>KEY GRAMMAR PART</u></b> bolded and underlined]"</blockquote>

🇪🇸 <b>SPANISH INTERPRETATION (tap to reveal):</b>

<tg-spoiler><b>"[Traducción exacta en español]"</b> — [1 línea explicando el matiz en español]</tg-spoiler>
<!-- SPLIT -->
💬 <b>EXAMPLE 3 (COMMON VARIATION):</b>

<blockquote>"[Third natural English sentence with the <b><u>KEY GRAMMAR PART</u></b> bolded and underlined]"</blockquote>

🇪🇸 <b>SPANISH INTERPRETATION (tap to reveal):</b>

<tg-spoiler><b>"[Traducción exacta en español]"</b> — [1 línea explicando el matiz en español]</tg-spoiler>

<i>Saved to your Grammar Bank — the AI will naturally weave this structure into your upcoming Daily Readings!</i>
"""
        raw = self._call_gemini(prompt, response_schema=GRAMMAR_LESSON_SCHEMA)
        return self._extract_json(raw)

    # -------------------------------------------------------------------------
    # 8. Reto Semanal de Escritura Exigente (1 vez por semana o /write)
    # -------------------------------------------------------------------------
    def generate_weekly_writing_challenge(
        self,
        learned_terms: list[dict[str, Any]],
        custom_queued_words: list[str] | None = None,
        top_errors: list[dict[str, Any]] | None = None,
    ) -> tuple[str, list[str]]:
        """
        Genera el reto semanal de escritura corta con 4 temas generales y cotidianos a elegir,
        integrando vocabulario del usuario y manteniendo evaluación gramatical estricta.
        """
        chosen_options = random.sample(WRITING_TOPICS, min(4, len(WRITING_TOPICS)))
        vocab_pool: list[dict[str, str]] = []
        existing_lower: set[str] = set()
        for qw in custom_queued_words or []:
            clean_qw = str(qw or "").strip()
            if clean_qw and clean_qw.lower() not in existing_lower:
                vocab_pool.append({"term": clean_qw, "meaning": "", "collocations": ""})
                existing_lower.add(clean_qw.lower())

        def _score_writing_candidate(rec: dict[str, Any]) -> tuple[int, int, float]:
            is_weak = 1 if (rec.get("is_leech") or rec.get("user_flagged_hard") or int(rec.get("weakness_streak", 0) or 0) > 0) else 0
            revs = int(rec.get("reviews_count", 0) or 0)
            return (is_weak, -min(revs, 6), random.random())

        ranked_terms = sorted(
            [t for t in learned_terms if str(t.get("term", "")).strip()],
            key=_score_writing_candidate,
            reverse=True,
        )
        for t in ranked_terms:
            t_name = str(t.get("term", "")).strip()
            if t_name.lower() in existing_lower:
                continue
            vocab_pool.append(
                {
                    "term": t_name,
                    "meaning": t.get("meaning", ""),
                    "primary_context": t.get("primary_context", ""),
                    "other_context": t.get("other_context", ""),
                    "collocations": t.get("collocations", ""),
                }
            )
            existing_lower.add(t_name.lower())
            if len(vocab_pool) >= 14:
                break

        terms_info = json.dumps(vocab_pool, ensure_ascii=False)
        options_info = json.dumps(chosen_options, ensure_ascii=False)
        errors_info = json.dumps(top_errors or [], ensure_ascii=False)

        prompt = f"""
Create the "✍️ <b>WEEKLY WRITING CHALLENGE (GRAMMAR & STYLE FOCUS)</b>" in clean Telegram HTML inside `formatted_html`, and return the EXACT 4–6 terms you featured inside `suggested_terms`.

4 ACCESSIBLE GENERAL LIFE TOPIC IDEAS TO OFFER THE USER (DO NOT add technical/software/corporate-meeting jargon):
{options_info}

CURATED VOCABULARY CANDIDATES (weak + queued + active bank):
{terms_info}

RECURRING L1-SPANISH ERROR PATTERNS TO TARGET:
{errors_info}

RULES:
- Clean emojis per section, BOLD UPPERCASE headings, and ALWAYS leave a real blank line between every section and every option so text never looks glued together (NEVER print literal `\\n` or `/nn` characters!).
- IMPORTANT — NO QUOTE BOXES FOR OPTIONS: Present **4 vivid, varied, engaging topic choices** in clean plain text (DO NOT wrap the options inside `<blockquote>` boxes!) using this exact clean format:

🌍 <b>OPTION A:</b> <i>[Concise, inviting prompt aligned with Option 1 &amp; suggested vocab]</i>

🌍 <b>OPTION B:</b> <i>[Concise, inviting prompt aligned with Option 2 &amp; suggested vocab]</i>

🌍 <b>OPTION C:</b> <i>[Concise, inviting prompt aligned with Option 3 &amp; suggested vocab]</i>

🌍 <b>OPTION D:</b> <i>[Concise, inviting prompt aligned with Option 4 &amp; suggested vocab]</i>

  Tell the user they can pick **WHICHEVER ONE THEY PREFER** (or write about any topic of their own choice!).
- From the curated vocabulary candidates above, choose ONLY 4–6 terms whose real contexts genuinely fit those 4 options cleanly (prefer versatile expressions, or make sure one of the 4 options naturally fits any specialized term's real domain!) listed cleanly with `• <b><u>TERM</u></b> — <tg-spoiler>[concise Spanish meaning]</tg-spoiler>` (NO `<blockquote>` boxes!). Copy those exact 4–6 chosen term strings into `suggested_terms`.
- Ask the user to write **one cohesive 4–6 sentence paragraph** on their chosen option using at least **2–3 suggested terms**, natural connectors, and clean grammar (watching out for any recurring pattern listed above if non-empty).
- Mention clearly that feedback will cover **✅ What you did well**, **❌ What to fix**, and **💡 Suggestions &amp; C1 Upgrade**.
- Use ONLY Telegram HTML (`<b>`, `<u>`, `<i>`, `<code>`, `<tg-spoiler>`). DO NOT use `<blockquote>` in this prompt.
"""
        raw = self._call_gemini(prompt, response_schema=WEEKLY_WRITING_SCHEMA)
        parsed = self._extract_json(raw)
        html_msg = str(parsed.get("formatted_html") or "").strip() if isinstance(parsed, dict) else str(raw).strip()
        suggested_raw = parsed.get("suggested_terms") if isinstance(parsed, dict) else []
        suggested_clean: list[str] = []
        seen_sug: set[str] = set()
        for item in suggested_raw or []:
            s = str(item or "").strip()
            if s and s.lower() not in seen_sug:
                seen_sug.add(s.lower())
                suggested_clean.append(s)
        if not suggested_clean:
            suggested_clean = [c["term"] for c in vocab_pool[:6] if c.get("term")]
        return html_msg, suggested_clean[:8]

    def evaluate_weekly_writing(
        self,
        user_text: str | None,
        audio_bytes: bytes | None,
        active_challenge: dict[str, Any],
        known_terms: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """
        Evaluación rigurosa para el Reto Semanal de Escritura:
        Organizada con emojis claros (Qué hiciste bien, Qué corregir y Sugerencias + Versión C1)
        y saltos de línea entre cada bloque.
        """
        lt_matches = self._check_with_languagetool(user_text) if user_text else []
        challenge_context = json.dumps(active_challenge, ensure_ascii=False)
        user_input_section = f"\nUSER WRITING SUBMISSION:\n{user_text}" if user_text else ""
        lt_section = (
            f"\nLANGUAGETOOL DETERMINISTIC CHECKS (en-US, motherTongue=es):\n{json.dumps(lt_matches, ensure_ascii=False)}\n"
            "Verify these deterministic catches cleanly (report genuine spelling/grammar/collocation errors in `What to fix` and `error_patterns`; ignore harmless proper nouns)."
            if lt_matches
            else ""
        )

        prompt = f"""
You are evaluating the user's **WEEKLY WRITING CHALLENGE**. Be rigorous with grammar, connectors, prepositions, and natural C1 style, while keeping the feedback super clean, organized with emojis, concise, and with a blank line (`\\n\\n`) between every section.

CHALLENGE CONTEXT:
{challenge_context}
{user_input_section}
{lt_section}

Rules:
0. VALID ATTEMPT CHECK (`is_valid_attempt`): If the submission is empty, silent audio, noise, a 1-2 word accidental text, or clearly does not attempt the writing challenge at all, set `is_valid_attempt: false`, `evaluations: []`, `writing_metrics: null`, and NEVER invent a response or grade it! Set `is_valid_attempt: true` whenever they genuinely attempted the writing exercise.
1. Format `feedback_message` in clean, concise Telegram HTML (`<b>`, `<u>`, `<i>`, `<code>`, `<blockquote>` ONLY — NO Markdown, zero bloat, blank line between EVERY section):

✍️ <b>WEEKLY WRITING EVALUATION</b>

✅ <b>WHAT YOU DID WELL:</b>

• [Concise bullet 1 on strong vocabulary, connectors, or natural phrasing]

• [Optional bullet 2 separated by a blank line]

❌ <b>WHAT TO FIX:</b>

• [Concise bullet 1 showing `<code>Mistake</code> ➔ <code>Correction</code> (brief reason)` — or `• No errors detected!` if spotless]

• [Optional bullet 2 separated by a blank line]

[ONLY INCLUDE IF THE SUBMISSION INVOLVES SLANG, STRONG EMOTION/VENTING, DATING/INTIMACY, TEASING/INSULTS, OR A REGISTER/TONE MISMATCH — OTHERWISE OMIT COMPLETELY:]
🚦 <b>SOCIAL NUANCE &amp; PRUDENCE:</b>

• [1 concise tone/register calibration note: how it lands with native readers and safer/punchier alternatives]

💡 <b>SUGGESTIONS &amp; C1 UPGRADE:</b>

• [Concise style, connector, or cohesion tip]

<blockquote>[Polished C1 version of their paragraph with target terms in <b><u>UPPERCASE</u></b>]</blockquote>

Set `next_step_prompt` to null. In `evaluations`, mark each target term they used with `passed: true`/`false` and FSRS `rating` (`1..4`). Extract any L1-Spanish transfer mistakes into `error_patterns`. Set `pronunciation_notes` to null unless audio was sent.
"""
        raw = self._call_gemini(prompt, audio_bytes=audio_bytes, response_schema=EVALUATION_SCHEMA)
        parsed = self._extract_json(raw)
        if isinstance(parsed, dict):
            if audio_bytes is not None and not user_text and not lt_matches and parsed.get("is_valid_attempt", True):
                transcript_str = str(parsed.get("transcription") or "").strip()
                if transcript_str:
                    lt_matches = self._check_with_languagetool(transcript_str)
            parsed["languagetool_matches"] = lt_matches
        return parsed

    # -------------------------------------------------------------------------
    # 9. Entrenamiento de Fluidez Oral (/fluent — Nation's 4th Strand)
    # -------------------------------------------------------------------------
    def generate_fluency_challenge(
        self,
        fluency_terms: list[dict[str, Any]],
        *,
        recent_grammars: list[str] | None = None,
    ) -> tuple[str, list[str]]:
        """
        Genera un reto rápido de fluidez oral (45-60s de nota de voz continua) usando
        3 términos ya conocidos (con tema de vida abierto + sugerencia gramatical B2/C1 opcional).
        """
        term_names = [t.get("term", "") for t in fluency_terms if t.get("term")]
        terms_info = json.dumps(fluency_terms, ensure_ascii=False)
        ctx = self._pick_practice_context(1)[0]
        archetype = self._pick_challenge_archetype()
        grammar_sug = self._pick_grammar_suggestion(recent_grammars=recent_grammars)
        grammar_cue, grammar_starter = self._get_grammar_sync_info(grammar_sug)
        prompt = f"""
Create a clean, spacious, energizing "🎙️ <b>FLUENCY SPRINT (45–60s CONTINUOUS VOICE)</b>" in Telegram HTML using these FAMILIAR terms:
{terms_info}

OPTIONAL TOPIC SPARK (ONLY if all 3 terms are versatile — otherwise pick a simple, relatable real topic where ALL 3 terms fit effortlessly!): {ctx}
LOW-FRICTION PROMPT FORMAT: {archetype}
ASSIGNED OPTIONAL B2/C1 GRAMMAR SUGGESTION (USE THIS EXACT STRUCTURE): {grammar_sug}
GRAMMAR SYNC CUE (shape the simple speaking prompt so it NATURALLY invites `{grammar_sug}` while staying super easy to talk about for 45–60s!): {grammar_cue} (optional starter: `{grammar_starter}`)

CRITICAL FORMATTING RULES (Paul Nation's Fluency Strand):
- ALWAYS leave a blank line (`\\n\\n`) between EVERY section, term field, and `<blockquote>` box!
- SPOILER RULE: Wrap **ONLY** the concise Spanish meaning inside `<tg-spoiler><b>...</b></tg-spoiler>`. Keep Primary Context and Other Context VISIBLE (NOT hidden!) and separated by blank lines with emojis!
- Put `<!-- SPLIT -->` between the 3 familiar terms block and the speaking challenge block.
- For each of the 3 familiar terms, format cleanly:

<b>[N]. <u>TERM IN CAPS</u></b>  <code>/[IPA]/</code>

🇪🇸 <b>SPANISH MEANING:</b> <tg-spoiler><b>[ONLY concise Spanish meaning]</b></tg-spoiler>

🎯 <b>PRIMARY CONTEXT:</b> [Primary context — NOT hidden]

🔄 <b>OTHER CONTEXT:</b> [Other context/nuance — NOT hidden]

[ALWAYS INCLUDE THIS GEOGRAPHIC SCOPE LINE — NEVER OMIT:
- If generalized international English: `🌐 <b>GLOBAL ENGLISH:</b> Widely used &amp; understood worldwide (🇺🇸 🇬🇧 🇨🇦 🇦🇺).`
- If notably regional in 🇺🇸 US, 🇬🇧 UK, 🇦🇺 AU, 🇨🇦 CA, etc.: `🇺🇸🇬🇧 <b>REGIONAL USAGE:</b> [1 crisp English sentence starting with country flag emoji(s) saying where it's common vs less common]`]

[ONLY IF this term carries casual slang, dating/intimacy, raw venting/anger, banter, or taboo/offensive register (OMIT completely for neutral terms!):
🟢🟢🟢/🟡🟡🟡/🔴🔴🔴 <b>SOCIAL REGISTER &amp; PRUDENCE:</b> [1 crisp English sentence starting with TRIPLE emoji: 🟢🟢🟢 safe casual slang | 🟡🟡🟡 raw/venting — friends only | 🔴🔴🔴 insult/taboo — extreme caution]]

- Then after `<!-- SPLIT -->`, show the speaking prompt (open life-topic suggestion, NO rigid scripted roleplay! If the topic touches emotion, dating, venting, or banter, encourage matching authentic spoken tone and intonation):

🎙️ <b>FLUENCY SPRINT — STEP 1 OF 2 (4-3-2 METHOD)</b>  <code>[● ○]</code>
<code>───────────────</code>

🌍 <b>CONTEXT &amp; SCENARIO:</b> <b>[Vivid Scenario authentically fitting ALL 3 terms]</b> — <i>[1 concrete, engaging angle — NEVER generic 'weekend plans / relaxing' filler]</i>

✍️ <b>CHALLENGE:</b> <i>[Dynamic 1–2 line prompt following `{archetype}` around this scenario inviting a 45–60 second continuous voice note weaving in these familiar terms naturally. After feedback, Step 2 invites a tighter ~35–40s re-delivery applying the fixes!]</i>

🧩 <b>SUGGESTED GRAMMAR (OPTIONAL — NOT GRADED):</b> <code>{grammar_sug}</code>

📐 <b>HOW IT WORKS:</b> <i>[1 crisp sentence explaining how `{grammar_sug}` works and when natives use it]</i>

💬 <b>GRAMMAR EXAMPLES (6 varied uses — without target terms):</b>

<blockquote>"[Example 1 of {grammar_sug} WITHOUT using any of the 3 target terms]"</blockquote>

<blockquote>"[Example 2 of {grammar_sug} WITHOUT using any of the 3 target terms]"</blockquote>

<blockquote>"[Example 3 of {grammar_sug} WITHOUT using any of the 3 target terms]"</blockquote>

- Use ONLY Telegram HTML (`<b>`, `<u>`, `<i>`, `<code>`, `<tg-spoiler>`, `<blockquote>`).
"""
        html_msg = self._ensure_grammar_examples(self._call_gemini(prompt), grammar_sug)
        return html_msg, term_names

    def evaluate_fluency_voice(
        self,
        user_text: str | None,
        audio_bytes: bytes | None,
        active_challenge: dict[str, Any],
        duration_seconds: int = 0,
    ) -> dict[str, Any]:
        """
        Evalúa fluidez comunicativa + corrección estricta anti-fosilización (Método 4-3-2 en 2 pasos):
        - Paso 1/2: Detecta TODOS los errores reales de gramática/calcos/preposiciones/artículos y genera
          Paso 2 (re-entrega más rápida y limpia en 35–40s aplicando las correcciones).
        - Paso 2/2: Evalúa cuánto mejoraron la fluidez y las correcciones del Paso 1 y cierra la sesión.
        """
        safe_challenge = {
            k: v
            for k, v in (active_challenge or {}).items()
            if k not in ("deferred_cards", "deferred_audios", "deferred_references", "hidden_cards")
        }
        cur_step = int(safe_challenge.get("step", 1))
        tot_steps = int(safe_challenge.get("total_steps", 2))
        challenge_context = json.dumps(safe_challenge, ensure_ascii=False)
        user_input_section = f"\nUSER TEXT INPUT:\n{user_text}" if user_text else ""
        dur_note = f"Audio duration: {duration_seconds} seconds." if duration_seconds > 0 else "Duration unavailable."
        lt_pre = self._check_with_languagetool(user_text) if user_text else []
        lt_note = (
            f"\nLANGUAGETOOL CHECKS:\n{json.dumps(lt_pre, ensure_ascii=False)}"
            if lt_pre
            else ""
        )

        if cur_step < tot_steps:
            step_next_rule = """6. **4-3-2 RE-DELIVERY (`next_step_prompt`):** Because this is Step 1 of 2, generate `next_step_prompt` in crisp Telegram HTML inviting the learner to re-tell the **SAME core story/idea in ~35–40 seconds** smoothly while actively fixing the exact 2–3 slips you flagged in `❌ WHAT TO FIX`:

🔄 <b>4-3-2 RE-DELIVERY — STEP 2 OF 2</b>  <code>[● ●]</code>
<code>───────────────</code>

🎯 <b>YOUR FIX CHECKLIST (apply while speaking faster &amp; smoother):</b>

• [Short target fix 1, e.g., <code>in trouble</code> (not <i>in troubles</i>)]

• [Short target fix 2]

🎙️ <i>Record a tighter 35–40s voice note telling the same idea cleanly without pausing to translate (or tap 🏁 Finish if done).</i>"""
        else:
            step_next_rule = "6. This is the FINAL step (Step 2 of 2 — 4-3-2 Re-Delivery). Compare briefly how much cleaner/smoother their re-delivery sounded compared to Step 1, and set `next_step_prompt` to null."

        prompt = f"""
Evaluate the user's **FLUENCY SPRINT (Step {cur_step} of {tot_steps})** submission — balancing encouragement for spoken flow with **STRICT, HONEST C1 ANTI-FOSSILIZATION FEEDBACK**.

CHALLENGE CONTEXT:
{challenge_context}
{dur_note}
{user_input_section}{lt_note}

CRITICAL ANTI-FOSSILIZATION RULES:
0. VALID ATTEMPT CHECK (`is_valid_attempt`): If audio is silent, background noise, empty, a 1-word accidental mic tap, or unrelated filler, OR if text does not attempt the prompt at all, set `is_valid_attempt: false`, `transcription: ""`, `evaluations: []`, `writing_metrics: null`, and NEVER invent a transcript! Set `is_valid_attempt: true` whenever they genuinely attempted an English response.
1. Transcribe ONLY what the user actually said in `transcription` (verbatim — DO NOT silently auto-correct grammar mistakes in the transcript!).
2. **NO SYCOPHANCY / ZERO FREE PASSES:** Carefully inspect the verbatim transcript for real L1-Spanish fossilization errors:
   - Uncountable plurals (`in troubles` ➔ `in trouble`, `some times off` ➔ `some time off`, `advices` ➔ `advice`)
   - Indirect question word order (`what are you doing` after *about/know/wonder* ➔ `what you are doing`)
   - Adjective vs verb/noun forms (`always worry` ➔ `always worried`, `are you interest` ➔ `are you interested`)
   - Missing articles (`a/an/the`), wrong prepositions (`asked to X` ➔ `asked X`), broken comparatives/auxiliaries (`is being be interesting than` ➔ `is more interesting than`)
   - **NEVER** write "No major errors detected" if ANY real grammar, collocation, article, or preposition error occurred! List the top 2–4 concrete `<code>Mistake</code> ➔ <code>Correction</code> (brief reason)` bullets cleanly.
3. OPTIONAL SUGGESTED GRAMMAR CHECK:
   - If used WELL: set `grammar_bonus_used: true` and INCLUDE `🧩 <b>SUGGESTED GRAMMAR:</b>` praising it.
   - If attempted with an ERROR: set `grammar_bonus_used: false` and INCLUDE `🧩 <b>SUGGESTED GRAMMAR:</b>` fixing it (NEVER penalize FSRS!).
   - If NOT attempted at all: set `grammar_bonus_used: false` and **COMPLETELY OMIT `🧩 <b>SUGGESTED GRAMMAR:</b>` — DO NOT MENTION IT AT ALL!**
4. HONEST FSRS RATINGS (`evaluations`):
   - `rating: 4` (Easy) **ONLY** if the target term AND its surrounding sentence were genuinely idiomatic and clean.
   - `rating: 3` (Good) if the target term was used accurately despite minor unrelated grammar slips.
   - `rating: 2` (Hard) if the target term was awkward/hesitant or had a collocation/preposition slip (`passed: true`).
   - `rating: 1` (Again) if misused (`passed: false`).
5. Populate `error_patterns` using ONLY these exact 6 canonical category names: `syntax_calque`, `verb_collocation`, `article_usage`, `preposition_transfer`, `false_friend`, `tense_aspect`.
6. Format `feedback_message` CLEAN, ORGANIZED WITH EMOJIS, CONCISE, AND WITH A BLANK LINE (`\\n\\n`) BETWEEN EVERY SECTION AND BULLET (Telegram HTML `<b>`, `<u>`, `<i>`, `<code>`, `<blockquote>`):

🎙️ <b>FLUENCY SPRINT FEEDBACK — STEP {cur_step}/{tot_steps}</b>

✅ <b>WHAT YOU DID WELL:</b>

• [Crisp bullet 1 on speaking pace/WPM, automaticity, or target terms used naturally]

• [Optional bullet 2]

❌ <b>WHAT TO FIX:</b>

• [Concrete `<code>Mistake</code> ➔ <code>Correction</code> (brief reason)` — list up to 4 real errors; ONLY write `• Clean delivery — no grammar errors detected!` if the transcript is genuinely error-free!]

[ONLY INCLUDE IF THE USER ACTUALLY ATTEMPTED THE SUGGESTED GRAMMAR — OTHERWISE OMIT COMPLETELY:]
🧩 <b>SUGGESTED GRAMMAR:</b>

• [Recognize good use OR fix the attempt]

[ONLY INCLUDE IF AUDIO REVEALED A CONCRETE ES➔EN PRONUNCIATION ISSUE:]
🎙️ <b>PRONUNCIATION:</b>

• [1 short ES➔EN pronunciation tip]

💡 <b>SUGGESTIONS &amp; C1 SPOKEN UPGRADE:</b>

• [1 concise speaking tip for smoother rhythm or natural connectors]

<blockquote>"[1 polished, natural spoken C1 sentence expressing their main point]"</blockquote>

{step_next_rule}
"""
        raw = self._call_gemini(prompt, audio_bytes=audio_bytes, response_schema=EVALUATION_SCHEMA)
        parsed = self._extract_json(raw)
        if isinstance(parsed, dict):
            tx = str(parsed.get("transcription") or user_text or "").strip()
            parsed["languagetool_matches"] = lt_pre if (user_text and lt_pre) else (
                self._check_with_languagetool(tx) if tx else []
            )
        return parsed

    # -------------------------------------------------------------------------
    # 10. Shadowing, Fonética Contrastiva ES -> EN & Trabalenguas Tácticos (/shadow)
    # -------------------------------------------------------------------------
    _SHADOWING_PHONETIC_TRAPS: list[tuple[str, str]] = [
        ("TH sounds (/θ/ & /ð/ vs /t/, /d/, /s/)", "Tip of the tongue lightly between the teeth — never stop it like a Spanish 't' or 'd'."),
        ("V vs B contrast (/v/ vs /b/)", "Top front teeth gently touch the lower lip for /v/ with vibration; lips only close for /b/."),
        ("Tense /iː/ vs Lax /ɪ/ (leave/live, cheap/chip, sheep/ship)", "Smile slightly and hold /iː/; keep jaw relaxed and super short for /ɪ/."),
        ("Final consonant clusters (-sts, -sks, -ths, -ed)", "Release every final consonant cleanly without dropping the ending or adding an extra vowel."),
        ("English /ɹ/ + American Flap /ɾ/ (rural, really, better, water)", "Curl the tongue tip back without touching the roof for /ɹ/; tap lightly for /ɾ/."),
        ("Initial S+consonant (sp-, st-, sk-, sm-, sl-)", "Start directly with a hissing /s/ — NEVER insert an 'e-' before it (speak, NOT espeak)."),
    ]

    def generate_shadowing_exercise(self, target_terms: list[dict[str, Any]]) -> dict[str, Any]:
        """
        Genera en 1 sola llamada una sesión progresiva en 4 pasos (2 Shadowing + 2 Trabalenguas):
        - Paso 1/4 (`step1_html` + `step1_audio_text`): 2–3 frases de Shadowing (Sonido Trampa A).
        - Paso 2/4 (`step2_html` + `step2_audio_text`): 2–3 frases de Shadowing (Sonido Trampa B).
        - Paso 3/4 (`step3_html` + `step3_audio_text`): Trabalenguas táctico #1 (Sonido Trampa A).
        - Paso 4/4 (`step4_html` + `step4_audio_text`): Trabalenguas táctico #2 (Sonido Trampa B).
        """
        terms_info = json.dumps(target_terms, ensure_ascii=False)
        schema = {
            "type": "OBJECT",
            "properties": {
                "step1_html": {"type": "STRING"},
                "step1_audio_text": {"type": "STRING"},
                "step2_html": {"type": "STRING"},
                "step2_audio_text": {"type": "STRING"},
                "step3_html": {"type": "STRING"},
                "step3_audio_text": {"type": "STRING"},
                "step4_html": {"type": "STRING"},
                "step4_audio_text": {"type": "STRING"},
                "target_terms": {"type": "ARRAY", "items": {"type": "STRING"}},
            },
            "required": [
                "step1_html",
                "step1_audio_text",
                "step2_html",
                "step2_audio_text",
                "step3_html",
                "step3_audio_text",
                "step4_html",
                "step4_audio_text",
                "target_terms",
            ],
        }
        ctx1, ctx2 = (self._pick_practice_context(2) + ["Everyday life"])[:2]
        (trap1_name, trap1_tip), (trap2_name, trap2_tip) = random.sample(self._SHADOWING_PHONETIC_TRAPS, 2)
        prompt = f"""
Create a focused, spacious 4-STEP (2 Shadowing + 2 Tongue Twisters) "🗣️ <b>SHADOWING &amp; TONGUE TWISTER DRILL (ES ➔ EN)</b>" in Telegram HTML.
Incorporate 1–2 of these vocabulary terms naturally if possible:
{terms_info}

PHONETIC TRAP A (Steps 1 &amp; 3): {trap1_name} | Cue: {trap1_tip}
PHONETIC TRAP B (Steps 2 &amp; 4): {trap2_name} | Cue: {trap2_tip}
EVERYDAY CONTEXT 1 (Step 1 — optional spark; if you weave in a specialized target term, adapt the sentence to THAT term's real domain!): {ctx1}
EVERYDAY CONTEXT 2 (Step 2 — optional spark; if you weave in a specialized target term, adapt the sentence to THAT term's real domain!): {ctx2}

Rules (ALWAYS leave a blank line `\\n\\n` between EVERY section and EVERY `<blockquote>` box; use ONLY Telegram HTML `<b>`, `<u>`, `<i>`, `<code>`, `<blockquote>`):

1. `step1_html` — **STEP 1 OF 4 ONLY (Shadowing Set 1 — Trap A)**:
   - Header: `🗣️ <b>SHADOWING DRILL — STEP 1 OF 4</b>  <code>[● ○ ○ ○]</code>\\n<code>───────────────</code>`
   - `🎯 <b>FOCUS SOUND 1:</b>` `{trap1_name}` (with IPA) + brief mouth/tongue cue (`{trap1_tip}`).
   - Provide **2–3 short, natural everyday sentences** rooted in `{ctx1}` (numbered 1, 2, 3), each in its OWN `<blockquote>...</blockquote>` box, marking primary stressed syllables in <b>CAPS</b> or linking clues in <i>italics</i> (plus optional brief tone tag like <i>[warm]</i>, <i>[playful]</i>, <i>[frustrated]</i> when natural).
   - Footer: `<i>Listen to the audio below 2–3 times, then record 1 voice note repeating these lines to unlock Step 2!</i>`
   - `step1_audio_text`: ONLY clean plain English text of Step 1's sentences (no HTML, no labels).

2. `step2_html` — **STEP 2 OF 4 ONLY (Shadowing Set 2 — Trap B)**:
   - Header: `🗣️ <b>SHADOWING DRILL — STEP 2 OF 4</b>  <code>[● ● ○ ○]</code>\\n<code>───────────────</code>`
   - `🎯 <b>FOCUS SOUND 2:</b>` `{trap2_name}` (with IPA) + brief mouth/tongue cue (`{trap2_tip}`).
   - Provide **2–3 short, natural everyday sentences** rooted in `{ctx2}` (numbered 1, 2, 3), each in its OWN `<blockquote>...</blockquote>` box, marking stressed syllables in <b>CAPS</b> or linking in <i>italics</i>. Include a fun <b>🎭 Tone Flip</b> cue on the last sentence (e.g., <i>[say it sarcastically OR warmly]</i>) so the user practices emotional intonation!
   - Footer: `<i>Listen to the audio below 2–3 times, then record 1 voice note repeating these lines to unlock the Tongue Twisters (Steps 3 &amp; 4)!</i>`
   - `step2_audio_text`: ONLY clean plain English text of Step 2's sentences.

3. `step3_html` — **STEP 3 OF 4 ONLY (Tongue Twister #1 — Trap A)**:
   - Header: `👅 <b>TONGUE TWISTER #1 — STEP 3 OF 4</b>  <code>[● ● ● ○]</code>\\n<code>───────────────</code>`
   - `🎯 <b>ARTICULATION FOCUS:</b>` `{trap1_name}` — `{trap1_tip}`.
   - Provide **1 fresh, punchy, adult C1 tactical tongue twister** (10–18 words, NO childish classics like Peter Piper or seashells) inside its OWN `<blockquote>...</blockquote>` box packed with `{trap1_name}`.
   - Footer: `<i>Listen to the tongue twister audio below, practice it 2–3 times, then send 1 voice note replicating it clearly!</i>`
   - `step3_audio_text`: ONLY clean plain English text of Tongue Twister #1.

4. `step4_html` — **STEP 4 OF 4 ONLY (Tongue Twister #2 — Trap B)**:
   - Header: `👅 <b>TONGUE TWISTER #2 — STEP 4 OF 4</b>  <code>[● ● ● ●]</code>\\n<code>───────────────</code>`
   - `🎯 <b>ARTICULATION FOCUS:</b>` `{trap2_name}` — `{trap2_tip}`.
   - Provide **1 fresh, punchy, adult C1 tactical tongue twister** (10–18 words, NO childish classics) inside its OWN `<blockquote>...</blockquote>` box packed with `{trap2_name}`.
   - Footer: `<i>Final step! Listen to the audio below, then record 1 voice note replicating this tongue twister clearly and smoothly!</i>`
   - `step4_audio_text`: ONLY clean plain English text of Tongue Twister #2.

5. `target_terms`: list the vocabulary term(s) woven in (or `[]`).
"""
        raw = self._call_gemini(prompt, response_schema=schema)
        return self._extract_json(raw)

    def evaluate_shadowing_voice(
        self,
        user_text: str | None,
        audio_bytes: bytes | None,
        active_challenge: dict[str, Any],
    ) -> dict[str, Any]:
        """Evalúa el paso activo de Shadowing (Pasos 1–2: Shadowing | Pasos 3–4: Trabalenguas fonéticos)."""
        safe_challenge = {
            k: v
            for k, v in active_challenge.items()
            if k not in ("deferred_cards", "deferred_audios", "deferred_references")
        }
        cur_step = int(safe_challenge.get("step", 1))
        tot_steps = int(safe_challenge.get("total_steps", 4))
        is_twister_step = (tot_steps >= 4 and cur_step >= 3) or (tot_steps == 2 and cur_step >= 2)
        stage_title = (
            f"TONGUE TWISTER FEEDBACK (STEP {cur_step}/{tot_steps})"
            if is_twister_step
            else f"SHADOWING FEEDBACK (STEP {cur_step}/{tot_steps})"
        )
        stage_target = (
            "the TONGUE TWISTER in `reference_text` (focus tightly on ES➔EN phoneme articulation, clarity, and rhythm)"
            if is_twister_step
            else "the SHADOWING target sentences in `reference_text` (focus on rhythm, stress, and target ES➔EN sounds)"
        )
        challenge_context = json.dumps(safe_challenge, ensure_ascii=False)
        user_input_section = f"\nUSER TEXT INPUT:\n{user_text}" if user_text else ""
        prompt = f"""
Evaluate the user's recording against {stage_target}.

CHALLENGE CONTEXT:
{challenge_context}
{user_input_section}

Rules:
0. VALID ATTEMPT CHECK (`is_valid_attempt`): If audio is silent, background noise, empty, a 1-word accidental mic tap, or unrelated text/audio that does not attempt the target lines, set `is_valid_attempt: false`, `transcription: ""`, `evaluations: []`, `writing_metrics: null`, and NEVER invent a transcript or mark it complete! Set `is_valid_attempt: true` whenever they genuinely attempted to say/write the target lines.
1. Transcribe ONLY what the user actually said in `transcription`.
2. In `evaluations`, keep `[]` unless a target vocabulary term was clearly practiced (`passed: true`, `rating: 3`).
3. Populate `pronunciation_notes` with concise ES➔EN feedback.
4. Format `feedback_message` CLEAN, ORGANIZED WITH EMOJIS, CONCISE, AND WITH A BLANK LINE (`\\n\\n`) BETWEEN EVERY SECTION (Telegram HTML `<b>`, `<u>`, `<i>`, `<code>`, `<blockquote>`):

{"👅" if is_twister_step else "🗣️"} <b>{stage_title}</b>

✅ <b>WHAT YOU DID WELL:</b>

• [Crisp bullet 1 on rhythm, stress, or target sounds nailed]

• [Optional bullet 2 on clarity/articulation]

❌ <b>WHAT TO FIX:</b>

• [Exact word/sound to adjust with IPA or stress guide like <code>COM-fort-a-ble</code> — or `• Clean pronunciation across all lines!`]

💡 <b>SUGGESTIONS:</b>

• [1 practical mouth-position, vowel, or articulation tip for next time]

5. ALWAYS set `next_step_prompt` to null and `error_patterns` to `[]` (the bot automatically delivers the next step when applicable).
"""
        raw = self._call_gemini(prompt, audio_bytes=audio_bytes, response_schema=EVALUATION_SCHEMA)
        return self._extract_json(raw)

    # -------------------------------------------------------------------------
    # 11. Connected Speech Lab (/link — Linking, Weak Forms, Flapping, Elision, Assimilation)
    # -------------------------------------------------------------------------
    _CONNECTED_RULE_GUIDES: dict[str, dict[str, str]] = {
        "cv_linking": {
            "title": "Consonant ➔ Vowel Catenation",
            "desc": "Final consonants attach smoothly to the next word's starting vowel (e.g., 'pick it up' ➔ 'pi-ki-DUP').",
        },
        "weak_forms": {
            "title": "Weak Forms & Schwa Reduction (/ə/)",
            "desc": "Function words (to, for, of, can, have, are) shrink to quick /ə/ syllables so stressed content words stand out.",
        },
        "flapping": {
            "title": "American /ɾ/ T-Flapping Across Words",
            "desc": "Intervocalic /t/ or /d/ between words turns into a quick tap like Spanish soft 'r' (e.g., 'put it on' ➔ 'pu-di-DON').",
        },
        "elision": {
            "title": "Cluster & Pronoun Elision",
            "desc": "Weak /t/, /d/, or /h/ drops inside consonant clusters and fast pronouns (e.g., 'ask him' ➔ 'as-KIM', 'must be' ➔ 'mus-BE').",
        },
        "assimilation": {
            "title": "Coalescent Assimilation (/t+j/ ➔ ch, /d+j/ ➔ j)",
            "desc": "Adjacent /t,d/ + /j/ ('you/your') blend smoothly (e.g., 'did you' ➔ 'DI-juh', 'don't you' ➔ 'DOUN-chuh').",
        },
    }

    def generate_connected_speech_drill(
        self,
        target_terms: list[dict[str, Any]],
        focus_rule: str = "cv_linking",
    ) -> dict[str, Any]:
        """
        Genera un micro-entrenamiento (/link) de Connected Speech enfocado en 1 mecanismo específico:
        incluye audio rápido natural (+3%) + mapa visual oculto de enlaces para decodificación e imitación.
        """
        guide = self._CONNECTED_RULE_GUIDES.get(focus_rule, self._CONNECTED_RULE_GUIDES["cv_linking"])
        terms_info = json.dumps(target_terms, ensure_ascii=False)
        ctx = self._pick_practice_context(1)[0]
        schema = {
            "type": "OBJECT",
            "properties": {
                "formatted_html": {"type": "STRING"},
                "plain_text_for_audio": {"type": "STRING"},
                "sentences": {"type": "ARRAY", "items": {"type": "STRING"}},
                "target_terms": {"type": "ARRAY", "items": {"type": "STRING"}},
            },
            "required": ["formatted_html", "plain_text_for_audio", "sentences", "target_terms"],
        }
        prompt = f"""
Create a sharp, practical "🔗 <b>CONNECTED SPEECH LAB</b>" drill in Telegram HTML.

TARGET MECHANISM FOR TODAY:
- Rule ID: `{focus_rule}`
- Title: {guide['title']}
- Mechanics: {guide['desc']}
OPTIONAL CONTEXT SPARK (if you weave in a specialized vocabulary term below, adapt the sentence to THAT term's authentic domain instead of forcing an unrelated topic!): {ctx}

OPTIONAL VOCABULARY TO WEAVE IN NATURALLY (use 1–2 if they fit smoothly):
{terms_info}

REQUIREMENTS:
1. Write **2 ultra-natural spoken English sentences** (casual everyday North American English set in `{ctx}` — NOT office meetings or technical topics — 8–14 words each) packed with genuine examples of **{guide['title']}** (when `{ctx}` involves venting, dating, or friendly banter, embrace authentic fast spoken reductions like `whaddya`, `get outta here`, `gonna`, `kinda`, or `couldn't care less` where natural!).
2. In `formatted_html` (ALWAYS leave a blank line `\\n\\n` between EVERY section and box):
   - Header: `🔗 <b>CONNECTED SPEECH LAB</b>`
   - `⚙️ <b>MECHANISM:</b> <code>{guide['title']}</code>`
   - `📖 <b>HOW IT WORKS:</b>` 1 crisp line explaining the rule (`{guide['desc']}`).
   - Instruction BEFORE revealing text:
     `🎧 <i>Listen to the natural-speed audio below first without opening the spoiler! Then reply with either (a) what you heard (quick dictation) OR (b) a voice note imitating the exact connected flow—no robotic pauses between words.</i>`
   - Put the exact lines + **Phonetic Flow Map** INSIDE `<blockquote expandable><b>DECODE &amp; CONNECTED FLOW MAP (tap after listening):</b>\n\n...</blockquote>`:
     * Separate Sentence 1 and Sentence 2 with a blank line (`\\n\\n`), and for each show:
       1. Clean spelling sentence
       2. Connected flow transcription showing linked syllables in lowercase/hyphens &amp; stressed beats in CAPS (e.g., `Flow: We HAF-tuh pu-di-DOFF b'cuz-yuh DID-n't shou-WUP`)
       3. Quick bullet naming the 2–3 exact links/reductions (`put it off ➔ pu-di-DOFF`).
   - Use ONLY Telegram HTML tags (`<b>`, `<u>`, `<i>`, `<code>`, `<blockquote expandable>`). NO Markdown.
3. In `plain_text_for_audio`:
   - ONLY the clean plain English text of those 2 sentences separated by `" ... "` so neural TTS reads them with natural coarticulation and zero HTML/notes.
4. In `sentences`: array with the 2 exact plain English sentences.
5. In `target_terms`: array of target vocabulary term(s) used (or `[]`).
"""
        raw = self._call_gemini(prompt, response_schema=schema)
        parsed = self._extract_json(raw)
        if isinstance(parsed, dict):
            parsed["focus_rule"] = focus_rule
        return parsed

    # -------------------------------------------------------------------------
    # 12. Quiz Contextual de Vocabulario en Opción Múltiple (/quiz)
    # -------------------------------------------------------------------------
    def generate_contextual_vocab_quiz(
        self,
        candidate_terms: list[dict[str, Any]],
        distractor_pool: list[str] | None = None,
        num_questions: int = 10,
    ) -> list[dict[str, Any]]:
        """
        Genera un quiz rápido de opción múltiple (10 preguntas por defecto) con contextos cotidianos
        para reforzar vocabulario, colocaciones y detectar términos débiles sin tener que escribir.
        """
        if not candidate_terms:
            return []

        contexts = self._pick_practice_context(max(num_questions, 10))
        terms_info = json.dumps(
            [
                {
                    "term": t.get("term", ""),
                    "type": t.get("type", ""),
                    "meaning": t.get("meaning", ""),
                    "definition": t.get("definition", ""),
                    "primary_context": t.get("primary_context", ""),
                    "other_context": t.get("other_context", ""),
                    "collocations": t.get("collocations", ""),
                    "pronunciation": t.get("pronunciation", ""),
                    "weakness_streak": int(t.get("weakness_streak", 0) or 0),
                }
                for t in candidate_terms[: max(num_questions, 12)]
            ],
            ensure_ascii=False,
        )
        distractors_info = json.dumps(list(distractor_pool or [])[:20], ensure_ascii=False)
        schema = {
            "type": "OBJECT",
            "properties": {
                "questions": {
                    "type": "ARRAY",
                    "items": {
                        "type": "OBJECT",
                        "properties": {
                            "target_term": {"type": "STRING"},
                            "question": {"type": "STRING"},
                            "distractors": {
                                "type": "ARRAY",
                                "items": {"type": "STRING"},
                            },
                            "explanation": {"type": "STRING"},
                        },
                        "required": ["target_term", "question", "distractors", "explanation"],
                    },
                }
            },
            "required": ["questions"],
        }

        prompt = f"""
Create EXACTLY {num_questions} multiple-choice contextual vocabulary questions in English.

TARGET VOCABULARY TO TEST (test different terms across questions if multiple exist):
{terms_info}

DISTRACTOR POOL (prefer drawing plausible distractor terms from this list or the user's vocabulary above; if fewer than 3 fit, use natural B2/C1 English expressions of similar grammar category):
{distractors_info}

OPTIONAL REAL-WORLD CONTEXT SPARKS (ONLY for versatile general terms — for ANY term with a specific `primary_context` or `other_context` like cinema/blades, crime, sports, dating, or venting, ALWAYS match THAT term's authentic domain and NEVER force an unrelated topic!):
{json.dumps(contexts, ensure_ascii=False)}

STRICT RULES:
1. Each question MUST test ONE exact `target_term` from TARGET VOCABULARY TO TEST (keep the exact spelling of `target_term`).
2. `question`: Write a crisp, realistic 1–2 sentence scenario with `[ ___ ]` (or asking which term fits best in context) matched 100% to `target_term`'s real `primary_context` / `other_context` (NEVER force a specialized term into an awkward unrelated topic, and avoid boring 'weekend plans / relaxing' filler!). ONLY `target_term` should fit naturally with the grammar/collocation/tone.
   - CRITICAL: Make sure verb tense / form fits naturally or phrase the blank neutrally, and NEVER include `target_term` itself inside `question`.
3. `distractors`: Provide EXACTLY 3 plausible wrong options (distinct from `target_term` and from each other; never repeat the same meaning synonymously so there is ONE clear best answer!).
4. `explanation`: 1–2 crisp sentences explaining why `target_term` fits this context/collocation, plus its IPA/Spanish gloss in brackets at the end (e.g., `(/.../ — Spanish meaning)`) and a quick `🟢🟢🟢/🟡🟡🟡/🔴🔴🔴` social prudence cue ONLY if the term is casual slang, raw venting, or taboo/offensive.
"""
        raw = self._call_gemini(prompt, response_schema=schema)
        parsed = self._extract_json(raw)
        raw_qs = parsed.get("questions", []) if isinstance(parsed, dict) else []

        normalized: list[dict[str, Any]] = []
        valid_pool = [t.get("term", "").strip() for t in candidate_terms if t.get("term")] + list(distractor_pool or [])
        for item in raw_qs[:num_questions]:
            if not isinstance(item, dict):
                continue
            target_term = self._clean_plain_field(item.get("target_term", ""))
            q_text = self._clean_plain_field(item.get("question", ""))
            explanation = self._clean_plain_field(item.get("explanation", "")) or "Fits the collocation and everyday tone best."
            raw_d = [self._clean_plain_field(d) for d in (item.get("distractors") or []) if self._clean_plain_field(d)]
            # Deduplicate distractors cleanly while keeping 3 distinct wrong options
            seen = {target_term.lower()}
            distractors: list[str] = []
            for d in raw_d:
                if d.lower() not in seen:
                    seen.add(d.lower())
                    distractors.append(d)
                if len(distractors) == 3:
                    break
            if len(distractors) < 3:
                for fallback_term in valid_pool:
                    if fallback_term.lower() not in seen:
                        seen.add(fallback_term.lower())
                        distractors.append(fallback_term)
                    if len(distractors) == 3:
                        break
            if not target_term or not q_text or len(distractors) < 2:
                continue

            target_opt = self._sentence_case(target_term)
            options = [target_opt] + [self._sentence_case(d) for d in distractors[:3]]
            random.shuffle(options)
            correct_idx = options.index(target_opt)
            normalized.append(
                {
                    "target_term": target_term,
                    "question": self._sentence_case(q_text),
                    "options": options,
                    "correct_index": correct_idx,
                    "explanation": explanation,
                }
            )
        return normalized

    def generate_mixed_adaptive_quiz(
        self,
        candidate_terms: list[dict[str, Any]],
        distractor_pool: list[str] | None = None,
        top_errors: list[dict[str, Any]] | None = None,
        num_questions: int = 10,
    ) -> list[dict[str, Any]]:
        """
        Genera un circuito mixto adaptativo de 10 preguntas A-D sin redactar:
        Q1-Q3 Context Match | Q4-Q5 Preposition Snap | Q6-Q7 Spot the Trap (ES->EN)
        Q8-Q9 C1 Upgrade / Odd One Out | Q10 Leech Reinforcement Check.
        """
        if not candidate_terms:
            return []

        contexts = self._pick_practice_context(max(num_questions, 10))
        terms_info = json.dumps(
            [
                {
                    "term": t.get("term", ""),
                    "type": t.get("type", ""),
                    "meaning": t.get("meaning", ""),
                    "definition": t.get("definition", ""),
                    "primary_context": t.get("primary_context", ""),
                    "other_context": t.get("other_context", ""),
                    "collocations": t.get("collocations", ""),
                    "weakness_streak": int(t.get("weakness_streak", 0) or 0),
                    "is_leech": bool(t.get("is_leech", False)),
                }
                for t in candidate_terms[: max(num_questions, 12)]
            ],
            ensure_ascii=False,
        )
        distractors_info = json.dumps(list(distractor_pool or [])[:20], ensure_ascii=False)
        errors_info = json.dumps(top_errors or [], ensure_ascii=False)

        schema = {
            "type": "OBJECT",
            "properties": {
                "questions": {
                    "type": "ARRAY",
                    "items": {
                        "type": "OBJECT",
                        "properties": {
                            "question_kind": {"type": "STRING"},
                            "target_term": {"type": "STRING"},
                            "error_category": {"type": "STRING", "nullable": True},
                            "question": {"type": "STRING"},
                            "options": {
                                "type": "ARRAY",
                                "items": {"type": "STRING"},
                            },
                            "correct_index": {"type": "INTEGER"},
                            "explanation": {"type": "STRING"},
                        },
                        "required": ["question_kind", "target_term", "question", "options", "correct_index", "explanation"],
                    },
                }
            },
            "required": ["questions"],
        }

        prompt = f"""
Create EXACTLY {num_questions} varied interactive multiple-choice questions (4 options each) forming an **ADAPTIVE MIXED QUIZ** in everyday English.

TARGET VOCABULARY BANK (ordered by weakness/priority — Q10 MUST reinforce the #1 weakest term `{candidate_terms[0].get('term', '')}`):
{terms_info}

DISTRACTOR POOL:
{distractors_info}

USER'S ACTIVE L1-SPANISH ERROR PATTERNS (`error_bank`):
{errors_info}

OPTIONAL REAL-WORLD CONTEXT SPARKS (ONLY for versatile general terms — ALWAYS adapt each question to the target term's real `primary_context` / `other_context` and NEVER force a specialized term into an unrelated topic or repetitive 'weekend/relaxing' filler!):
{json.dumps(contexts, ensure_ascii=False)}

REQUIRED 10-QUESTION MIX CIRCUIT (CALIBRATION: COMFORTABLE B2+ / CLEAR C1 — NO TRICK QUESTIONS OR OBSCURE AMBIGUITY):
- Questions 1–3 (`question_kind: "context"`): Crisp 1-sentence everyday scenario (10–15 words) with `[ ___ ]` and a clear clue pointing to `target_term`. Distractors MUST have clearly different meanings (no near-synonym trickery!). `target_term` MUST match one term from TARGET VOCABULARY.
- Questions 4–5 (`question_kind: "prep_snap"`): Preposition / Particle / Collocation Snap! Short everyday sentence (under 14 words) with `[ ___ ]` for a clear, high-frequency particle or collocation of a `target_term` (including dating/emotional particles like `hit on` vs `hit it off`, `lead someone on`, `pissed off`, etc. when present in the bank; options are 4 distinct short prepositions/particles or phrases).
- Questions 6–7 (`question_kind: "spot_trap"`): **Spot the Natural Sentence (ES ➔ EN Trap)**! Prompt: `"Which sentence sounds 100% natural in English (free of Spanish transfer traps)?"` Give 4 short everyday sentences (under 12 words each): 3 have clear, recognizable L1-Spanish mistakes (e.g., `depend of`, `explain me`, missing `it` in `Is important`, false friend `actually/library`, wrong `the` before plural/abstract nouns) targeting `top_errors`, and EXACTLY 1 is cleanly natural. Set `error_category` to the tested trap category.
- Question 8 (`question_kind: "c1_upgrade"`): Give a simple everyday B1 sentence (e.g., `"We were very tired so we stayed home"` or a flat emotional line like `"I was very angry because he lied to me"`) and ask `"Which option upgrades this naturally using an authentic C1/native expression?"` with 4 clear options (only 1 fits the meaning accurately and naturally; make the 3 wrong options clearly off in meaning, tone, or awkward).
- Question 9 (`question_kind: "odd_one_out"`): Pick 1 `target_term` and ask `"In which situation or collocation does '<TERM>' NOT fit?"` with 4 short clear options (3 clearly natural uses, 1 obviously incompatible by meaning, grammar, OR social register — e.g., using raw banter/venting slang in a formal boss meeting).
- Question 10 (`question_kind: "leech_check"`): Final fair reinforcement challenge on `{candidate_terms[0].get('term', '')}` with a helpful everyday clue and 3 clearly distinct distractors.

CRITICAL RULES:
- Keep difficulty approachable and rewarding (~20% easier than hard exam traps: clear context clues, short sentences, zero tricky near-identical distractors).
- Each `options` array MUST have EXACTLY 4 distinct strings, and `correct_index` (0..3) MUST point to the exact single right answer!
- Write `question`, `options`, and `explanation` in PLAIN TEXT ONLY (NO HTML tags like `<b>`, `<i>`, `<code>`, `<u>`, or `<blockquote>`).
- Every `explanation` MUST be 1–2 crisp sentences explaining why the right answer works (and why the trap/wrong one fails) + Spanish meaning gloss if helpful.
"""
        raw = self._call_gemini(prompt, response_schema=schema)
        parsed = self._extract_json(raw)
        raw_qs = parsed.get("questions", []) if isinstance(parsed, dict) else []

        normalized: list[dict[str, Any]] = []
        valid_kinds = {"context", "prep_snap", "spot_trap", "c1_upgrade", "odd_one_out", "leech_check"}
        for item in raw_qs[:num_questions]:
            if not isinstance(item, dict):
                continue
            q_kind = str(item.get("question_kind", "context")).strip().lower()
            if q_kind not in valid_kinds:
                q_kind = "context"
            target_term = self._clean_plain_field(item.get("target_term", ""))
            error_cat = str(item.get("error_category") or "").strip().lower() or None
            q_text = self._clean_plain_field(item.get("question", ""))
            explanation = self._clean_plain_field(item.get("explanation", "")) or "Fits the natural everyday English pattern best."
            raw_opts = [self._clean_plain_field(o) for o in (item.get("options") or []) if self._clean_plain_field(o)]
            try:
                raw_cor = int(item.get("correct_index", 0))
            except (TypeError, ValueError):
                raw_cor = 0
            if not q_text or len(raw_opts) < 2 or raw_cor < 0 or raw_cor >= len(raw_opts):
                continue

            cor_text = self._sentence_case(raw_opts[raw_cor])
            dedup: list[str] = []
            seen_o: set[str] = set()
            for o in raw_opts[:4]:
                o_sc = self._sentence_case(o)
                o_key = o_sc.lower()
                if o_key not in seen_o:
                    seen_o.add(o_key)
                    dedup.append(o_sc)
            if cor_text not in dedup or len(dedup) < 2:
                continue

            random.shuffle(dedup)
            cor_idx = dedup.index(cor_text)
            normalized.append(
                {
                    "question_kind": q_kind,
                    "target_term": target_term,
                    "error_category": error_cat,
                    "question": self._sentence_case(q_text),
                    "options": dedup,
                    "correct_index": cor_idx,
                    "explanation": explanation,
                }
            )
        return normalized

    def generate_weakness_rescue_quiz(
        self,
        weak_terms: list[dict[str, Any]],
        distractor_pool: list[str] | None = None,
        top_errors: list[dict[str, Any]] | None = None,
        num_questions: int = 5,
    ) -> list[dict[str, Any]]:
        """
        Genera un Rescue Drill enfocado EXCLUSIVAMENTE en los leeches/términos débiles
        del usuario y sus patrones recurrentes de interferencia ES->EN (/weak — 5 preguntas A-D).
        """
        if not weak_terms:
            return []

        contexts = self._pick_practice_context(max(num_questions, 5))
        terms_info = json.dumps(
            [
                {
                    "term": t.get("term", ""),
                    "type": t.get("type", ""),
                    "meaning": t.get("meaning", ""),
                    "definition": t.get("definition", ""),
                    "primary_context": t.get("primary_context", ""),
                    "other_context": t.get("other_context", ""),
                    "collocations": t.get("collocations", ""),
                    "weakness_streak": int(t.get("weakness_streak", 0) or 0),
                    "fail_count": int(t.get("fail_count", 0) or 0),
                    "is_leech": bool(t.get("is_leech", False)),
                }
                for t in weak_terms[: max(num_questions, 6)]
            ],
            ensure_ascii=False,
        )
        distractors_info = json.dumps(list(distractor_pool or [])[:16], ensure_ascii=False)
        errors_info = json.dumps(top_errors or [], ensure_ascii=False)

        schema = {
            "type": "OBJECT",
            "properties": {
                "questions": {
                    "type": "ARRAY",
                    "items": {
                        "type": "OBJECT",
                        "properties": {
                            "question_kind": {"type": "STRING"},
                            "target_term": {"type": "STRING"},
                            "error_category": {"type": "STRING", "nullable": True},
                            "question": {"type": "STRING"},
                            "options": {
                                "type": "ARRAY",
                                "items": {"type": "STRING"},
                            },
                            "correct_index": {"type": "INTEGER"},
                            "explanation": {"type": "STRING"},
                        },
                        "required": ["question_kind", "target_term", "question", "options", "correct_index", "explanation"],
                    },
                }
            },
            "required": ["questions"],
        }

        prompt = f"""
Create EXACTLY {num_questions} focused interactive multiple-choice questions (4 options each) forming a **WEAKNESS & ERROR RESCUE DRILL** in everyday English.

PRIORITY WEAK TERMS / LEECHES TO RESCUE:
{terms_info}

DISTRACTOR POOL:
{distractors_info}

USER'S ACTIVE L1-SPANISH ERROR PATTERNS (`error_bank`):
{errors_info}

OPTIONAL REAL-WORLD CONTEXT SPARKS (ONLY for versatile terms — ALWAYS adapt each rescue question to the weak term's authentic `primary_context` / `other_context` and NEVER force an unrelated topic!):
{json.dumps(contexts, ensure_ascii=False)}

REQUIRED 5-QUESTION RESCUE STRUCTURE (CLEAR, FAIR, HIGH-RETENTION):
- Questions 1–2 (`question_kind: "leech_check"`): Crisp 1-sentence everyday context (10–16 words) with `[ ___ ]` directly rescuing the top 2 weak/leech terms above, with 3 clearly distinct distractors.
- Question 3 (`question_kind: "prep_snap"`): Preposition / particle / collocation snap testing the exact particle or natural collocation of one of the weak terms above.
- Questions 4–5 (`question_kind: "spot_trap"`): **Spot the Natural Sentence (ES ➔ EN Trap)** directly attacking the user's top L1-Spanish `error_bank` categories above (or common ES➔EN preposition/false-friend/syntax traps if `error_bank` is empty). Prompt: `"Which sentence sounds 100% natural in English (free of Spanish transfer traps)?"` Give 4 short everyday sentences (3 with clear L1-Spanish mistakes, EXACTLY 1 completely natural). Set `error_category` accurately.

STRICT RULES:
- Each `options` array MUST have EXACTLY 4 distinct strings, and `correct_index` (0..3) MUST point to the single right answer.
- Write `question`, `options`, and `explanation` in PLAIN TEXT ONLY (NO HTML tags).
- Every `explanation` must be 1–2 crisp sentences explaining why the right answer works and the exact memory cue / Spanish gloss.
"""
        raw = self._call_gemini(prompt, response_schema=schema)
        parsed = self._extract_json(raw)
        raw_qs = parsed.get("questions", []) if isinstance(parsed, dict) else []

        normalized: list[dict[str, Any]] = []
        valid_kinds = {"context", "prep_snap", "spot_trap", "c1_upgrade", "odd_one_out", "leech_check"}
        for item in raw_qs[:num_questions]:
            if not isinstance(item, dict):
                continue
            q_kind = str(item.get("question_kind", "leech_check")).strip().lower()
            if q_kind not in valid_kinds:
                q_kind = "leech_check"
            target_term = self._clean_plain_field(item.get("target_term", ""))
            error_cat = str(item.get("error_category") or "").strip().lower() or None
            q_text = self._clean_plain_field(item.get("question", ""))
            explanation = self._clean_plain_field(item.get("explanation", "")) or "Fits the natural everyday English pattern best."
            raw_opts = [self._clean_plain_field(o) for o in (item.get("options") or []) if self._clean_plain_field(o)]
            try:
                raw_cor = int(item.get("correct_index", 0))
            except (TypeError, ValueError):
                raw_cor = 0
            if not q_text or len(raw_opts) < 2 or raw_cor < 0 or raw_cor >= len(raw_opts):
                continue

            cor_text = self._sentence_case(raw_opts[raw_cor])
            dedup: list[str] = []
            seen_o: set[str] = set()
            for o in raw_opts[:4]:
                o_sc = self._sentence_case(o)
                o_key = o_sc.lower()
                if o_key not in seen_o:
                    seen_o.add(o_key)
                    dedup.append(o_sc)
            if cor_text not in dedup or len(dedup) < 2:
                continue

            random.shuffle(dedup)
            cor_idx = dedup.index(cor_text)
            normalized.append(
                {
                    "question_kind": q_kind,
                    "target_term": target_term,
                    "error_category": error_cat,
                    "question": self._sentence_case(q_text),
                    "options": dedup,
                    "correct_index": cor_idx,
                    "explanation": explanation,
                }
            )
        return normalized

    def evaluate_connected_speech_response(
        self,
        user_text: str | None,
        audio_bytes: bytes | None,
        active_challenge: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Evalúa decodificación escrita ("qué escuchaste") o imitación oral de Connected Speech
        detectando cortes silábicos/glotales L1 ES->EN frente a flujo conectado real.
        """
        safe_challenge = {
            k: v
            for k, v in (active_challenge or {}).items()
            if k not in ("deferred_cards", "deferred_audios", "deferred_references", "hidden_cards")
        }
        challenge_context = json.dumps(safe_challenge, ensure_ascii=False)
        user_input_section = f"\nUSER WRITTEN DECODING:\n{user_text}" if user_text else ""
        focus_rule = str(active_challenge.get("focus_rule", "cv_linking"))
        guide = self._CONNECTED_RULE_GUIDES.get(focus_rule, self._CONNECTED_RULE_GUIDES["cv_linking"])
        prompt = f"""
Evaluate the user's response to this **CONNECTED SPEECH LAB** drill (`{guide['title']}`).

CHALLENGE CONTEXT:
{challenge_context}
{user_input_section}

Rules:
0. VALID ATTEMPT CHECK (`is_valid_attempt`): If audio is silent, background noise, empty, an accidental mic tap (<2 intelligible words), or if the text/audio clearly does NOT attempt to decode or imitate the drill sentences, you MUST set `is_valid_attempt: false`, `transcription: ""`, `connected_flow_natural: false`, `evaluations: []`, `writing_metrics: null`, and NEVER invent a transcript or praise an empty recording! Set `is_valid_attempt: true` only when the user genuinely attempted to decode or repeat the sentences.
1. If audio was sent, transcribe ONLY what the user actually said in `transcription` (if silent, set `""`).
2. Assess connected-speech mastery (`connected_flow_natural`):
   - **If AUDIO was sent:** Set `connected_flow_natural` to `true` if linking/flapping/reductions flowed smoothly across word boundaries, or `false` if words sounded separated. Give 1–2 concrete flow fixes (`word1‿word2 ➔ flow-sound`).
   - **If TEXT was sent (listening dictation):** Compare against the target sentences. Set `connected_flow_natural` to `true` if decoded accurately, or `false` if reductions hid words.
3. In `evaluations`, keep `[]` unless they practiced a vocabulary term properly (`passed: true`, `rating: 3`).
4. Format `feedback_message` CLEAN, ORGANIZED WITH EMOJIS, CONCISE, AND WITH A BLANK LINE (`\\n\\n`) BETWEEN EVERY SECTION (Telegram HTML `<b>`, `<u>`, `<i>`, `<code>`, `<blockquote>`):

🔗 <b>CONNECTED SPEECH FEEDBACK</b>

✅ <b>WHAT YOU DID WELL:</b>

• [Crisp bullet 1 on phrases that linked smoothly or were decoded accurately]

• [Optional bullet 2 separated by a blank line]

❌ <b>WHAT TO FIX:</b>

• [Phrase that sounded separated or was missed, e.g., <code>word1‿word2 ➔ phonetic flow</code> — or `• Smooth connected flow throughout!`]

💡 <b>SUGGESTIONS:</b>

• [1 practical linking/rhythm tip to keep it effortless at natural speed]

5. Set `next_step_prompt` to null and `error_patterns` to `[]`.
"""
        raw = self._call_gemini(prompt, audio_bytes=audio_bytes, response_schema=EVALUATION_SCHEMA)
        return self._extract_json(raw)

    # -------------------------------------------------------------------------
    # 13. Hot Take Micro-Debate en 2 Turnos (/debate — Interacción Negociada)
    # -------------------------------------------------------------------------
    def generate_micro_debate(
        self,
        target_terms: list[dict[str, Any]],
        *,
        boss_terms: list[str] | None = None,
    ) -> dict[str, Any]:
        """Genera un debate rápido en 2 turnos con una opinión picante ('Hot Take') + audio corto."""
        terms_info = json.dumps(target_terms[:2], ensure_ascii=False)
        term_names = [str(t.get("term", "")).strip() for t in target_terms[:2] if t.get("term")]
        t1 = term_names[0].upper() if term_names else "TARGET TERM"
        boss_set = {b.lower() for b in (boss_terms or [])}
        t1_boss = "  •  ⚔️ <b>BOSS</b>" if (term_names and term_names[0].lower() in boss_set) else ""
        ctx = self._pick_practice_context(1)[0]
        schema = {
            "type": "OBJECT",
            "properties": {
                "formatted_html": {"type": "STRING"},
                "hot_take_audio_text": {"type": "STRING"},
                "hot_take_topic": {"type": "STRING"},
            },
            "required": ["formatted_html", "hot_take_audio_text", "hot_take_topic"],
        }
        prompt = f"""
Create a sharp, fun **2-TURN HOT TAKE MICRO-DEBATE (STEP 1 OF 2)** in Telegram HTML to trigger spontaneous C1 spoken/written argumentation (Long's Interaction Hypothesis).

TERMS TO WEAVE ACROSS THE 2 TURNS (Turn 1 uses ONLY `{t1}`; Turn 2 will challenge them with the second term):
{terms_info}
OPTIONAL TOPIC SPARK (ONLY if `{t1}` is versatile — otherwise craft the Hot Take inside `{t1}`'s authentic domain/context so the user can actually use `{t1}` naturally!): {ctx}

Rules:
1. Invent 1 genuinely spicy, debatable, fun "Hot Take" (2 short punchy spoken sentences, ~25–35 words) tailored so `{t1}` fits effortlessly into the argument (e.g., cinema/fantasy/books if `{t1}` is literary, football/sports if athletic, relationships/dating if social, or bold tech/culture/life debates if versatile) — NEVER force an unrelated topic!
2. In `formatted_html` (ALWAYS leave a blank line `\\n\\n` between EVERY section and `<blockquote>`):
   ⚡ <b>HOT TAKE MICRO-DEBATE — TURN 1 OF 2</b>  <code>[● ○]</code>
   <code>───────────────</code>

   🔥 <b>THE HOT TAKE:</b>

   <blockquote>"[Your 2-sentence spicy, natural spoken Hot Take]"</blockquote>

   📌 <b>TURN 1 TARGET TERM:</b> <b><u>{t1}</u></b>{t1_boss}

   ✍️ <b>YOUR MOVE:</b> <i>Push back OR agree with a real argument (voice note or text, 2–3 sentences) using <b><u>{t1}</u></b>. Watch out — I'll counter-argue in Turn 2!</i>
3. In `hot_take_audio_text`: ONLY the exact clean plain English text of the 2-sentence Hot Take (no quotes/HTML) so neural TTS speaks it with punchy energy.
4. In `hot_take_topic`: 3–6 word title of the debate.
"""
        raw = self._call_gemini(prompt, response_schema=schema)
        parsed = self._extract_json(raw)
        if isinstance(parsed, dict):
            parsed["target_terms"] = term_names
        return parsed

    def evaluate_micro_debate(
        self,
        user_text: str | None,
        audio_bytes: bytes | None,
        active_challenge: dict[str, Any],
        known_terms: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Evalúa el turno del debate con feedback estricto y lanza contra-argumento reactivo en Turno 2."""
        safe_challenge = {
            k: v
            for k, v in (active_challenge or {}).items()
            if k not in ("deferred_cards", "deferred_audios", "deferred_references", "hidden_cards")
        }
        cur_step = int(safe_challenge.get("step", 1))
        tot_steps = int(safe_challenge.get("total_steps", 2))
        target_terms = list(safe_challenge.get("target_terms") or [])
        t2_raw = target_terms[1] if len(target_terms) >= 2 else (target_terms[0] if target_terms else "A C1 EXPRESSION")
        t2 = t2_raw.upper()
        t2_profile = self._get_term_profile(t2_raw, known_terms)
        t2_profile_note = (
            f" (Turn 2 term profile: {json.dumps(t2_profile, ensure_ascii=False)} — steer your rebuttal/angle naturally so `{t2}` genuinely fits its real context!)"
            if len(t2_profile) > 1
            else ""
        )
        challenge_context = json.dumps(safe_challenge, ensure_ascii=False)
        user_input_section = f"\nUSER TEXT ARGUMENT:\n{user_text}" if user_text else ""
        lt_pre = self._check_with_languagetool(user_text) if user_text else []
        lt_note = f"\nLANGUAGETOOL CHECKS:\n{json.dumps(lt_pre, ensure_ascii=False)}" if lt_pre else ""

        if cur_step < tot_steps:
            next_turn_rule = f"""5. **IN-CHARACTER COUNTER-ARGUMENT (`next_step_prompt`):** React directly to what the user just argued with a witty, sharp 2-sentence rebuttal (real negotiated conversation!) and challenge them for Turn 2 using <b><u>{t2}</u></b>{t2_profile_note}:

⚡ <b>COUNTER-ARGUMENT — TURN 2 OF 2</b>  <code>[● ●]</code>
<code>───────────────</code>

🥊 <b>MY REBUTTAL:</b>

<blockquote>"[Your witty 2-sentence counter-argument directly answering their exact point!]"</blockquote>

📌 <b>TURN 2 TARGET TERM:</b> <b><u>{t2}</u></b>

✍️ <b>CLOSING SHOT:</b> <i>Defend your stance or concede one nuance in 2–3 sentences (voice or text) using <b><u>{t2}</u></b>!</i>"""
        else:
            next_turn_rule = "5. This was Turn 2 of 2 (final closing shot). Give a crisp 1-line debate verdict inside `💡 SUGGESTIONS & C1 UPGRADE` and set `next_step_prompt` to null."

        prompt = f"""
Evaluate the user's **MICRO-DEBATE (Turn {cur_step} of {tot_steps})** response honestly (catching real L1-Spanish grammar/collocation errors — NO sycophancy!).

CHALLENGE CONTEXT:
{challenge_context}
{user_input_section}{lt_note}

Rules:
0. VALID ATTEMPT CHECK (`is_valid_attempt`): false if silent/empty/unrelated (<2 words); true if genuine attempt.
1. If audio was sent, transcribe verbatim in `transcription` (never auto-fix errors in transcript).
2. In `evaluations`, grade ONLY the target term attempted in this turn (`rating`: 1–4 honestly; 4 ONLY when clean and idiomatic).
3. Extract real L1-Spanish errors using ONLY canonical categories (`syntax_calque`, `verb_collocation`, `article_usage`, `preposition_transfer`, `false_friend`, `tense_aspect`).
4. Format `feedback_message` cleanly with blank lines (`\\n\\n`) between every section & bullet:

⚡ <b>DEBATE FEEDBACK — TURN {cur_step}/{tot_steps}</b>

✅ <b>STRONG POINTS:</b>

• [1–2 crisp bullets on their argument &amp; target term usage]

❌ <b>WHAT TO FIX:</b>

• [Concrete `<code>Mistake</code> ➔ <code>Correction</code> (brief reason)` — or `• Sharp, error-free delivery!`]

💡 <b>SUGGESTIONS &amp; C1 UPGRADE:</b>

• [1 punchy persuasion/phrasing tip]

<blockquote>"[1 crisp C1 version of their strongest argument]"</blockquote>

{next_turn_rule}
"""
        raw = self._call_gemini(prompt, audio_bytes=audio_bytes, response_schema=EVALUATION_SCHEMA)
        parsed = self._extract_json(raw)
        if isinstance(parsed, dict):
            tx = str(parsed.get("transcription") or user_text or "").strip()
            parsed["languagetool_matches"] = lt_pre if (user_text and lt_pre) else (
                self._check_with_languagetool(tx) if tx else []
            )
        return parsed

    # -------------------------------------------------------------------------
    # 14. Hunt Your Own Bug (/bugs — Delayed Self-Correction con Errores Reales)
    # -------------------------------------------------------------------------
    def generate_bug_hunt_drill(
        self,
        recent_mistakes: list[dict[str, str]],
        top_errors: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """
        Genera un reto de detective con 3 frases (2 inspiradas en errores REALES recientes del usuario
        y 1 frase C1 impecable en posición aleatoria) para entrenar Delayed Self-Correction.
        """
        clean_pos = random.choice([1, 2, 3])
        mistakes_json = json.dumps(recent_mistakes[:5], ensure_ascii=False)
        errors_json = json.dumps(top_errors[:3], ensure_ascii=False)
        schema = {
            "type": "OBJECT",
            "properties": {
                "formatted_html": {"type": "STRING"},
                "answer_key": {"type": "STRING"},
                "clean_sentence_number": {"type": "INTEGER"},
            },
            "required": ["formatted_html", "answer_key", "clean_sentence_number"],
        }
        prompt = f"""
Create a sharp, addictive **🕵️ HUNT YOUR OWN BUG** detective challenge in Telegram HTML (Delayed Self-Correction — Schmidt's Noticing Hypothesis).

USER'S REAL PAST MISTAKES FROM RECENT SESSIONS:
{mistakes_json}

USER'S TOP RECURRING L1-SPANISH HABITS:
{errors_json}

MANDATORY LAYOUT RULE:
- Write **3 vivid, varied, natural English sentences** (draw from diverse real topics like movies, sports, tech, travel, relationships, debates, work, or wild stories — NEVER repetitive 'weekend plans / relaxing' filler!) numbered `1.`, `2.`, `3.` (each in its OWN `<blockquote>...</blockquote>` box separated by blank lines):
  * Sentence **`#{clean_pos}`** MUST be **100% CLEAN, NATURAL, ERROR-FREE C1 ENGLISH** (the decoy!).
  * The **other 2 sentences** MUST each contain **1–2 realistic L1-Spanish bugs modeled directly on the user's actual recent mistakes above** (e.g., `syntax_calque`, `verb_collocation`, `article_usage`, indirect question word order, uncountable plurals — subtly paraphrased so they feel fresh yet attack the EXACT same blind spot!).
  * DO NOT reveal which sentence is clean or highlight the bugs in `formatted_html`!

1. In `formatted_html` (ALWAYS leave a blank line `\\n\\n` between EVERY section and `<blockquote>`):
   🕵️ <b>HUNT YOUR OWN BUG — DETECTIVE DRILL</b>
   <code>───────────────</code>

   🎯 <b>YOUR MISSION:</b> 2 of these sentences hide real L1-Spanish traps from your own recent sessions. <b>1 sentence is spotless.</b>

   <blockquote><b>1.</b> [Sentence 1]</blockquote>

   <blockquote><b>2.</b> [Sentence 2]</blockquote>

   <blockquote><b>3.</b> [Sentence 3]</blockquote>

   ✍️ <b>REPLY (text or voice):</b> <i>Tell me which number is CLEAN, and send the fixed versions of the 2 buggy sentences!</i>

2. In `answer_key`: concise internal answer key naming clean sentence `#{clean_pos}` and the exact bugs + clean C1 fixes for the other two (NOT shown to user — used by evaluator!).
3. In `clean_sentence_number`: integer `{clean_pos}`.
"""
        raw = self._call_gemini(prompt, response_schema=schema)
        return self._extract_json(raw)

    def evaluate_bug_hunt_response(
        self,
        user_text: str | None,
        audio_bytes: bytes | None,
        active_challenge: dict[str, Any],
    ) -> dict[str, Any]:
        """Evalúa la detección y autocorrección de los errores reales en /bugs."""
        safe_challenge = {
            k: v
            for k, v in (active_challenge or {}).items()
            if k not in ("deferred_cards", "deferred_audios", "deferred_references", "hidden_cards")
        }
        challenge_context = json.dumps(safe_challenge, ensure_ascii=False)
        user_input_section = f"\nUSER DETECTIVE ANSWER:\n{user_text}" if user_text else ""
        prompt = f"""
Evaluate the user's **🕵️ HUNT YOUR OWN BUG** detective response against `reference_text` (the answer key) in `CHALLENGE CONTEXT`.

CHALLENGE CONTEXT:
{challenge_context}
{user_input_section}

Rules:
0. VALID ATTEMPT CHECK (`is_valid_attempt`): false if silent/empty/unrelated; true if they tried to spot/fix the sentences.
1. If audio was sent, transcribe verbatim in `transcription`.
2. In `evaluations`, keep `[]` (this drill targets error-pattern habits, not FSRS term intervals).
3. In `error_patterns`:
   - If the user MISSED a real bug or repeated the L1-Spanish mistake in their correction, report that canonical category (`syntax_calque`, `verb_collocation`, `article_usage`, `preposition_transfer`, `false_friend`, `tense_aspect`).
   - If the user accurately caught the clean sentence AND fixed both buggy sentences cleanly, return `error_patterns: []` (this awards a clean-streak win toward mastering their habits!).
4. Format `feedback_message` cleanly with blank lines (`\\n\\n`) between every section & bullet:

🕵️ <b>BUG HUNT VERDICT</b>

✅ <b>WHAT YOU CAUGHT:</b>

• [Crisp bullet on which clean sentence / bugs they spotted accurately]

❌ <b>BUGS MISSED OR REFINEMENTS:</b>

• [Show the exact <code>Buggy phrase</code> ➔ <code>Natural C1 Fix</code> (why it's a Spanish-to-English trap) — or `• 3/3 Perfect detective work — you caught every trap!`]

💡 <b>HABIT TAKEAWAY:</b>

• [1 memorable mental rule to kill this exact ES➔EN pattern permanently]

<blockquote>"[1 crisp golden C1 sentence showcasing the cleanest fix]"</blockquote>

5. Set `next_step_prompt` to null.
"""
        raw = self._call_gemini(prompt, audio_bytes=audio_bytes, response_schema=EVALUATION_SCHEMA)
        return self._extract_json(raw)
