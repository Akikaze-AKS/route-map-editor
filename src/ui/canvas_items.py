"""QGraphicsItem subclasses for stations, route segments, and draggable line labels."""

from __future__ import annotations

import math
from typing import Callable

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
    QPixmap,
    QTransform,
)
from PySide6.QtWidgets import (
    QGraphicsEllipseItem,
    QGraphicsItem,
    QGraphicsLineItem,
    QGraphicsSceneMouseEvent,
    QGraphicsSimpleTextItem,
    QStyleOptionGraphicsItem,
    QWidget,
)

from src.models.map_data import (
    ImageBox,
    LegendSettings,
    Line,
    MapData,
    Segment,
    Station,
    StationStyleTheme,
    TextBox,
    default_station_theme,
)
from src.ui.i18n import tr


VERTICAL_CHAR_MAP = str.maketrans(
    {
        "ー": "︱",
        "－": "︱",
        "-": "｜",
        "（": "︵",
        "）": "︶",
        "(": "︵",
        ")": "︶",
    }
)


def _to_vertical_text(text: str) -> str:
    """Convert a station name string into vertical writing (one character per line)."""
    if not text or "\n" in text:
        return text
    return "\n".join(text.translate(VERTICAL_CHAR_MAP))


class CompactLabelItem(QGraphicsItem):
    """Text label item that uses horizontal character pitch for vertical multi-line text."""

    def __init__(self, text: str = "", parent: QGraphicsItem | None = None) -> None:
        super().__init__(parent)
        self._text: str = text
        self._font: QFont = QFont()
        self._brush: QBrush = QBrush(QColor("#000000"))
        self._vertical_spacing: float = 0.0
        self._rect: QRectF = QRectF()
        self._line_step: float = 0.0
        self._recompute_bounds()

    def setVerticalSpacing(self, spacing: float) -> None:
        val = float(spacing)
        if abs(self._vertical_spacing - val) > 1e-6:
            self._vertical_spacing = val
            self._recompute_bounds()

    def text(self) -> str:
        return self._text

    def setText(self, text: str) -> None:
        if self._text != text:
            self._text = text
            self._recompute_bounds()

    def font(self) -> QFont:
        return QFont(self._font)

    def setFont(self, font: QFont) -> None:
        self._font = QFont(font)
        self._recompute_bounds()

    def brush(self) -> QBrush:
        return QBrush(self._brush)

    def setBrush(self, brush: QBrush) -> None:
        self._brush = QBrush(brush)
        self.update()

    def _recompute_bounds(self) -> None:
        self.prepareGeometryChange()
        metrics = QFontMetricsF(self._font)
        if not self._text:
            self._rect = QRectF(0.0, 0.0, 0.0, 0.0)
            self._line_step = 0.0
            self.update()
            return

        if "\n" not in self._text:
            w = max(metrics.horizontalAdvance(self._text), metrics.boundingRect(self._text).width())
            h = metrics.height()
            self._rect = QRectF(0.0, 0.0, w, h)
            self._line_step = h
        else:
            lines = self._text.split("\n")
            pitch = max(
                metrics.horizontalAdvance("あ"),
                metrics.boundingRect("あ").height() * 0.85,
                metrics.ascent() * 1.05,
            )
            self._line_step = max(6.0, pitch + self._vertical_spacing)
            max_w = max(
                (max(metrics.horizontalAdvance(ch), pitch * 0.6) for ch in lines),
                default=pitch,
            )
            self._rect = QRectF(0.0, 0.0, max_w, self._line_step * len(lines))
        self.update()

    def boundingRect(self) -> QRectF:
        return self._rect

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        if not self._text:
            return
        painter.save()
        painter.setFont(self._font)
        painter.setPen(QPen(self._brush.color()))
        if "\n" not in self._text:
            painter.drawText(
                self._rect,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                self._text,
            )
        else:
            lines = self._text.split("\n")
            for idx, ch in enumerate(lines):
                cell = QRectF(
                    0.0,
                    idx * self._line_step,
                    self._rect.width(),
                    self._line_step,
                )
                painter.drawText(cell, Qt.AlignmentFlag.AlignCenter, ch)
        painter.restore()


def offset_polyline(points: list[QPointF], offset: float) -> list[QPointF]:
    """Shift a polyline laterally by a uniform `offset` pixels along its left-hand normal."""
    if len(points) < 2 or abs(offset) < 1e-6:
        return list(points)
    return offset_polyline_per_edge(points, [offset] * (len(points) - 1))


def offset_polyline_per_edge(
    points: list[QPointF], edge_offsets: list[float]
) -> list[QPointF]:
    """Shift each edge i of a polyline laterally by edge_offsets[i] with smooth lane transitions."""
    n = len(points)
    m = n - 1
    if m < 1:
        return list(points)

    offsets = [float(edge_offsets[i]) if i < len(edge_offsets) else 0.0 for i in range(m)]
    if all(abs(d) < 1e-6 for d in offsets):
        return list(points)

    edge_dirs: list[tuple[float, float]] = []
    edge_lens: list[float] = []
    edge_starts: list[QPointF] = []
    edge_ends: list[QPointF] = []

    for i in range(m):
        dx = points[i + 1].x() - points[i].x()
        dy = points[i + 1].y() - points[i].y()
        length = math.hypot(dx, dy)
        edge_lens.append(length)
        if length < 1e-6:
            ux, uy, nx, ny = 0.0, 0.0, 0.0, 0.0
        else:
            ux, uy = dx / length, dy / length
            nx, ny = -uy, ux
        edge_dirs.append((ux, uy))
        d = offsets[i]
        edge_starts.append(QPointF(points[i].x() + nx * d, points[i].y() + ny * d))
        edge_ends.append(QPointF(points[i + 1].x() + nx * d, points[i + 1].y() + ny * d))

    result: list[QPointF] = [edge_starts[0]]
    for i in range(1, m):
        e_prev = edge_ends[i - 1]
        s_next = edge_starts[i]
        if math.hypot(s_next.x() - e_prev.x(), s_next.y() - e_prev.y()) < 1e-4:
            result.append(s_next)
            continue

        u1x, u1y = edge_dirs[i - 1]
        u2x, u2y = edge_dirs[i]
        cross = u1x * u2y - u1y * u2x

        if abs(cross) > 0.08:
            t = (
                (s_next.x() - e_prev.x()) * u2y - (s_next.y() - e_prev.y()) * u2x
            ) / cross
            inter = QPointF(e_prev.x() + u1x * t, e_prev.y() + u1y * t)
            limit = max(abs(offsets[i - 1]), abs(offsets[i])) * 3.5 + 8.0
            if math.hypot(inter.x() - points[i].x(), inter.y() - points[i].y()) <= limit:
                result.append(inter)
            else:
                result.append(e_prev)
                result.append(s_next)
        else:
            # Nearly collinear transition between different parallel offsets
            d_prev = abs(offsets[i - 1])
            d_next = abs(offsets[i])
            if d_prev < d_next:
                t_len = min(22.0, edge_lens[i - 1] * 0.25)
                if t_len > 1.0:
                    result.append(
                        QPointF(e_prev.x() - u1x * t_len, e_prev.y() - u1y * t_len)
                    )
                result.append(s_next)
            elif d_prev > d_next:
                result.append(e_prev)
                t_len = min(22.0, edge_lens[i] * 0.25)
                if t_len > 1.0:
                    result.append(
                        QPointF(s_next.x() + u2x * t_len, s_next.y() + u2y * t_len)
                    )
            else:
                result.append(e_prev)
                result.append(s_next)

    result.append(edge_ends[-1])
    return result


def build_curve_path_and_anchors(
    points: list[QPointF],
    corner_radius: float = 42.0,
    edge_offsets: list[float] | None = None,
) -> tuple[QPainterPath, list[QPointF]]:
    """Build a crisp polyline with concentric circular-arc corner fillets and on-curve anchor points."""
    path = QPainterPath()
    n = len(points)
    if n < 2:
        return path, list(points)

    anchors: list[QPointF] = [QPointF(points[0])]
    path.moveTo(points[0])
    if n == 2:
        path.lineTo(points[1])
        anchors.append(QPointF(points[1]))
        return path, anchors

    for i in range(1, n - 1):
        prev_pt = points[i - 1]
        curr_pt = points[i]
        next_pt = points[i + 1]

        # Incoming unit direction (prev -> curr) and outgoing unit direction (curr -> next)
        in_x = curr_pt.x() - prev_pt.x()
        in_y = curr_pt.y() - prev_pt.y()
        len1 = math.hypot(in_x, in_y)

        out_x = next_pt.x() - curr_pt.x()
        out_y = next_pt.y() - curr_pt.y()
        len2 = math.hypot(out_x, out_y)

        if len1 < 1e-6 or len2 < 1e-6:
            path.lineTo(curr_pt)
            anchors.append(QPointF(curr_pt))
            continue

        u1x, u1y = in_x / len1, in_y / len1
        u2x, u2y = out_x / len2, out_y / len2
        dot = max(-1.0, min(1.0, u1x * u2x + u1y * u2y))
        cross = u1x * u2y - u1y * u2x

        # Nearly collinear (bend angle < ~3 deg): keep straight
        if abs(cross) < 0.05 and dot > 0.995:
            path.lineTo(curr_pt)
            anchors.append(QPointF(curr_pt))
            continue
        # 180-degree reversal: avoid degenerate arc
        if dot < -0.995:
            path.lineTo(curr_pt)
            anchors.append(QPointF(curr_pt))
            continue

        theta = math.acos(dot)  # exterior bend angle in (0, pi)
        tan_half = math.tan(theta / 2.0)
        if tan_half < 1e-6:
            path.lineTo(curr_pt)
            anchors.append(QPointF(curr_pt))
            continue

        # Adjust corner radius concentrically for parallel offsets so inner/outer arcs share center
        r_target = corner_radius
        if edge_offsets and len(edge_offsets) >= 2:
            d_prev = edge_offsets[min(i - 1, len(edge_offsets) - 1)]
            d_next = edge_offsets[min(i, len(edge_offsets) - 1)]
            d_avg = (d_prev + d_next) / 2.0
            turn_sign = 1.0 if cross > 0.0 else -1.0
            signed_inward = d_avg * turn_sign
            r_target = max(4.0, corner_radius - signed_inward)

        max_tangent = min(len1 * 0.45, len2 * 0.45)
        t_dist = min(r_target * tan_half, max_tangent)
        r_eff = t_dist / tan_half
        if r_eff < 1.0:
            path.lineTo(curr_pt)
            anchors.append(QPointF(curr_pt))
            continue

        before = QPointF(curr_pt.x() - u1x * t_dist, curr_pt.y() - u1y * t_dist)

        # Inward unit normal to incoming edge at `before`
        turn_sign = 1.0 if cross > 0.0 else -1.0
        nx_in = -u1y * turn_sign
        ny_in = u1x * turn_sign
        center = QPointF(before.x() + nx_in * r_eff, before.y() + ny_in * r_eff)

        # Exact midpoint of the circular arc (closest point on the arc to curr_pt)
        vx = curr_pt.x() - center.x()
        vy = curr_pt.y() - center.y()
        v_len = math.hypot(vx, vy)
        if v_len > 1e-6:
            arc_mid = QPointF(
                center.x() + (vx / v_len) * r_eff,
                center.y() + (vy / v_len) * r_eff,
            )
        else:
            arc_mid = QPointF(curr_pt)
        anchors.append(arc_mid)

        # Qt arcTo angles: 0 deg = 3 o'clock, positive = counter-clockwise
        start_deg = -math.degrees(
            math.atan2(before.y() - center.y(), before.x() - center.x())
        )
        sweep_deg = -math.degrees(theta) * turn_sign
        arc_rect = QRectF(
            center.x() - r_eff, center.y() - r_eff, r_eff * 2.0, r_eff * 2.0
        )

        path.lineTo(before)
        path.arcTo(arc_rect, start_deg, sweep_deg)

    path.lineTo(points[-1])
    anchors.append(QPointF(points[-1]))
    return path, anchors


