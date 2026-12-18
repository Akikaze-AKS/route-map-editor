"""PNG and SVG exporters for QGraphicsScene route maps."""

from __future__ import annotations

import math
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgGenerator
from PySide6.QtWidgets import QGraphicsScene


def _compute_export_rect(scene: QGraphicsScene, margin: float) -> QRectF:
    """Compute the scene bounding rectangle with padding, or a fallback rect."""
    bounds = scene.itemsBoundingRect()
    if bounds.isNull() or bounds.isEmpty():
        return QRectF(0.0, 0.0, 800.0, 600.0)
    return bounds.adjusted(-margin, -margin, margin, margin)


def _hide_waypoint_items(scene: QGraphicsScene) -> list:
    """Temporarily hide waypoint guide nodes during export and return hidden items."""
    hidden = []
    for item in scene.items():
        station = getattr(item, "station", None)
        if station is not None and getattr(station, "style", None) == "waypoint":
            if item.isVisible():
                item.setVisible(False)
                hidden.append(item)
    return hidden


def export_png(
    scene: QGraphicsScene,
    path: str | Path,
    margin: float = 40.0,
    scale: float = 2.0,
) -> None:
    """Export the scene contents to a PNG image file."""
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)

    selected_items = scene.selectedItems()
    scene.clearSelection()
    hidden_waypoints = _hide_waypoint_items(scene)
    try:
        source_rect = _compute_export_rect(scene, margin)
        width = max(1, int(math.ceil(source_rect.width() * scale)))
        height = max(1, int(math.ceil(source_rect.height() * scale)))

        image = QImage(width, height, QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.white)

        painter = QPainter(image)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
            scene.render(
                painter,
                target=QRectF(0.0, 0.0, float(width), float(height)),
                source=source_rect,
            )
        finally:
            painter.end()

        if not image.save(str(file_path), "PNG"):
            raise OSError(f"Failed to save PNG file: {file_path}")
    finally:
        for item in hidden_waypoints:
            item.setVisible(True)
        for item in selected_items:
            item.setSelected(True)


def export_svg(
    scene: QGraphicsScene,
    path: str | Path,
    margin: float = 40.0,
) -> None:
    """Export the scene contents to an SVG vector file."""
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)

    selected_items = scene.selectedItems()
    scene.clearSelection()
    hidden_waypoints = _hide_waypoint_items(scene)
    try:
        source_rect = _compute_export_rect(scene, margin)
        width = max(1, int(math.ceil(source_rect.width())))
        height = max(1, int(math.ceil(source_rect.height())))

        generator = QSvgGenerator()
        generator.setFileName(str(file_path))
        generator.setSize(QSize(width, height))
        generator.setViewBox(QRectF(0.0, 0.0, float(width), float(height)))
        generator.setTitle("RouteMapEditor")
        generator.setDescription("Exported from RouteMapEditor")

        painter = QPainter(generator)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
            painter.fillRect(
                QRectF(0.0, 0.0, float(width), float(height)),
                Qt.GlobalColor.white,
            )
            scene.render(
                painter,
                target=QRectF(0.0, 0.0, float(width), float(height)),
                source=source_rect,
            )
        finally:
            painter.end()
    finally:
        for item in hidden_waypoints:
            item.setVisible(True)
        for item in selected_items:
            item.setSelected(True)
