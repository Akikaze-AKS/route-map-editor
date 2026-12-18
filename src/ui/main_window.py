"""Main application window for RouteMapEditor."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QDockWidget,
    QFileDialog,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QScrollArea,
    QToolBar,
)

from src.io.exporter import export_png, export_svg
from src.io.serializer import load_map, save_map
from src.models.map_data import Line, MapData
from src.ui.canvas_view import CanvasView, EditorMode
from src.ui.i18n import get_language, set_language, tr
from src.ui.property_panel import PropertyPanel


def _resource_path(relative: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent.parent))
    return base / relative


APP_ICON_PATH = _resource_path("assets/app_icon.png")


class MainWindow(QMainWindow):
    """Top-level window combining menu bar, toolbar, canvas, and property panel."""

    MAX_HISTORY = 100

    def __init__(self) -> None:
        super().__init__()
        self._settings = QSettings("RouteMapEditor", "RouteMapEditor")
        saved_lang = str(self._settings.value("ui/language", "ja"))
        set_language(saved_lang)

        self.resize(1200, 800)
        if APP_ICON_PATH.exists():
            self.setWindowIcon(QIcon(str(APP_ICON_PATH)))
        self._current_file: Path | None = None
        self._is_dirty: bool = False
        self._map_data: MapData = MapData.create_default()

        # Undo / Redo snapshot history
        self._history: list[dict] = []
        self._history_index: int = -1
        self._saved_history_index: int = 0
        self._restoring_history: bool = False
        self._history_timer = QTimer(self)
        self._history_timer.setSingleShot(True)
        self._history_timer.setInterval(200)
        self._history_timer.timeout.connect(self._commit_history_snapshot)

        self.canvas_view = CanvasView(self)
        self.setCentralWidget(self.canvas_view)

        self.property_panel = PropertyPanel(self)
        self.property_scroll = QScrollArea(self)
        self.property_scroll.setWidgetResizable(True)
        self.property_scroll.setWidget(self.property_panel)

        self.property_dock = QDockWidget("プロパティ", self)
        self.property_dock.setWidget(self.property_scroll)
        self.property_dock.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable
            | QDockWidget.DockWidgetFeature.DockWidgetFloatable
        )
        self.property_dock.setMinimumWidth(290)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.property_dock)

        self._create_toolbar()
        self._create_menus()
        self._connect_signals()
        self.retranslate_ui()

        self.load_map_data(self._map_data, file_path=None)
        self.select_mode_action.setChecked(True)
        self.canvas_view.set_mode(EditorMode.SELECT)
        self.canvas_view.set_grid_snap(True)

    def _create_toolbar(self) -> None:
        toolbar = QToolBar("メインツールバー", self)
        toolbar.setMovable(False)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)

        # Mode switch actions (exclusive)
        mode_group = QActionGroup(self)
        mode_group.setExclusive(True)

        self.select_mode_action = QAction("選択", self)
        self.select_mode_action.setCheckable(True)
        self.select_mode_action.setToolTip(
            "駅や路線をドラッグ移動 / 余白ドラッグで表示範囲移動 / Shift+ドラッグで範囲選択 / Deleteで削除"
        )
        self.select_mode_action.triggered.connect(
            lambda: self.canvas_view.set_mode(EditorMode.SELECT)
        )

        self.pan_mode_action = QAction("移動", self)
        self.pan_mode_action.setCheckable(True)
        self.pan_mode_action.setToolTip("キャンバスを左ドラッグして表示範囲を移動")
        self.pan_mode_action.triggered.connect(
            lambda: self.canvas_view.set_mode(EditorMode.PAN)
        )

        self.add_station_action = QAction("駅追加", self)
        self.add_station_action.setCheckable(True)
        self.add_station_action.setToolTip("キャンバスをクリックして駅を配置")
        self.add_station_action.triggered.connect(
            lambda: self.canvas_view.set_mode(EditorMode.ADD_STATION)
        )

        self.add_waypoint_action = QAction("経由点追加", self)
        self.add_waypoint_action.setCheckable(True)
        self.add_waypoint_action.setToolTip(
            "キャンバスをクリックして経由点（丸も文字も出力されない点）を配置"
        )
        self.add_waypoint_action.triggered.connect(
            lambda: self.canvas_view.set_mode(EditorMode.ADD_WAYPOINT)
        )

        self.connect_line_action = QAction("路線接続", self)
        self.connect_line_action.setCheckable(True)
        self.connect_line_action.setToolTip(
            "2駅以上（経由点含む）を順にクリック → 右クリック / Enter / 最終点再クリックで確定"
        )
        self.connect_line_action.triggered.connect(
            lambda: self.canvas_view.set_mode(EditorMode.CONNECT_LINE)
        )

        self.add_text_action = QAction("テキスト追加", self)
        self.add_text_action.setCheckable(True)
        self.add_text_action.setToolTip(
            "キャンバスをクリックして任意のテキスト（個別フォント設定可）を配置"
        )
        self.add_text_action.triggered.connect(
            lambda: self.canvas_view.set_mode(EditorMode.ADD_TEXT)
        )

        for action in (
            self.select_mode_action,
            self.pan_mode_action,
            self.add_station_action,
            self.add_waypoint_action,
            self.connect_line_action,
            self.add_text_action,
        ):
            mode_group.addAction(action)
            toolbar.addAction(action)

        self.add_image_action = QAction("画像追加", self)
        self.add_image_action.setToolTip(
            "任意の画像ファイル（PNG/JPG/SVG等）を選択してキャンバスに配置"
        )
        self.add_image_action.triggered.connect(self.add_image_dialog)
        toolbar.addAction(self.add_image_action)

        toolbar.addSeparator()

        # Grid snap toggle
        self.grid_snap_action = QAction("グリッドスナップ", self)
        self.grid_snap_action.setCheckable(True)
        self.grid_snap_action.setChecked(True)
        self.grid_snap_action.toggled.connect(self.canvas_view.set_grid_snap)
        toolbar.addAction(self.grid_snap_action)

        toolbar.addSeparator()

        # Undo / Redo actions
        self.undo_action = QAction("元に戻す", self)
        self.undo_action.setShortcut(QKeySequence.StandardKey.Undo)
        self.undo_action.setToolTip("直前の操作を元に戻す (Ctrl+Z)")
        self.undo_action.triggered.connect(self.undo)
        toolbar.addAction(self.undo_action)

        self.redo_action = QAction("やり直す", self)
        self.redo_action.setShortcuts(
            [QKeySequence.StandardKey.Redo, QKeySequence("Ctrl+Shift+Z")]
        )
        self.redo_action.setToolTip("元に戻した操作をやり直す (Ctrl+Y / Ctrl+Shift+Z)")
        self.redo_action.triggered.connect(self.redo)
        toolbar.addAction(self.redo_action)

        toolbar.addSeparator()

        # File actions
        self.new_action = QAction("新規", self)
        self.new_action.setShortcut(QKeySequence.StandardKey.New)
        self.new_action.setToolTip("新規路線図を作成 (Ctrl+N)")
        self.new_action.triggered.connect(self.new_map)
        toolbar.addAction(self.new_action)

        self.open_action = QAction("開く", self)
        self.open_action.setShortcut(QKeySequence.StandardKey.Open)
        self.open_action.setToolTip("JSONファイルを開く (Ctrl+O)")
        self.open_action.triggered.connect(self.open_map_dialog)
        toolbar.addAction(self.open_action)

        self.save_action = QAction("保存", self)
        self.save_action.setShortcut(QKeySequence.StandardKey.Save)
        self.save_action.setToolTip("上書き保存 / 未保存時は名前を付けて保存 (Ctrl+S)")
        self.save_action.triggered.connect(self.save_map_quick)
        toolbar.addAction(self.save_action)

        self.save_as_action = QAction("名前を付けて保存...", self)
        save_as_keys = QKeySequence.keyBindings(QKeySequence.StandardKey.SaveAs)
        if not save_as_keys:
            save_as_keys = [QKeySequence("Ctrl+Shift+S")]
        self.save_as_action.setShortcuts(save_as_keys)
        self.save_as_action.setToolTip(tr("tip_save_as"))
        self.save_as_action.triggered.connect(self.save_map_as_dialog)

        self.quit_action = QAction("終了", self)
        self.quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        self.quit_action.setMenuRole(QAction.MenuRole.QuitRole)
        self.quit_action.triggered.connect(self.close)

        toolbar.addSeparator()

        self.export_png_action = QAction("PNG書き出し", self)
        self.export_png_action.triggered.connect(self.export_png_dialog)
        toolbar.addAction(self.export_png_action)

        self.export_svg_action = QAction("SVG書き出し", self)
        self.export_svg_action.triggered.connect(self.export_svg_dialog)
        toolbar.addAction(self.export_svg_action)

        # Additional edit/view actions (accessible via menus & shortcuts)
        self.select_all_action = QAction("すべて選択", self)
        self.select_all_action.setShortcut(QKeySequence.StandardKey.SelectAll)
        self.select_all_action.triggered.connect(self.select_all)

        self.deselect_action = QAction("選択解除 / キャンセル", self)
        self.deselect_action.setShortcut(QKeySequence(Qt.Key.Key_Escape))
        self.deselect_action.triggered.connect(self.deselect_or_cancel)

        self.delete_action = QAction("選択を削除", self)
        self.delete_action.setShortcuts(
            [QKeySequence.StandardKey.Delete, QKeySequence(Qt.Key.Key_Backspace)]
        )
        self.delete_action.triggered.connect(self.delete_selected)

        self.zoom_in_action = QAction("拡大", self)
        self.zoom_in_action.setShortcuts(
            [QKeySequence.StandardKey.ZoomIn, QKeySequence("Ctrl+=")]
        )
        self.zoom_in_action.triggered.connect(self.canvas_view.zoom_in)

        self.zoom_out_action = QAction("縮小", self)
        self.zoom_out_action.setShortcut(QKeySequence.StandardKey.ZoomOut)
        self.zoom_out_action.triggered.connect(self.canvas_view.zoom_out)

        self.zoom_reset_action = QAction("ズームを100%に戻す", self)
        self.zoom_reset_action.setShortcut(QKeySequence("Ctrl+0"))
        self.zoom_reset_action.triggered.connect(self.canvas_view.reset_zoom)

    def _create_menus(self) -> None:
        menu_bar = self.menuBar()

        self.file_menu = menu_bar.addMenu(tr("menu_file"))
        self.file_menu.addAction(self.new_action)
        self.file_menu.addAction(self.open_action)
        self.file_menu.addAction(self.save_action)
        self.file_menu.addAction(self.save_as_action)
        self.file_menu.addSeparator()
        self.file_menu.addAction(self.export_png_action)
        self.file_menu.addAction(self.export_svg_action)
        self.file_menu.addSeparator()
        self.file_menu.addAction(self.quit_action)

        self.edit_menu = menu_bar.addMenu(tr("menu_edit"))
        self.edit_menu.addAction(self.undo_action)
        self.edit_menu.addAction(self.redo_action)
        self.edit_menu.addSeparator()
        self.edit_menu.addAction(self.select_all_action)
        self.edit_menu.addAction(self.deselect_action)
        self.edit_menu.addAction(self.delete_action)

        self.view_menu = menu_bar.addMenu(tr("menu_view"))
        self.view_menu.addAction(self.zoom_in_action)
        self.view_menu.addAction(self.zoom_out_action)
        self.view_menu.addAction(self.zoom_reset_action)
        self.view_menu.addSeparator()
        self.view_menu.addAction(self.grid_snap_action)

        self.lang_menu = menu_bar.addMenu(tr("menu_language"))
        lang_group = QActionGroup(self)
        lang_group.setExclusive(True)

        self.lang_ja_action = QAction("日本語", self)
        self.lang_ja_action.setCheckable(True)
        self.lang_ja_action.setChecked(get_language() == "ja")
        self.lang_ja_action.triggered.connect(lambda: self.switch_language("ja"))

        self.lang_en_action = QAction("English", self)
        self.lang_en_action.setCheckable(True)
        self.lang_en_action.setChecked(get_language() == "en")
        self.lang_en_action.triggered.connect(lambda: self.switch_language("en"))

        lang_group.addAction(self.lang_ja_action)
        lang_group.addAction(self.lang_en_action)
        self.lang_menu.addAction(self.lang_ja_action)
        self.lang_menu.addAction(self.lang_en_action)

    def switch_language(self, lang: str) -> None:
        """Switch UI language live between Japanese ('ja') and English ('en')."""
        set_language(lang)
        self._settings.setValue("ui/language", get_language())
        self.lang_ja_action.setChecked(get_language() == "ja")
        self.lang_en_action.setChecked(get_language() == "en")
        self.retranslate_ui()
        self.statusBar().showMessage(tr("st_lang_changed"))

    def retranslate_ui(self) -> None:
        """Re-apply all localized texts across menus, toolbar, dock, and panels."""
        self.property_dock.setWindowTitle(tr("dock_properties"))
        self.file_menu.setTitle(tr("menu_file"))
        self.edit_menu.setTitle(tr("menu_edit"))
        self.view_menu.setTitle(tr("menu_view"))
        self.lang_menu.setTitle(tr("menu_language"))

        self.select_mode_action.setText(tr("act_select"))
        self.select_mode_action.setToolTip(tr("tip_select"))
        self.pan_mode_action.setText(tr("act_pan"))
        self.pan_mode_action.setToolTip(tr("tip_pan"))
        self.add_station_action.setText(tr("act_add_station"))
        self.add_station_action.setToolTip(tr("tip_add_station"))
        self.add_waypoint_action.setText(tr("act_add_waypoint"))
        self.add_waypoint_action.setToolTip(tr("tip_add_waypoint"))
        self.connect_line_action.setText(tr("act_connect_line"))
        self.connect_line_action.setToolTip(tr("tip_connect_line"))
        self.add_text_action.setText(tr("act_add_text"))
        self.add_text_action.setToolTip(tr("tip_add_text"))
        self.add_image_action.setText(tr("act_add_image"))
        self.add_image_action.setToolTip(tr("tip_add_image"))

        self.grid_snap_action.setText(tr("act_grid_snap"))
        self.undo_action.setText(tr("act_undo"))
        self.undo_action.setToolTip(tr("tip_undo"))
        self.redo_action.setText(tr("act_redo"))
        self.redo_action.setToolTip(tr("tip_redo"))

        self.new_action.setText(tr("act_new"))
        self.new_action.setToolTip(tr("tip_new"))
        self.open_action.setText(tr("act_open"))
        self.open_action.setToolTip(tr("tip_open"))
        self.save_action.setText(tr("act_save"))
        self.save_action.setToolTip(tr("tip_save"))
        self.save_as_action.setText(tr("act_save_as"))
        self.save_as_action.setToolTip(tr("tip_save_as"))
        self.quit_action.setText(tr("act_quit"))
        self.export_png_action.setText(tr("act_export_png"))
        self.export_svg_action.setText(tr("act_export_svg"))

        self.select_all_action.setText(tr("act_select_all"))
        self.deselect_action.setText(tr("act_deselect"))
        self.delete_action.setText(tr("act_delete"))
        self.zoom_in_action.setText(tr("act_zoom_in"))
        self.zoom_out_action.setText(tr("act_zoom_out"))
        self.zoom_reset_action.setText(tr("act_zoom_reset"))

        self.property_panel.retranslate_ui()
        self.canvas_view.viewport().update()
        self._update_window_title()

    def _connect_signals(self) -> None:
        self.canvas_view.station_selected.connect(self.property_panel.set_station)
        self.canvas_view.station_moved.connect(
            self.property_panel.refresh_station_coords
        )
        self.canvas_view.text_selected.connect(self.property_panel.set_text_box)
        self.canvas_view.text_moved.connect(self.property_panel.refresh_text_coords)
        self.canvas_view.image_selected.connect(self.property_panel.set_image_box)
        self.canvas_view.image_moved.connect(self.property_panel.refresh_image_coords)
        self.canvas_view.map_changed.connect(
            self.property_panel.refresh_station_stop_lines
        )
        self.canvas_view.map_changed.connect(self._on_map_mutated)
        self.canvas_view.status_message.connect(self.statusBar().showMessage)

        self.property_panel.station_updated.connect(
            self.canvas_view.update_station_item
        )
        self.property_panel.station_pick_requested.connect(
            self.canvas_view.focus_station_by_id
        )
        self.property_panel.station_theme_updated.connect(
            self.canvas_view.refresh_all_stations
        )
        self.property_panel.global_font_updated.connect(
            self.canvas_view.refresh_all_items
        )
        self.property_panel.line_added.connect(self._on_line_added)
        self.property_panel.line_removed.connect(self._on_line_removed)
        self.property_panel.line_updated.connect(self._on_line_updated)
        self.property_panel.lines_reordered.connect(
            self.canvas_view.refresh_parallel_order
        )
        self.property_panel.active_line_changed.connect(
            self.canvas_view.set_active_line_id
        )
        self.property_panel.legend_updated.connect(self.canvas_view.refresh_legend)
        self.property_panel.text_updated.connect(self.canvas_view.update_text_item)
        self.property_panel.image_updated.connect(self.canvas_view.update_image_item)

    def _on_line_added(self, line: Line) -> None:
        self.canvas_view.set_active_line_id(line.id)
        self.property_panel.refresh_legend_controls()
        self.canvas_view.refresh_legend(emit_change=False)
        self._on_map_mutated()
        self.statusBar().showMessage(tr("st_line_added", name=line.name))

    def _on_line_removed(self, line_id: str) -> None:
        line = self._map_data.get_line(line_id)
        name = line.name if line is not None else line_id
        self.canvas_view.remove_line(line_id)
        next_id = self._map_data.lines[0].id if self._map_data.lines else None
        self.property_panel._refresh_line_list(select_line_id=next_id)
        self.property_panel.refresh_legend_controls()
        self.property_panel.refresh_station_stop_lines()
        self.statusBar().showMessage(tr("st_line_removed", name=name))

    def _on_line_updated(self, line_id: str) -> None:
        self.canvas_view.update_line_style(line_id)
        self.property_panel.refresh_legend_controls()

    def _on_map_mutated(self) -> None:
        if self._restoring_history:
            return
        self._mark_dirty()
        self._history_timer.start()
        self._update_undo_redo_actions()

    def _mark_dirty(self) -> None:
        if not self._is_dirty:
            self._is_dirty = True
            self._update_window_title()

    def _update_window_title(self) -> None:
        base = self._current_file.name if self._current_file is not None else tr("untitled")
        suffix = " *" if self._is_dirty else ""
        self.setWindowTitle(f"RouteMapEditor - {base}{suffix}")

    # --- Undo / Redo history ---

    def _reset_history(self) -> None:
        self._history_timer.stop()
        self._history = [copy.deepcopy(self._map_data.to_dict())]
        self._history_index = 0
        self._saved_history_index = 0
        self._update_undo_redo_actions()

    def _commit_history_snapshot(self) -> None:
        if self._restoring_history:
            return
        self._history_timer.stop()
        snap = copy.deepcopy(self._map_data.to_dict())
        if (
            0 <= self._history_index < len(self._history)
            and self._history[self._history_index] == snap
        ):
            self._update_undo_redo_actions()
            return
        # Drop any redo branch after current index
        self._history = self._history[: self._history_index + 1]
        if self._saved_history_index > self._history_index:
            self._saved_history_index = -1
        self._history.append(snap)
        if len(self._history) > self.MAX_HISTORY:
            overflow = len(self._history) - self.MAX_HISTORY
            self._history = self._history[overflow:]
            self._saved_history_index -= overflow
        self._history_index = len(self._history) - 1
        self._update_undo_redo_actions()

    def _update_undo_redo_actions(self) -> None:
        has_pending = self._history_timer.isActive()
        self.undo_action.setEnabled(self._history_index > 0 or has_pending)
        self.redo_action.setEnabled(self._history_index < len(self._history) - 1)

    def _restore_from_snapshot(self, snap: dict) -> None:
        selected_station = self.canvas_view.get_selected_station()
        selected_station_id = selected_station.id if selected_station is not None else None
        active_line_id = self.canvas_view.active_line_id

        self._restoring_history = True
        try:
            restored = MapData.from_dict(copy.deepcopy(snap))
            self._map_data = restored
            self.canvas_view.set_map_data(restored)
            self.property_panel.set_map_data(restored)
            if active_line_id and restored.get_line(active_line_id) is not None:
                self.canvas_view.set_active_line_id(active_line_id)
                self.property_panel._refresh_line_list(select_line_id=active_line_id)
            if selected_station_id and restored.get_station(selected_station_id) is not None:
                self.canvas_view.select_station_by_id(selected_station_id)
        finally:
            self._restoring_history = False

        self._is_dirty = self._history_index != self._saved_history_index
        self._update_window_title()
        self._update_undo_redo_actions()

    def undo(self) -> None:
        focused = QApplication.focusWidget()
        if isinstance(focused, QLineEdit) and focused.isUndoAvailable():
            focused.undo()
            return
        if isinstance(focused, QPlainTextEdit) and focused.document().isUndoAvailable():
            focused.undo()
            return
        self._commit_history_snapshot()
        if self._history_index <= 0:
            return
        self._history_index -= 1
        self._restore_from_snapshot(self._history[self._history_index])
        self.statusBar().showMessage(tr("st_undo"))

    def redo(self) -> None:
        focused = QApplication.focusWidget()
        if isinstance(focused, QLineEdit) and focused.isRedoAvailable():
            focused.redo()
            return
        if isinstance(focused, QPlainTextEdit) and focused.document().isRedoAvailable():
            focused.redo()
            return
        if self._history_index >= len(self._history) - 1:
            return
        self._history_index += 1
        self._restore_from_snapshot(self._history[self._history_index])
        self.statusBar().showMessage(tr("st_redo"))

    # --- Selection & editing shortcuts ---

    def select_all(self) -> None:
        focused = QApplication.focusWidget()
        if isinstance(focused, (QLineEdit, QPlainTextEdit, QAbstractSpinBox)):
            focused.selectAll()
            return
        self.canvas_view.select_all_items()
        self.statusBar().showMessage(tr("st_selected_all"))

    def deselect_or_cancel(self) -> None:
        if self.canvas_view.has_connect_chain():
            self.canvas_view.cancel_connect_chain()
            self.statusBar().showMessage(tr("st_connect_cancelled"))
            return
        if self.canvas_view.scene_obj.selectedItems():
            self.canvas_view.clear_selection()
            self.statusBar().showMessage(tr("st_deselected"))
            return
        if self.canvas_view.mode != EditorMode.SELECT:
            self.select_mode_action.trigger()
            self.statusBar().showMessage(tr("st_back_to_select"))

    def delete_selected(self) -> None:
        focused = QApplication.focusWidget()
        if isinstance(focused, (QLineEdit, QPlainTextEdit, QAbstractSpinBox)):
            return
        self.canvas_view.delete_selected_items()

    def load_map_data(self, map_data: MapData, file_path: Path | None = None) -> None:
        """Load a MapData instance into both the canvas and property panel."""
        self._restoring_history = True
        try:
            self._map_data = map_data
            self._current_file = file_path
            self._is_dirty = False
            self.canvas_view.set_map_data(map_data)
            self.property_panel.set_map_data(map_data)
        finally:
            self._restoring_history = False
        self._reset_history()
        self._update_window_title()

    def _show_error_dialog(self, title: str, body: str) -> None:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Critical)
        box.setWindowTitle(title)
        box.setText(body)
        box.addButton(tr("btn_ok"), QMessageBox.ButtonRole.AcceptRole)
        box.exec()

    def _build_unsaved_dialog(self, action_key: str) -> tuple[QMessageBox, object, object, object]:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(tr("dlg_unsaved_title"))
        box.setText(tr("dlg_unsaved_body", action=tr(action_key)))
        save_btn = box.addButton(tr("btn_save"), QMessageBox.ButtonRole.AcceptRole)
        discard_btn = box.addButton(tr("btn_discard"), QMessageBox.ButtonRole.DestructiveRole)
        cancel_btn = box.addButton(tr("btn_cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(save_btn)
        return box, save_btn, discard_btn, cancel_btn

    def _confirm_discard_or_save(self, action_key: str = "action_exit") -> bool:
        """Prompt user if there are unsaved JSON changes with fully localized buttons."""
        if not self._is_dirty:
            return True
        box, save_btn, discard_btn, _cancel_btn = self._build_unsaved_dialog(action_key)
        box.exec()
        clicked = box.clickedButton()
        if clicked is save_btn:
            return self.save_map_dialog()
        if clicked is discard_btn:
            return True
        return False

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._confirm_discard_or_save("action_exit"):
            event.accept()
        else:
            event.ignore()

    # --- File operations ---

    def new_map(self) -> None:
        if not self._confirm_discard_or_save("action_new"):
            return
        self.load_map_data(MapData.create_default(), file_path=None)
        self.statusBar().showMessage(tr("st_new_map"))

    def open_map_dialog(self) -> None:
        if not self._confirm_discard_or_save("action_open"):
            return
        file_name, _ = QFileDialog.getOpenFileName(
            self,
            tr("dlg_open_title"),
            str(self._current_file.parent) if self._current_file else "",
            "RouteMap JSON (*.json);;All Files (*)",
        )
        if not file_name:
            return
        try:
            path = Path(file_name)
            map_data = load_map(path)
            self.load_map_data(map_data, file_path=path)
            self.statusBar().showMessage(tr("st_loaded", name=path.name))
        except Exception as exc:
            self._show_error_dialog(
                tr("dlg_err_open_title"), tr("dlg_err_open_body", err=exc)
            )

    def save_map_quick(self) -> bool:
        """Overwrite the current JSON file if known, otherwise open Save As dialog."""
        if self._current_file is not None:
            return self._save_to_path(self._current_file)
        return self.save_map_as_dialog()

    def save_map_dialog(self) -> bool:
        """Save the current map (overwrites if a file is already open)."""
        return self.save_map_quick()

    def save_map_as_dialog(self) -> bool:
        default_path = str(self._current_file) if self._current_file else "route_map.json"
        file_name, _ = QFileDialog.getSaveFileName(
            self,
            tr("dlg_save_as_title"),
            default_path,
            "RouteMap JSON (*.json);;All Files (*)",
        )
        if not file_name:
            return False
        path = Path(file_name)
        if path.suffix.lower() != ".json":
            path = path.with_suffix(".json")
        return self._save_to_path(path)

    def _save_to_path(self, path: Path) -> bool:
        try:
            self._commit_history_snapshot()
            save_map(self._map_data, path)
            self._current_file = path
            self._saved_history_index = self._history_index
            self._is_dirty = False
            self._update_window_title()
            self.statusBar().showMessage(tr("st_saved", name=path.name))
            return True
        except Exception as exc:
            self._show_error_dialog(
                tr("dlg_err_save_title"), tr("dlg_err_save_body", err=exc)
            )
            return False

    def add_image_dialog(self) -> None:
        start_dir = str(self._current_file.parent) if self._current_file else ""
        file_name, _ = QFileDialog.getOpenFileName(
            self,
            tr("dlg_add_image_title"),
            start_dir,
            "Image Files (*.png *.jpg *.jpeg *.bmp *.webp *.svg);;All Files (*)",
        )
        if not file_name:
            return
        self.select_mode_action.trigger()
        self.canvas_view.add_image_at(file_name)

    def export_png_dialog(self) -> None:
        file_name, _ = QFileDialog.getSaveFileName(
            self,
            tr("dlg_export_png_title"),
            "route_map.png",
            "PNG Image (*.png)",
        )
        if not file_name:
            return
        try:
            path = Path(file_name)
            if path.suffix.lower() != ".png":
                path = path.with_suffix(".png")
            export_png(self.canvas_view.scene_obj, path)
            self.statusBar().showMessage(tr("st_exported_png", name=path.name))
        except Exception as exc:
            self._show_error_dialog(
                tr("dlg_err_export_title"), tr("dlg_err_png_body", err=exc)
            )

    def export_svg_dialog(self) -> None:
        file_name, _ = QFileDialog.getSaveFileName(
            self,
            tr("dlg_export_svg_title"),
            "route_map.svg",
            "SVG Image (*.svg)",
        )
        if not file_name:
            return
        try:
            path = Path(file_name)
            if path.suffix.lower() != ".svg":
                path = path.with_suffix(".svg")
            export_svg(self.canvas_view.scene_obj, path)
            self.statusBar().showMessage(tr("st_exported_svg", name=path.name))
        except Exception as exc:
            self._show_error_dialog(
                tr("dlg_err_export_title"), tr("dlg_err_svg_body", err=exc)
            )
