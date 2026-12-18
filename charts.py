"""
Generador de gráficas visuales de progreso para el Bot C1 SRS (/chart).
Usa matplotlib con backend Agg sin interfaz gráfica (lazy-import para bajo consumo en reposo).
Dashboard dark-mode de 4 paneles:
1. Dominio del vocabulario (Mastered / Reviewing / Learning)
2. Constancia y actividad diaria de los últimos 14 días
3. Carga de repasos próximos (10 días con día de la semana y fecha)
4. Tendencia de escritura/expresión (o distribución de estabilidad FSRS)
"""

from __future__ import annotations

import gc
import io
from collections import Counter
from datetime import datetime, timedelta
from typing import Any

import pytz

BOGOTA_TZ = pytz.timezone("America/Bogota")

_EN_WDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_EN_MONTHS = ("", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

# Paleta oscura editorial moderna (estilo dark-mode obsidian & neon-pastel)
_BG_FIG = "#0b0f19"
_BG_CARD = "#131c2e"
_BORDER = "#263554"
_TEXT_MAIN = "#f8fafc"
_TEXT_MUTED = "#94a3b8"
_ACCENT_BLUE = "#38bdf8"
_ACCENT_GREEN = "#10b981"
_ACCENT_AMBER = "#f59e0b"
_ACCENT_CORAL = "#fb7185"
_ACCENT_VIOLET = "#a78bfa"
_ACCENT_TEAL = "#2dd4bf"


def _build_fallback_activity_14d(
    today,
    terms: list[dict[str, Any]],
    skill_tracker: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    counts: Counter[str] = Counter()
    for t in terms:
        lr = str(t.get("last_reviewed", "")).strip()
        di = str(t.get("date_introduced", "")).strip()
        if lr:
            counts[lr] += 1
        if di and di != lr:
            counts[di] += 1
    for s in (skill_tracker or {}).get("sessions") or []:
        if isinstance(s, dict):
            sd = str(s.get("date", "")).strip()
            if sd:
                counts[sd] += 1
    out: list[dict[str, Any]] = []
    for offset in range(13, -1, -1):
        d = today - timedelta(days=offset)
        d_str = d.strftime("%Y-%m-%d")
        label = "Today" if offset == 0 else f"{_EN_WDAYS[d.weekday()]} {d.day}"
        out.append({"date": d_str, "label": label, "total": int(counts.get(d_str, 0))})
    return out


def render_progress_chart(
    stats: dict[str, Any],
    terms: list[dict[str, Any]],
    skill_tracker: dict[str, Any] | None = None,
    activity_14d: list[dict[str, Any]] | None = None,
) -> bytes:
    """Genera un PNG dark-mode de 4 paneles thread-safe usando Matplotlib OO (FigureCanvasAgg)."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg as FigureCanvas
    from matplotlib.figure import Figure
    from matplotlib.gridspec import GridSpec

    today = datetime.now(BOGOTA_TZ).date()
    today_str = today.strftime("%Y-%m-%d")
    today_pretty = f"{_EN_WDAYS[today.weekday()]}, {_EN_MONTHS[today.month]} {today.day}, {today.year}"

    total = int(stats.get("total", len(terms)))
    learning = int(stats.get("learning", 0))
    reviewing = int(stats.get("reviewing", 0))
    mastered = int(stats.get("mastered", 0))
    due_today = int(stats.get("due_today", 0))
    leeches = int(stats.get("leeches_count", 0))
    streak = int(stats.get("streak_current", 0))
    best_streak = int(stats.get("streak_best", 0))
    improvement = stats.get("improvement") or {}
    retention_pct = improvement.get("fsrs_retention_pct")

    quiz_attempts = sum(int(t.get("quiz_attempts", 0) or 0) for t in terms)
    quiz_fails = sum(int(t.get("quiz_fails", 0) or 0) for t in terms)
    quiz_acc_pct = (
        round(((quiz_attempts - quiz_fails) / quiz_attempts) * 100.0, 1)
        if quiz_attempts > 0
        else None
    )

    fig = Figure(figsize=(12.6, 8.2), dpi=150, facecolor=_BG_FIG)
    FigureCanvas(fig)
    gs = GridSpec(2, 2, figure=fig, height_ratios=[1.0, 1.05], hspace=0.48, wspace=0.26)
    fig.subplots_adjust(left=0.105, right=0.965, top=0.815, bottom=0.11)

    # Encabezado y KPIs principales
    fig.text(
        0.04,
        0.935,
        "ENGLISH C1 SRS  —  PERFORMANCE DASHBOARD",
        color=_TEXT_MAIN,
        fontsize=15.5,
        fontweight="bold",
        family="DejaVu Sans",
    )
    ret_str = f"{retention_pct}%" if retention_pct is not None else "—"
    kpi_parts = [
        today_pretty,
        f"Bank: {total} terms",
        f"Due Today: {due_today}",
        f"Retention: {ret_str}",
        f"Streak: {streak}d (Best {best_streak}d)",
    ]
    if quiz_acc_pct is not None:
        kpi_parts.append(f"Quiz Acc: {quiz_acc_pct}%")
    if leeches > 0:
        kpi_parts.append(f"Hard/Leeches: {leeches}")
    fig.text(
        0.04,
        0.885,
        "   •   ".join(kpi_parts),
        color=_TEXT_MUTED,
        fontsize=9.8,
        family="DejaVu Sans",
    )

    def _style_axis(ax, title: str) -> None:
        ax.set_facecolor(_BG_CARD)
        ax.set_title(title, color=_TEXT_MAIN, fontsize=11.2, fontweight="bold", loc="left", pad=10)
        for spine in ax.spines.values():
            spine.set_color(_BORDER)
            spine.set_linewidth(0.9)
        ax.tick_params(colors=_TEXT_MUTED, labelsize=8.4)

    # ------------------------------------------------------------------
    # Panel 1 (Top-Left): Distribución de Dominio (Learning / Reviewing / Mastered)
    # ------------------------------------------------------------------
    ax1 = fig.add_subplot(gs[0, 0])
    _style_axis(ax1, "Vocabulary Mastery Breakdown")
    categories = ["Mastered\n(≥21d)", "Reviewing\n(3–20d)", "Learning\n(1–2d)"]
    values = [mastered, reviewing, learning]
    colors = [_ACCENT_GREEN, _ACCENT_BLUE, _ACCENT_AMBER]
    y_pos = [2, 1, 0]

    bars = ax1.barh(y_pos, values, color=colors, height=0.56, edgecolor="none", zorder=3)
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(categories, color=_TEXT_MAIN, fontsize=9.2, fontweight="bold")
    max_val = max(values) if values else 1
    ax1.set_xlim(0, max(5, max_val * 1.32))
    ax1.grid(axis="x", color=_BORDER, linestyle="--", linewidth=0.6, alpha=0.55, zorder=0)
    ax1.set_xlabel("Terms", color=_TEXT_MUTED, fontsize=8.6)

    for bar, val in zip(bars, values):
        pct = round((val / total) * 100) if total > 0 else 0
        ax1.text(
            bar.get_width() + max(0.25, max_val * 0.03),
            bar.get_y() + bar.get_height() / 2.0,
            f"{val} ({pct}%)",
            va="center",
            ha="left",
            color=_TEXT_MAIN,
            fontsize=9.1,
            fontweight="bold",
        )

    # ------------------------------------------------------------------
    # Panel 2 (Top-Right): Constancia — Actividad Diaria (Últimos 14 Días)
    # ------------------------------------------------------------------
    ax2 = fig.add_subplot(gs[0, 1])
    act_series = (
        activity_14d
        if isinstance(activity_14d, list) and activity_14d
        else (
            stats.get("activity_14d")
            if isinstance(stats.get("activity_14d"), list) and stats.get("activity_14d")
            else _build_fallback_activity_14d(today, terms, skill_tracker)
        )
    )
    act_recent = act_series[-14:]
    act_vals = [int(item.get("total", 0) or 0) for item in act_recent]
    act_labels = []
    for i, item in enumerate(act_recent):
        if i == len(act_recent) - 1:
            act_labels.append("Today")
        else:
            d_raw = str(item.get("date", "")).strip()
            try:
                d_obj = datetime.strptime(d_raw, "%Y-%m-%d").date()
                act_labels.append(f"{_EN_WDAYS[d_obj.weekday()]} {d_obj.day}")
            except ValueError:
                act_labels.append(str(item.get("label", d_raw[5:])))

    active_days = sum(1 for v in act_vals if v > 0)
    _style_axis(ax2, f"Daily Practice Consistency ({active_days}/14 Active Days)")
    x_act = list(range(len(act_vals)))
    act_colors = [
        _ACCENT_TEAL if i == len(act_vals) - 1 and v > 0 else (_ACCENT_GREEN if v > 0 else _BORDER)
        for i, v in enumerate(act_vals)
    ]
    bars_act = ax2.bar(x_act, act_vals, color=act_colors, width=0.62, zorder=3)
    ax2.set_xticks(x_act)
    ax2.set_xticklabels(act_labels, rotation=40, ha="right", fontsize=7.6, color=_TEXT_MUTED)
    max_act = max(act_vals) if act_vals else 1
    ax2.set_ylim(0, max(4, max_act + 2))
    ax2.grid(axis="y", color=_BORDER, linestyle="--", linewidth=0.6, alpha=0.55, zorder=0)
    ax2.set_ylabel("Activities", color=_TEXT_MUTED, fontsize=8.6)

    for b, v in zip(bars_act, act_vals):
        if v > 0:
            ax2.text(
                b.get_x() + b.get_width() / 2.0,
                b.get_height() + 0.15,
                str(v),
                ha="center",
                va="bottom",
                color=_TEXT_MAIN,
                fontsize=8.0,
                fontweight="bold",
            )

    # ------------------------------------------------------------------
    # Panel 3 (Bottom-Left): Carga de Repasos FSRS (Próximos 10 Días con Día + Fecha)
    # ------------------------------------------------------------------
    ax3 = fig.add_subplot(gs[1, 0])
    _style_axis(ax3, "Upcoming Review Schedule (Next 10 Days)")

    day_offsets = list(range(10))
    day_dates = [(today + timedelta(days=d)).strftime("%Y-%m-%d") for d in day_offsets]
    day_labels = []
    for d in day_offsets:
        dt = today + timedelta(days=d)
        if d == 0:
            day_labels.append("Today")
        else:
            day_labels.append(f"{_EN_WDAYS[dt.weekday()]} {dt.day}")

    due_counts: Counter[str] = Counter()
    for t in terms:
        nrd = str(t.get("next_review_date", "")).strip()
        if not nrd:
            continue
        if nrd <= today_str:
            due_counts[today_str] += 1
        elif nrd in day_dates:
            due_counts[nrd] += 1

    load_vals = [due_counts.get(d_str, 0) for d_str in day_dates]
    bar_colors = [_ACCENT_CORAL if i == 0 and v > 0 else _ACCENT_BLUE for i, v in enumerate(load_vals)]
    x_idx = list(range(len(day_offsets)))
    bars3 = ax3.bar(x_idx, load_vals, color=bar_colors, width=0.58, zorder=3)
    ax3.set_xticks(x_idx)
    ax3.set_xticklabels(day_labels, rotation=36, ha="right", fontsize=7.9, color=_TEXT_MUTED)
    max_load = max(load_vals) if load_vals else 1
    ax3.set_ylim(0, max(4, max_load + 2))
    ax3.grid(axis="y", color=_BORDER, linestyle="--", linewidth=0.6, alpha=0.55, zorder=0)
    ax3.set_ylabel("Terms Due", color=_TEXT_MUTED, fontsize=8.6)

    for b, v in zip(bars3, load_vals):
        if v > 0:
            ax3.text(
                b.get_x() + b.get_width() / 2.0,
                b.get_height() + 0.15,
                str(v),
                ha="center",
                va="bottom",
                color=_TEXT_MAIN,
                fontsize=8.3,
                fontweight="bold",
            )

    # ------------------------------------------------------------------
    # Panel 4 (Bottom-Right): Tendencia de Escritura/Expresión o Estabilidad FSRS
    # ------------------------------------------------------------------
    ax4 = fig.add_subplot(gs[1, 1])
    sessions = [
        s
        for s in ((skill_tracker or {}).get("sessions") or [])
        if isinstance(s, dict)
        and (s.get("spelling") is not None or s.get("naturalness") is not None or s.get("cohesion") is not None)
    ]

    if len(sessions) >= 2:
        _style_axis(ax4, "Writing & Expression Trend (Last Sessions)")
        recent = sessions[-10:]
        xs = list(range(1, len(recent) + 1))
        x_lbls = [f"#{i}\n{str(s.get('date', ''))[5:]}" for i, s in enumerate(recent, start=1)]

        def _plot_series(key: str, label: str, color: str, marker: str) -> None:
            pts_x = [x for x, s in zip(xs, recent) if s.get(key) is not None]
            pts_y = [float(s[key]) for s in recent if s.get(key) is not None]
            if pts_x:
                ax4.plot(
                    pts_x,
                    pts_y,
                    label=label,
                    color=color,
                    marker=marker,
                    linewidth=2.1,
                    markersize=5.2,
                    zorder=4,
                )

        _plot_series("spelling", "Spelling", _ACCENT_BLUE, "o")
        _plot_series("naturalness", "Naturalness", _ACCENT_GREEN, "s")
        _plot_series("cohesion", "Flow", _ACCENT_VIOLET, "^")

        ax4.set_xticks(xs)
        ax4.set_xticklabels(x_lbls, fontsize=7.6, color=_TEXT_MUTED)
        ax4.set_ylim(0.5, 10.6)
        ax4.set_yticks([2, 4, 6, 8, 10])
        ax4.grid(True, color=_BORDER, linestyle="--", linewidth=0.6, alpha=0.55, zorder=0)
        ax4.set_ylabel("Score / 10", color=_TEXT_MUTED, fontsize=8.6)
        leg = ax4.legend(
            loc="lower left",
            ncol=3,
            frameon=True,
            facecolor=_BG_FIG,
            edgecolor=_BORDER,
            fontsize=8.0,
        )
        for text_obj in leg.get_texts():
            text_obj.set_color(_TEXT_MAIN)
    else:
        _style_axis(ax4, "Memory Stability Distribution (FSRS)")
        buckets = [
            ("1d\n(New)", lambda iv: iv <= 1),
            ("2–6d\n(Short)", lambda iv: 2 <= iv <= 6),
            ("7–20d\n(Solid)", lambda iv: 7 <= iv <= 20),
            ("21–60d\n(Mastered)", lambda iv: 21 <= iv <= 60),
            ("60d+\n(Deep)", lambda iv: iv > 60),
        ]
        b_labels = [b[0] for b in buckets]
        b_vals = [sum(1 for t in terms if pred(int(t.get("interval_days", 1) or 1))) for _, pred in buckets]
        b_cols = [_ACCENT_CORAL, _ACCENT_AMBER, _ACCENT_BLUE, _ACCENT_GREEN, _ACCENT_VIOLET]
        bx = list(range(len(buckets)))
        bars4 = ax4.bar(bx, b_vals, color=b_cols, width=0.54, zorder=3)
        ax4.set_xticks(bx)
        ax4.set_xticklabels(b_labels, color=_TEXT_MAIN, fontsize=8.4)
        max_b = max(b_vals) if b_vals else 1
        ax4.set_ylim(0, max(5, max_b + 2))
        ax4.grid(axis="y", color=_BORDER, linestyle="--", linewidth=0.6, alpha=0.55, zorder=0)
        ax4.set_ylabel("Terms", color=_TEXT_MUTED, fontsize=8.6)
        for b, v in zip(bars4, b_vals):
            if v > 0:
                ax4.text(
                    b.get_x() + b.get_width() / 2.0,
                    b.get_height() + 0.15,
                    str(v),
                    ha="center",
                    va="bottom",
                    color=_TEXT_MAIN,
                    fontsize=9.0,
                    fontweight="bold",
                )

    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=fig.get_facecolor(), edgecolor="none")
    fig.clear()
    gc.collect()
    buf.seek(0)
    return buf.getvalue()