def build_curve_path(
    points: list[QPointF],
    corner_radius: float = 42.0,
    edge_offsets: list[float] | None = None,
) -> QPainterPath:
    """Build a crisp polyline with concentric circular-arc corner fillets."""
    path, _ = build_curve_path_and_anchors(
        points, corner_radius=corner_radius, edge_offsets=edge_offsets
    )
    return path


def _extend_curve_ends(
    path: QPainterPath, points: list[QPointF], end_ext: float
) -> QPainterPath:
    """Return a path extended linearly at both endpoints by end_ext along endpoint tangents."""
    if end_ext <= 0.0 or len(points) < 2:
        return path

    p_start = points[0]
    p_after = path.pointAtPercent(0.01)
    dx_s = p_start.x() - p_after.x()
    dy_s = p_start.y() - p_after.y()
    len_s = math.hypot(dx_s, dy_s)
    if len_s > 1e-6:
        ext_start = QPointF(
            p_start.x() + (dx_s / len_s) * end_ext,
            p_start.y() + (dy_s / len_s) * end_ext,
        )
    else:
        ext_start = p_start

    p_end = points[-1]
    p_before = path.pointAtPercent(0.99)
    dx_e = p_end.x() - p_before.x()
    dy_e = p_end.y() - p_before.y()
    len_e = math.hypot(dx_e, dy_e)
    if len_e > 1e-6:
        ext_end = QPointF(
            p_end.x() + (dx_e / len_e) * end_ext,
            p_end.y() + (dy_e / len_e) * end_ext,
        )
    else:
        ext_end = p_end

    extended = QPainterPath()
    extended.moveTo(ext_start)
    extended.lineTo(p_start)
    extended.connectPath(path)
    extended.lineTo(ext_end)
    return extended


class LineLabelItem(QGraphicsItem):
    """Draggable badge displaying a line's name relative to its segment midpoint."""

    def __init__(
        self, parent_segment: SegmentItem, extra_index: int | None = None
    ) -> None:
        super().__init__(parent_segment)
        self._segment_item = parent_segment
        self._extra_index = extra_index
        self._rect = QRectF(-20.0, -10.0, 40.0, 20.0)
        self._dragging = False
        self._drag_start_scene = QPointF()
        self._drag_start_offset = QPointF()

        self.setZValue(15.0)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.sync_from_parent()

    def _get_offset_and_visible(self) -> tuple[float, float, bool]:
        seg = self._segment_item.segment
        if self._extra_index is None:
            return seg.label_offset_x, seg.label_offset_y, bool(seg.show_label)
        if 0 <= self._extra_index < len(seg.extra_labels):
            extra = seg.extra_labels[self._extra_index]
            return extra.offset_x, extra.offset_y, bool(extra.visible)
        return 0.0, 0.0, False

    def _set_offset(self, ox: float, oy: float) -> None:
        seg = self._segment_item.segment
        if self._extra_index is None:
            seg.label_offset_x = ox
            seg.label_offset_y = oy
        elif 0 <= self._extra_index < len(seg.extra_labels):
            seg.extra_labels[self._extra_index].offset_x = ox
            seg.extra_labels[self._extra_index].offset_y = oy

    def _label_font(self) -> QFont:
        font = QFont()
        size = 20
        if self._segment_item._line_font_provider is not None:
            family, size = self._segment_item._line_font_provider()
            if family:
                font.setFamily(family)
        font.setPointSize(max(6, int(size)))
        font.setBold(True)
        return font

    def sync_from_parent(self) -> None:
        """Update visibility, badge geometry, and position from parent segment."""
        line = self._segment_item.line_model
        ox, oy, item_visible = self._get_offset_and_visible()
        visible = bool(line.show_name and line.name.strip() and item_visible)
        self.setVisible(visible)
        if not visible:
            return

        self.prepareGeometryChange()
        metrics = QFontMetricsF(self._label_font())
        text_rect = metrics.boundingRect(line.name)
        pad_x = 6.0
        pad_y = 2.0
        w = max(24.0, text_rect.width() + pad_x * 2.0)
        h = max(16.0, text_rect.height() + pad_y * 2.0)
        self._rect = QRectF(-w / 2.0, -h / 2.0, w, h)

        mid = self._segment_item.midpoint()
        self.setPos(mid.x() + ox, mid.y() + oy)
        self.update()

    def boundingRect(self) -> QRectF:
        return self._rect.adjusted(-2.0, -2.0, 2.0, 2.0)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        line = self._segment_item.line_model
        line_color = QColor(line.color)
        if not line_color.isValid():
            line_color = QColor("#0072BC")

        bg_color = QColor(line.label_bg_color)
        if not bg_color.isValid():
            bg_color = QColor("#FFFFFF")
        bg_color.setAlpha(230)

        border_hex = line.label_border_color.strip()
        border_color = QColor(border_hex) if border_hex else line_color
        if not border_color.isValid():
            border_color = line_color

        text_color = QColor(line.label_text_color)
        if not text_color.isValid():
            text_color = QColor("#111827")

        painter.save()
        painter.setFont(self._label_font())
        painter.setBrush(QBrush(bg_color))
        painter.setPen(QPen(border_color, 1.2))
        painter.drawRoundedRect(self._rect, 4.0, 4.0)
        painter.setPen(QPen(text_color))
        painter.drawText(self._rect, Qt.AlignmentFlag.AlignCenter, line.name)
        painter.restore()

    def mousePressEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        can_drag = (
            self._segment_item._can_drag_provider is None
            or self._segment_item._can_drag_provider()
        )
        if event.button() == Qt.MouseButton.LeftButton and can_drag:
            ox, oy, _ = self._get_offset_and_visible()
            self._dragging = True
            self._drag_start_scene = event.scenePos()
            self._drag_start_offset = QPointF(ox, oy)
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        if self._dragging:
            delta = event.scenePos() - self._drag_start_scene
            self._set_offset(
                self._drag_start_offset.x() + delta.x(),
                self._drag_start_offset.y() + delta.y(),
            )
            self.sync_from_parent()
            if self._segment_item._on_dragged is not None:
                self._segment_item._on_dragged(self._segment_item)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        if self._dragging and event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)


