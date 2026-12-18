"""Interactive QGraphicsView canvas for editing route maps."""

from __future__ import annotations

import math
from enum import Enum

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPen,
    QPixmap,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QGraphicsItem,
    QGraphicsPathItem,
    QGraphicsScene,
    QGraphicsView,
)

from src.models.map_data import ImageBox, MapData, Segment, Station, TextBox
from src.ui.canvas_items import (
    ImageAnnotationItem,
    LegendItem,
    SegmentItem,
    StationItem,
    TextAnnotationItem,
    build_curve_path,
)
from src.ui.i18n import tr


class EditorMode(str, Enum):
    """Canvas interaction modes."""

    SELECT = "select"
    PAN = "pan"
    ADD_STATION = "add_station"
    ADD_WAYPOINT = "add_waypoint"
    CONNECT_LINE = "connect_line"
    ADD_TEXT = "add_text"


class CanvasView(QGraphicsView):
    """Zoomable, pannable route map canvas with grid snapping and curve drawing."""

    MIN_ZOOM = 0.2
    MAX_ZOOM = 5.0
    ZOOM_STEP = 1.15
    PARALLEL_LINE_GAP = 0.0
    DEFAULT_SCENE_RECT = QRectF(-2000.0, -2000.0, 4000.0, 4000.0)
    SCENE_EXPAND_MARGIN = 600.0
    SCENE_EXPAND_STEP = 1000.0

    station_selected = Signal(object)  # Station | None
    station_moved = Signal(object)  # Station
    text_selected = Signal(object)  # TextBox | None
    text_moved = Signal(object)  # TextBox
    image_selected = Signal(object)  # ImageBox | None
    image_moved = Signal(object)  # ImageBox
    map_changed = Signal()
    status_message = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.scene_obj = QGraphicsScene(self)
        self.scene_obj.setSceneRect(QRectF(self.DEFAULT_SCENE_RECT))
        self.setScene(self.scene_obj)

        self.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
        )
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)

        self.map_data: MapData = MapData.create_default()
        self.mode: EditorMode = EditorMode.SELECT
        self.grid_snap: bool = True
        self.active_line_id: str | None = None

        self._station_items: dict[str, StationItem] = {}
        self._segment_items: dict[str, SegmentItem] = {}
        self._text_items: dict[str, TextAnnotationItem] = {}
        self._image_items: dict[str, ImageAnnotationItem] = {}
        self._legend_item: LegendItem | None = None
        self._connect_chain: list[StationItem] = []
        self._preview_path_item: QGraphicsPathItem | None = None

        self._zoom_factor: float = 1.0
        self._space_pressed: bool = False
        self._panning: bool = False
        self._pan_start: QPoint = QPoint()

        self.scene_obj.selectionChanged.connect(self._on_selection_changed)

    def set_map_data(self, map_data: MapData) -> None:
        """Replace current map data and rebuild all scene items."""
        self._clear_connect_chain()
        self._preview_path_item = None
        self.scene_obj.blockSignals(True)
        self.scene_obj.clear()
        self.scene_obj.blockSignals(False)

        self._station_items.clear()
        self._segment_items.clear()
        self._text_items.clear()
        self._image_items.clear()
        self._legend_item = None
        self.map_data = map_data
        self.active_line_id = map_data.lines[0].id if map_data.lines else None

        for station in map_data.stations:
            self._create_station_item(station)

        for segment in map_data.segments:
            self._create_segment_item(segment, refresh_layout=False)

        for text_box in map_data.texts:
            self._create_text_item(text_box)

        for image_box in map_data.images:
            self._create_image_item(image_box)

        self._legend_item = LegendItem(
            map_data_provider=lambda: self.map_data,
            snap_provider=self.snap_point,
            on_moved=self._on_legend_moved,
        )
        self.scene_obj.addItem(self._legend_item)

        self.recompute_parallel_offsets()
        for st_item in self._station_items.values():
            st_item.update_label()
        self._legend_item.refresh()

        self.scene_obj.setSceneRect(QRectF(self.DEFAULT_SCENE_RECT))
        self.ensure_scene_bounds(preserve_center=False)

        self.viewport().update()
        self.station_selected.emit(None)
        self.text_selected.emit(None)
        self.image_selected.emit(None)

    def ensure_scene_bounds(
        self,
        extra_point: QPointF | None = None,
        preserve_center: bool = True,
    ) -> bool:
        """Expand the drawable sceneRect seamlessly whenever items or viewport approach an edge."""
        cur = self.scene_obj.sceneRect()
        needed = self.scene_obj.itemsBoundingRect()
        if extra_point is not None:
            pt_rect = QRectF(extra_point.x() - 1.0, extra_point.y() - 1.0, 2.0, 2.0)
            needed = pt_rect if needed.isEmpty() else needed.united(pt_rect)

        if self.viewport().width() > 0 and self.viewport().height() > 0:
            view_rect = self.mapToScene(self.viewport().rect()).boundingRect()
            needed = view_rect if needed.isEmpty() else needed.united(view_rect)

        if needed.isEmpty():
            return False

        margin = self.SCENE_EXPAND_MARGIN
        step = self.SCENE_EXPAND_STEP
        padded = needed.adjusted(-margin, -margin, margin, margin)

        new_left = (
            min(cur.left() - step, math.floor(padded.left() / step) * step)
            if padded.left() < cur.left()
            else cur.left()
        )
        new_right = (
            max(cur.right() + step, math.ceil(padded.right() / step) * step)
            if padded.right() > cur.right()
            else cur.right()
        )
        new_top = (
            min(cur.top() - step, math.floor(padded.top() / step) * step)
            if padded.top() < cur.top()
            else cur.top()
        )
        new_bottom = (
            max(cur.bottom() + step, math.ceil(padded.bottom() / step) * step)
            if padded.bottom() > cur.bottom()
            else cur.bottom()
        )

        new_rect = QRectF(new_left, new_top, new_right - new_left, new_bottom - new_top)
        if new_rect == cur:
            return False

        old_center = (
            self.mapToScene(self.viewport().rect().center())
            if preserve_center and self.viewport().width() > 0
            else None
        )
        self.scene_obj.setSceneRect(new_rect)
        if old_center is not None:
            self.centerOn(old_center)
        return True

    def set_mode(self, mode: EditorMode) -> None:
        """Switch interaction mode."""
        self.mode = mode
        self._clear_connect_chain()
        movable = mode == EditorMode.SELECT
        for item in self._station_items.values():
            item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, movable)
        for item in self._text_items.values():
            item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, movable)
        for item in self._image_items.values():
            item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, movable)
        if self._legend_item is not None:
            self._legend_item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, movable)

        if mode == EditorMode.SELECT:
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.status_message.emit(tr("st_mode_select"))
        elif mode == EditorMode.PAN:
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self.status_message.emit(tr("st_mode_pan"))
        elif mode == EditorMode.ADD_STATION:
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.setCursor(Qt.CursorShape.CrossCursor)
            self.status_message.emit(tr("st_mode_add_station"))
        elif mode == EditorMode.ADD_WAYPOINT:
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.setCursor(Qt.CursorShape.CrossCursor)
            self.status_message.emit(tr("st_mode_add_waypoint"))
        elif mode == EditorMode.CONNECT_LINE:
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.status_message.emit(tr("st_mode_connect"))
        elif mode == EditorMode.ADD_TEXT:
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.setCursor(Qt.CursorShape.IBeamCursor)
            self.status_message.emit(tr("st_mode_add_text"))

    def set_grid_snap(self, enabled: bool) -> None:
        self.grid_snap = enabled
        state = "ON" if enabled else "OFF"
        self.status_message.emit(tr("st_grid_snap", state=state))

    def set_active_line_id(self, line_id: str | None) -> None:
        self.active_line_id = line_id

    def snap_point(self, point: QPointF) -> QPointF:
        """Snap a scene coordinate to the current grid if grid_snap is enabled."""
        if not self.grid_snap:
            return point
        grid = max(1, int(self.map_data.canvas.grid_size))
        snapped_x = round(point.x() / grid) * grid
        snapped_y = round(point.y() / grid) * grid
        return QPointF(snapped_x, snapped_y)

    def add_station_at(self, scene_pos: QPointF) -> Station:
        """Add a new station at the given scene coordinate."""
        snapped = self.snap_point(scene_pos)
        station_id = self.map_data.next_station_id()
        station_num = station_id.removeprefix("st_")
        station = Station(
            id=station_id,
            name=f"駅{station_num}",
            x=snapped.x(),
            y=snapped.y(),
            label_pos="top",
        )
        self.map_data.stations.append(station)
        item = self._create_station_item(station)
        item.setFlag(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable,
            self.mode == EditorMode.SELECT,
        )

        self.scene_obj.clearSelection()
        item.setSelected(True)
        self.ensure_scene_bounds(snapped)
        self.map_changed.emit()
        self.status_message.emit(
            f"駅を追加しました: {station.name} ({int(station.x)}, {int(station.y)})"
        )
        return station

    def add_waypoint_at(self, scene_pos: QPointF) -> Station:
        """Add an invisible waypoint node at the given scene coordinate."""
        snapped = self.snap_point(scene_pos)
        station_id = self.map_data.next_station_id()
        waypoint = Station(
            id=station_id,
            name="",
            x=snapped.x(),
            y=snapped.y(),
            label_pos="top",
            style="waypoint",
        )
        self.map_data.stations.append(waypoint)
        item = self._create_station_item(waypoint)
        item.setFlag(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable,
            self.mode == EditorMode.SELECT,
        )

        self.scene_obj.clearSelection()
        item.setSelected(True)
        self.ensure_scene_bounds(snapped)
        self.map_changed.emit()
        self.status_message.emit(
            f"経由点を追加しました: ({int(waypoint.x)}, {int(waypoint.y)})"
        )
        return waypoint

    def connect_stations(
        self, from_station_id: str, to_station_id: str, line_id: str | None = None
    ) -> Segment | None:
        """Create a straight segment connecting two stations."""
        return self.connect_station_chain([from_station_id, to_station_id], line_id=line_id)

    def _find_extendable_segment(
        self,
        line_id: str | None,
        start_station_id: str,
        append_station_ids: list[str] | None = None,
    ) -> tuple[Segment, bool] | None:
        """Find a unique segment on `line_id` whose start or end matches `start_station_id`."""
        if not line_id:
            return None
        matches: list[tuple[Segment, bool]] = []
        for seg in self.map_data.segments:
            if seg.line_id != line_id:
                continue
            if seg.to_station_id == start_station_id:
                matches.append((seg, True))
            elif seg.from_station_id == start_station_id:
                matches.append((seg, False))
        if len(matches) != 1:
            return None
        seg, at_end = matches[0]
        if append_station_ids is not None:
            existing = set(seg.station_ids)
            if any(sid in existing for sid in append_station_ids):
                return None
        return seg, at_end

    def connect_station_chain(
        self,
        station_ids: list[str],
        line_id: str | None = None,
        allow_extend: bool = True,
    ) -> Segment | None:
        """Create a segment, or extend an existing segment on the same line if starting from its endpoint."""
        target_line_id = line_id or self.active_line_id
        if not target_line_id:
            self.status_message.emit("アクティブ路線が選択されていません。")
            return None
        if len(station_ids) < 2:
            return None
        if len(set(station_ids)) != len(station_ids):
            self.status_message.emit("同じ駅を重複して指定することはできません。")
            return None

        line = self.map_data.get_line(target_line_id)
        if line is None:
            return None

        # Extend existing segment if starting from its unique endpoint on the same line
        if allow_extend:
            ext = self._find_extendable_segment(
                target_line_id, station_ids[0], station_ids[1:]
            )
            if ext is not None:
                existing_seg, at_end = ext
                if at_end:
                    new_chain = [*existing_seg.station_ids, *station_ids[1:]]
                else:
                    new_chain = [*reversed(station_ids[1:]), *existing_seg.station_ids]
                existing_seg.from_station_id = new_chain[0]
                existing_seg.to_station_id = new_chain[-1]
                existing_seg.via_station_ids = new_chain[1:-1]

                self._remove_segment_item(existing_seg.id)
                self._create_segment_item(existing_seg)
                self.map_changed.emit()

                names = [
                    (
                        self.map_data.get_station(sid).name
                        if self.map_data.get_station(sid)
                        and self.map_data.get_station(sid).name
                        else sid
                    )
                    for sid in new_chain
                ]
                self.status_message.emit(
                    f"路線を延長しました: {' → '.join(names)} ({line.name})"
                )
                return existing_seg

        if self.map_data.has_segment_chain(target_line_id, station_ids):
            self.status_message.emit("この路線では既に同じ区間が接続されています。")
            return None

        segment = Segment(
            id=self.map_data.next_segment_id(),
            line_id=line.id,
            from_station_id=station_ids[0],
            to_station_id=station_ids[-1],
            via_station_ids=list(station_ids[1:-1]),
        )
        self.map_data.segments.append(segment)
        self._create_segment_item(segment)
        self.map_changed.emit()

        names = [
            (self.map_data.get_station(sid).name if self.map_data.get_station(sid) else sid)
            for sid in station_ids
        ]
        kind = "カーブ接続" if len(station_ids) >= 3 else "直線接続"
        self.status_message.emit(f"{kind}しました: {' → '.join(names)} ({line.name})")
        return segment

    def finalize_connect_chain(self) -> Segment | None:
        """Commit the currently selected station chain as a new segment."""
        if len(self._connect_chain) < 2:
            self._clear_connect_chain()
            self.status_message.emit("路線接続をキャンセルしました。")
            return None
        station_ids = [item.station.id for item in self._connect_chain]
        self._clear_connect_chain()
        return self.connect_station_chain(station_ids)

    def delete_selected_items(self) -> None:
        """Delete selected stations (with connected segments) and selected segments."""
        selected = list(self.scene_obj.selectedItems())
        if not selected:
            return

        removed_any = False
        station_items = [item for item in selected if isinstance(item, StationItem)]
        segment_items = [item for item in selected if isinstance(item, SegmentItem)]
        text_items = [item for item in selected if isinstance(item, TextAnnotationItem)]
        image_items = [item for item in selected if isinstance(item, ImageAnnotationItem)]

        for st_item in station_items:
            if st_item in self._connect_chain:
                self._clear_connect_chain()
            removed_seg_ids = self.map_data.remove_station(st_item.station.id)
            for seg_id in removed_seg_ids:
                self._remove_segment_item(seg_id)
            self._station_items.pop(st_item.station.id, None)
            self.scene_obj.removeItem(st_item)
            removed_any = True

        for seg_item in segment_items:
            seg_id = seg_item.segment.id
            if seg_id in self._segment_items:
                self.map_data.remove_segment(seg_id)
                self._remove_segment_item(seg_id)
                removed_any = True

        for txt_item in text_items:
            txt_id = txt_item.text_box.id
            if txt_id in self._text_items:
                self.map_data.remove_text(txt_id)
                self._text_items.pop(txt_id, None)
                self.scene_obj.removeItem(txt_item)
                removed_any = True

        for img_item in image_items:
            img_id = img_item.image_box.id
            if img_id in self._image_items:
                self.map_data.remove_image(img_id)
                self._image_items.pop(img_id, None)
                self.scene_obj.removeItem(img_item)
                removed_any = True

        if removed_any:
            self.map_changed.emit()
            self.station_selected.emit(None)
            self.text_selected.emit(None)
            self.image_selected.emit(None)
            self.status_message.emit(tr("st_deleted"))

    def add_image_at(self, file_path: str, scene_pos: QPointF | None = None) -> ImageBox:
        """Create a new image annotation at scene_pos (or viewport center)."""
        if scene_pos is None:
            scene_pos = self.mapToScene(self.viewport().rect().center())
        snapped = self.snap_point(scene_pos)

        pixmap = QPixmap(file_path)
        if not pixmap.isNull() and pixmap.width() > 0 and pixmap.height() > 0:
            w, h = float(pixmap.width()), float(pixmap.height())
            max_init = 400.0
            if max(w, h) > max_init:
                scale = max_init / max(w, h)
                w *= scale
                h *= scale
        else:
            w, h = 200.0, 200.0

        image_box = ImageBox(
            id=self.map_data.next_image_id(),
            path=file_path,
            x=snapped.x() - w / 2.0,
            y=snapped.y() - h / 2.0,
            width=round(w),
            height=round(h),
        )
        self.map_data.images.append(image_box)
        item = self._create_image_item(image_box)
        self.scene_obj.clearSelection()
        item.setSelected(True)
        self.ensure_scene_bounds(snapped)
        self.map_changed.emit()
        self.status_message.emit(tr("st_image_added", path=file_path))
        return image_box

    def update_image_item(self, image_id: str) -> None:
        item = self._image_items.get(image_id)
        if item is None:
            return
        item.set_image_position(item.image_box.x, item.image_box.y)
        item.refresh()
        self.map_changed.emit()

    def add_text_at(self, scene_pos: QPointF, text: str = "テキスト") -> TextBox:
        """Create a new free-standing text annotation at the given position."""
        snapped = self.snap_point(scene_pos)
        text_box = TextBox(
            id=self.map_data.next_text_id(),
            text=text,
            x=snapped.x(),
            y=snapped.y(),
            font_family=self.map_data.font_family,
        )
        self.map_data.texts.append(text_box)
        item = self._create_text_item(text_box)
        self.scene_obj.clearSelection()
        item.setSelected(True)
        self.ensure_scene_bounds(snapped)
        self.map_changed.emit()
        self.status_message.emit(tr("st_text_added", text=text_box.text))
        return text_box

    def update_text_item(self, text_id: str) -> None:
        """Refresh a TextAnnotationItem after its model fields changed."""
        item = self._text_items.get(text_id)
        if item is None:
            return
        item.set_text_position(item.text_box.x, item.text_box.y)
        item.refresh()
        self.map_changed.emit()

    def refresh_legend(self, emit_change: bool = True) -> None:
        """Refresh the LegendItem on the canvas."""
        if self._legend_item is not None:
            self._legend_item.refresh()
        if emit_change:
            self.map_changed.emit()

    def update_station_item(self, station_id: str) -> None:
        """Refresh a StationItem after its model fields changed in the property panel."""
        item = self._station_items.get(station_id)
        if item is None:
            return
        item.set_station_position(item.station.x, item.station.y)
        item.update_label()
        self.ensure_scene_bounds(QPointF(item.station.x, item.station.y))
        self.map_changed.emit()

    def refresh_all_stations(self) -> None:
        """Refresh all StationItems after bulk station style colors changed."""
        for item in self._station_items.values():
            item.update_label()
        self.map_changed.emit()

    def refresh_all_items(self) -> None:
        """Refresh all stations, line labels, legend, and text items after global font/size changes."""
        for seg_item in self._segment_items.values():
            seg_item.sync_labels()
        for st_item in self._station_items.values():
            st_item.update_label()
        for txt_item in self._text_items.values():
            txt_item.refresh()
        if self._legend_item is not None:
            self._legend_item.refresh()
        self.map_changed.emit()

    def recompute_parallel_offsets(self) -> None:
        """Assign symmetric lateral offsets per shared edge with consistent corridor orientation."""
        line_order = {line.id: idx for idx, line in enumerate(self.map_data.lines)}
        edge_groups: dict[tuple[str, str], list[tuple[SegmentItem, int, str, str]]] = {}
        seg_edge_offsets: dict[str, list[float]] = {}

        for seg_item in self._segment_items.values():
            ids = seg_item.segment.station_ids
            seg_edge_offsets[seg_item.segment.id] = [0.0] * max(0, len(ids) - 1)
            for edge_idx in range(len(ids) - 1):
                a, b = ids[edge_idx], ids[edge_idx + 1]
                edge_key = (a, b) if a <= b else (b, a)
                edge_groups.setdefault(edge_key, []).append(
                    (seg_item, edge_idx, a, b)
                )

        # Orient connected chains of shared edges consistently along segment traversal
        # so parallel lines never flip sides when station IDs change sort order or around curves.
        shared_keys = {k for k, entries in edge_groups.items() if len(entries) > 1}
        canonical_dir: dict[tuple[str, str], tuple[str, str]] = {}

        for start_key in sorted(shared_keys):
            if start_key in canonical_dir:
                continue
            u, v = start_key
            st_u = self.map_data.get_station(u)
            st_v = self.map_data.get_station(v)
            if st_u is not None and st_v is not None:
                root_dir = (u, v) if (st_u.x, st_u.y, u) <= (st_v.x, st_v.y, v) else (v, u)
            else:
                root_dir = (u, v)
            canonical_dir[start_key] = root_dir

            queue: list[tuple[str, str]] = [start_key]
            head = 0
            while head < len(queue):
                curr_key = queue[head]
                head += 1
                cu, _ = canonical_dir[curr_key]
                for seg_item, edge_idx, a, _ in edge_groups[curr_key]:
                    curr_reversed = a != cu
                    ids = seg_item.segment.station_ids
                    for neighbor_idx in (edge_idx - 1, edge_idx + 1):
                        if 0 <= neighbor_idx < len(ids) - 1:
                            na, nb = ids[neighbor_idx], ids[neighbor_idx + 1]
                            nkey = (na, nb) if na <= nb else (nb, na)
                            if nkey in shared_keys and nkey not in canonical_dir:
                                canonical_dir[nkey] = (
                                    (nb, na) if curr_reversed else (na, nb)
                                )
                                queue.append(nkey)

        for edge_key in shared_keys:
            entries = edge_groups[edge_key]
            cu, _ = canonical_dir[edge_key]
            entries_sorted = sorted(
                entries,
                key=lambda quad: (
                    line_order.get(quad[0].segment.line_id, 999999),
                    quad[0].segment.id,
                    quad[1],
                ),
            )
            widths = [
                float(seg_item.line_model.width)
                + float(seg_item.line_model.side_border_width) * 2.0
                for seg_item, _, _, _ in entries_sorted
            ]
            total_width = sum(widths) + self.PARALLEL_LINE_GAP * (len(entries_sorted) - 1)
            cursor = -total_width / 2.0
            for (seg_item, edge_idx, a, _), eff_w in zip(entries_sorted, widths):
                center_offset = cursor + eff_w / 2.0
                is_reversed = a != cu
                signed_offset = -center_offset if is_reversed else center_offset
                seg_edge_offsets[seg_item.segment.id][edge_idx] = signed_offset
                cursor += eff_w + self.PARALLEL_LINE_GAP

        total_lines = max(1, len(self.map_data.lines))
        for seg_id, offsets in seg_edge_offsets.items():
            seg_item = self._segment_items.get(seg_id)
            if seg_item is not None:
                seg_item.set_edge_offsets(offsets)
                idx = line_order.get(seg_item.segment.line_id, total_lines)
                # Higher in the line list -> higher zValue (drawn on top), always below stations (10.0)
                seg_item.setZValue(1.0 + (total_lines - idx) / (total_lines + 1.0) * 7.0)

    def refresh_parallel_order(self) -> None:
        """Recompute parallel lane order and refresh station markers after line reordering."""
        self.recompute_parallel_offsets()
        for st_item in self._station_items.values():
            st_item.update_label()
        if self._legend_item is not None:
            self._legend_item.refresh()
        self.map_changed.emit()

    def update_line_style(self, line_id: str) -> None:
        """Refresh all SegmentItems belonging to the specified line."""
        line = self.map_data.get_line(line_id)
        if line is None:
            return
        for seg_item in self._segment_items.values():
            if seg_item.segment.line_id == line_id:
                seg_item.update_style(line)
        self.recompute_parallel_offsets()
        for st_item in self._station_items.values():
            st_item.update_label()
        if self._legend_item is not None:
            self._legend_item.refresh()
        self.map_changed.emit()

    def remove_line(self, line_id: str) -> None:
        """Delete a line and all its segments from both MapData and the scene."""
        if self._connect_chain and self.active_line_id == line_id:
            self._clear_connect_chain()

        removed_seg_ids = self.map_data.remove_line(line_id)
        for seg_id in removed_seg_ids:
            seg_item = self._segment_items.pop(seg_id, None)
            if seg_item is not None:
                for st_item in seg_item.station_items:
                    st_item.remove_segment(seg_item)
                self.scene_obj.removeItem(seg_item)

        if self.active_line_id == line_id:
            self.active_line_id = (
                self.map_data.lines[0].id if self.map_data.lines else None
            )

        self.recompute_parallel_offsets()
        for st_item in self._station_items.values():
            st_item.update_label()
        if self._legend_item is not None:
            self._legend_item.refresh()
        self.map_changed.emit()

    def get_selected_station(self) -> Station | None:
        for item in self.scene_obj.selectedItems():
            if isinstance(item, StationItem):
                return item.station
        return None

    def get_selected_text(self) -> TextBox | None:
        for item in self.scene_obj.selectedItems():
            if isinstance(item, TextAnnotationItem):
                return item.text_box
        return None

    def get_selected_image(self) -> ImageBox | None:
        for item in self.scene_obj.selectedItems():
            if isinstance(item, ImageAnnotationItem):
                return item.image_box
        return None

    def has_connect_chain(self) -> bool:
        return bool(self._connect_chain)

    def cancel_connect_chain(self) -> None:
        self._clear_connect_chain()

    def clear_selection(self) -> None:
        """Deselect all stations and segments on the canvas."""
        self.scene_obj.clearSelection()

    def select_all_items(self) -> None:
        """Select all stations, segments, and text annotations on the canvas."""
        for item in self._station_items.values():
            item.setSelected(True)
        for item in self._segment_items.values():
            item.setSelected(True)
        for item in self._text_items.values():
            item.setSelected(True)
        for item in self._image_items.values():
            item.setSelected(True)

    def select_station_by_id(self, station_id: str) -> None:
        """Programmatically select a station by ID if it exists."""
        st_item = self._station_items.get(station_id)
        if st_item is not None:
            self.scene_obj.clearSelection()
            st_item.setSelected(True)

    def focus_station_by_id(self, station_id: str) -> None:
        """Select a station by ID and center the canvas view on it."""
        st_item = self._station_items.get(station_id)
        if st_item is None:
            return
        self.select_station_by_id(station_id)
        self.centerOn(st_item)
        label = st_item.station.name or station_id
        self.status_message.emit(tr("st_station_focused", name=label))

    def zoom_in(self) -> None:
        new_zoom = self._zoom_factor * self.ZOOM_STEP
        if new_zoom <= self.MAX_ZOOM:
            self._zoom_factor = new_zoom
            self.scale(self.ZOOM_STEP, self.ZOOM_STEP)

    def zoom_out(self) -> None:
        factor = 1.0 / self.ZOOM_STEP
        new_zoom = self._zoom_factor * factor
        if new_zoom >= self.MIN_ZOOM:
            self._zoom_factor = new_zoom
            self.scale(factor, factor)

    def reset_zoom(self) -> None:
        self.resetTransform()
        self._zoom_factor = 1.0

    # --- Internal item helpers ---

    def _create_station_item(self, station: Station) -> StationItem:
        item = StationItem(
            station=station,
            snap_provider=self.snap_point,
            on_moved=self._on_station_item_moved,
            theme_provider=self.map_data.get_station_theme,
            font_provider=lambda: (
                self.map_data.font_family,
                self.map_data.circle_station_font_size,
                self.map_data.stadium_station_font_size,
            ),
            segments_provider=lambda: list(self._segment_items.values()),
            circle_radius_provider=lambda: self.map_data.circle_station_radius,
            circle_label_distance_provider=lambda: self.map_data.circle_label_distance,
            show_sub_name_provider=lambda: self.map_data.show_sub_name,
            vertical_spacing_provider=lambda: self.map_data.stadium_vertical_spacing,
            sub_font_family_provider=lambda: self.map_data.sub_font_family,
            sub_font_size_provider=lambda: self.map_data.sub_font_size,
            sub_label_offset_provider=lambda: (
                self.map_data.sub_label_offset_x,
                self.map_data.sub_label_offset_y,
            ),
        )
        self.scene_obj.addItem(item)
        self._station_items[station.id] = item
        return item

    def _create_segment_item(
        self, segment: Segment, refresh_layout: bool = True
    ) -> SegmentItem | None:
        station_items: list[StationItem] = []
        for sid in segment.station_ids:
            st_item = self._station_items.get(sid)
            if st_item is None:
                return None
            station_items.append(st_item)

        line = self.map_data.get_line(segment.line_id)
        if len(station_items) < 2 or line is None:
            return None

        seg_item = SegmentItem(
            segment=segment,
            line=line,
            station_items=station_items,
            snap_provider=self.snap_point,
            can_drag_provider=lambda: self.mode == EditorMode.SELECT,
            on_dragged=self._on_segment_dragged,
            line_font_provider=lambda: (
                self.map_data.font_family,
                self.map_data.line_font_size,
            ),
        )
        for st_item in station_items:
            st_item.add_segment(seg_item)
        self.scene_obj.addItem(seg_item)
        self._segment_items[segment.id] = seg_item
        if refresh_layout:
            self.recompute_parallel_offsets()
            for st_item in self._station_items.values():
                st_item.update_label()
        return seg_item

    def _remove_segment_item(self, segment_id: str) -> None:
        seg_item = self._segment_items.pop(segment_id, None)
        if seg_item is None:
            return
        for st_item in seg_item.station_items:
            st_item.remove_segment(seg_item)
        self.scene_obj.removeItem(seg_item)
        self.recompute_parallel_offsets()
        for st_item in self._station_items.values():
            st_item.update_label()

    def _clear_connect_chain(self) -> None:
        for st_item in self._connect_chain:
            st_item.set_connect_highlight(False)
        self._connect_chain.clear()
        if self._preview_path_item is not None:
            self.scene_obj.removeItem(self._preview_path_item)
            self._preview_path_item = None

    def _update_connect_preview(self) -> None:
        if len(self._connect_chain) < 2:
            if self._preview_path_item is not None:
                self.scene_obj.removeItem(self._preview_path_item)
                self._preview_path_item = None
            return

        points = [st_item.pos() for st_item in self._connect_chain]
        path = build_curve_path(points)
        if self._preview_path_item is None:
            self._preview_path_item = QGraphicsPathItem()
            self._preview_path_item.setZValue(5.0)
            pen = QPen(QColor("#2563EB"), 3.0, Qt.PenStyle.DashLine)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            self._preview_path_item.setPen(pen)
            self.scene_obj.addItem(self._preview_path_item)
        self._preview_path_item.setPath(path)

    def _station_item_at(self, view_pos: QPoint) -> StationItem | None:
        """Find the closest StationItem within a generous 14px click radius."""
        hit_radius = 14
        search_rect = QRect(
            view_pos.x() - hit_radius,
            view_pos.y() - hit_radius,
            hit_radius * 2,
            hit_radius * 2,
        )
        candidates: list[StationItem] = []
        seen_ids: set[int] = set()
        for item in self.items(search_rect):
            target: StationItem | None = None
            if isinstance(item, StationItem):
                target = item
            else:
                parent = item.parentItem()
                if isinstance(parent, StationItem):
                    target = parent
            if target is not None and id(target) not in seen_ids:
                seen_ids.add(id(target))
                candidates.append(target)

        if not candidates:
            return None
        if len(candidates) == 1:
            return candidates[0]

        scene_click = self.mapToScene(view_pos)
        return min(
            candidates,
            key=lambda st: math.hypot(
                st.pos().x() - scene_click.x(), st.pos().y() - scene_click.y()
            ),
        )

    def _create_text_item(self, text_box: TextBox) -> TextAnnotationItem:
        item = TextAnnotationItem(
            text_box=text_box,
            snap_provider=self.snap_point,
            on_moved=self._on_text_item_moved,
            default_font_provider=lambda: self.map_data.font_family,
        )
        item.setFlag(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable,
            self.mode == EditorMode.SELECT,
        )
        self.scene_obj.addItem(item)
        self._text_items[text_box.id] = item
        return item

    def _create_image_item(self, image_box: ImageBox) -> ImageAnnotationItem:
        item = ImageAnnotationItem(
            image_box=image_box,
            snap_provider=self.snap_point,
            on_moved=self._on_image_item_moved,
        )
        item.setFlag(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable,
            self.mode == EditorMode.SELECT,
        )
        self.scene_obj.addItem(item)
        self._image_items[image_box.id] = item
        return item

    def _on_image_item_moved(self, image_item: ImageAnnotationItem) -> None:
        self.ensure_scene_bounds(image_item.pos())
        self.image_moved.emit(image_item.image_box)
        self.map_changed.emit()

    def _on_text_item_moved(self, text_item: TextAnnotationItem) -> None:
        self.ensure_scene_bounds(text_item.pos())
        self.text_moved.emit(text_item.text_box)
        self.map_changed.emit()

    def _on_legend_moved(self) -> None:
        self.ensure_scene_bounds()
        self.map_changed.emit()

    def _on_station_item_moved(self, station_item: StationItem) -> None:
        self.ensure_scene_bounds(station_item.pos())
        self.station_moved.emit(station_item.station)
        self.map_changed.emit()

    def _on_segment_dragged(self, _seg_item: SegmentItem) -> None:
        self.ensure_scene_bounds()
        selected = self.get_selected_station()
        if selected is not None:
            self.station_moved.emit(selected)
        self.map_changed.emit()

    def _on_selection_changed(self) -> None:
        self.station_selected.emit(self.get_selected_station())
        self.text_selected.emit(self.get_selected_text())
        self.image_selected.emit(self.get_selected_image())

    # --- Rendering & Events ---

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:
        painter.fillRect(rect, QColor("#FFFFFF"))

        grid = max(5, int(self.map_data.canvas.grid_size))
        left = math.floor(rect.left() / grid) * grid
        top = math.floor(rect.top() / grid) * grid

        minor_pen = QPen(QColor("#E5E7EB"), 0)
        major_pen = QPen(QColor("#D1D5DB"), 0)
        major_step = grid * 5

        x = left
        while x <= rect.right():
            painter.setPen(major_pen if x % major_step == 0 else minor_pen)
            painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
            x += grid

        y = top
        while y <= rect.bottom():
            painter.setPen(major_pen if y % major_step == 0 else minor_pen)
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            y += grid

    def wheelEvent(self, event: QWheelEvent) -> None:
        delta = event.angleDelta().y()
        if delta == 0:
            event.ignore()
            return

        factor = self.ZOOM_STEP if delta > 0 else 1.0 / self.ZOOM_STEP
        new_zoom = self._zoom_factor * factor
        if new_zoom < self.MIN_ZOOM or new_zoom > self.MAX_ZOOM:
            event.accept()
            return

        self._zoom_factor = new_zoom
        self.scale(factor, factor)
        event.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if (
            event.button() == Qt.MouseButton.MiddleButton
            or (self._space_pressed and event.button() == Qt.MouseButton.LeftButton)
            or (
                self.mode == EditorMode.PAN
                and event.button() == Qt.MouseButton.LeftButton
            )
        ):
            self._panning = True
            self._pan_start = event.position().toPoint()
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return

        if (
            self.mode == EditorMode.CONNECT_LINE
            and event.button() == Qt.MouseButton.RightButton
        ):
            self.finalize_connect_chain()
            event.accept()
            return

        if event.button() == Qt.MouseButton.LeftButton:
            view_pos = event.position().toPoint()
            if self.mode == EditorMode.SELECT:
                clicked_item = self.itemAt(view_pos)
                if clicked_item is None:
                    if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
                        super().mousePressEvent(event)
                        return
                    # Left-drag on empty canvas space pans the viewport
                    self.scene_obj.clearSelection()
                    self._panning = True
                    self._pan_start = view_pos
                    self.setDragMode(QGraphicsView.DragMode.NoDrag)
                    self.setCursor(Qt.CursorShape.ClosedHandCursor)
                    event.accept()
                    return
                self.setDragMode(QGraphicsView.DragMode.NoDrag)

            if self.mode == EditorMode.ADD_STATION:
                scene_pos = self.mapToScene(view_pos)
                self.add_station_at(scene_pos)
                event.accept()
                return

            if self.mode == EditorMode.ADD_WAYPOINT:
                scene_pos = self.mapToScene(view_pos)
                self.add_waypoint_at(scene_pos)
                event.accept()
                return

            if self.mode == EditorMode.ADD_TEXT:
                scene_pos = self.mapToScene(view_pos)
                self.add_text_at(scene_pos)
                event.accept()
                return

            if self.mode == EditorMode.CONNECT_LINE:
                clicked_station = self._station_item_at(view_pos)
                if clicked_station is None:
                    self._clear_connect_chain()
                    self.status_message.emit("路線接続をキャンセルしました。")
                elif (
                    len(self._connect_chain) >= 2
                    and self._connect_chain[-1] is clicked_station
                ):
                    self.finalize_connect_chain()
                elif clicked_station in self._connect_chain:
                    self._clear_connect_chain()
                    self.status_message.emit("路線接続をキャンセルしました。")
                else:
                    self._connect_chain.append(clicked_station)
                    clicked_station.set_connect_highlight(True)
                    self._update_connect_preview()
                    names = " → ".join(
                        (st.station.name or st.station.id) for st in self._connect_chain
                    )
                    if len(self._connect_chain) == 1:
                        ext = self._find_extendable_segment(
                            self.active_line_id, clicked_station.station.id
                        )
                        if ext is not None:
                            self.status_message.emit(
                                f"延長開始: {names} — 延長先の駅をクリックしてください"
                            )
                        else:
                            self.status_message.emit(
                                f"始点: {names} — 次の駅をクリックしてください"
                            )
                    else:
                        self.status_message.emit(
                            f"選択中: {names}（さらに駅をクリックでカーブ / 右クリック・Enter・最終駅再クリックで確定）"
                        )
                event.accept()
                return

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._panning:
            current = event.position().toPoint()
            delta = current - self._pan_start
            self._pan_start = current
            self.horizontalScrollBar().setValue(
                self.horizontalScrollBar().value() - delta.x()
            )
            self.verticalScrollBar().setValue(
                self.verticalScrollBar().value() - delta.y()
            )
            self.ensure_scene_bounds(preserve_center=True)
            event.accept()
            return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._panning and (
            event.button() == Qt.MouseButton.MiddleButton
            or event.button() == Qt.MouseButton.LeftButton
        ):
            self._panning = False
            if self._space_pressed or self.mode == EditorMode.PAN:
                self.setCursor(Qt.CursorShape.OpenHandCursor)
            else:
                self._restore_mode_cursor()
            event.accept()
            return

        super().mouseReleaseEvent(event)
        if self.mode == EditorMode.SELECT:
            self.setDragMode(QGraphicsView.DragMode.NoDrag)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self._space_pressed = True
            if not self._panning:
                self.setCursor(Qt.CursorShape.OpenHandCursor)
            event.accept()
            return

        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self.mode == EditorMode.CONNECT_LINE and self._connect_chain:
                self.finalize_connect_chain()
                event.accept()
                return

        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.delete_selected_items()
            event.accept()
            return

        if event.key() == Qt.Key.Key_Escape:
            if self._connect_chain:
                self._clear_connect_chain()
                self.status_message.emit("路線接続をキャンセルしました。")
            elif self.scene_obj.selectedItems():
                self.scene_obj.clearSelection()
                self.status_message.emit("選択を解除しました。")
            event.accept()
            return

        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self._space_pressed = False
            if not self._panning:
                self._restore_mode_cursor()
            event.accept()
            return

        super().keyReleaseEvent(event)

    def _restore_mode_cursor(self) -> None:
        if self.mode == EditorMode.PAN:
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        elif self.mode in (EditorMode.ADD_STATION, EditorMode.ADD_WAYPOINT):
            self.setCursor(Qt.CursorShape.CrossCursor)
        elif self.mode == EditorMode.CONNECT_LINE:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        elif self.mode == EditorMode.ADD_TEXT:
            self.setCursor(Qt.CursorShape.IBeamCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)
