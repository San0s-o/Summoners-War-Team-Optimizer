"""Account overview dashboard with summary cards and charts."""
from __future__ import annotations

from typing import Callable, List, Optional, Tuple, Any

from PySide6.QtCore import Qt, QMargins, QPointF, QRect, QRectF, QEasingCurve, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QFontMetrics, QPen
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QScrollArea, QPushButton,
    QGridLayout, QComboBox, QStackedLayout,
)
from PySide6.QtCharts import (
    QChart, QChartView, QBarCategoryAxis,
    QValueAxis, QLineSeries,
)

from desktop_app.domain.models import AccountData, Rune, Artifact
from desktop_app.domain.presets import SET_NAMES, EFFECT_ID_TO_MAINSTAT_KEY
from desktop_app.domain.artifact_effects import (
    artifact_rank_label,
    artifact_effect_text,
    ARTIFACT_MAIN_FOCUS_BY_EFFECT_ID,
)
from desktop_app.domain.rune_quality import (
    relevant_runes,
)
from desktop_app.engine.efficiency import rune_efficiency_max
from desktop_app.services.overview_analytics import (
    compute_artifact_overview_stats,
    compute_rune_overview_stats,
    ranked_artifact_items,
    ranked_rune_items,
)
from desktop_app.i18n import tr
from desktop_app.ui.dpi import dp
from desktop_app.ui.siege_cards_widget import _ASSETS, _rune_rich_tooltip, _rune_set_icon_cached

# -- colours (from active theme) -----------------------------
from desktop_app.ui import theme as _theme

_BG = _theme.C["bg"]
_CARD_BG = _theme.C["card_bg"]
_CARD_BORDER = _theme.C["card_border"]
_TEXT = _theme.C["text"]
_TEXT_DIM = _theme.C["text_dim"]
_ACCENT = _theme.C["overview_accent"]
_GREEN = _theme.C["overview_green"]
_ORANGE = _theme.C["overview_orange"]
_RED = _theme.C["overview_red"]
_PURPLE = _theme.C["overview_purple"]
_CHART_BG = QColor(_theme.C["chart_bg"])
_CHART_TEXT = QColor(_theme.C["chart_text"])
_CHART_GRID = QColor(_theme.C["chart_grid"])


def _refresh_overview_colors() -> None:
    """Re-read colours from the active theme (call after theme switch)."""
    global _BG, _CARD_BG, _CARD_BORDER, _TEXT, _TEXT_DIM
    global _ACCENT, _GREEN, _ORANGE, _RED, _PURPLE
    global _CHART_BG, _CHART_TEXT, _CHART_GRID
    _BG = _theme.C["bg"]
    _CARD_BG = _theme.C["card_bg"]
    _CARD_BORDER = _theme.C["card_border"]
    _TEXT = _theme.C["text"]
    _TEXT_DIM = _theme.C["text_dim"]
    _ACCENT = _theme.C["overview_accent"]
    _GREEN = _theme.C["overview_green"]
    _ORANGE = _theme.C["overview_orange"]
    _RED = _theme.C["overview_red"]
    _PURPLE = _theme.C["overview_purple"]
    _CHART_BG = QColor(_theme.C["chart_bg"])
    _CHART_TEXT = QColor(_theme.C["chart_text"])
    _CHART_GRID = QColor(_theme.C["chart_grid"])

_EFF_BUCKET_COLORS = [
    "#e74c3c",  # <60
    "#e67e22",  # 60-70
    "#f39c12",  # 70-80
    "#f1c40f",  # 80-90
    "#2ecc71",  # 90-100
    "#27ae60",  # 100-110
    "#1abc9c",  # 110+
]

_IMPORTANT_SET_IDS = [13, 15, 3, 10, 18, 14]  # Violent, Will, Swift, Despair, Destroy, Nemesis