class SegmentItem(QGraphicsLineItem):
    """Visual representation of a straight or curved route segment."""

    def __init__(
        self,
        segment: Segment,
        line: Line,
        station_items: list[StationItem],
        snap_provider: Callable[[QPointF], QPointF] | None = None,
        can_drag_provider: Callable[[], bool] | None = None,
        on_dragged: Callable[[SegmentItem], None] | None = None,
        line_font_provider: Callable[[], tuple[str, int]] | None = None,
    ) -> None:
        super().__init__()
        self.segment = segment
        self.line_model = line
        self.station_items: list[StationItem] = list(station_items)
        self._snap_provider = snap_provider
        self._can_drag_provider = can_drag_provider
        self._on_dragged = on_dragged
        self._line_font_provider = line_font_provider

        self._dragging = False
        self._drag_start_scene = QPointF()
        self._drag_initial_positions: dict[str, QPointF] = {}
        self.edge_offsets: list[float] = [0.0] * max(0, len(self.station_items) - 1)

        self.setZValue(1.0)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.label_item = LineLabelItem(self, extra_index=None)
        self.extra_label_items: list[LineLabelItem] = []
        self.update_style(line)
        self.update_position()

    @property
    def from_item(self) -> StationItem:
        return self.station_items[0]

    @property
    def to_item(self) -> StationItem:
        return self.station_items[-1]

    @property
    def parallel_offset(self) -> float:
        """Largest signed parallel offset among edges (for compatibility & clearance)."""
        if not self.edge_offsets:
            return 0.0
        return max(self.edge_offsets, key=abs)

    def set_parallel_offset(self, offset: float) -> None:
        """Set a uniform lateral offset across all edges of this segment."""
        edge_count = max(0, len(self.station_items) - 1)
        self.set_edge_offsets([float(offset)] * edge_count)

    def set_edge_offsets(self, offsets: list[float]) -> None:
        """Set per-edge lateral offsets (in scene px) for partial or full parallel rendering."""
        edge_count = max(0, len(self.station_items) - 1)
        normalized = [
            float(offsets[i]) if i < len(offsets) else 0.0 for i in range(edge_count)
        ]
        if len(normalized) != len(self.edge_offsets) or any(
            abs(a - b) > 1e-6 for a, b in zip(normalized, self.edge_offsets)
        ):
            self.edge_offsets = normalized
            self.update_position()

    def _display_points(self) -> list[QPointF]:
        return offset_polyline_per_edge(self._station_points(), self.edge_offsets)

    def station_display_point(self, station_item: StationItem) -> QPointF | None:
        """Return the exact on-curve scene position on this segment for station_item."""
        points = self._station_points()
        n = len(points)
        if n < 2:
            return None
        try:
            idx = self.station_items.index(station_item)
        except ValueError:
            return None

        disp_points = self._display_points()
        offsets = (
            self.edge_offsets if len(disp_points) == n else None
        )
        _, anchors = build_curve_path_and_anchors(disp_points, edge_offsets=offsets)
        if len(anchors) == n:
            return anchors[idx]

        # Fallback when extra lane-transition vertices were inserted: pick closest anchor
        target = points[idx]
        return min(
            anchors,
            key=lambda pt: math.hypot(pt.x() - target.x(), pt.y() - target.y()),
        )

    def _is_curved(self) -> bool:
        return len(self._display_points()) >= 3

    def _curve_path(self, points: list[QPointF]) -> QPainterPath:
        """Build the curve path passing concentric edge offsets when vertex counts align."""
        offsets = (
            self.edge_offsets
            if len(points) == len(self.station_items)
            else None
        )
        return build_curve_path(points, edge_offsets=offsets)

    def midpoint(self) -> QPointF:
        """Return the geometric midpoint along the (offset) straight or curved segment."""
        points = self._display_points()
        if len(points) < 2:
            return QPointF()
        if len(points) == 2:
            return QPointF(
                (points[0].x() + points[1].x()) / 2.0,
                (points[0].y() + points[1].y()) / 2.0,
            )
        return self._curve_path(points).pointAtPercent(0.5)

    def sync_labels(self) -> None:
        """Synchronize primary and extra LineLabelItems with segment.extra_labels."""
        desired = len(self.segment.extra_labels)
        if len(self.extra_label_items) != desired:
            sc = self.scene()
            for old in self.extra_label_items:
                old.setParentItem(None)
                if sc is not None:
                    sc.removeItem(old)
            self.extra_label_items = [
                LineLabelItem(self, extra_index=i) for i in range(desired)
            ]
        self.label_item.sync_from_parent()
        for extra_item in self.extra_label_items:
            extra_item.sync_from_parent()

    def update_style(self, line: Line) -> None:
        """Apply color, width, cap style, border, and font settings from Line model."""
        self.prepareGeometryChange()
        self.line_model = line
        self.sync_labels()
        self.update()

    def update_position(self) -> None:
        """Sync endpoints/waypoints to the current positions of connected stations."""
        self.prepareGeometryChange()
        points = self._display_points()
        if len(points) >= 2:
            self.setLine(QLineF(points[0], points[-1]))
        self.sync_labels()
        self.update()

    def _station_points(self) -> list[QPointF]:
        return [item.pos() for item in self.station_items]

    def _straight_metrics(self) -> tuple[QPointF, float, float, float, float, float, bool]:
        points = self._display_points()
        p1 = points[0]
        p2 = points[-1]
        dx = p2.x() - p1.x()
        dy = p2.y() - p1.y()
        length = math.hypot(dx, dy)
        angle_deg = math.degrees(math.atan2(dy, dx)) if length > 0.0 else 0.0
        half_w = max(1.0, float(self.line_model.width)) / 2.0
        side_b = max(0.0, float(self.line_model.side_border_width))
        end_b = max(0.0, float(self.line_model.end_border_width))
        is_square = self.line_model.cap_style == "square"
        return p1, length, angle_deg, half_w, side_b, end_b, is_square

    def shape(self) -> QPainterPath:
        points = self._display_points()
        if len(points) < 2:
            return QPainterPath()

        if not self._is_curved():
            p1, length, angle_deg, half_w, side_b, end_b, is_square = (
                self._straight_metrics()
            )
            outer_rx = half_w + end_b + 2.0
            outer_ry = half_w + side_b + 2.0
            local_rect = QRectF(
                -outer_rx, -outer_ry, length + outer_rx * 2.0, outer_ry * 2.0
            )
            local_path = QPainterPath()
            if is_square:
                local_path.addRect(local_rect)
            else:
                local_path.addRoundedRect(local_rect, outer_rx, outer_ry)
            transform = QTransform()
            transform.translate(p1.x(), p1.y())
            transform.rotate(angle_deg)
            return transform.map(local_path)

        base_path = self._curve_path(points)
        width = max(1.0, float(self.line_model.width))
        side_b = max(0.0, float(self.line_model.side_border_width))
        end_b = max(0.0, float(self.line_model.end_border_width))
        ext_path = _extend_curve_ends(base_path, points, end_b)

        stroker = QPainterPathStroker()
        stroker.setWidth(width + side_b * 2.0 + 4.0)
        stroker.setCapStyle(
            Qt.PenCapStyle.SquareCap
            if self.line_model.cap_style == "square"
            else Qt.PenCapStyle.RoundCap
        )
        stroker.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        return stroker.createStroke(ext_path)

    def boundingRect(self) -> QRectF:
        return self.shape().boundingRect().adjusted(-4.0, -4.0, 4.0, 4.0)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        points = self._display_points()
        if len(points) < 2:
            return

        line_color = QColor(self.line_model.color)
        if not line_color.isValid():
            line_color = QColor("#0072BC")

        border_color = QColor(self.line_model.border_color)
        if not border_color.isValid():
            border_color = QColor("#000000")

        if not self._is_curved():
            self._paint_straight(painter, line_color, border_color)
        else:
            base_path = self._curve_path(points)
            self._paint_curved(painter, base_path, points, line_color, border_color)

    @staticmethod
    def _paint_diagonal_stripes(
        painter: QPainter, clip_path: QPainterPath, width: float
    ) -> None:
        """Overlay crisp 45-degree white vector stripes clipped to the line body."""
        rect = clip_path.boundingRect()
        if rect.isEmpty():
            return
        stripe_w = max(2.5, width * 0.36)
        pitch = max(7.0, width * 0.92)
        painter.save()
        painter.setClipPath(clip_path)
        pen = QPen(QColor("#FFFFFF"), stripe_w)
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        h = rect.height() + stripe_w * 2.0
        x = rect.left() - h
        x_end = rect.right() + h
        y_bottom = rect.bottom() + stripe_w
        y_top = rect.top() - stripe_w
        while x <= x_end:
            painter.drawLine(QPointF(x, y_bottom), QPointF(x + h, y_top))
            x += pitch
        painter.restore()

    def _paint_straight(
        self, painter: QPainter, line_color: QColor, border_color: QColor
    ) -> None:
        p1, length, angle_deg, half_w, side_b, end_b, is_square = (
            self._straight_metrics()
        )
        width = half_w * 2.0
        style = self.line_model.line_style
        inner_rect = QRectF(-half_w, -half_w, length + half_w * 2.0, width)
        outer_rx = half_w + end_b
        outer_ry = half_w + side_b
        outer_rect = QRectF(-outer_rx, -outer_ry, length + outer_rx * 2.0, outer_ry * 2.0)

        painter.save()
        painter.translate(p1)
        painter.rotate(angle_deg)

        if style == "dashed":
            center_line = QLineF(0.0, 0.0, length, 0.0)
            dash_px = max(10.0, width * 1.4)
            gap_px = max(8.0, width * 0.9)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            if self.isSelected():
                hl_pen = QPen(QColor("#F59E0B"), width + side_b * 2.0 + 5.0)
                hl_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                painter.setPen(hl_pen)
                painter.drawLine(center_line)
            if side_b > 0.0 or end_b > 0.0:
                bw = width + side_b * 2.0
                b_pen = QPen(border_color, bw)
                b_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                b_pen.setDashPattern(
                    [
                        (dash_px + side_b * 2.0) / bw,
                        max(0.25, (gap_px - side_b * 2.0) / bw),
                    ]
                )
                b_pen.setDashOffset(-side_b / bw)
                painter.setPen(b_pen)
                painter.drawLine(center_line)
            m_pen = QPen(line_color, width)
            m_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            m_pen.setDashPattern([dash_px / width, gap_px / width])
            painter.setPen(m_pen)
            painter.drawLine(center_line)
            painter.restore()
            return

        painter.setPen(Qt.PenStyle.NoPen)

        if self.isSelected():
            hl_pad = 2.5
            hl_rect = outer_rect.adjusted(-hl_pad, -hl_pad, hl_pad, hl_pad)
            painter.setBrush(QBrush(QColor("#F59E0B")))
            if is_square:
                painter.drawRect(hl_rect)
            else:
                painter.drawRoundedRect(hl_rect, outer_rx + hl_pad, outer_ry + hl_pad)

        if side_b > 0.0 or end_b > 0.0:
            painter.setBrush(QBrush(border_color))
            if is_square:
                painter.drawRect(outer_rect)
            else:
                painter.drawRoundedRect(outer_rect, outer_rx, outer_ry)

        inner_path = QPainterPath()
        if is_square:
            inner_path.addRect(inner_rect)
        else:
            inner_path.addRoundedRect(inner_rect, half_w, half_w)

        painter.setBrush(QBrush(line_color))
        painter.drawPath(inner_path)

        if style == "diagonal_stripe":
            self._paint_diagonal_stripes(painter, inner_path, width)
        elif style == "stripe":
            painter.save()
            painter.setClipPath(inner_path)
            s_pen = QPen(QColor("#FFFFFF"), width)
            s_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            s_pen.setDashPattern([1.2, 1.2])
            painter.setPen(s_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawLine(QLineF(-half_w, 0.0, length + half_w, 0.0))
            painter.restore()
        elif style == "double":
            inner_w = max(2.0, width * 0.36)
            d_pen = QPen(QColor("#FFFFFF"), inner_w)
            d_pen.setCapStyle(
                Qt.PenCapStyle.SquareCap if is_square else Qt.PenCapStyle.RoundCap
            )
            painter.setPen(d_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawLine(QLineF(0.0, 0.0, length, 0.0))

        painter.restore()

    def _paint_curved(
        self,
        painter: QPainter,
        base_path: QPainterPath,
        points: list[QPointF],
        line_color: QColor,
        border_color: QColor,
    ) -> None:
        width = max(1.0, float(self.line_model.width))
        side_b = max(0.0, float(self.line_model.side_border_width))
        end_b = max(0.0, float(self.line_model.end_border_width))
        style = self.line_model.line_style
        cap = (
            Qt.PenCapStyle.SquareCap
            if self.line_model.cap_style == "square"
            else Qt.PenCapStyle.RoundCap
        )
        ext_path = _extend_curve_ends(base_path, points, end_b)

        painter.save()
        painter.setBrush(Qt.BrushStyle.NoBrush)

        if style == "dashed":
            dash_px = max(10.0, width * 1.4)
            gap_px = max(8.0, width * 0.9)
            if self.isSelected():
                hl_pen = QPen(QColor("#F59E0B"), width + side_b * 2.0 + 5.0)
                hl_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                hl_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                painter.setPen(hl_pen)
                painter.drawPath(base_path)
            if side_b > 0.0 or end_b > 0.0:
                bw = width + side_b * 2.0
                b_pen = QPen(border_color, bw)
                b_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                b_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                b_pen.setDashPattern(
                    [
                        (dash_px + side_b * 2.0) / bw,
                        max(0.25, (gap_px - side_b * 2.0) / bw),
                    ]
                )
                b_pen.setDashOffset(-side_b / bw)
                painter.setPen(b_pen)
                painter.drawPath(base_path)
            m_pen = QPen(line_color, width)
            m_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            m_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            m_pen.setDashPattern([dash_px / width, gap_px / width])
            painter.setPen(m_pen)
            painter.drawPath(base_path)
            painter.restore()
            return

        if self.isSelected():
            hl_pen = QPen(QColor("#F59E0B"), width + side_b * 2.0 + 5.0)
            hl_pen.setCapStyle(cap)
            hl_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(hl_pen)
            painter.drawPath(ext_path)

        if side_b > 0.0 or end_b > 0.0:
            border_pen = QPen(border_color, width + side_b * 2.0)
            border_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            if end_b > 0.0:
                border_pen.setCapStyle(cap)
                painter.setPen(border_pen)
                painter.drawPath(ext_path)
            else:
                border_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                painter.setPen(border_pen)
                painter.drawPath(base_path)

        main_pen = QPen(line_color, width)
        main_pen.setCapStyle(cap)
        main_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(main_pen)
        painter.drawPath(base_path)

        if style == "diagonal_stripe":
            stroker = QPainterPathStroker()
            stroker.setWidth(width)
            stroker.setCapStyle(cap)
            stroker.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            stroke_path = stroker.createStroke(base_path)
            self._paint_diagonal_stripes(painter, stroke_path, width)
        elif style == "stripe":
            stroker = QPainterPathStroker()
            stroker.setWidth(width)
            stroker.setCapStyle(cap)
            stroker.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            stroke_path = stroker.createStroke(base_path)
            painter.save()
            painter.setClipPath(stroke_path)
            s_pen = QPen(QColor("#FFFFFF"), width)
            s_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            s_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            s_pen.setDashPattern([1.2, 1.2])
            painter.setPen(s_pen)
            painter.drawPath(base_path)
            painter.restore()
        elif style == "double":
            d_pen = QPen(QColor("#FFFFFF"), max(2.0, width * 0.36))
            d_pen.setCapStyle(cap)
            d_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(d_pen)
            painter.drawPath(base_path)

        painter.restore()

    # --- Drag & Drop movement of the route segment ---

    def mousePressEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._can_drag_provider is not None
            and self._can_drag_provider()
        ):
            self._dragging = True
            self._drag_start_scene = event.scenePos()
            self._drag_initial_positions = {
                st.station.id: QPointF(st.pos()) for st in self.station_items
            }
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        if self._dragging and self.station_items:
            raw_delta = event.scenePos() - self._drag_start_scene
            anchor_id = self.station_items[0].station.id
            anchor_init = self._drag_initial_positions[anchor_id]
            target_anchor = anchor_init + raw_delta
            if self._snap_provider is not None:
                target_anchor = self._snap_provider(target_anchor)
            applied_delta = target_anchor - anchor_init

            for st_item in self.station_items:
                init_pos = self._drag_initial_positions[st_item.station.id]
                st_item.set_station_position(
                    init_pos.x() + applied_delta.x(),
                    init_pos.y() + applied_delta.y(),
                )

            if self._on_dragged is not None:
                self._on_dragged(self)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        if self._dragging and event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
            self.unsetCursor()
            event.accept()
        super().mouseReleaseEvent(event)


class StationItem(QGraphicsEllipseItem):
    """Visual representation of a station node (circle, stadium/track, or waypoint)."""

    RADIUS = 6.0
    WAYPOINT_RADIUS = 5.0
    LABEL_OFFSET = 6.0
    STADIUM_MIN_WIDTH = 64.0
    STADIUM_MIN_HEIGHT = 30.0
    STADIUM_PAD_X = 16.0
    STADIUM_PAD_Y = 7.0
    SUB_FONT_SCALE = 0.55
    SUB_LABEL_GAP = 1.0

    def __init__(
        self,
        station: Station,
        snap_provider: Callable[[QPointF], QPointF],
        on_moved: Callable[[StationItem], None],
        theme_provider: Callable[[str], StationStyleTheme] | None = None,
        font_provider: Callable[[], tuple[str, int, int]] | None = None,
        segments_provider: Callable[[], list[SegmentItem]] | None = None,
        circle_radius_provider: Callable[[], float] | None = None,
        circle_label_distance_provider: Callable[[], float] | None = None,
        show_sub_name_provider: Callable[[], bool] | None = None,
        vertical_spacing_provider: Callable[[], float] | None = None,
        sub_font_family_provider: Callable[[], str] | None = None,
        sub_font_size_provider: Callable[[], int] | None = None,
        sub_label_offset_provider: Callable[[], tuple[float, float]] | None = None,
    ) -> None:
        r = self.RADIUS
        super().__init__(-r, -r, r * 2.0, r * 2.0)
        self.station = station
        self._snap_provider = snap_provider
        self._on_moved = on_moved
        self._theme_provider = theme_provider
        self._font_provider = font_provider
        self._segments_provider = segments_provider
        self._circle_radius_provider = circle_radius_provider
        self._circle_label_distance_provider = circle_label_distance_provider
        self._show_sub_name_provider = show_sub_name_provider
        self._vertical_spacing_provider = vertical_spacing_provider
        self._sub_font_family_provider = sub_font_family_provider
        self._sub_font_size_provider = sub_font_size_provider
        self._sub_label_offset_provider = sub_label_offset_provider
        self._suppress_snap = False
        self._connect_highlight = False
        self.effective_label_pos: str = station.label_pos
        self.connected_segments: list[SegmentItem] = []

        self.setZValue(10.0)
        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
            | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )

        self.label_item = CompactLabelItem(station.name, self)
        self.sub_label_item = QGraphicsSimpleTextItem("", self)
        self.sub_label_item.setVisible(False)

        self._suppress_snap = True
        self.setPos(QPointF(station.x, station.y))
        self._suppress_snap = False
        self.update_label()

    def _current_theme(self) -> StationStyleTheme:
        if self._theme_provider is not None:
            return self._theme_provider(self.station.style)
        return default_station_theme(self.station.style)

    def _current_font_settings(self) -> tuple[str, int, int]:
        if self._font_provider is not None:
            return self._font_provider()
        return ("", 20, 24)

    def _current_circle_radius(self) -> float:
        if self._circle_radius_provider is not None:
            return max(3.0, min(30.0, float(self._circle_radius_provider())))
        return self.RADIUS

    def _circle_label_clearance(self) -> float:
        """Compute label offset distance from station center (+10px per connected line)."""
        r = self._current_circle_radius()
        _, circle_font_size, _ = self._current_font_settings()
        max_single_extent = r
        max_line_thickness = 0.0
        unique_line_ids: set[str] = set()
        for seg in self.connected_segments:
            unique_line_ids.add(seg.segment.line_id)
            line = seg.line_model
            thickness = float(line.width) + float(line.side_border_width) * 2.0
            max_single_extent = max(max_single_extent, thickness / 2.0)
            max_line_thickness = max(max_line_thickness, thickness)

        line_count_gap = float(len(unique_line_ids)) * 10.0
        line_gap = max_line_thickness * 0.25
        font_gap = max(0.0, float(circle_font_size)) * 0.35
        global_offset = (
            float(self._circle_label_distance_provider())
            if self._circle_label_distance_provider is not None
            else -30.0
        )
        station_offset = float(self.station.label_distance_offset)
        return max(
            2.0,
            max_single_extent
            + self.LABEL_OFFSET
            + line_gap
            + font_gap
            + line_count_gap
            + global_offset
            + station_offset,
        )

    def _circle_marker_centers(self) -> list[QPointF]:
        """Return local center coordinates for circle markers (one per non-passing connected line)."""
        if not self.connected_segments:
            return [QPointF(0.0, 0.0)]

        pass_set = set(self.station.pass_line_ids)
        per_line_offsets: dict[str, list[QPointF]] = {}
        station_pos = self.pos()

        for seg in self.connected_segments:
            line_id = seg.segment.line_id
            if line_id in pass_set:
                continue
            disp_pt = seg.station_display_point(self)
            if disp_pt is not None:
                local_pt = disp_pt - station_pos
                per_line_offsets.setdefault(line_id, []).append(local_pt)

        centers: list[QPointF] = []
        for pts in per_line_offsets.values():
            non_zero = [p for p in pts if math.hypot(p.x(), p.y()) > 1e-3]
            chosen = non_zero if non_zero else pts
            avg_x = sum(p.x() for p in chosen) / len(chosen)
            avg_y = sum(p.y() for p in chosen) / len(chosen)
            centers.append(QPointF(avg_x, avg_y))
        return centers

    def _compute_circle_label_offset(
        self, pos_name: str, text_rect: QRectF
    ) -> tuple[float, float]:
        clearance = self._circle_label_clearance()
        diag = clearance * 0.70710678
        if pos_name == "top":
            return (-text_rect.width() / 2.0, -clearance - text_rect.height())
        if pos_name == "bottom":
            return (-text_rect.width() / 2.0, clearance)
        if pos_name == "left":
            return (-clearance - text_rect.width(), -text_rect.height() / 2.0)
        if pos_name == "right":
            return (clearance, -text_rect.height() / 2.0)
        if pos_name == "top_left":
            return (-diag - text_rect.width(), -diag - text_rect.height())
        if pos_name == "top_right":
            return (diag, -diag - text_rect.height())
        if pos_name == "bottom_left":
            return (-diag - text_rect.width(), diag)
        if pos_name == "bottom_right":
            return (diag, diag)
        return (-text_rect.width() / 2.0, -clearance - text_rect.height())

    def _line_uniform_label_order(
        self, all_segments: list[SegmentItem]
    ) -> list[str]:
        """Compute a consistent label priority order shared by all stations on the same line."""
        diagonals = ["top_right", "bottom_right", "top_left", "bottom_left"]
        if not self.connected_segments:
            preferred = self.station.label_pos
            base = ["top", "bottom", "right", "left", *diagonals]
            return [preferred] + [pos for pos in base if pos != preferred]

        primary_line_id = self.connected_segments[0].segment.line_id
        total_dx = 0.0
        total_dy = 0.0
        for seg in all_segments:
            if seg.segment.line_id != primary_line_id:
                continue
            pts = seg._station_points()
            for i in range(len(pts) - 1):
                total_dx += abs(pts[i + 1].x() - pts[i].x())
                total_dy += abs(pts[i + 1].y() - pts[i].y())

        if total_dx >= total_dy:
            return ["top", "bottom", "right", "left", *diagonals]
        return ["right", "left", "top", "bottom", *diagonals]

    def _choose_non_overlapping_label_pos(self, text_rect: QRectF) -> str:
        """Resolve label position: manual station override > line override > auto uniform."""
        if self.station.label_pos_manual:
            return self.station.label_pos

        if self.connected_segments:
            line_pos = self.connected_segments[0].line_model.station_label_pos
            if line_pos != "auto":
                return line_pos

        segments = (
            self._segments_provider()
            if self._segments_provider is not None
            else self.connected_segments
        )
        if not segments:
            return self.station.label_pos

        candidates = self._line_uniform_label_order(segments)
        station_pos = self.pos()
        best_pos = candidates[0]
        best_score = float("inf")

        for pos_name in candidates:
            lx, ly = self._compute_circle_label_offset(pos_name, text_rect)
            inset_x = min(4.0, text_rect.width() * 0.2)
            inset_y = min(4.0, text_rect.height() * 0.2)
            scene_rect = QRectF(
                station_pos.x() + lx + inset_x,
                station_pos.y() + ly + inset_y,
                max(2.0, text_rect.width() - inset_x * 2.0),
                max(2.0, text_rect.height() - inset_y * 2.0),
            )

            label_path = QPainterPath()
            label_path.addRect(scene_rect)

            overlap_score = 0.0
            for seg in segments:
                if not seg.boundingRect().intersects(scene_rect):
                    continue
                seg_path = seg.shape()
                if seg_path.intersects(scene_rect):
                    inter = seg_path.intersected(label_path).boundingRect()
                    overlap_score += max(1.0, inter.width() * inter.height())

            if overlap_score == 0.0:
                return pos_name
            if overlap_score < best_score:
                best_score = overlap_score
                best_pos = pos_name

        return best_pos

    def _refresh_connected_station_labels(self) -> None:
        visited: set[int] = {id(self)}
        self.update_label()
        for seg_item in self.connected_segments:
            for st_item in seg_item.station_items:
                if id(st_item) not in visited:
                    visited.add(id(st_item))
                    st_item.update_label()

    def add_segment(self, segment_item: SegmentItem) -> None:
        if segment_item not in self.connected_segments:
            self.connected_segments.append(segment_item)

    def remove_segment(self, segment_item: SegmentItem) -> None:
        if segment_item in self.connected_segments:
            self.connected_segments.remove(segment_item)

    def set_connect_highlight(self, active: bool) -> None:
        """Highlight this station when selected during line connection."""
        if self._connect_highlight != active:
            self._connect_highlight = active
            self.update()

    def set_station_position(self, x: float, y: float) -> None:
        """Programmatically move the station without grid snapping."""
        self.station.x = float(x)
        self.station.y = float(y)
        self._suppress_snap = True
        self.setPos(QPointF(self.station.x, self.station.y))
        self._suppress_snap = False
        for seg_item in self.connected_segments:
            seg_item.update_position()
        self._refresh_connected_station_labels()

    def update_label(self) -> None:
        """Update station geometry, theme text color, global font/size, and bilingual labels."""
        self.prepareGeometryChange()

        if self.station.style == "waypoint":
            self.label_item.setVisible(False)
            self.label_item.setRotation(0.0)
            self.sub_label_item.setVisible(False)
            self.sub_label_item.setRotation(0.0)
            r = self.WAYPOINT_RADIUS
            self.setRect(QRectF(-r, -r, r * 2.0, r * 2.0))
            self.effective_label_pos = "none"
            self.update()
            return

        self.label_item.setVisible(True)
        theme = self._current_theme()
        text_color = QColor(theme.text_color)
        if not text_color.isValid():
            text_color = QColor("#111827")
        self.label_item.setBrush(QBrush(text_color))
        self.sub_label_item.setBrush(QBrush(text_color))

        font_family, circle_font_size, stadium_font_size = self._current_font_settings()
        font = QFont()
        if font_family:
            font.setFamily(font_family)

        sub_font_family = (
            self._sub_font_family_provider()
            if self._sub_font_family_provider is not None
            else ""
        )
        sub_font_size = (
            int(self._sub_font_size_provider())
            if self._sub_font_size_provider is not None
            else 0
        )

        def _make_sub_font(base_size: int) -> QFont:
            sf = QFont()
            if sub_font_family:
                sf.setFamily(sub_font_family)
            elif font_family:
                sf.setFamily(font_family)
            pt = (
                max(6, sub_font_size)
                if sub_font_size > 0
                else max(6, int(round(base_size * self.SUB_FONT_SCALE)))
            )
            sf.setPointSize(pt)
            sf.setBold(False)
            return sf

        show_sub_enabled = (
            self._show_sub_name_provider()
            if self._show_sub_name_provider is not None
            else True
        )
        sub_text = self.station.sub_name.strip()
        has_sub = bool(show_sub_enabled and sub_text)

        if self.station.style == "stadium":
            ox = float(self.station.stadium_offset_x)
            oy = float(self.station.stadium_offset_y)
            font.setPointSize(max(6, int(stadium_font_size)))
            font.setBold(True)
            v_spacing = (
                float(self._vertical_spacing_provider())
                if self._vertical_spacing_provider is not None
                else 0.0
            )
            self.label_item.setVerticalSpacing(v_spacing)
            self.label_item.setFont(font)

            angle = float(self.station.stadium_angle)
            norm_angle = abs(angle) % 180.0
            is_vertical_mode = norm_angle > 1e-3 and norm_angle < 179.999
            display_name = (
                _to_vertical_text(self.station.name)
                if is_vertical_mode
                else self.station.name
            )
            self.label_item.setText(display_name)
            text_rect = self.label_item.boundingRect()

            if is_vertical_mode:
                if self.station.stadium_text_rotate:
                    text_rot = angle - 90.0 if angle >= 0.0 else angle + 90.0
                else:
                    text_rot = 0.0
            else:
                text_rot = 0.0

            if has_sub and self.station.sub_label_placement == "inside":
                sub_font = _make_sub_font(stadium_font_size)
                self.sub_label_item.setFont(sub_font)
                self.sub_label_item.setText(sub_text)
                self.sub_label_item.setVisible(True)
                sub_rect = self.sub_label_item.boundingRect()

                if is_vertical_mode:
                    gap = 3.0
                    group_w = text_rect.width() + gap + sub_rect.height()
                    group_h = max(text_rect.height(), sub_rect.width())
                    auto_width = max(
                        self.STADIUM_MIN_WIDTH, group_h + self.STADIUM_PAD_X * 2.0
                    )
                    auto_height = max(
                        self.STADIUM_MIN_HEIGHT, group_w + self.STADIUM_PAD_Y * 2.0
                    )
                    main_x = ox - group_w / 2.0
                    self.label_item.setPos(main_x, oy - text_rect.height() / 2.0)
                    self.label_item.setTransformOriginPoint(
                        text_rect.width() / 2.0, text_rect.height() / 2.0
                    )
                    self.label_item.setRotation(text_rot)

                    sub_cx = ox - group_w / 2.0 + text_rect.width() + gap + sub_rect.height() / 2.0
                    self.sub_label_item.setPos(
                        sub_cx - sub_rect.width() / 2.0, oy - sub_rect.height() / 2.0
                    )
                    self.sub_label_item.setTransformOriginPoint(
                        sub_rect.width() / 2.0, sub_rect.height() / 2.0
                    )
                    self.sub_label_item.setRotation(90.0 + text_rot)
                else:
                    total_w = max(text_rect.width(), sub_rect.width())
                    total_h = text_rect.height() + self.SUB_LABEL_GAP + sub_rect.height()
                    auto_width = max(
                        self.STADIUM_MIN_WIDTH, total_w + self.STADIUM_PAD_X * 2.0
                    )
                    auto_height = max(
                        self.STADIUM_MIN_HEIGHT, total_h + self.STADIUM_PAD_Y * 2.0
                    )
                    self.label_item.setPos(ox - text_rect.width() / 2.0, oy - total_h / 2.0)
                    self.label_item.setTransformOriginPoint(
                        text_rect.width() / 2.0, text_rect.height() / 2.0
                    )
                    self.label_item.setRotation(0.0)
                    self.sub_label_item.setPos(
                        ox - sub_rect.width() / 2.0,
                        oy - total_h / 2.0 + text_rect.height() + self.SUB_LABEL_GAP,
                    )
                    self.sub_label_item.setRotation(0.0)
            else:
                if is_vertical_mode:
                    auto_width = max(
                        self.STADIUM_MIN_WIDTH, text_rect.height() + self.STADIUM_PAD_X * 2.0
                    )
                    auto_height = max(
                        self.STADIUM_MIN_HEIGHT, text_rect.width() + self.STADIUM_PAD_Y * 2.0
                    )
                else:
                    auto_width = max(
                        self.STADIUM_MIN_WIDTH, text_rect.width() + self.STADIUM_PAD_X * 2.0
                    )
                    auto_height = max(
                        self.STADIUM_MIN_HEIGHT, text_rect.height() + self.STADIUM_PAD_Y * 2.0
                    )
                self.label_item.setPos(ox - text_rect.width() / 2.0, oy - text_rect.height() / 2.0)
                self.label_item.setTransformOriginPoint(
                    text_rect.width() / 2.0, text_rect.height() / 2.0
                )
                self.label_item.setRotation(text_rot)

            width = (
                self.station.stadium_width
                if self.station.stadium_width > 0.0
                else auto_width
            )
            height = (
                self.station.stadium_height
                if self.station.stadium_height > 0.0
                else auto_height
            )
            self.setRect(QRectF(-width / 2.0, -height / 2.0, width, height))

            if has_sub and self.station.sub_label_placement == "outside":
                outside_theme = (
                    self._theme_provider("circle")
                    if self._theme_provider is not None
                    else default_station_theme("circle")
                )
                outside_color = QColor(outside_theme.text_color)
                if not outside_color.isValid():
                    outside_color = QColor("#000000")
                self.sub_label_item.setBrush(QBrush(outside_color))

                sub_font = _make_sub_font(stadium_font_size)
                self.sub_label_item.setFont(sub_font)
                self.sub_label_item.setText(sub_text)
                self.sub_label_item.setRotation(0.0)
                self.sub_label_item.setVisible(True)

                sub_rect = self.sub_label_item.boundingRect()
                outer_bounds = self.shape().boundingRect()
                gap = 4.0
                sub_pos = self.station.sub_label_pos
                if sub_pos == "top":
                    sx = ox - sub_rect.width() / 2.0
                    sy = outer_bounds.top() - gap - sub_rect.height()
                elif sub_pos == "left":
                    sx = outer_bounds.left() - gap - sub_rect.width()
                    sy = oy - sub_rect.height() / 2.0
                elif sub_pos == "right":
                    sx = outer_bounds.right() + gap
                    sy = oy - sub_rect.height() / 2.0
                else:  # bottom (default)
                    sx = ox - sub_rect.width() / 2.0
                    sy = outer_bounds.bottom() + gap
                self.sub_label_item.setPos(sx, sy)
            elif not has_sub:
                self.sub_label_item.setVisible(False)
                self.sub_label_item.setRotation(0.0)

            self.effective_label_pos = "center"
        else:
            font.setPointSize(max(6, int(circle_font_size)))
            font.setBold(False)
            self.label_item.setFont(font)
            self.label_item.setText(self.station.name)
            self.label_item.setRotation(0.0)

            r = self._current_circle_radius()
            self.setRect(QRectF(-r, -r, r * 2.0, r * 2.0))
            main_rect = self.label_item.boundingRect()

            if has_sub:
                sub_font = _make_sub_font(circle_font_size)
                self.sub_label_item.setFont(sub_font)
                self.sub_label_item.setText(sub_text)
                self.sub_label_item.setRotation(0.0)
                self.sub_label_item.setVisible(True)
                sub_rect = self.sub_label_item.boundingRect()

                sub_pos = self.station.sub_label_pos
                if sub_pos in ("left", "right"):
                    h_gap = 6.0
                    total_w = main_rect.width() + h_gap + sub_rect.width()
                    total_h = max(main_rect.height(), sub_rect.height())
                    combined_rect = QRectF(0.0, 0.0, total_w, total_h)
                    chosen_pos = self._choose_non_overlapping_label_pos(combined_rect)
                    self.effective_label_pos = chosen_pos
                    lx, ly = self._compute_circle_label_offset(chosen_pos, combined_rect)
                    main_y = ly + (total_h - main_rect.height()) / 2.0
                    sub_y = ly + (total_h - sub_rect.height()) / 2.0
                    if sub_pos == "left":
                        self.sub_label_item.setPos(lx, sub_y)
                        self.label_item.setPos(lx + sub_rect.width() + h_gap, main_y)
                    else:  # right
                        self.label_item.setPos(lx, main_y)
                        self.sub_label_item.setPos(lx + main_rect.width() + h_gap, sub_y)
                else:
                    total_w = max(main_rect.width(), sub_rect.width())
                    total_h = main_rect.height() + self.SUB_LABEL_GAP + sub_rect.height()
                    combined_rect = QRectF(0.0, 0.0, total_w, total_h)
                    chosen_pos = self._choose_non_overlapping_label_pos(combined_rect)
                    self.effective_label_pos = chosen_pos
                    lx, ly = self._compute_circle_label_offset(chosen_pos, combined_rect)

                    if chosen_pos in ("left", "top_left", "bottom_left"):
                        main_x = lx + (total_w - main_rect.width())
                        sub_x = lx + (total_w - sub_rect.width())
                    elif chosen_pos in ("right", "top_right", "bottom_right"):
                        main_x = lx
                        sub_x = lx
                    else:
                        main_x = lx + (total_w - main_rect.width()) / 2.0
                        sub_x = lx + (total_w - sub_rect.width()) / 2.0

                    if sub_pos == "top":
                        self.sub_label_item.setPos(sub_x, ly)
                        self.label_item.setPos(
                            main_x, ly + sub_rect.height() + self.SUB_LABEL_GAP
                        )
                    else:  # bottom
                        self.label_item.setPos(main_x, ly)
                        self.sub_label_item.setPos(
                            sub_x, ly + main_rect.height() + self.SUB_LABEL_GAP
                        )
            else:
                self.sub_label_item.setVisible(False)
                self.sub_label_item.setRotation(0.0)
                chosen_pos = self._choose_non_overlapping_label_pos(main_rect)
                self.effective_label_pos = chosen_pos
                lx, ly = self._compute_circle_label_offset(chosen_pos, main_rect)
                total_w = main_rect.width()
                total_h = main_rect.height()
                self.label_item.setPos(lx, ly)

            # Apply sub-label offset before rigid rotation so both rotate together
            if self.sub_label_item.isVisible():
                g_ox, g_oy = (
                    self._sub_label_offset_provider()
                    if self._sub_label_offset_provider is not None
                    else (0.0, 0.0)
                )
                total_sub_ox = float(g_ox) + float(self.station.sub_label_offset_x)
                total_sub_oy = float(g_oy) + float(self.station.sub_label_offset_y)
                if total_sub_ox != 0.0 or total_sub_oy != 0.0:
                    cur_sub_pos = self.sub_label_item.pos()
                    self.sub_label_item.setPos(
                        cur_sub_pos.x() + total_sub_ox,
                        cur_sub_pos.y() + total_sub_oy,
                    )

            label_angle = float(self.station.label_angle)
            if abs(label_angle) > 1e-3:
                if chosen_pos == "top":
                    ax, ay = lx + total_w / 2.0, ly + total_h
                elif chosen_pos == "bottom":
                    ax, ay = lx + total_w / 2.0, ly
                elif chosen_pos == "left":
                    ax, ay = lx + total_w, ly + total_h / 2.0
                elif chosen_pos == "right":
                    ax, ay = lx, ly + total_h / 2.0
                elif chosen_pos == "top_left":
                    ax, ay = lx + total_w, ly + total_h
                elif chosen_pos == "top_right":
                    ax, ay = lx, ly + total_h
                elif chosen_pos == "bottom_left":
                    ax, ay = lx + total_w, ly
                elif chosen_pos == "bottom_right":
                    ax, ay = lx, ly
                else:
                    ax, ay = lx + total_w / 2.0, ly + total_h / 2.0

                mp = self.label_item.pos()
                self.label_item.setTransformOriginPoint(ax - mp.x(), ay - mp.y())
                self.label_item.setRotation(label_angle)
                if self.sub_label_item.isVisible():
                    sp = self.sub_label_item.pos()
                    self.sub_label_item.setTransformOriginPoint(ax - sp.x(), ay - sp.y())
                    self.sub_label_item.setRotation(label_angle)
            else:
                self.label_item.setTransformOriginPoint(0.0, 0.0)
                self.label_item.setRotation(0.0)
                self.sub_label_item.setTransformOriginPoint(0.0, 0.0)
                self.sub_label_item.setRotation(0.0)

        if self.station.style == "stadium" and self.sub_label_item.isVisible():
            g_ox, g_oy = (
                self._sub_label_offset_provider()
                if self._sub_label_offset_provider is not None
                else (0.0, 0.0)
            )
            total_sub_ox = float(g_ox) + float(self.station.sub_label_offset_x)
            total_sub_oy = float(g_oy) + float(self.station.sub_label_offset_y)
            if total_sub_ox != 0.0 or total_sub_oy != 0.0:
                cur_sub_pos = self.sub_label_item.pos()
                self.sub_label_item.setPos(
                    cur_sub_pos.x() + total_sub_ox,
                    cur_sub_pos.y() + total_sub_oy,
                )

        self.update()

    def shape(self) -> QPainterPath:
        path = QPainterPath()
        rect = self.rect()
        if self.station.style == "stadium":
            radius = min(rect.width(), rect.height()) / 2.0
            path.addRoundedRect(rect, radius, radius)
            ox = float(self.station.stadium_offset_x)
            oy = float(self.station.stadium_offset_y)
            if ox != 0.0 or oy != 0.0 or self.station.stadium_angle != 0.0:
                transform = QTransform()
                if ox != 0.0 or oy != 0.0:
                    transform.translate(ox, oy)
                if self.station.stadium_angle != 0.0:
                    transform.rotate(self.station.stadium_angle)
                return transform.map(path)
            return path
        if self.station.style == "waypoint":
            hit_r = self.WAYPOINT_RADIUS + 2.0
            path.addEllipse(QRectF(-hit_r, -hit_r, hit_r * 2.0, hit_r * 2.0))
            return path

        hit_r = max(self._current_circle_radius(), 12.0)
        centers = self._circle_marker_centers()
        if not centers:
            path.addEllipse(QRectF(-hit_r, -hit_r, hit_r * 2.0, hit_r * 2.0))
        else:
            for c in centers:
                path.addEllipse(
                    QRectF(c.x() - hit_r, c.y() - hit_r, hit_r * 2.0, hit_r * 2.0)
                )
        return path

    def boundingRect(self) -> QRectF:
        if self.station.style in ("stadium", "circle"):
            return self.shape().boundingRect().adjusted(-4.0, -4.0, 4.0, 4.0)
        return super().boundingRect().adjusted(-3.0, -3.0, 3.0, 3.0)

    def itemChange(
        self,
        change: QGraphicsItem.GraphicsItemChange,
        value: object,
    ) -> object:
        if (
            change == QGraphicsItem.GraphicsItemChange.ItemPositionChange
            and isinstance(value, QPointF)
            and not self._suppress_snap
        ):
            return self._snap_provider(value)

        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            pos = self.pos()
            self.station.x = pos.x()
            self.station.y = pos.y()
            for seg_item in self.connected_segments:
                seg_item.update_position()
            if not self._suppress_snap:
                self._refresh_connected_station_labels()
                self._on_moved(self)

        return super().itemChange(change, value)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        if self.station.style == "waypoint":
            rect = self.rect()
            if self._connect_highlight:
                pen = QPen(QColor("#2563EB"), 2.0)
                brush = QBrush(QColor(219, 234, 254, 200))
            elif self.isSelected():
                pen = QPen(QColor("#F59E0B"), 2.0)
                brush = QBrush(QColor(254, 243, 199, 200))
            else:
                pen = QPen(QColor(107, 114, 128, 160), 1.2, Qt.PenStyle.DashLine)
                brush = QBrush(QColor(255, 255, 255, 140))
            painter.setPen(pen)
            painter.setBrush(brush)
            painter.drawEllipse(rect)
            cross = 2.5
            painter.drawLine(QPointF(-cross, 0.0), QPointF(cross, 0.0))
            painter.drawLine(QPointF(0.0, -cross), QPointF(0.0, cross))
            return

        is_stadium = self.station.style == "stadium"
        base_pen_width = 2.5 if is_stadium else 2.0
        theme = self._current_theme()

        fill_color = QColor(theme.fill_color)
        if not fill_color.isValid():
            fill_color = QColor("#FFFFFF")
        border_color = QColor(theme.border_color)
        if not border_color.isValid():
            border_color = QColor("#1F2937")

        if self._connect_highlight:
            pen = QPen(QColor("#2563EB"), 3.0)
            brush = QBrush(QColor("#DBEAFE"))
        elif self.isSelected():
            pen = QPen(QColor("#F59E0B"), 3.0)
            brush = QBrush(QColor("#FEF3C7"))
        else:
            pen = QPen(border_color, base_pen_width)
            brush = QBrush(fill_color)

        painter.setPen(pen)
        painter.setBrush(brush)
        rect = self.rect()
        if is_stadium:
            painter.save()
            ox = float(self.station.stadium_offset_x)
            oy = float(self.station.stadium_offset_y)
            if ox != 0.0 or oy != 0.0:
                painter.translate(ox, oy)
            if self.station.stadium_angle != 0.0:
                painter.rotate(self.station.stadium_angle)
            radius = min(rect.width(), rect.height()) / 2.0
            painter.drawRoundedRect(rect, radius, radius)
            painter.restore()
        else:
            r = self._current_circle_radius()
            centers = self._circle_marker_centers()
            if not centers:
                if self._connect_highlight or self.isSelected():
                    guide_pen = QPen(pen.color(), 1.8, Qt.PenStyle.DashLine)
                    painter.setPen(guide_pen)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawEllipse(QRectF(-r, -r, r * 2.0, r * 2.0))
                return
            for c in centers:
                painter.drawEllipse(QRectF(c.x() - r, c.y() - r, r * 2.0, r * 2.0))


class LegendItem(QGraphicsItem):
    """Draggable route map legend box supporting custom order, title, shapes, and border."""

    PAD_X = 16.0
    PAD_Y = 12.0
    ROW_GAP = 8.0
    SWATCH_GAP = 10.0

    def __init__(
        self,
        map_data_provider: Callable[[], MapData],
        snap_provider: Callable[[QPointF], QPointF],
        on_moved: Callable[[], None],
    ) -> None:
        super().__init__()
        self._map_data_provider = map_data_provider
        self._snap_provider = snap_provider
        self._on_moved = on_moved
        self._suppress_snap = False
        self._rect = QRectF(0.0, 0.0, 120.0, 60.0)
        self._visible_lines: list[Line] = []
        self._title_height: float = 0.0
        self._row_height: float = 20.0
        self._swatch_w: float = 28.0
        self._swatch_h: float = 14.0

        self.setZValue(25.0)
        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
            | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.refresh()

    def _fonts(self, md: MapData) -> tuple[QFont, QFont]:
        legend = md.legend
        base_pt = max(8, int(legend.font_size))
        item_font = QFont()
        item_family = legend.font_family.strip() or md.font_family.strip()
        if item_family:
            item_font.setFamily(item_family)
        item_font.setPointSize(base_pt)
        item_font.setBold(False)

        title_font = QFont()
        title_family = legend.title_font_family.strip() or item_family
        if title_family:
            title_font.setFamily(title_family)
        title_pt = (
            max(8, int(legend.title_font_size))
            if legend.title_font_size > 0
            else base_pt + 2
        )
        title_font.setPointSize(title_pt)
        title_font.setBold(True)
        return title_font, item_font

    def refresh(self) -> None:
        """Recompute geometry, visibility, and position from MapData.legend."""
        md = self._map_data_provider()
        legend: LegendSettings = md.legend
        self.prepareGeometryChange()

        self._suppress_snap = True
        self.setPos(QPointF(legend.x, legend.y))
        self._suppress_snap = False

        if not legend.visible:
            self.setVisible(False)
            self._rect = QRectF(0.0, 0.0, 0.0, 0.0)
            return

        self.setVisible(True)
        hidden = set(legend.hidden_line_ids)
        self._visible_lines = [
            line for line in md.ordered_legend_lines() if line.id not in hidden
        ]

        title_font, item_font = self._fonts(md)
        title_fm = QFontMetricsF(title_font)
        item_fm = QFontMetricsF(item_font)

        title_text = legend.title.strip()
        self._title_height = title_fm.height() + 8.0 if title_text else 0.0
        title_w = title_fm.horizontalAdvance(title_text) if title_text else 0.0

        shape = legend.swatch_shape
        self._row_height = max(item_fm.height(), float(legend.font_size) * 1.15)
        if shape == "line":
            self._swatch_w = max(26.0, float(legend.font_size) * 1.9)
            self._swatch_h = max(8.0, float(legend.font_size) * 0.65)
        else:
            sz = max(12.0, float(legend.font_size) * 0.95)
            self._swatch_w = sz
            self._swatch_h = sz

        max_line_w = 0.0
        for line in self._visible_lines:
            w = self._swatch_w + self.SWATCH_GAP + item_fm.horizontalAdvance(line.name)
            max_line_w = max(max_line_w, w)

        content_w = max(title_w, max_line_w, 80.0)
        rows_h = 0.0
        if self._visible_lines:
            rows_h = (
                len(self._visible_lines) * self._row_height
                + (len(self._visible_lines) - 1) * self.ROW_GAP
            )
            if title_text:
                rows_h += 6.0

        auto_w = content_w + self.PAD_X * 2.0
        auto_h = max(40.0, self._title_height + rows_h + self.PAD_Y * 2.0)
        total_w = float(legend.width) if legend.width > 0.0 else auto_w
        total_h = float(legend.height) if legend.height > 0.0 else auto_h
        self._rect = QRectF(0.0, 0.0, total_w, total_h)
        self.update()

    def boundingRect(self) -> QRectF:
        return self._rect.adjusted(-4.0, -4.0, 4.0, 4.0)

    def itemChange(
        self, change: QGraphicsItem.GraphicsItemChange, value: object
    ) -> object:
        if (
            change == QGraphicsItem.GraphicsItemChange.ItemPositionChange
            and isinstance(value, QPointF)
            and not self._suppress_snap
        ):
            return self._snap_provider(value)

        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            pos = self.pos()
            md = self._map_data_provider()
            md.legend.x = pos.x()
            md.legend.y = pos.y()
            if not self._suppress_snap:
                self._on_moved()

        return super().itemChange(change, value)

    def _paint_swatch(
        self, painter: QPainter, line: Line, rect: QRectF, shape: str
    ) -> None:
        line_color = QColor(line.color)
        if not line_color.isValid():
            line_color = QColor("#0072BC")
        border_color = QColor(line.border_color)
        if not border_color.isValid():
            border_color = QColor("#000000")

        painter.save()
        if shape == "circle":
            painter.setBrush(QBrush(line_color))
            painter.setPen(QPen(border_color, 1.0))
            painter.drawEllipse(rect)
        elif shape == "rect":
            painter.setBrush(QBrush(line_color))
            painter.setPen(QPen(border_color, 1.0))
            painter.drawRect(rect)
        elif shape == "rounded":
            painter.setBrush(QBrush(line_color))
            painter.setPen(QPen(border_color, 1.0))
            r = min(rect.width(), rect.height()) * 0.28
            painter.drawRoundedRect(rect, r, r)
        else:  # "line" bar honoring line_style
            style = line.line_style
            cy = rect.center().y()
            if style == "dashed":
                pen = QPen(line_color, rect.height())
                pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                pen.setDashPattern([1.1, 0.7])
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawLine(QPointF(rect.left(), cy), QPointF(rect.right(), cy))
            else:
                path = QPainterPath()
                path.addRect(rect)
                painter.setBrush(QBrush(line_color))
                painter.setPen(QPen(border_color, 1.0))
                painter.drawPath(path)
                if style == "diagonal_stripe":
                    SegmentItem._paint_diagonal_stripes(painter, path, rect.height())
                elif style == "stripe":
                    painter.save()
                    painter.setClipPath(path)
                    s_pen = QPen(QColor("#FFFFFF"), rect.height())
                    s_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                    s_pen.setDashPattern([0.9, 0.9])
                    painter.setPen(s_pen)
                    painter.drawLine(QPointF(rect.left(), cy), QPointF(rect.right(), cy))
                    painter.restore()
                elif style == "double":
                    d_pen = QPen(QColor("#FFFFFF"), max(2.0, rect.height() * 0.36))
                    d_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                    painter.setPen(d_pen)
                    painter.drawLine(
                        QPointF(rect.left() + 1.0, cy),
                        QPointF(rect.right() - 1.0, cy),
                    )
                if line.side_border_width > 0:
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.setPen(QPen(border_color, 1.0))
                    painter.drawRect(rect)
        painter.restore()

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        md = self._map_data_provider()
        legend = md.legend
        if not legend.visible or self._rect.isEmpty():
            return

        title_font, item_font = self._fonts(md)
        painter.save()

        if legend.show_border:
            painter.setBrush(QBrush(QColor(255, 255, 255, 240)))
            pen = (
                QPen(QColor("#F59E0B"), 2.2)
                if self.isSelected()
                else QPen(QColor("#1F2937"), 1.5)
            )
            painter.setPen(pen)
            painter.drawRoundedRect(self._rect, 8.0, 8.0)
        elif self.isSelected():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#F59E0B"), 1.5, Qt.PenStyle.DashLine))
            painter.drawRoundedRect(self._rect, 6.0, 6.0)

        y = self.PAD_Y
        title_text = legend.title.strip()
        if title_text:
            painter.setFont(title_font)
            painter.setPen(QPen(QColor("#111827")))
            title_rect = QRectF(
                self.PAD_X,
                y,
                self._rect.width() - self.PAD_X * 2.0,
                self._title_height - 4.0,
            )
            painter.drawText(
                title_rect,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                title_text,
            )
            y += self._title_height
            if self._visible_lines:
                painter.setPen(QPen(QColor("#D1D5DB"), 1.0))
                painter.drawLine(
                    QPointF(self.PAD_X, y - 2.0),
                    QPointF(self._rect.width() - self.PAD_X, y - 2.0),
                )
                y += 6.0

        painter.setFont(item_font)
        for line in self._visible_lines:
            swatch_y = y + (self._row_height - self._swatch_h) / 2.0
            swatch_rect = QRectF(self.PAD_X, swatch_y, self._swatch_w, self._swatch_h)
            self._paint_swatch(painter, line, swatch_rect, legend.swatch_shape)

            text_x = self.PAD_X + self._swatch_w + self.SWATCH_GAP
            text_rect = QRectF(
                text_x,
                y,
                self._rect.width() - text_x - self.PAD_X,
                self._row_height,
            )
            painter.setPen(QPen(QColor("#111827")))
            painter.drawText(
                text_rect,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                line.name,
            )
            y += self._row_height + self.ROW_GAP

        painter.restore()