# ------------------------------------------------------------
# Summary card
# ------------------------------------------------------------
class _SummaryCard(QFrame):
    def __init__(self, title: str, value: str, accent: str | None = None, parent=None):
        super().__init__(parent)
        if accent is None:
            accent = _theme.C["overview_accent"]
        self.setObjectName("SummaryCard")
        self.setProperty("hoverCard", True)
        self.setFrameShape(QFrame.NoFrame)

        c = _theme.C
        is_cp = _theme.current_name == "cyberpunk"
        self.setStyleSheet(f"""
            QFrame#SummaryCard {{
                background: {c['card_bg']};
                border: 1px solid transparent;
                border-radius: {dp(8)}px;
            }}
            QFrame#SummaryCard:hover {{ border-color: {c['border_hover']}; }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(dp(12), dp(8), dp(12), dp(8))
        layout.setSpacing(dp(4))

        lbl_title = QLabel(title)
        title_color = c['accent'] if is_cp else c['text_dim']
        title_weight = "font-weight: bold;" if is_cp else ""
        lbl_title.setStyleSheet(
            f"color: {title_color}; font-size: 11pt; border: none; background: transparent;"
            f" text-transform: {c['card_title_transform']}; letter-spacing: {c['card_title_spacing']};"
            f" {title_weight}"
        )
        lbl_title.setAlignment(Qt.AlignLeft | Qt.AlignBottom)
        lbl_title.setWordWrap(True)
        layout.addWidget(lbl_title)

        mono = c["mono_font"]
        font_css = f"font-family: {mono};" if mono else ""
        val_size = "24pt" if is_cp else "18pt"
        lbl_val = QLabel(value)
        lbl_val.setStyleSheet(
            f"color: {accent}; font-size: {val_size}; font-weight: bold;"
            f" border: none; background: transparent; {font_css}"
        )
        lbl_val.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        layout.addWidget(lbl_val)

        self._lbl_sub = QLabel("")
        self._lbl_sub.setStyleSheet(
            f"color: {c['text_dim']}; font-size: 11pt; border: none; background: transparent;"
        )
        self._lbl_sub.setAlignment(Qt.AlignLeft)
        self._lbl_sub.setVisible(False)
        layout.addWidget(self._lbl_sub)

        self._lbl_val = lbl_val
        self._lbl_title = lbl_title

    def update_value(self, value: str, accent: str | None = None):
        if accent:
            mono = _theme.C["mono_font"]
            font_css = f"font-family: {mono};" if mono else ""
            val_size = "24pt" if _theme.current_name == "cyberpunk" else "18pt"
            self._lbl_val.setStyleSheet(
                f"color: {accent}; font-size: {val_size}; font-weight: bold;"
                f" border: none; background: transparent; {font_css}"
            )
        self._animate_value(value)

    def _animate_value(self, new_text: str) -> None:
        """Animate numeric value change; fall back to instant set for non-numbers."""
        # Stop any running counter animation
        if hasattr(self, "_counter_anim") and self._counter_anim:
            self._counter_anim.stop()
            self._counter_anim = None
        try:
            def _parse_numeric(text: str) -> tuple[float, str, bool, int, str | None]:
                raw = text.strip()
                suffix_local = "%"
                if raw.endswith("%"):
                    raw = raw[:-1].strip()
                else:
                    suffix_local = ""
                if not raw:
                    raise ValueError("empty numeric text")

                last_dot = raw.rfind(".")
                last_comma = raw.rfind(",")
                dec_sep: str | None = None

                if last_dot >= 0 and last_comma >= 0:
                    dec_sep = "." if last_dot > last_comma else ","
                elif last_dot >= 0:
                    after = raw[last_dot + 1:]
                    if 0 < len(after) <= 2:
                        dec_sep = "."
                elif last_comma >= 0:
                    after = raw[last_comma + 1:]
                    if 0 < len(after) <= 2:
                        dec_sep = ","

                if dec_sep == ".":
                    normalized = raw.replace(",", "")
                    decimals = len(raw.rsplit(".", 1)[1])
                elif dec_sep == ",":
                    normalized = raw.replace(".", "").replace(",", ".")
                    decimals = len(raw.rsplit(",", 1)[1])
                else:
                    normalized = raw.replace(".", "").replace(",", "")
                    decimals = 0

                value = float(normalized)
                use_float_local = dec_sep is not None
                group_sep: str | None = None
                if not use_float_local:
                    if "." in raw and "," not in raw:
                        group_sep = "."
                    elif "," in raw and "." not in raw:
                        group_sep = ","
                return value, suffix_local, use_float_local, decimals, group_sep

            new_val, suffix, use_float, decimals, group_sep = _parse_numeric(new_text)
            old_val, _, _, _, _ = _parse_numeric(self._lbl_val.text())
            if old_val == new_val:
                self._lbl_val.setText(new_text)
                return
            anim = QVariantAnimation(self)
            anim.setStartValue(old_val)
            anim.setEndValue(new_val)
            anim.setDuration(500)
            anim.setEasingCurve(QEasingCurve.OutCubic)

            def _tick(v: float) -> None:
                if use_float:
                    prec = max(1, min(2, int(decimals)))
                    txt = f"{v:.{prec}f}"
                    if "," in new_text and "." not in new_text:
                        txt = txt.replace(".", ",")
                    self._lbl_val.setText(f"{txt}{suffix}")
                else:
                    iv = int(round(v))
                    if group_sep:
                        txt = f"{iv:,}"
                        if group_sep == ".":
                            txt = txt.replace(",", ".")
                    else:
                        txt = str(iv)
                    self._lbl_val.setText(f"{txt}{suffix}")

            anim.valueChanged.connect(_tick)
            anim.start()
            self._counter_anim = anim
        except (ValueError, AttributeError):
            self._lbl_val.setText(new_text)

    def set_subtitle(self, text: str) -> None:
        self._lbl_sub.setText(text)
        self._lbl_sub.setVisible(bool(text))

    def update_title(self, title: str) -> None:
        self._lbl_title.setText(title)


# ------------------------------------------------------------
# Chart helpers
# ------------------------------------------------------------
def _make_chart(title: str) -> QChart:
    chart = QChart()
    chart.setTitle(title)
    chart.setAnimationOptions(QChart.SeriesAnimations)
    chart.setBackgroundBrush(QColor(_theme.C["chart_bg"]))
    chart_text = QColor(_theme.C["chart_text"])
    chart.setTitleBrush(chart_text)
    title_font = QFont()
    title_font.setPointSize(12)
    title_font.setWeight(QFont.Bold)
    chart.setTitleFont(title_font)
    legend = chart.legend()
    legend.setLabelColor(chart_text)
    legend_font = QFont()
    legend_font.setPointSize(11)
    legend.setFont(legend_font)
    legend.setAlignment(Qt.AlignBottom)
    chart.setMargins(QMargins(10, 8, 10, 8))
    return chart


def _make_chart_view(chart: QChart) -> QChartView:
    view = QChartView(chart)
    view.setRenderHint(QPainter.Antialiasing)
    view.setMinimumHeight(dp(320))
    view.setStyleSheet(f"background: {_theme.C['bg']}; border: 1px solid {_theme.C['card_border']}; border-radius: 8px;")
    return view


def _style_bar_axis(axis: QBarCategoryAxis | QValueAxis) -> None:
    axis.setLabelsColor(QColor(_theme.C["chart_text"]))
    axis.setGridLineColor(QColor(_theme.C["chart_grid"]))
    axis.setLinePenColor(QColor(_theme.C["chart_grid"]))


_PCT_KEYS = {"HP%", "ATK%", "DEF%", "CR", "CD", "RES", "ACC"}


def _stat_label(eff_id: int, value: Any) -> str:
    key = EFFECT_ID_TO_MAINSTAT_KEY.get(int(eff_id or 0), f"Eff {eff_id}")
    base = key.rstrip("%")
    translated = tr("card_stat." + base)
    name = translated if not translated.startswith("card_stat.") else base
    try:
        v = float(value)
        if abs(v - int(v)) < 1e-9:
            val = str(int(v))
        else:
            val = f"{v:.2f}".rstrip("0").rstrip(".")
    except Exception:
        val = str(value)
    suffix = "%" if key in _PCT_KEYS else ""
    return f"{name} +{val}{suffix}"


def _mainstat_key(eff_id: int) -> str:
    return EFFECT_ID_TO_MAINSTAT_KEY.get(int(eff_id or 0), f"Eff {int(eff_id or 0)}")


def _artifact_mainstat_label(eff_id: int, value: Any) -> str:
    focus = ARTIFACT_MAIN_FOCUS_BY_EFFECT_ID.get(int(eff_id or 0))
    if focus:
        try:
            v = float(value)
            val = str(int(v)) if abs(v - int(v)) < 1e-9 else f"{v:.2f}".rstrip("0").rstrip(".")
        except Exception:
            val = str(value)
        return f"{focus} +{val}"
    return artifact_effect_text(int(eff_id or 0), value, fallback_prefix="Effekt")



_GEM_COLOR = "#1abc9c"  # teal for gem-swapped subs


def _artifact_detail_text(art: Artifact, idx: int, eff: float) -> str:
    slot_name = tr("overview.slot_left") if int(art.slot or 0) == 1 else tr("overview.slot_right") if int(art.slot or 0) == 2 else f"Slot {int(art.slot or 0)}"
    type_name = (
        tr("art_opt.type_attribute") if int(art.type_ or 0) == 1
        else tr("art_opt.type_type") if int(art.type_ or 0) == 2
        else f"{tr('artifact.type')} {int(art.type_ or 0)}"
    )
    base_rank = int(getattr(art, "original_rank", 0) or 0)
    if base_rank <= 0:
        base_rank = int(art.rank or 0)
    quality = artifact_rank_label(base_rank, fallback_prefix="Rank")
    lines = [
        f"{tr('overview.rank', idx=idx + 1)} | {tr('overview.efficiency')} {eff:.2f}%",
        f"{tr('ui.artifact_id')}: {int(art.artifact_id or 0)}",
        f"{tr('overview.quality')} {quality} | +{int(art.level or 0)}",
    ]
    if art.pri_effect and len(art.pri_effect) >= 2:
        lines.append(f"{tr('overview.mainstat')} {_artifact_mainstat_label(int(art.pri_effect[0] or 0), art.pri_effect[1])}")
    if art.sec_effects:
        lines.append(f"<b>{tr('ui.subs')}:</b>")
        for sec in art.sec_effects:
            if not sec:
                continue
            eff_id = int(sec[0] or 0)
            val = sec[1] if len(sec) > 1 else 0
            upgrades = int(sec[2] or 0) if len(sec) > 2 else 0
            # Artifact export payload keeps conversion metadata in trailing fields.
            # Non-zero values indicate a transformed/changed substat and should be highlighted
            # analogous to rune gem-swaps.
            converted_flag = (
                (int(sec[3] or 0) > 0 if len(sec) > 3 else False)
                or (int(sec[4] or 0) > 0 if len(sec) > 4 else False)
            )
            text = f"{artifact_effect_text(eff_id, val, fallback_prefix='Effekt')} ({tr('ui.rolls', n=upgrades)})"
            if converted_flag:
                lines.append(f'<span style="color:{_GEM_COLOR}">&nbsp;&bull;&nbsp;{text}</span>')
            else:
                lines.append(f"&nbsp;&bull;&nbsp;{text}")
    return "<br>".join(lines)


def _rune_curve_tooltip(item: Tuple[float, Any], idx: int, series_name: str) -> str:
    _eff, payload = item
    rune, eff_curr, eff_hero, eff_legend = payload
    dim = _theme.C["text_dim"]
    cells = []
    for name, colour, eff in (
        (tr("overview.series_current"), "#f39c12", eff_curr),
        (tr("overview.series_hero_max"), "#4aa3ff", eff_hero),
        (tr("overview.series_legend_max"), "#2ecc71", eff_legend),
    ):
        weight = "700" if name == series_name else "400"  # the hovered curve stands out
        cells.append(
            f"<td style='padding-right:14px'><span style='color:{dim}; font-size:9pt'>{name}</span><br>"
            f"<span style='color:{colour}; font-size:12pt; font-weight:{weight}'>{eff:.1f}%</span></td>"
        )
    footer = (
        f"<span style='color:{dim}; font-size:9pt'>{tr('overview.rank', idx=idx + 1)} · {tr('overview.efficiency')}</span>"
        f"<table cellspacing='0' cellpadding='0'><tr>{''.join(cells)}</tr></table>"
    )
    return _rune_rich_tooltip(rune, footer)


def _artifact_curve_tooltip(item: Tuple[float, Any], idx: int, series_name: str) -> str:
    eff, art = item
    return f"<b>{series_name}</b><br>{_artifact_detail_text(art, idx, eff)}"


class _IndexedLineChartView(QChartView):
    def __init__(
        self,
        chart: QChart,
        series_entries: List[Tuple[str, QLineSeries, List[Tuple[float, Any]], Callable[[Tuple[float, Any], int, str], str]]],
        zoom_callback: Callable[[int], None] | None = None,
    ):
        super().__init__(chart)
        self._entries = series_entries
        self._zoom_callback = zoom_callback
        self._active_key: Optional[Tuple[str, int]] = None
        self._popup = QFrame(None, Qt.ToolTip | Qt.FramelessWindowHint)
        self._popup.setStyleSheet(
            f"QFrame {{ background: {_theme.C['popup_bg']}; border: 1px solid {_theme.C['popup_border']}; border-radius: 5px; }}"
            "QLabel { color: #e6edf3; padding: 6px 10px; }"
        )
        self._popup_layout = QVBoxLayout(self._popup)
        self._popup_layout.setContentsMargins(0, 0, 0, 0)
        self._popup_label = QLabel("")
        self._popup_label.setTextFormat(Qt.RichText)
        self._popup_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self._popup_label.setWordWrap(False)
        self._popup_layout.addWidget(self._popup_label)
        self.setRenderHint(QPainter.Antialiasing)
        self.setMinimumHeight(dp(320))
        self.setStyleSheet(f"background: {_theme.C['card_bg']}; border: 1px solid {_theme.C['card_border']}; border-radius: 4px;")
        self.setMouseTracking(True)

        # rubber-band selection state
        self._drag_start: Optional[QPointF] = None
        self._drag_current: Optional[QPointF] = None
        self._is_zoomed: bool = False

        # overlay widget for the selection rectangle
        self._rubber_band = QFrame(self)
        self._rubber_band.setStyleSheet(
            "background: rgba(74, 163, 255, 25); border: 1px solid #4aa3ff;"
        )
        self._rubber_band.hide()

    # -- rubber-band zoom helpers -----------------------

    def _apply_zoom(self, x1: float, x2: float) -> None:
        """Zoom axes to the given X range and fit Y accordingly."""
        if not self._entries:
            return
        start_idx = max(0, int(round(x1)) - 1)
        end_idx = min(len(self._entries[0][2]), int(round(x2)))
        if end_idx <= start_idx:
            return
        for ax in self.chart().axes(Qt.Horizontal):
            ax.setRange(x1, x2)
        self._fit_y(start_idx, end_idx)
        self._is_zoomed = True

    def _reset_zoom(self) -> None:
        if not self._entries:
            return
        n = len(self._entries[0][2])
        for ax in self.chart().axes(Qt.Horizontal):
            ax.setRange(1, n)
        self._fit_y(0, n)
        self._is_zoomed = False

    def _fit_y(self, start_idx: int, end_idx: int) -> None:
        all_vals: List[float] = []
        for _, _, items, _ in self._entries:
            for i in range(start_idx, min(end_idx, len(items))):
                all_vals.append(float(items[i][0]))
        if not all_vals:
            return
        min_v, max_v = min(all_vals), max(all_vals)
        pad = max(2.0, (max_v - min_v) * 0.12)
        for ax in self.chart().axes(Qt.Vertical):
            ax.setRange(max(0.0, min_v - pad), max_v + pad)

    def _update_rubber_band(self) -> None:
        if self._drag_start is None or self._drag_current is None:
            self._rubber_band.hide()
            return
        plot = self.chart().plotArea()
        x1 = max(self._drag_start.x(), plot.left())
        x2 = min(self._drag_current.x(), plot.right())
        if x1 > x2:
            x1, x2 = x2, x1
        y1 = plot.top()
        y2 = plot.bottom()
        self._rubber_band.setGeometry(int(x1), int(y1), max(1, int(x2 - x1)), int(y2 - y1))
        self._rubber_band.show()

    # -- mouse events ----------------------------------

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            pos = event.position()
            if self.chart().plotArea().contains(pos):
                self._drag_start = pos
                self._drag_current = pos
                self._popup.hide()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._is_zoomed:
            self._reset_zoom()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._drag_start is not None:
            end = event.position()
            start = self._drag_start
            self._drag_start = None
            self._drag_current = None
            self._rubber_band.hide()

            if self._entries:
                plot = self.chart().plotArea()
                px1 = max(start.x(), plot.left())
                px2 = min(end.x(), plot.right())
                if px1 > px2:
                    px1, px2 = px2, px1
                if px2 - px1 > 8:
                    ref_series = self._entries[0][1]
                    v1 = self.chart().mapToValue(QPointF(px1, 0), ref_series)
                    v2 = self.chart().mapToValue(QPointF(px2, 0), ref_series)
                    self._apply_zoom(max(1.0, v1.x()), min(float(len(self._entries[0][2])), v2.x()))
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_start is not None:
            self._drag_current = event.position()
            self._update_rubber_band()
            event.accept()
            return
        # original tooltip logic below
        pos = event.position()
        plot = self.chart().plotArea()
        if not plot.contains(pos):
            self._active_key = None
            self._popup.hide()
            super().mouseMoveEvent(event)
            return
        if not self._entries:
            self._active_key = None
            self._popup.hide()
            super().mouseMoveEvent(event)
            return

        value = self.chart().mapToValue(pos, self._entries[0][1])
        idx = int(round(value.x())) - 1
        if idx < 0:
            self._active_key = None
            self._popup.hide()
            super().mouseMoveEvent(event)
            return

        closest: Optional[Tuple[float, str, int, Tuple[float, Any], Callable[[Tuple[float, Any], int, str], str], QLineSeries]] = None
        for name, series, items, tooltip_fn in self._entries:
            if idx >= len(items):
                continue
            point_eff = float(items[idx][0])
            point_pos = self.chart().mapToPosition(QPointF(float(idx + 1), point_eff), series)
            dx = abs(point_pos.x() - pos.x())
            dy = abs(point_pos.y() - pos.y())
            if dx > 10 or dy > 16:
                continue
            dist = dx + dy
            cand = (dist, name, idx, items[idx], tooltip_fn, series)
            if closest is None or dist < closest[0]:
                closest = cand

        if closest is None:
            self._active_key = None
            self._popup.hide()
            super().mouseMoveEvent(event)
            return

        _, series_name, i, item, tooltip_fn, _ = closest
        active_key = (series_name, i)
        if self._active_key != active_key:
            self._active_key = active_key
            self._popup_label.setText(tooltip_fn(item, i, series_name))
            self._popup.adjustSize()
            gpos = event.globalPosition().toPoint()
            popup_size = self._popup.sizeHint()
            screen = self.screen()
            if screen:
                avail = screen.availableGeometry()
                x = gpos.x() + 14
                y = gpos.y() + 14
                # Flip left if popup would exceed right edge
                if x + popup_size.width() > avail.right():
                    x = gpos.x() - popup_size.width() - 14
                # Flip up if popup would exceed bottom edge
                if y + popup_size.height() > avail.bottom():
                    y = gpos.y() - popup_size.height() - 14
                self._popup.move(x, y)
            else:
                self._popup.move(gpos.x() + 14, gpos.y() + 14)
            self._popup.show()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        self._active_key = None
        self._popup.hide()
        self._drag_start = None
        self._drag_current = None
        self._rubber_band.hide()
        super().leaveEvent(event)

    def wheelEvent(self, event) -> None:
        if self._zoom_callback is None:
            super().wheelEvent(event)
            return
        if not (event.modifiers() & Qt.ControlModifier):
            super().wheelEvent(event)
            return
        delta = event.angleDelta().y()
        if delta == 0:
            return
        step = -50 if delta > 0 else 50
        self._zoom_callback(step)
        event.accept()


class _BarRows(QWidget):
    """Painted ranked bars: icon, name, bar, count and share per row."""

    ROW_H = 24

    def __init__(self, on_click: Callable[[int], None]):
        super().__init__()
        self.rows: List[Tuple[QIcon, str, int]] = []
        self.clickable = True
        self._on_click = on_click
        self._hover = -1
        self.setMouseTracking(True)

    def set_rows(self, rows: List[Tuple[QIcon, str, int]], clickable: bool) -> None:
        self.rows, self.clickable, self._hover = rows, clickable, -1
        self.setFixedHeight(len(rows) * dp(self.ROW_H))
        self.update()

    def _row_at(self, y: float) -> int:
        idx = int(y // dp(self.ROW_H))
        return idx if 0 <= idx < len(self.rows) else -1

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        idx = self._row_at(event.position().y())
        self.setCursor(Qt.PointingHandCursor if idx >= 0 and self.clickable else Qt.ArrowCursor)
        if idx != self._hover:
            self._hover = idx
            self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = -1
        self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        idx = self._row_at(event.position().y())
        if event.button() == Qt.LeftButton and idx >= 0 and self.clickable:
            self._on_click(idx)

    def paintEvent(self, event) -> None:  # noqa: N802
        if not self.rows:
            return
        c = _theme.C
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        row_h = dp(self.ROW_H)
        total = sum(n for _i, _l, n in self.rows) or 1
        peak = max(n for _i, _l, n in self.rows) or 1
        icon_w = dp(26) if any(not icon.isNull() for icon, _l, _n in self.rows) else 0
        label_x, label_w, num_w = dp(4) + icon_w, dp(100), dp(92)
        bar_x = label_x + label_w
        bar_w = max(dp(20), self.width() - bar_x - num_w)
        fm = QFontMetrics(self.font())
        for i, (icon, label, n) in enumerate(self.rows):
            y = i * row_h
            if i == self._hover and self.clickable:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(c["bg_mid"]))
                p.drawRoundedRect(QRectF(0, y + 1, self.width(), row_h - 2), dp(6), dp(6))
            if not icon.isNull():
                icon.paint(p, QRect(dp(4), y + (row_h - dp(18)) // 2, dp(18), dp(18)))
            p.setPen(QColor(c["text"]))
            p.drawText(QRect(label_x, y, label_w - dp(6), row_h), Qt.AlignVCenter | Qt.AlignLeft,
                       fm.elidedText(label, Qt.ElideRight, label_w - dp(6)))
            track = QRectF(bar_x, y + row_h / 2 - dp(4), bar_w, dp(8))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(c["bg_input"]))
            p.drawRoundedRect(track, dp(4), dp(4))
            fill = QColor(c["accent"])
            p.setBrush(fill.lighter(120) if i == self._hover else fill)
            p.drawRoundedRect(QRectF(bar_x, track.y(), max(dp(4), bar_w * n / peak), dp(8)), dp(4), dp(4))
            p.setPen(QColor(c["text"]))
            p.drawText(QRect(bar_x + bar_w, y, dp(42), row_h), Qt.AlignVCenter | Qt.AlignRight, str(n))
            p.setPen(QColor(c["text_dim"]))
            p.drawText(QRect(bar_x + bar_w + dp(46), y, dp(38), row_h), Qt.AlignVCenter | Qt.AlignRight,
                       f"{100 * n / total:.0f}%")
        p.end()


class _RuneSetBars(QFrame):
    """Rune sets as ranked bars, largest first; a click drills down: set -> slots -> main stats."""

    def __init__(self, runes: List[Rune], parent=None):
        super().__init__(parent)
        c = _theme.C
        self.setObjectName("runeSetBars")
        self.setStyleSheet(
            f"QFrame#runeSetBars {{ background: {c['card_bg']}; border: 1px solid {c['card_border']}; border-radius: {dp(8)}px; }}"
            "QLabel, QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }"
        )
        self._all = list(runes or [])
        self._stack: List[Tuple[str, List[Rune]]] = []  # drill path: (label, runes)
        self._groups: List[List[Rune]] = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(dp(14), dp(10), dp(10), dp(8))
        lay.setSpacing(dp(4))
        head = QHBoxLayout()
        self._title = QLabel()
        self._title.setStyleSheet(f"color: {c['text']}; font-size: 12pt; font-weight: 700;")
        head.addWidget(self._title, 1)
        self._total = QLabel()
        self._total.setStyleSheet(f"color: {c['text_dim']};")
        head.addWidget(self._total)
        lay.addLayout(head)
        sub = QHBoxLayout()
        self._back = QPushButton()
        self._back.setStyleSheet(
            f"QPushButton {{ background: transparent; border: none; color: {c['accent']}; padding: 0px {dp(2)}px;"
            f" min-height: 0px; font-size: 10pt; font-weight: 600; }} QPushButton:hover {{ color: {c['text']}; }}"
        )
        self._back.setCursor(Qt.PointingHandCursor)
        self._back.clicked.connect(self._go_back)
        sub.addWidget(self._back)
        self._hint = QLabel()
        self._hint.setStyleSheet(f"color: {c['text_dim']}; font-size: 10pt;")
        sub.addWidget(self._hint, 1)
        lay.addLayout(sub)
        self._bars = _BarRows(self._drill)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(self._bars)
        lay.addWidget(scroll, 1)
        self._rebuild()

    def _rebuild(self) -> None:
        runes = self._stack[-1][1] if self._stack else self._all
        level = len(self._stack)
        groups: dict[Any, List[Rune]] = {}
        if level == 0:
            for r in runes:
                groups.setdefault(int(r.set_id or 0), []).append(r)
            ranked = sorted(groups.items(), key=lambda kv: -len(kv[1]))
            rows = [(_rune_set_icon_cached(str(_ASSETS), sid), SET_NAMES.get(sid, f"Set {sid}"), lst) for sid, lst in ranked]
            title = tr("overview.set_dist_chart")
        elif level == 1:
            for r in runes:
                groups.setdefault(int(r.slot_no or 0), []).append(r)
            rows = [(QIcon(), f"{tr('ui.slot')} {slot}", groups[slot]) for slot in range(1, 7) if slot in groups]
            title = tr("overview.set_slot_dist_chart", name=self._stack[0][0])
        else:
            for r in runes:
                groups.setdefault(_mainstat_key(int(r.pri_eff[0] if r.pri_eff else 0)), []).append(r)
            rows = [(QIcon(), key, lst) for key, lst in sorted(groups.items(), key=lambda kv: -len(kv[1]))]
            title = tr("overview.slot_mainstat_dist_chart", name=self._stack[0][0], slot=self._stack[1][0])
        self._groups = [lst for _icon, _label, lst in rows]
        self._bars.set_rows([(icon, label, len(lst)) for icon, label, lst in rows], clickable=level < 2)
        self._title.setText(title)
        self._total.setText(tr("overview.drill_center_count", count=len(runes)))
        self._back.setVisible(level > 0)
        self._back.setText("‹ " + (self._stack[-2][0] if level > 1 else tr("overview.drill_center_sets")))
        self._hint.setText(tr("overview.drill_hint_sets") if level == 0 else tr("overview.drill_hint_slots") if level == 1 else "")

    def _drill(self, idx: int) -> None:
        label = self._bars.rows[idx][1]
        # slot rows read "Slot 2": keep just the number for the main-stat title
        self._stack.append((label.split()[-1] if self._stack else label, self._groups[idx]))
        self._rebuild()

    def _go_back(self) -> None:
        self._stack.pop()
        self._rebuild()


# ------------------------------------------------------------
# Overview widget
# ------------------------------------------------------------
class OverviewWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        _bg = _theme.C["bg"]
        self.setStyleSheet(f"background: {_bg};")
        self._account: Optional[AccountData] = None

        self._views = QStackedLayout(self)
        self._empty = QLabel(tr("overview.empty"))
        self._empty.setWordWrap(True)
        self._empty.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self._empty.setContentsMargins(dp(22), dp(22), dp(22), 0)
        self._empty.setStyleSheet(
            f"background: {_theme.C['tab_pane']}; color: {_theme.C['text_dim']}; font-size: 11pt;"
        )
        self._views.addWidget(self._empty)
        self._dashboard = QWidget()
        self._views.addWidget(self._dashboard)
        outer = QVBoxLayout(self._dashboard)
        outer.setContentsMargins(dp(8), dp(8), dp(8), dp(8))
        outer.setSpacing(dp(8))

        # top section: cards left, rune set distribution right
        self._top_overview_row = QHBoxLayout()
        self._top_overview_row.setSpacing(dp(8))
        outer.addLayout(self._top_overview_row)

        self._cards_host = QWidget()
        self._cards_host.setStyleSheet(f"background: {_bg};")
        self._cards_grid = QGridLayout(self._cards_host)
        self._cards_grid.setContentsMargins(0, 0, 0, 0)
        self._cards_grid.setSpacing(dp(8))
        self._top_overview_row.addWidget(self._cards_host, 3)

        c = _theme.C
        self._card_units = _SummaryCard(tr("overview.monsters"), "\u2014")
        self._card_runes = _SummaryCard(tr("overview.runes"), "\u2014")
        self._card_artifacts = _SummaryCard(tr("overview.artifacts"), "\u2014")
        self._card_rune_avg = _SummaryCard(tr("overview.rune_eff"), "\u2014", c["overview_green"])
        self._card_art_avg_t1 = _SummaryCard(tr("overview.attr_art_eff"), "—", c["overview_purple"])
        self._card_art_avg_t2 = _SummaryCard(tr("overview.type_art_eff"), "—", c["overview_purple"])
        self._card_rune_best = _SummaryCard(tr("overview.best_rune"), "\u2014", c["overview_orange"])

        self._set_eff_cards: dict[int, _SummaryCard] = {}
        for sid in _IMPORTANT_SET_IDS:
            name = SET_NAMES.get(sid, f"Set {sid}")
            card = _SummaryCard(tr("overview.set_eff", name=name), "\u2014", c["overview_green"])
            self._set_eff_cards[sid] = card

        # row 1: count cards
        self._cards_grid.addWidget(self._card_units, 0, 0)
        self._cards_grid.addWidget(self._card_runes, 0, 1)
        self._cards_grid.addWidget(self._card_artifacts, 0, 2)

        # row 2: core efficiency cards
        self._cards_grid.addWidget(self._card_rune_avg, 1, 0)
        self._cards_grid.addWidget(self._card_art_avg_t1, 1, 1)
        self._cards_grid.addWidget(self._card_art_avg_t2, 1, 2)
        self._cards_grid.addWidget(self._card_rune_best, 1, 3)

        # remaining rows: important set efficiencies
        for i, sid in enumerate(_IMPORTANT_SET_IDS):
            row = 2 + (i // 4)
            col = i % 4
            self._cards_grid.addWidget(self._set_eff_cards[sid], row, col)

        self._rune_set_host = QWidget()
        self._rune_set_host_layout = QVBoxLayout(self._rune_set_host)
        self._rune_set_host_layout.setContentsMargins(0, 0, 0, 0)
        self._rune_set_host_layout.setSpacing(0)
        self._top_overview_row.addWidget(self._rune_set_host, 2)

        controls_row = QHBoxLayout()
        controls_row.setSpacing(dp(8))
        self._lbl_top_n = QLabel(tr("overview.chart_top_label"))
        self._lbl_top_n.setStyleSheet(f"color: {_theme.C['text_dim']};")
        self._top_n_combo = QComboBox()
        self._top_n_combo.setStyleSheet(
            f"color: {_theme.C['text']}; background: {_theme.C['card_bg']}; border: 1px solid {_theme.C['card_border']};"
        )
        for n in (100, 400, 800, 1000):
            self._top_n_combo.addItem(str(n), int(n))
        self._top_n_combo.setCurrentIndex(max(0, self._top_n_combo.findData(400)))
        self._top_n_combo.currentIndexChanged.connect(self._on_top_n_changed)
        self._lbl_rune_set_filter = QLabel(tr("overview.rune_set_filter_label"))
        self._lbl_rune_set_filter.setStyleSheet(f"color: {_theme.C['text_dim']};")
        self._rune_set_filter_combo = QComboBox()
        self._rune_set_filter_combo.setStyleSheet(
            f"color: {_theme.C['text']}; background: {_theme.C['card_bg']}; border: 1px solid {_theme.C['card_border']};"
        )
        self._rune_set_filter_combo.currentIndexChanged.connect(self._on_rune_set_filter_changed)
        controls_row.addWidget(self._lbl_top_n)
        controls_row.addWidget(self._top_n_combo)
        controls_row.addWidget(self._lbl_rune_set_filter)
        controls_row.addWidget(self._rune_set_filter_combo)
        controls_row.addStretch(1)
        outer.addLayout(controls_row)

        # -- scrollable chart grid --------------------
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet(f"QScrollArea {{ border: none; background: {_bg}; }}")
        outer.addWidget(scroll, 1)

        container = QWidget()
        container.setStyleSheet(f"background: {_bg};")
        self._grid = QGridLayout(container)
        self._grid.setSpacing(dp(8))
        scroll.setWidget(container)

        # placeholders for charts
        self._rune_eff_view: QChartView | None = None
        self._rune_set_view: QWidget | None = None
        self._art_eff_view: QChartView | None = None

    # -- public API ------------------------------------
    def set_data(self, account: AccountData | None) -> None:
        self._account = account
        if account is None:
            self._views.setCurrentWidget(self._empty)
            return
        self._views.setCurrentWidget(self._dashboard)
        self._refresh_rune_set_filter_options()
        self._update_cards(account)
        self._build_charts(account)

    def retranslate(self) -> None:
        self._empty.setText(tr("overview.empty"))
        self._card_units.update_title(tr("overview.monsters"))
        self._card_runes.update_title(tr("overview.runes"))
        self._card_artifacts.update_title(tr("overview.artifacts"))
        self._card_rune_avg.update_title(tr("overview.rune_eff"))
        self._card_art_avg_t1.update_title(tr("overview.attr_art_eff"))
        self._card_art_avg_t2.update_title(tr("overview.type_art_eff"))
        self._card_rune_best.update_title(tr("overview.best_rune"))
        self._lbl_top_n.setText(tr("overview.chart_top_label"))
        self._lbl_rune_set_filter.setText(tr("overview.rune_set_filter_label"))
        self._refresh_rune_set_filter_options()
        for sid, card in self._set_eff_cards.items():
            name = SET_NAMES.get(sid, f"Set {sid}")
            card.update_title(tr("overview.set_eff", name=name))
        if self._account is not None:
            self._build_charts(self._account)

    # -- cards -----------------------------------------
    def _update_cards(self, acc: AccountData) -> None:
        rune_stats = compute_rune_overview_stats(acc.runes, list(self._set_eff_cards.keys()))
        art_stats = compute_artifact_overview_stats(acc.artifacts)

        self._card_units.update_value(str(len(acc.units_by_id)))
        self._card_units.set_subtitle("")
        self._card_runes.update_value(f"{rune_stats.n_runes:,}".replace(",", "."))
        self._card_runes.set_subtitle("")
        self._card_artifacts.update_value(f"{art_stats.n_artifacts:,}".replace(",", "."))
        self._card_artifacts.set_subtitle("")

        if rune_stats.avg_eff is not None:
            self._card_rune_avg.update_value(f"{rune_stats.avg_eff:.1f}%")
        self._card_rune_avg.set_subtitle("")
        if rune_stats.best_eff is not None:
            self._card_rune_best.update_value(f"{rune_stats.best_eff:.1f}%")
        self._card_rune_best.set_subtitle("")

        if art_stats.avg_eff_t1 is not None:
            self._card_art_avg_t1.update_value(f"{art_stats.avg_eff_t1:.1f}%")
        else:
            self._card_art_avg_t1.update_value("—")
        self._card_art_avg_t1.set_subtitle("")

        if art_stats.avg_eff_t2 is not None:
            self._card_art_avg_t2.update_value(f"{art_stats.avg_eff_t2:.1f}%")
        else:
            self._card_art_avg_t2.update_value("—")
        self._card_art_avg_t2.set_subtitle("")

        for sid, card in self._set_eff_cards.items():
            avg_v = rune_stats.set_avg_eff.get(sid)
            if avg_v is not None:
                card.update_value(f"{avg_v:.1f}%")
            else:
                card.update_value("\u2014")
            card.set_subtitle("")

    # -- charts ----------------------------------------
    def _clear_grid(self) -> None:
        while self._rune_set_host_layout.count():
            item = self._rune_set_host_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        while self._grid.count():
            item = self._grid.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

    def _build_charts(self, acc: AccountData) -> None:
        self._clear_grid()

        filtered_runes = relevant_runes(acc.runes)
        rune_items = ranked_rune_items(acc.runes)
        art_items = ranked_artifact_items(acc.artifacts)

        self._rune_eff_view = self._build_rune_eff_chart(rune_items)
        self._rune_set_view = self._build_rune_set_chart(filtered_runes)
        self._art_eff_view = self._build_art_eff_chart(art_items)
        self._rune_set_host_layout.addWidget(self._rune_set_view, 1)

        self._grid.addWidget(self._rune_eff_view, 0, 0, 1, 2)
        self._grid.addWidget(self._art_eff_view, 1, 0, 1, 2)

    def _on_top_n_changed(self, _value: int) -> None:
        if self._account is not None:
            self._build_charts(self._account)

    def _on_rune_set_filter_changed(self, _value: int) -> None:
        if self._account is not None:
            self._build_charts(self._account)

    def _selected_rune_set_id(self) -> int:
        return int(self._rune_set_filter_combo.currentData() or 0)

    def _refresh_rune_set_filter_options(self) -> None:
        selected = self._selected_rune_set_id()
        self._rune_set_filter_combo.blockSignals(True)
        self._rune_set_filter_combo.clear()
        self._rune_set_filter_combo.addItem(tr("overview.filter_all_sets"), 0)

        if self._account is not None:
            filtered_runes = relevant_runes(self._account.runes)
            set_ids = sorted(
                {int(r.set_id or 0) for r in filtered_runes if int(r.set_id or 0) > 0},
                key=lambda sid: SET_NAMES.get(sid, f"Set {sid}"),
            )
            for sid in set_ids:
                self._rune_set_filter_combo.addItem(SET_NAMES.get(sid, f"Set {sid}"), sid)

        idx = self._rune_set_filter_combo.findData(selected)
        self._rune_set_filter_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self._rune_set_filter_combo.blockSignals(False)

    def _change_top_n(self, delta: int) -> None:
        cur_idx = int(self._top_n_combo.currentIndex())
        if cur_idx < 0:
            return
        if int(delta) < 0:
            nxt_idx = max(0, cur_idx - 1)
        elif int(delta) > 0:
            nxt_idx = min(self._top_n_combo.count() - 1, cur_idx + 1)
        else:
            return
        if nxt_idx != cur_idx:
            self._top_n_combo.setCurrentIndex(nxt_idx)

    def _build_rune_eff_chart(self, items: List[Tuple[float, Rune]]) -> QChartView:
        selected_set_id = self._selected_rune_set_id()
        if selected_set_id > 0:
            items = [(eff, rune) for eff, rune in items if int(rune.set_id or 0) == selected_set_id]

        top_n = int(self._top_n_combo.currentData() or 400)
        ranked_base = sorted(items, key=lambda x: x[0], reverse=True)[:top_n]
        ranked_payload: List[Tuple[Rune, float, float, float]] = []
        for curr_eff, rune in ranked_base:
            hero_eff = rune_efficiency_max(rune, "hero")
            legend_eff = rune_efficiency_max(rune, "legend")
            ranked_payload.append((rune, curr_eff, hero_eff, legend_eff))
        n = len(ranked_payload)

        current_items: List[Tuple[float, Any]] = []
        hero_items: List[Tuple[float, Any]] = []
        legend_items: List[Tuple[float, Any]] = []
        for rune, curr_eff, hero_eff, legend_eff in ranked_payload:
            payload = (rune, curr_eff, hero_eff, legend_eff)
            current_items.append((curr_eff, payload))
            hero_items.append((hero_eff, payload))
            legend_items.append((legend_eff, payload))

        series_current = QLineSeries()
        series_current.setName(tr("overview.series_current"))
        _pen = QPen(QColor("#f39c12")); _pen.setWidthF(2.5)
        series_current.setPen(_pen)
        for idx, (eff, _) in enumerate(current_items, start=1):
            series_current.append(float(idx), float(eff))

        series_hero = QLineSeries()
        series_hero.setName(tr("overview.series_hero_max"))
        _pen = QPen(QColor("#4aa3ff")); _pen.setWidthF(1.5)
        series_hero.setPen(_pen)
        for idx, (eff, _) in enumerate(hero_items, start=1):
            series_hero.append(float(idx), float(eff))

        series_legend = QLineSeries()
        series_legend.setName(tr("overview.series_legend_max"))
        _pen = QPen(QColor("#2ecc71")); _pen.setWidthF(1.5)
        series_legend.setPen(_pen)
        for idx, (eff, _) in enumerate(legend_items, start=1):
            series_legend.append(float(idx), float(eff))

        chart_title = tr("overview.rune_eff_chart", n=top_n)
        if selected_set_id > 0:
            chart_title = f"{chart_title} - {SET_NAMES.get(selected_set_id, f'Set {selected_set_id}')}"
        chart = _make_chart(chart_title)
        chart.addSeries(series_current)
        chart.addSeries(series_hero)
        chart.addSeries(series_legend)
        chart.legend().setVisible(True)

        ax_x = QValueAxis()
        ax_x.setLabelFormat("%d")
        ax_x.setRange(1, max(n, 1))
        ax_x.setTitleText(tr("overview.axis_count"))
        _style_bar_axis(ax_x)
        chart.addAxis(ax_x, Qt.AlignBottom)
        series_current.attachAxis(ax_x)
        series_hero.attachAxis(ax_x)
        series_legend.attachAxis(ax_x)

        ax_y = QValueAxis()
        all_vals = [x[0] for x in current_items] + [x[0] for x in hero_items] + [x[0] for x in legend_items]
        if all_vals:
            min_eff = min(all_vals)
            max_eff = max(all_vals)
            pad = max(6.0, (max_eff - min_eff) * 0.12)
            ax_y.setRange(max(0.0, min_eff - pad), max_eff + pad)
        else:
            ax_y.setRange(0, 100)
        ax_y.setLabelFormat("%.1f")
        ax_y.setTitleText(tr("overview.axis_eff"))
        _style_bar_axis(ax_y)
        chart.addAxis(ax_y, Qt.AlignLeft)
        series_current.attachAxis(ax_y)
        series_hero.attachAxis(ax_y)
        series_legend.attachAxis(ax_y)

        return _IndexedLineChartView(
            chart,
            [
                (tr("overview.series_current"), series_current, current_items, _rune_curve_tooltip),
                (tr("overview.series_hero_max"), series_hero, hero_items, _rune_curve_tooltip),
                (tr("overview.series_legend_max"), series_legend, legend_items, _rune_curve_tooltip),
            ],
            zoom_callback=self._change_top_n,
        )

    def _build_rune_set_chart(self, runes: List[Rune]) -> QWidget:
        return _RuneSetBars(runes)

    def _build_art_eff_chart(self, items: List[Tuple[float, Artifact]]) -> QChartView:
        top_n = int(self._top_n_combo.currentData() or 400)
        by_type: dict[int, List[Tuple[float, Artifact]]] = {1: [], 2: []}
        for eff, art in items:
            t = int(art.type_ or 0)
            if t in by_type:
                by_type[t].append((eff, art))

        chart = _make_chart(tr("overview.art_eff_chart", n=top_n))
        chart.legend().setVisible(True)

        entries: List[Tuple[str, QLineSeries, List[Tuple[float, Any]], Callable[[Tuple[float, Any], int, str], str]]] = []
        max_len = 0
        all_vals: List[float] = []
        colors = {1: "#1abc9c", 2: "#4aa3ff"}
        names = {1: tr("overview.series_attr_art"), 2: tr("overview.series_type_art")}

        for t in (1, 2):
            ranked = sorted(by_type[t], key=lambda x: x[0], reverse=True)[:top_n]
            if not ranked:
                continue
            s = QLineSeries()
            s.setName(names[t])
            _pen = QPen(QColor(colors[t])); _pen.setWidthF(2.0)
            s.setPen(_pen)
            wrapped: List[Tuple[float, Any]] = []
            for idx, (eff, art) in enumerate(ranked, start=1):
                wrapped.append((eff, art))
                s.append(float(idx), float(eff))
                all_vals.append(float(eff))
            chart.addSeries(s)
            entries.append((names[t], s, wrapped, _artifact_curve_tooltip))
            max_len = max(max_len, len(ranked))

        ax_x = QValueAxis()
        ax_x.setLabelFormat("%d")
        ax_x.setRange(1, max(max_len, 1))
        ax_x.setTitleText(tr("overview.axis_count"))
        _style_bar_axis(ax_x)
        chart.addAxis(ax_x, Qt.AlignBottom)
        for _, s, _, _ in entries:
            s.attachAxis(ax_x)

        ax_y = QValueAxis()
        if all_vals:
            min_eff = min(all_vals)
            max_eff = max(all_vals)
            pad = max(5.0, (max_eff - min_eff) * 0.12)
            ax_y.setRange(max(0.0, min_eff - pad), max_eff + pad)
        else:
            ax_y.setRange(0, 100)
        ax_y.setLabelFormat("%.1f")
        ax_y.setTitleText(tr("overview.axis_eff"))
        _style_bar_axis(ax_y)
        chart.addAxis(ax_y, Qt.AlignLeft)
        for _, s, _, _ in entries:
            s.attachAxis(ax_y)

        return _IndexedLineChartView(chart, entries, zoom_callback=self._change_top_n)