class TextAnnotationItem(QGraphicsItem):
    """Draggable, selectable free-standing text annotation with individual font styling."""

    PAD_X = 6.0
    PAD_Y = 4.0

    def __init__(
        self,
        text_box: TextBox,
        snap_provider: Callable[[QPointF], QPointF],
        on_moved: Callable[[TextAnnotationItem], None],
        default_font_provider: Callable[[], str] | None = None,
    ) -> None:
        super().__init__()
        self.text_box = text_box
        self._snap_provider = snap_provider
        self._on_moved = on_moved
        self._default_font_provider = default_font_provider
        self._suppress_snap = False
        self._rect = QRectF(0.0, 0.0, 60.0, 30.0)

        self.setZValue(22.0)
        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
            | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )
        self.setCursor(Qt.CursorShape.OpenHandCursor)

        self._suppress_snap = True
        self.setPos(QPointF(text_box.x, text_box.y))
        self._suppress_snap = False
        self.refresh()

    def _effective_font(self) -> QFont:
        font = QFont()
        family = self.text_box.font_family.strip()
        if not family and self._default_font_provider is not None:
            family = self._default_font_provider().strip()
        if family:
            font.setFamily(family)
        font.setPointSize(max(6, int(self.text_box.font_size)))
        font.setBold(bool(self.text_box.bold))
        return font

    def set_text_position(self, x: float, y: float) -> None:
        self.text_box.x = float(x)
        self.text_box.y = float(y)
        self._suppress_snap = True
        self.setPos(QPointF(self.text_box.x, self.text_box.y))
        self._suppress_snap = False

    def refresh(self) -> None:
        self.prepareGeometryChange()
        fm = QFontMetricsF(self._effective_font())
        lines = (self.text_box.text or " ").split("\n")
        max_w = max((fm.horizontalAdvance(ln) for ln in lines), default=20.0)
        line_h = fm.lineSpacing()
        total_h = max(fm.height(), line_h * len(lines))
        self._rect = QRectF(
            0.0,
            0.0,
            max(24.0, max_w + self.PAD_X * 2.0),
            max(20.0, total_h + self.PAD_Y * 2.0),
        )
        self.update()

    def boundingRect(self) -> QRectF:
        return self._rect.adjusted(-3.0, -3.0, 3.0, 3.0)

    def itemChange(
        self, change: QGraphicsItem.GraphicsItemChange, value: object
    ) -> object:
        if (
            change == QGraphicsItem.GraphicsItemChange.ItemPositionChange
            and isinstance(value, QPointF)
            and not self._suppress_snap
        ):
            return self._snap_provider(value)

        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            pos = self.pos()
            self.text_box.x = pos.x()
            self.text_box.y = pos.y()
            if not self._suppress_snap:
                self._on_moved(self)

        return super().itemChange(change, value)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        color = QColor(self.text_box.color)
        if not color.isValid():
            color = QColor("#111827")

        painter.save()
        if self.isSelected():
            painter.setBrush(QBrush(QColor(254, 243, 199, 100)))
            painter.setPen(QPen(QColor("#F59E0B"), 1.5, Qt.PenStyle.DashLine))
            painter.drawRoundedRect(self._rect, 4.0, 4.0)

        painter.setFont(self._effective_font())
        painter.setPen(QPen(color))
        text_rect = self._rect.adjusted(
            self.PAD_X, self.PAD_Y, -self.PAD_X, -self.PAD_Y
        )
        painter.drawText(
            text_rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
            self.text_box.text,
        )
        painter.restore()


class ImageAnnotationItem(QGraphicsItem):
    """Draggable, selectable image annotation with size, opacity, rotation, and layer control."""

    def __init__(
        self,
        image_box: ImageBox,
        snap_provider: Callable[[QPointF], QPointF],
        on_moved: Callable[[ImageAnnotationItem], None],
    ) -> None:
        super().__init__()
        self.image_box = image_box
        self._snap_provider = snap_provider
        self._on_moved = on_moved
        self._suppress_snap = False
        self._cached_path: str = ""
        self._pixmap: QPixmap = QPixmap()

        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
            | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )
        self.setCursor(Qt.CursorShape.OpenHandCursor)

        self._suppress_snap = True
        self.setPos(QPointF(image_box.x, image_box.y))
        self._suppress_snap = False
        self.refresh()

    def _ensure_pixmap(self) -> None:
        if self._cached_path != self.image_box.path:
            self._cached_path = self.image_box.path
            self._pixmap = QPixmap(self.image_box.path) if self.image_box.path else QPixmap()

    def set_image_position(self, x: float, y: float) -> None:
        self.image_box.x = float(x)
        self.image_box.y = float(y)
        self._suppress_snap = True
        self.setPos(QPointF(self.image_box.x, self.image_box.y))
        self._suppress_snap = False

    def refresh(self) -> None:
        self.prepareGeometryChange()
        self._ensure_pixmap()
        self.setZValue(0.2 if self.image_box.layer == "back" else 20.0)
        self.setTransformOriginPoint(
            self.image_box.width / 2.0, self.image_box.height / 2.0
        )
        self.setRotation(self.image_box.rotation)
        self.update()

    def boundingRect(self) -> QRectF:
        return QRectF(0.0, 0.0, self.image_box.width, self.image_box.height).adjusted(
            -3.0, -3.0, 3.0, 3.0
        )

    def itemChange(
        self, change: QGraphicsItem.GraphicsItemChange, value: object
    ) -> object:
        if (
            change == QGraphicsItem.GraphicsItemChange.ItemPositionChange
            and isinstance(value, QPointF)
            and not self._suppress_snap
        ):
            return self._snap_provider(value)

        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            pos = self.pos()
            self.image_box.x = pos.x()
            self.image_box.y = pos.y()
            if not self._suppress_snap:
                self._on_moved(self)

        return super().itemChange(change, value)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:
        rect = QRectF(0.0, 0.0, self.image_box.width, self.image_box.height)
        painter.save()
        painter.setOpacity(self.image_box.opacity)

        if not self._pixmap.isNull():
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            painter.drawPixmap(rect, self._pixmap, QRectF(self._pixmap.rect()))
        else:
            painter.setBrush(QBrush(QColor("#F3F4F6")))
            painter.setPen(QPen(QColor("#9CA3AF"), 1.5, Qt.PenStyle.DashLine))
            painter.drawRect(rect)
            painter.setPen(QPen(QColor("#6B7280")))
            painter.drawText(
                rect,
                Qt.AlignmentFlag.AlignCenter,
                tr("img_missing"),
            )

        if self.isSelected():
            painter.setOpacity(1.0)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#F59E0B"), 2.0, Qt.PenStyle.DashLine))
            painter.drawRect(rect)

        painter.restore()
