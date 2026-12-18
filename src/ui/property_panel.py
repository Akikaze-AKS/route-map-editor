"""Right-side property panel with collapsible sections for stations, fonts, themes, and lines."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFontComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from src.models.map_data import (
    THEMED_STATION_STYLES,
    VALID_LABEL_POSITIONS,
    ExtraLineLabel,
    ImageBox,
    Line,
    MapData,
    Station,
    TextBox,
)
from src.ui.i18n import tr

DEFAULT_LINE_COLORS: tuple[str, ...] = (
    "#0072BC",
    "#E60012",
    "#009944",
    "#F39800",
    "#8F76D6",
    "#00A0E9",
    "#D7003A",
    "#7E57C2",
)

STATION_STYLE_LABELS: tuple[tuple[str, str], ...] = (
    ("circle", "通常（丸）"),
    ("stadium", "トラック型（駅名入り）"),
    ("waypoint", "経由点（非表示）"),
)

THEME_TARGET_LABELS: tuple[tuple[str, str], ...] = (
    ("circle", "通常（丸）"),
    ("stadium", "トラック型（駅名入り）"),
    ("all", "両方一括"),
)

CAP_STYLE_LABELS: tuple[tuple[str, str], ...] = (
    ("square", "四角"),
    ("round", "丸"),
)

LINE_STYLE_LABELS: tuple[tuple[str, str], ...] = (
    ("solid", "実線（標準）"),
    ("diagonal_stripe", "斜め縞模様"),
    ("stripe", "交互縞模様（JR風）"),
    ("double", "二重線（中抜き）"),
    ("dashed", "破線"),
)

STATION_LABEL_POS_LABELS: tuple[tuple[str, str], ...] = (
    ("auto", "自動（路線設定に従う）"),
    ("top", "上 (top)"),
    ("bottom", "下 (bottom)"),
    ("left", "左 (left)"),
    ("right", "右 (right)"),
    ("top_left", "左上 (top_left)"),
    ("top_right", "右上 (top_right)"),
    ("bottom_left", "左下 (bottom_left)"),
    ("bottom_right", "右下 (bottom_right)"),
)

LINE_LABEL_POS_LABELS: tuple[tuple[str, str], ...] = (
    ("auto", "自動（路線方向で統一）"),
    ("top", "上 (top)"),
    ("bottom", "下 (bottom)"),
    ("left", "左 (left)"),
    ("right", "右 (right)"),
    ("top_left", "左上 (top_left)"),
    ("top_right", "右上 (top_right)"),
    ("bottom_left", "左下 (bottom_left)"),
    ("bottom_right", "右下 (bottom_right)"),
)

SUB_LABEL_POS_LABELS: tuple[tuple[str, str], ...] = (
    ("left", "左 (left)"),
    ("right", "右 (right)"),
    ("bottom", "下 (bottom)"),
    ("top", "上 (top)"),
)

STADIUM_SUB_PLACEMENT_LABELS: tuple[tuple[str, str], ...] = (
    ("outside", "枠外 (outside)"),
    ("inside", "枠内 (inside)"),
)

LEGEND_SHAPE_LABELS: tuple[tuple[str, str], ...] = (
    ("line", "路線バー（線種反映）"),
    ("rect", "四角"),
    ("rounded", "角丸四角"),
    ("circle", "丸"),
)

IMAGE_LAYER_LABELS: tuple[tuple[str, str], ...] = (
    ("front", "前面（路線・駅の上）"),
    ("back", "背景（路線の下）"),
)


def _color_swatch_icon(hex_color: str) -> QIcon:
    pixmap = QPixmap(16, 16)
    color = QColor(hex_color)
    pixmap.fill(color if color.isValid() else QColor("#0072BC"))
    return QIcon(pixmap)


class CollapsibleSection(QWidget):
    """A collapsible accordion-style section with a clickable toggle header."""

    def __init__(self, title: str, expanded: bool = True, parent=None) -> None:
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.toggle_btn = QToolButton(self)
        self.toggle_btn.setText(title)
        self.toggle_btn.setCheckable(True)
        self.toggle_btn.setChecked(expanded)
        self.toggle_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.toggle_btn.setArrowType(
            Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow
        )
        self.toggle_btn.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.toggle_btn.setStyleSheet(
            "QToolButton {"
            "  font-weight: bold;"
            "  text-align: left;"
            "  padding: 6px 8px;"
            "  background-color: #F3F4F6;"
            "  border: 1px solid #D1D5DB;"
            "  border-radius: 4px;"
            "}"
            "QToolButton:hover { background-color: #E5E7EB; }"
        )
        self.toggle_btn.toggled.connect(self._on_toggled)
        outer.addWidget(self.toggle_btn)

        self.content_frame = QFrame(self)
        self.content_frame.setObjectName("collapsibleContent")
        self.content_frame.setFrameShape(QFrame.Shape.NoFrame)
        self.content_frame.setStyleSheet(
            "#collapsibleContent { border: 1px solid #E5E7EB; border-top: none; border-radius: 0 0 4px 4px; }"
        )
        self.content_frame.setVisible(expanded)
        outer.addWidget(self.content_frame)

    def set_content_layout(self, layout: QLayout) -> None:
        layout.setContentsMargins(8, 8, 8, 8)
        self.content_frame.setLayout(layout)

    def set_expanded(self, expanded: bool) -> None:
        self.toggle_btn.setChecked(expanded)

    def is_expanded(self) -> bool:
        return self.toggle_btn.isChecked()

    def set_content_enabled(self, enabled: bool) -> None:
        self.content_frame.setEnabled(enabled)

    def _on_toggled(self, checked: bool) -> None:
        self.toggle_btn.setArrowType(
            Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow
        )
        self.content_frame.setVisible(checked)


class PropertyPanel(QWidget):
    """Inspector panel with collapsible sections for stations, fonts, themes, and lines."""

    station_updated = Signal(str)  # station_id
    station_pick_requested = Signal(str)  # station_id
    station_theme_updated = Signal()
    global_font_updated = Signal()
    line_added = Signal(object)  # Line
    line_removed = Signal(str)  # line_id
    line_updated = Signal(str)  # line_id
    lines_reordered = Signal()
    active_line_changed = Signal(str)  # line_id
    legend_updated = Signal()
    text_updated = Signal(str)  # text_id
    image_updated = Signal(str)  # image_id

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._map_data: MapData | None = None
        self._current_station: Station | None = None
        self._current_line: Line | None = None
        self._current_text: TextBox | None = None
        self._current_image: ImageBox | None = None
        self._pick_buttons: list[QPushButton] = []
        self._form_rows: list[tuple[QFormLayout, object, str]] = []
        self._stadium_preset_buttons: list[tuple[QPushButton, str]] = []

        self._build_ui()
        self.retranslate_ui()
        self.set_station(None)
        self.set_text_box(None)
        self.set_image_box(None)

    def _build_ui(self) -> None:
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(8, 8, 8, 8)
        root_layout.setSpacing(8)

        # --- Station properties ---
        self.station_section = CollapsibleSection("駅プロパティ", expanded=True)
        station_form = QFormLayout()

        self.station_name_edit = QLineEdit()
        self.station_name_edit.textEdited.connect(self._on_station_name_edited)

        self.station_sub_name_edit = QLineEdit()
        self.station_sub_name_edit.setPlaceholderText("例: Shinjuku")
        self.station_sub_name_edit.textEdited.connect(self._on_station_sub_name_edited)

        self.station_sub_pos_combo = QComboBox()
        for value, label in SUB_LABEL_POS_LABELS:
            self.station_sub_pos_combo.addItem(label, value)
        self.station_sub_pos_combo.currentIndexChanged.connect(
            self._on_station_sub_pos_changed
        )

        self.station_sub_offset_x_spin = QSpinBox()
        self.station_sub_offset_x_spin.setRange(-1000, 1000)
        self.station_sub_offset_x_spin.setSingleStep(1)
        self.station_sub_offset_x_spin.setSuffix(" px")
        self.station_sub_offset_x_spin.setToolTip(
            "この駅の副表記の左右オフセット（-で左 / +で右）"
        )
        self.station_sub_offset_x_spin.valueChanged.connect(
            self._on_station_sub_offset_changed
        )

        self.station_sub_offset_y_spin = QSpinBox()
        self.station_sub_offset_y_spin.setRange(-1000, 1000)
        self.station_sub_offset_y_spin.setSingleStep(1)
        self.station_sub_offset_y_spin.setSuffix(" px")
        self.station_sub_offset_y_spin.setToolTip(
            "この駅の副表記の上下オフセット（-で上 / +で下）"
        )
        self.station_sub_offset_y_spin.valueChanged.connect(
            self._on_station_sub_offset_changed
        )

        self.station_x_spin = QDoubleSpinBox()
        self.station_x_spin.setRange(-100000.0, 100000.0)
        self.station_x_spin.setDecimals(1)
        self.station_x_spin.setSingleStep(20.0)
        self.station_x_spin.valueChanged.connect(self._on_station_coord_changed)

        self.station_y_spin = QDoubleSpinBox()
        self.station_y_spin.setRange(-100000.0, 100000.0)
        self.station_y_spin.setDecimals(1)
        self.station_y_spin.setSingleStep(20.0)
        self.station_y_spin.valueChanged.connect(self._on_station_coord_changed)

        self.station_style_combo = QComboBox()
        for value, label in STATION_STYLE_LABELS:
            self.station_style_combo.addItem(label, value)
        self.station_style_combo.currentIndexChanged.connect(
            self._on_station_style_changed
        )

        self.label_pos_combo = QComboBox()
        for value, label in STATION_LABEL_POS_LABELS:
            self.label_pos_combo.addItem(label, value)
        self.label_pos_combo.currentIndexChanged.connect(
            self._on_station_label_pos_changed
        )

        self.station_label_dist_spin = QSpinBox()
        self.station_label_dist_spin.setRange(-500, 1000)
        self.station_label_dist_spin.setSuffix(" px")
        self.station_label_dist_spin.setValue(0)
        self.station_label_dist_spin.setToolTip("基準距離からの個別オフセット（+で離す / -で近づける）")
        self.station_label_dist_spin.valueChanged.connect(
            self._on_station_label_dist_changed
        )

        self.station_label_angle_spin = QSpinBox()
        self.station_label_angle_spin.setRange(-180, 180)
        self.station_label_angle_spin.setSingleStep(15)
        self.station_label_angle_spin.setSuffix("°")
        self.station_label_angle_spin.setValue(0)
        self.station_label_angle_spin.setToolTip("丸形駅の駅名角度（斜め表記: 例 -45°, 45°）")
        self.station_label_angle_spin.valueChanged.connect(
            self._on_station_label_angle_changed
        )

        self.label_angle_presets_widget = QWidget()
        label_angle_presets = QHBoxLayout(self.label_angle_presets_widget)
        label_angle_presets.setContentsMargins(0, 0, 0, 0)
        label_angle_presets.setSpacing(4)
        for lbl, deg in (("0°", 0), ("-45°", -45), ("45°", 45), ("90°", 90)):
            btn = QPushButton(lbl)
            btn.setMinimumWidth(38)
            btn.clicked.connect(
                lambda _checked=False, angle=deg: self.station_label_angle_spin.setValue(angle)
            )
            label_angle_presets.addWidget(btn)

        station_form.addRow("駅名:", self.station_name_edit)
        station_form.addRow("副表記 (英語等):", self.station_sub_name_edit)
        station_form.addRow("副表記の位置:", self.station_sub_pos_combo)
        station_form.addRow("副表記ズレ X (左右):", self.station_sub_offset_x_spin)
        station_form.addRow("副表記ズレ Y (上下):", self.station_sub_offset_y_spin)
        station_form.addRow("X座標:", self.station_x_spin)
        station_form.addRow("Y座標:", self.station_y_spin)
        station_form.addRow("表記スタイル:", self.station_style_combo)
        station_form.addRow("ラベル位置:", self.label_pos_combo)
        station_form.addRow("ラベル離れ具合:", self.station_label_dist_spin)
        station_form.addRow("ラベル角度 (斜め):", self.station_label_angle_spin)
        station_form.addRow("角度プリセット:", self.label_angle_presets_widget)
        self._form_rows.extend(
            [
                (station_form, self.station_name_edit, "lbl_station_name"),
                (station_form, self.station_sub_name_edit, "lbl_sub_name"),
                (station_form, self.station_sub_pos_combo, "lbl_sub_pos"),
                (station_form, self.station_sub_offset_x_spin, "lbl_sub_offset_x"),
                (station_form, self.station_sub_offset_y_spin, "lbl_sub_offset_y"),
                (station_form, self.station_x_spin, "lbl_x"),
                (station_form, self.station_y_spin, "lbl_y"),
                (station_form, self.station_style_combo, "lbl_station_style"),
                (station_form, self.label_pos_combo, "lbl_label_pos"),
                (station_form, self.station_label_dist_spin, "lbl_label_dist"),
                (station_form, self.station_label_angle_spin, "lbl_label_angle"),
                (station_form, self.label_angle_presets_widget, "lbl_angle_presets"),
            ]
        )

        # Stadium-specific shape controls (width, height, orientation, text rotation)
        self.stadium_options_widget = QWidget()
        stadium_form = QFormLayout(self.stadium_options_widget)
        stadium_form.setContentsMargins(0, 6, 0, 0)

        self.stadium_width_spin = QSpinBox()
        self.stadium_width_spin.setRange(0, 500)
        self.stadium_width_spin.setSpecialValueText("自動")
        self.stadium_width_spin.setSuffix(" px")
        self.stadium_width_spin.setSingleStep(10)
        self.stadium_width_spin.valueChanged.connect(self._on_stadium_size_changed)

        self.stadium_height_spin = QSpinBox()
        self.stadium_height_spin.setRange(0, 500)
        self.stadium_height_spin.setSpecialValueText("自動")
        self.stadium_height_spin.setSuffix(" px")
        self.stadium_height_spin.setSingleStep(5)
        self.stadium_height_spin.valueChanged.connect(self._on_stadium_size_changed)

        self.stadium_angle_spin = QSpinBox()
        self.stadium_angle_spin.setRange(-180, 180)
        self.stadium_angle_spin.setSingleStep(15)
        self.stadium_angle_spin.setSuffix("°")
        self.stadium_angle_spin.valueChanged.connect(self._on_stadium_angle_changed)

        angle_presets = QHBoxLayout()
        angle_presets.setSpacing(4)
        for key, label, deg in (
            ("preset_h0", "横 0°", 0),
            ("preset_d45", "斜 45°", 45),
            ("preset_v90", "縦 90°", 90),
            ("preset_dm45", "斜 -45°", -45),
        ):
            btn = QPushButton(label)
            btn.setMinimumWidth(42)
            btn.clicked.connect(
                lambda _checked=False, angle=deg: self.stadium_angle_spin.setValue(angle)
            )
            angle_presets.addWidget(btn)
            self._stadium_preset_buttons.append((btn, key))

        self.stadium_text_rotate_check = QCheckBox("文字も一緒に回転")
        self.stadium_text_rotate_check.toggled.connect(
            self._on_stadium_text_rotate_toggled
        )

        self.stadium_sub_placement_combo = QComboBox()
        for value, label in STADIUM_SUB_PLACEMENT_LABELS:
            self.stadium_sub_placement_combo.addItem(label, value)
        self.stadium_sub_placement_combo.currentIndexChanged.connect(
            self._on_stadium_sub_placement_changed
        )

        self.stadium_offset_x_spin = QSpinBox()
        self.stadium_offset_x_spin.setRange(-1000, 1000)
        self.stadium_offset_x_spin.setSingleStep(5)
        self.stadium_offset_x_spin.setSuffix(" px")
        self.stadium_offset_x_spin.setToolTip("トラック型駅の左右位置調整（-で左 / +で右）")
        self.stadium_offset_x_spin.valueChanged.connect(self._on_stadium_offset_changed)

        self.stadium_offset_y_spin = QSpinBox()
        self.stadium_offset_y_spin.setRange(-1000, 1000)
        self.stadium_offset_y_spin.setSingleStep(5)
        self.stadium_offset_y_spin.setSuffix(" px")
        self.stadium_offset_y_spin.setToolTip("トラック型駅の上下位置調整（-で上 / +で下）")
        self.stadium_offset_y_spin.valueChanged.connect(self._on_stadium_offset_changed)

        self.stadium_offset_reset_btn = QPushButton("位置を中央に戻す")
        self.stadium_offset_reset_btn.clicked.connect(self._on_stadium_offset_reset)

        stadium_form.addRow("トラック幅:", self.stadium_width_spin)
        stadium_form.addRow("トラック高さ:", self.stadium_height_spin)
        stadium_form.addRow("位置調整 X (左右):", self.stadium_offset_x_spin)
        stadium_form.addRow("位置調整 Y (上下):", self.stadium_offset_y_spin)
        stadium_form.addRow("", self.stadium_offset_reset_btn)
        stadium_form.addRow("向き (角度):", self.stadium_angle_spin)
        stadium_form.addRow("向きプリセット:", angle_presets)
        stadium_form.addRow("副表記の配置:", self.stadium_sub_placement_combo)
        stadium_form.addRow("", self.stadium_text_rotate_check)
        self._form_rows.extend(
            [
                (stadium_form, self.stadium_width_spin, "lbl_stadium_w"),
                (stadium_form, self.stadium_height_spin, "lbl_stadium_h"),
                (stadium_form, self.stadium_offset_x_spin, "lbl_stadium_ox"),
                (stadium_form, self.stadium_offset_y_spin, "lbl_stadium_oy"),
                (stadium_form, self.stadium_angle_spin, "lbl_stadium_angle"),
                (stadium_form, angle_presets, "lbl_stadium_presets"),
                (stadium_form, self.stadium_sub_placement_combo, "lbl_stadium_sub_place"),
            ]
        )

        station_form.addRow(self.stadium_options_widget)
        self.stadium_options_widget.setVisible(False)

        # Circle-specific per-line stop/pass (show/hide circle marker) controls
        self.stop_lines_widget = QWidget()
        self.stop_lines_layout = QVBoxLayout(self.stop_lines_widget)
        self.stop_lines_layout.setContentsMargins(0, 4, 0, 0)
        self.stop_lines_layout.setSpacing(4)
        self._stop_line_checkboxes: dict[str, QCheckBox] = {}
        station_form.addRow("停車路線 (丸表示):", self.stop_lines_widget)
        self._form_rows.append((station_form, self.stop_lines_widget, "lbl_stop_lines"))
        self.stop_lines_widget.setVisible(False)

        self.station_section.set_content_layout(station_form)
        root_layout.addWidget(self.station_section)

        # --- Global font settings ---
        self.font_section = CollapsibleSection("全体フォント設定（一括）", expanded=False)
        font_form = QFormLayout()

        self.global_font_combo = QFontComboBox()
        self.global_font_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.global_font_combo.setMinimumContentsLength(10)
        self.global_font_combo.currentFontChanged.connect(self._on_global_font_changed)

        self.circle_font_size_spin = QSpinBox()
        self.circle_font_size_spin.setRange(6, 48)
        self.circle_font_size_spin.setSuffix(" pt")
        self.circle_font_size_spin.setValue(20)
        self.circle_font_size_spin.valueChanged.connect(
            self._on_circle_font_size_changed
        )

        self.stadium_font_size_spin = QSpinBox()
        self.stadium_font_size_spin.setRange(6, 48)
        self.stadium_font_size_spin.setSuffix(" pt")
        self.stadium_font_size_spin.setValue(24)
        self.stadium_font_size_spin.valueChanged.connect(
            self._on_stadium_font_size_changed
        )

        self.vertical_spacing_spin = QSpinBox()
        self.vertical_spacing_spin.setRange(-20, 40)
        self.vertical_spacing_spin.setSuffix(" px")
        self.vertical_spacing_spin.setValue(0)
        self.vertical_spacing_spin.setToolTip(
            "トラック型駅を縦書きにした際の文字間隔調整（+で広げる / -で狭める）"
        )
        self.vertical_spacing_spin.valueChanged.connect(
            self._on_vertical_spacing_changed
        )

        self.line_font_size_spin = QSpinBox()
        self.line_font_size_spin.setRange(6, 48)
        self.line_font_size_spin.setSuffix(" pt")
        self.line_font_size_spin.setValue(20)
        self.line_font_size_spin.valueChanged.connect(self._on_line_font_size_changed)

        self.show_sub_name_check = QCheckBox("副表記を一括表示")
        self.show_sub_name_check.setChecked(True)
        self.show_sub_name_check.toggled.connect(self._on_show_sub_name_toggled)

        self.use_custom_sub_font_check = QCheckBox("別フォントを使用")
        self.use_custom_sub_font_check.setChecked(False)
        self.use_custom_sub_font_check.toggled.connect(
            self._on_use_custom_sub_font_toggled
        )

        self.sub_font_combo = QFontComboBox()
        self.sub_font_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.sub_font_combo.setMinimumContentsLength(10)
        self.sub_font_combo.setEnabled(False)
        self.sub_font_combo.currentFontChanged.connect(self._on_sub_font_changed)

        self.sub_font_size_spin = QSpinBox()
        self.sub_font_size_spin.setRange(5, 48)
        self.sub_font_size_spin.setSpecialValueText("自動")
        self.sub_font_size_spin.setSuffix(" pt")
        self.sub_font_size_spin.setValue(5)
        self.sub_font_size_spin.setToolTip(
            "副表記の文字サイズを一括指定（「自動」で主表記サイズに応じた比率）"
        )
        self.sub_font_size_spin.valueChanged.connect(self._on_sub_font_size_changed)

        self.global_sub_offset_x_spin = QSpinBox()
        self.global_sub_offset_x_spin.setRange(-1000, 1000)
        self.global_sub_offset_x_spin.setSingleStep(1)
        self.global_sub_offset_x_spin.setSuffix(" px")
        self.global_sub_offset_x_spin.setToolTip(
            "すべての副表記の本表記からの左右離れ具合を一括調整（-で左 / +で右）"
        )
        self.global_sub_offset_x_spin.valueChanged.connect(
            self._on_global_sub_offset_changed
        )

        self.global_sub_offset_y_spin = QSpinBox()
        self.global_sub_offset_y_spin.setRange(-1000, 1000)
        self.global_sub_offset_y_spin.setSingleStep(1)
        self.global_sub_offset_y_spin.setSuffix(" px")
        self.global_sub_offset_y_spin.setToolTip(
            "すべての副表記の本表記からの上下離れ具合を一括調整（-で上 / +で下）"
        )
        self.global_sub_offset_y_spin.valueChanged.connect(
            self._on_global_sub_offset_changed
        )

        font_form.addRow("全体フォント:", self.global_font_combo)
        font_form.addRow("丸形駅サイズ:", self.circle_font_size_spin)
        font_form.addRow("トラック型サイズ:", self.stadium_font_size_spin)
        font_form.addRow("縦書き文字間隔:", self.vertical_spacing_spin)
        font_form.addRow("路線名サイズ:", self.line_font_size_spin)
        font_form.addRow("二言語表記:", self.show_sub_name_check)
        font_form.addRow("副表記サイズ:", self.sub_font_size_spin)
        font_form.addRow("副表記ズレ X (一括):", self.global_sub_offset_x_spin)
        font_form.addRow("副表記ズレ Y (一括):", self.global_sub_offset_y_spin)
        font_form.addRow("副表記フォント:", self.use_custom_sub_font_check)
        font_form.addRow("", self.sub_font_combo)
        self._form_rows.extend(
            [
                (font_form, self.global_font_combo, "lbl_global_font"),
                (font_form, self.circle_font_size_spin, "lbl_circle_font_size"),
                (font_form, self.stadium_font_size_spin, "lbl_stadium_font_size"),
                (font_form, self.vertical_spacing_spin, "lbl_vertical_spacing"),
                (font_form, self.line_font_size_spin, "lbl_line_font_size"),
                (font_form, self.show_sub_name_check, "lbl_bilingual"),
                (font_form, self.sub_font_size_spin, "lbl_sub_font_size"),
                (font_form, self.global_sub_offset_x_spin, "lbl_global_sub_ox"),
                (font_form, self.global_sub_offset_y_spin, "lbl_global_sub_oy"),
                (font_form, self.use_custom_sub_font_check, "lbl_sub_font"),
            ]
        )

        self.font_section.set_content_layout(font_form)
        root_layout.addWidget(self.font_section)

        # --- Bulk station style color & circle size settings ---
        self.theme_section = CollapsibleSection(
            "駅スタイル一括設定（色・丸サイズ）", expanded=False
        )
        theme_form = QFormLayout()

        self.circle_radius_spin = QSpinBox()
        self.circle_radius_spin.setRange(3, 30)
        self.circle_radius_spin.setSuffix(" px")
        self.circle_radius_spin.setValue(6)
        self.circle_radius_spin.valueChanged.connect(self._on_circle_radius_changed)

        self.circle_label_dist_spin = QSpinBox()
        self.circle_label_dist_spin.setRange(-500, 1000)
        self.circle_label_dist_spin.setSuffix(" px")
        self.circle_label_dist_spin.setValue(-30)
        self.circle_label_dist_spin.setToolTip("すべての丸形駅の駅名離れ具合を一括調整（既定 -30px）")
        self.circle_label_dist_spin.valueChanged.connect(
            self._on_circle_label_dist_changed
        )

        self.theme_target_combo = QComboBox()
        for value, label in THEME_TARGET_LABELS:
            self.theme_target_combo.addItem(label, value)
        self.theme_target_combo.currentIndexChanged.connect(
            self._on_theme_target_changed
        )

        fill_row, self.theme_fill_edit, self.theme_fill_btn = self._create_color_row(
            "#FFFFFF",
            lambda text: self._on_theme_color_edited("fill_color", text),
            lambda: self._on_pick_theme_color("fill_color", "駅の塗りつぶし色を選択"),
        )
        border_row, self.theme_border_edit, self.theme_border_btn = (
            self._create_color_row(
                "#000000",
                lambda text: self._on_theme_color_edited("border_color", text),
                lambda: self._on_pick_theme_color("border_color", "駅の縁の色を選択"),
            )
        )
        text_row, self.theme_text_edit, self.theme_text_btn = self._create_color_row(
            "#000000",
            lambda text: self._on_theme_color_edited("text_color", text),
            lambda: self._on_pick_theme_color("text_color", "駅名のフォント色を選択"),
        )

        theme_form.addRow("丸形駅の半径:", self.circle_radius_spin)
        theme_form.addRow("駅名離れ具合(一括):", self.circle_label_dist_spin)
        theme_form.addRow("対象スタイル:", self.theme_target_combo)
        theme_form.addRow("塗りつぶし色:", fill_row)
        theme_form.addRow("縁の色:", border_row)
        theme_form.addRow("フォント色:", text_row)
        self._form_rows.extend(
            [
                (theme_form, self.circle_radius_spin, "lbl_circle_radius"),
                (theme_form, self.circle_label_dist_spin, "lbl_global_label_dist"),
                (theme_form, self.theme_target_combo, "lbl_theme_target"),
                (theme_form, fill_row, "lbl_fill_color"),
                (theme_form, border_row, "lbl_border_color"),
                (theme_form, text_row, "lbl_text_color"),
            ]
        )

        self.theme_section.set_content_layout(theme_form)
        root_layout.addWidget(self.theme_section)

        # --- Line management ---
        self.line_section = CollapsibleSection("路線一覧（アクティブ路線）", expanded=True)
        line_layout = QVBoxLayout()

        self.line_list = QListWidget()
        self.line_list.setMinimumHeight(90)
        self.line_list.setMaximumHeight(140)
        self.line_list.currentItemChanged.connect(self._on_line_selection_changed)
        line_layout.addWidget(self.line_list)

        line_btn_row = QHBoxLayout()
        line_btn_row.setSpacing(6)
        self.add_line_btn = QPushButton("+ 新規路線を追加")
        self.add_line_btn.clicked.connect(self._on_add_line_clicked)
        self.delete_line_btn = QPushButton("選択路線を削除")
        self.delete_line_btn.clicked.connect(self._on_delete_line_clicked)
        line_btn_row.addWidget(self.add_line_btn)
        line_btn_row.addWidget(self.delete_line_btn)
        line_layout.addLayout(line_btn_row)

        order_row = QHBoxLayout()
        order_row.setSpacing(6)
        self.move_line_up_btn = QPushButton("↑ 上へ（並行・重なり順）")
        self.move_line_up_btn.setToolTip("選択中の路線の並び順を 1 つ上げます（並行順・上側の重なり順も変わります）")
        self.move_line_up_btn.clicked.connect(lambda: self._move_selected_line(-1))

        self.move_line_down_btn = QPushButton("↓ 下へ（並行・重なり順）")
        self.move_line_down_btn.setToolTip("選択中の路線の並び順を 1 つ下げます（並行順・上側の重なり順も変わります）")
        self.move_line_down_btn.clicked.connect(lambda: self._move_selected_line(1))

        order_row.addWidget(self.move_line_up_btn)
        order_row.addWidget(self.move_line_down_btn)
        line_layout.addLayout(order_row)

        self.line_stations_label = QLabel("この路線の駅一覧 (0駅):")
        self.line_stations_label.setStyleSheet("margin-top: 4px; font-weight: bold;")
        line_layout.addWidget(self.line_stations_label)

        self.line_stations_list = QListWidget()
        self.line_stations_list.setMinimumHeight(80)
        self.line_stations_list.setMaximumHeight(160)
        self.line_stations_list.setToolTip(
            "駅をクリックするとキャンバス上でその駅を選択し、画面中央に表示します"
        )
        self.line_stations_list.itemClicked.connect(self._on_line_station_item_clicked)
        line_layout.addWidget(self.line_stations_list)

        self.line_editor_widget = QWidget()
        line_form = QFormLayout(self.line_editor_widget)
        line_form.setContentsMargins(0, 6, 0, 0)

        self.line_name_edit = QLineEdit()
        self.line_name_edit.textEdited.connect(self._on_line_name_edited)

        self.line_show_name_check = QCheckBox("キャンバスに表示")
        self.line_show_name_check.setChecked(True)
        self.line_show_name_check.toggled.connect(self._on_line_show_name_toggled)

        self.line_labels_container = QWidget()
        line_labels_outer = QVBoxLayout(self.line_labels_container)
        line_labels_outer.setContentsMargins(0, 2, 0, 2)
        line_labels_outer.setSpacing(4)
        self.line_labels_rows_layout = QVBoxLayout()
        self.line_labels_rows_layout.setContentsMargins(0, 0, 0, 0)
        self.line_labels_rows_layout.setSpacing(3)
        line_labels_outer.addLayout(self.line_labels_rows_layout)
        self.add_line_label_btn = QPushButton("+ 路線名表示を追加")
        self.add_line_label_btn.clicked.connect(self._on_add_line_label_clicked)
        line_labels_outer.addWidget(self.add_line_label_btn)

        color_row, self.line_color_edit, self.line_color_btn = self._create_color_row(
            "#0072BC",
            self._on_line_color_edited,
            self._on_pick_color_clicked,
        )

        self.line_width_spin = QSpinBox()
        self.line_width_spin.setRange(1, 30)
        self.line_width_spin.valueChanged.connect(self._on_line_width_changed)

        self.line_cap_combo = QComboBox()
        for value, label in CAP_STYLE_LABELS:
            self.line_cap_combo.addItem(label, value)
        self.line_cap_combo.currentIndexChanged.connect(self._on_line_cap_changed)

        self.line_style_combo = QComboBox()
        for value, label in LINE_STYLE_LABELS:
            self.line_style_combo.addItem(label, value)
        self.line_style_combo.currentIndexChanged.connect(self._on_line_style_changed)

        border_color_row, self.line_border_color_edit, self.line_border_color_btn = (
            self._create_color_row(
                "#000000",
                self._on_line_border_color_edited,
                self._on_pick_border_color_clicked,
            )
        )

        self.line_side_border_spin = QSpinBox()
        self.line_side_border_spin.setRange(0, 20)
        self.line_side_border_spin.valueChanged.connect(
            self._on_line_side_border_changed
        )

        self.line_end_border_spin = QSpinBox()
        self.line_end_border_spin.setRange(0, 20)
        self.line_end_border_spin.valueChanged.connect(
            self._on_line_end_border_changed
        )

        self.line_station_label_pos_combo = QComboBox()
        for value, label in LINE_LABEL_POS_LABELS:
            self.line_station_label_pos_combo.addItem(label, value)
        self.line_station_label_pos_combo.currentIndexChanged.connect(
            self._on_line_station_label_pos_changed
        )

        (
            label_text_row,
            self.line_label_text_color_edit,
            self.line_label_text_color_btn,
        ) = self._create_color_row(
            "#111827",
            lambda text: self._on_line_label_color_edited("label_text_color", text),
            lambda: self._on_pick_line_label_color(
                "label_text_color", "路線名のフォント色を選択"
            ),
        )
        (
            label_bg_row,
            self.line_label_bg_color_edit,
            self.line_label_bg_color_btn,
        ) = self._create_color_row(
            "#FFFFFF",
            lambda text: self._on_line_label_color_edited("label_bg_color", text),
            lambda: self._on_pick_line_label_color(
                "label_bg_color", "路線名の枠内色を選択"
            ),
        )
        (
            label_border_row,
            self.line_label_border_color_edit,
            self.line_label_border_color_btn,
        ) = self._create_color_row(
            "空=路線色",
            lambda text: self._on_line_label_color_edited("label_border_color", text),
            lambda: self._on_pick_line_label_color(
                "label_border_color", "路線名の枠色を選択"
            ),
        )

        line_form.addRow("路線名:", self.line_name_edit)
        line_form.addRow("路線名表示:", self.line_show_name_check)
        line_form.addRow("個別ラベル管理:", self.line_labels_container)
        line_form.addRow("路線名フォント色:", label_text_row)
        line_form.addRow("路線名枠内色:", label_bg_row)
        line_form.addRow("路線名枠色:", label_border_row)
        line_form.addRow("駅名位置 (丸形):", self.line_station_label_pos_combo)
        line_form.addRow("カラー:", color_row)
        line_form.addRow("線種スタイル:", self.line_style_combo)
        line_form.addRow("線幅:", self.line_width_spin)
        line_form.addRow("端の形状:", self.line_cap_combo)
        line_form.addRow("縁取り色:", border_color_row)
        line_form.addRow("縁の幅 (側面):", self.line_side_border_spin)
        line_form.addRow("端の幅 (先端):", self.line_end_border_spin)
        self._form_rows.extend(
            [
                (line_form, self.line_name_edit, "lbl_line_name"),
                (line_form, self.line_show_name_check, "lbl_line_show_name"),
                (line_form, self.line_labels_container, "lbl_line_labels_indiv"),
                (line_form, label_text_row, "lbl_line_label_text"),
                (line_form, label_bg_row, "lbl_line_label_bg"),
                (line_form, label_border_row, "lbl_line_label_border"),
                (line_form, self.line_station_label_pos_combo, "lbl_line_station_pos"),
                (line_form, color_row, "lbl_line_color"),
                (line_form, self.line_style_combo, "lbl_line_style"),
                (line_form, self.line_width_spin, "lbl_line_width"),
                (line_form, self.line_cap_combo, "lbl_line_cap"),
                (line_form, border_color_row, "lbl_line_border_color"),
                (line_form, self.line_side_border_spin, "lbl_line_side_border"),
                (line_form, self.line_end_border_spin, "lbl_line_end_border"),
            ]
        )

        line_layout.addWidget(self.line_editor_widget)
        self.line_section.set_content_layout(line_layout)
        root_layout.addWidget(self.line_section)

        # --- Route legend settings ---
        self.legend_section = CollapsibleSection("路線凡例設定", expanded=False)
        legend_layout = QVBoxLayout()
        legend_form = QFormLayout()

        self.legend_visible_check = QCheckBox("キャンバスに凡例を表示")
        self.legend_visible_check.setChecked(False)
        self.legend_visible_check.toggled.connect(self._on_legend_visible_toggled)

        self.legend_title_edit = QLineEdit("路線案内")
        self.legend_title_edit.setPlaceholderText("例: 路線案内（空で非表示）")
        self.legend_title_edit.textEdited.connect(self._on_legend_title_edited)

        self.legend_title_font_size_spin = QSpinBox()
        self.legend_title_font_size_spin.setRange(7, 64)
        self.legend_title_font_size_spin.setSpecialValueText("自動")
        self.legend_title_font_size_spin.setSuffix(" pt")
        self.legend_title_font_size_spin.setValue(7)
        self.legend_title_font_size_spin.valueChanged.connect(
            self._on_legend_title_font_size_changed
        )

        self.legend_title_custom_font_check = QCheckBox("別フォントを使用")
        self.legend_title_custom_font_check.setChecked(False)
        self.legend_title_custom_font_check.toggled.connect(
            self._on_legend_title_custom_font_toggled
        )

        self.legend_title_font_combo = QFontComboBox()
        self.legend_title_font_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.legend_title_font_combo.setMinimumContentsLength(10)
        self.legend_title_font_combo.setEnabled(False)
        self.legend_title_font_combo.currentFontChanged.connect(
            self._on_legend_title_font_changed
        )

        self.legend_font_size_spin = QSpinBox()
        self.legend_font_size_spin.setRange(8, 48)
        self.legend_font_size_spin.setSuffix(" pt")
        self.legend_font_size_spin.setValue(16)
        self.legend_font_size_spin.valueChanged.connect(
            self._on_legend_font_size_changed
        )

        self.legend_custom_font_check = QCheckBox("別フォントを使用")
        self.legend_custom_font_check.setChecked(False)
        self.legend_custom_font_check.toggled.connect(
            self._on_legend_custom_font_toggled
        )

        self.legend_font_combo = QFontComboBox()
        self.legend_font_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.legend_font_combo.setMinimumContentsLength(10)
        self.legend_font_combo.setEnabled(False)
        self.legend_font_combo.currentFontChanged.connect(self._on_legend_font_changed)

        self.legend_shape_combo = QComboBox()
        for value, label in LEGEND_SHAPE_LABELS:
            self.legend_shape_combo.addItem(label, value)
        self.legend_shape_combo.currentIndexChanged.connect(
            self._on_legend_shape_changed
        )

        self.legend_border_check = QCheckBox("枠で囲う")
        self.legend_border_check.setChecked(True)
        self.legend_border_check.toggled.connect(self._on_legend_border_toggled)

        self.legend_width_spin = QSpinBox()
        self.legend_width_spin.setRange(0, 2000)
        self.legend_width_spin.setSpecialValueText("自動")
        self.legend_width_spin.setSuffix(" px")
        self.legend_width_spin.setSingleStep(10)
        self.legend_width_spin.setValue(0)
        self.legend_width_spin.valueChanged.connect(self._on_legend_size_changed)

        self.legend_height_spin = QSpinBox()
        self.legend_height_spin.setRange(0, 2000)
        self.legend_height_spin.setSpecialValueText("自動")
        self.legend_height_spin.setSuffix(" px")
        self.legend_height_spin.setSingleStep(10)
        self.legend_height_spin.setValue(0)
        self.legend_height_spin.valueChanged.connect(self._on_legend_size_changed)

        legend_form.addRow("凡例表示:", self.legend_visible_check)
        legend_form.addRow("表題:", self.legend_title_edit)
        legend_form.addRow("表題サイズ:", self.legend_title_font_size_spin)
        legend_form.addRow("表題フォント:", self.legend_title_custom_font_check)
        legend_form.addRow("", self.legend_title_font_combo)
        legend_form.addRow("フォントサイズ:", self.legend_font_size_spin)
        legend_form.addRow("凡例フォント:", self.legend_custom_font_check)
        legend_form.addRow("", self.legend_font_combo)
        legend_form.addRow("先頭カラー形状:", self.legend_shape_combo)
        legend_form.addRow("外枠:", self.legend_border_check)
        legend_form.addRow("枠の幅:", self.legend_width_spin)
        legend_form.addRow("枠の高さ:", self.legend_height_spin)
        self._form_rows.extend(
            [
                (legend_form, self.legend_visible_check, "lbl_legend_visible"),
                (legend_form, self.legend_title_edit, "lbl_legend_title"),
                (legend_form, self.legend_title_font_size_spin, "lbl_legend_title_size"),
                (legend_form, self.legend_title_custom_font_check, "lbl_legend_title_font"),
                (legend_form, self.legend_font_size_spin, "lbl_legend_font_size"),
                (legend_form, self.legend_custom_font_check, "lbl_legend_font"),
                (legend_form, self.legend_shape_combo, "lbl_legend_shape"),
                (legend_form, self.legend_border_check, "lbl_legend_border"),
                (legend_form, self.legend_width_spin, "lbl_legend_w"),
                (legend_form, self.legend_height_spin, "lbl_legend_h"),
            ]
        )
        legend_layout.addLayout(legend_form)

        self.legend_order_label = QLabel("凡例内の表示順（チェックで表示/非表示）:")
        self.legend_order_label.setStyleSheet("margin-top: 4px; font-weight: bold;")
        legend_layout.addWidget(self.legend_order_label)

        self.legend_order_list = QListWidget()
        self.legend_order_list.setMinimumHeight(80)
        self.legend_order_list.setMaximumHeight(150)
        self.legend_order_list.currentRowChanged.connect(
            lambda _row: self._update_legend_order_buttons()
        )
        self.legend_order_list.itemChanged.connect(self._on_legend_item_check_changed)
        legend_layout.addWidget(self.legend_order_list)

        legend_btn_row = QHBoxLayout()
        legend_btn_row.setSpacing(6)
        self.legend_move_up_btn = QPushButton("↑ 上へ")
        self.legend_move_up_btn.clicked.connect(lambda: self._move_legend_line(-1))
        self.legend_move_down_btn = QPushButton("↓ 下へ")
        self.legend_move_down_btn.clicked.connect(lambda: self._move_legend_line(1))
        legend_btn_row.addWidget(self.legend_move_up_btn)
        legend_btn_row.addWidget(self.legend_move_down_btn)
        legend_layout.addLayout(legend_btn_row)

        self.legend_section.set_content_layout(legend_layout)
        root_layout.addWidget(self.legend_section)

        # --- Free text annotation properties ---
        self.text_section = CollapsibleSection("テキストプロパティ（任意テキスト）", expanded=False)
        text_form = QFormLayout()

        self.text_content_edit = QPlainTextEdit()
        self.text_content_edit.setMaximumHeight(72)
        self.text_content_edit.setPlaceholderText("任意のテキストを入力（改行可）")
        self.text_content_edit.textChanged.connect(self._on_text_content_changed)

        self.text_font_combo = QFontComboBox()
        self.text_font_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.text_font_combo.setMinimumContentsLength(10)
        self.text_font_combo.currentFontChanged.connect(self._on_text_font_changed)

        self.text_font_size_spin = QSpinBox()
        self.text_font_size_spin.setRange(6, 120)
        self.text_font_size_spin.setSuffix(" pt")
        self.text_font_size_spin.setValue(24)
        self.text_font_size_spin.valueChanged.connect(self._on_text_font_size_changed)

        self.text_bold_check = QCheckBox("太字")
        self.text_bold_check.toggled.connect(self._on_text_bold_toggled)

        text_color_row, self.text_color_edit, self.text_color_btn = (
            self._create_color_row(
                "#111827",
                self._on_text_color_edited,
                self._on_pick_text_color_clicked,
            )
        )

        self.text_x_spin = QDoubleSpinBox()
        self.text_x_spin.setRange(-100000.0, 100000.0)
        self.text_x_spin.setDecimals(1)
        self.text_x_spin.setSingleStep(20.0)
        self.text_x_spin.valueChanged.connect(self._on_text_coord_changed)

        self.text_y_spin = QDoubleSpinBox()
        self.text_y_spin.setRange(-100000.0, 100000.0)
        self.text_y_spin.setDecimals(1)
        self.text_y_spin.setSingleStep(20.0)
        self.text_y_spin.valueChanged.connect(self._on_text_coord_changed)

        text_form.addRow("内容:", self.text_content_edit)
        text_form.addRow("個別フォント:", self.text_font_combo)
        text_form.addRow("サイズ:", self.text_font_size_spin)
        text_form.addRow("スタイル:", self.text_bold_check)
        text_form.addRow("文字色:", text_color_row)
        text_form.addRow("X座標:", self.text_x_spin)
        text_form.addRow("Y座標:", self.text_y_spin)
        self._form_rows.extend(
            [
                (text_form, self.text_content_edit, "lbl_text_content"),
                (text_form, self.text_font_combo, "lbl_text_font"),
                (text_form, self.text_font_size_spin, "lbl_text_size"),
                (text_form, self.text_bold_check, "lbl_text_style"),
                (text_form, text_color_row, "lbl_text_color_field"),
                (text_form, self.text_x_spin, "lbl_x"),
                (text_form, self.text_y_spin, "lbl_y"),
            ]
        )

        self.text_section.set_content_layout(text_form)
        root_layout.addWidget(self.text_section)

        # --- Free image annotation properties ---
        self.image_section = CollapsibleSection("画像プロパティ（配置画像）", expanded=False)
        image_form = QFormLayout()

        img_file_row = QHBoxLayout()
        self.image_path_edit = QLineEdit()
        self.image_path_edit.setReadOnly(True)
        self.image_browse_btn = QPushButton("変更")
        self.image_browse_btn.setFixedWidth(56)
        self.image_browse_btn.clicked.connect(self._on_browse_image_clicked)
        img_file_row.addWidget(self.image_path_edit)
        img_file_row.addWidget(self.image_browse_btn)

        self.image_width_spin = QSpinBox()
        self.image_width_spin.setRange(10, 4000)
        self.image_width_spin.setSingleStep(10)
        self.image_width_spin.setSuffix(" px")
        self.image_width_spin.valueChanged.connect(self._on_image_width_changed)

        self.image_height_spin = QSpinBox()
        self.image_height_spin.setRange(10, 4000)
        self.image_height_spin.setSingleStep(10)
        self.image_height_spin.setSuffix(" px")
        self.image_height_spin.valueChanged.connect(self._on_image_height_changed)

        self.image_keep_aspect_check = QCheckBox("縦横比を維持")
        self.image_keep_aspect_check.setChecked(True)

        self.image_opacity_spin = QSpinBox()
        self.image_opacity_spin.setRange(5, 100)
        self.image_opacity_spin.setSingleStep(5)
        self.image_opacity_spin.setSuffix(" %")
        self.image_opacity_spin.setValue(100)
        self.image_opacity_spin.valueChanged.connect(self._on_image_opacity_changed)

        self.image_rotation_spin = QSpinBox()
        self.image_rotation_spin.setRange(-180, 180)
        self.image_rotation_spin.setSingleStep(15)
        self.image_rotation_spin.setSuffix("°")
        self.image_rotation_spin.valueChanged.connect(self._on_image_rotation_changed)

        self.image_layer_combo = QComboBox()
        for value, label in IMAGE_LAYER_LABELS:
            self.image_layer_combo.addItem(label, value)
        self.image_layer_combo.currentIndexChanged.connect(self._on_image_layer_changed)

        self.image_x_spin = QDoubleSpinBox()
        self.image_x_spin.setRange(-100000.0, 100000.0)
        self.image_x_spin.setDecimals(1)
        self.image_x_spin.setSingleStep(20.0)
        self.image_x_spin.valueChanged.connect(self._on_image_coord_changed)

        self.image_y_spin = QDoubleSpinBox()
        self.image_y_spin.setRange(-100000.0, 100000.0)
        self.image_y_spin.setDecimals(1)
        self.image_y_spin.setSingleStep(20.0)
        self.image_y_spin.valueChanged.connect(self._on_image_coord_changed)

        image_form.addRow("ファイル:", img_file_row)
        image_form.addRow("幅:", self.image_width_spin)
        image_form.addRow("高さ:", self.image_height_spin)
        image_form.addRow("", self.image_keep_aspect_check)
        image_form.addRow("不透明度:", self.image_opacity_spin)
        image_form.addRow("回転角度:", self.image_rotation_spin)
        image_form.addRow("表示レイヤー:", self.image_layer_combo)
        image_form.addRow("X座標:", self.image_x_spin)
        image_form.addRow("Y座標:", self.image_y_spin)
        self._form_rows.extend(
            [
                (image_form, img_file_row, "lbl_img_file"),
                (image_form, self.image_width_spin, "lbl_img_w"),
                (image_form, self.image_height_spin, "lbl_img_h"),
                (image_form, self.image_opacity_spin, "lbl_img_opacity"),
                (image_form, self.image_rotation_spin, "lbl_img_rotation"),
                (image_form, self.image_layer_combo, "lbl_img_layer"),
                (image_form, self.image_x_spin, "lbl_x"),
                (image_form, self.image_y_spin, "lbl_y"),
            ]
        )

        self.image_section.set_content_layout(image_form)
        root_layout.addWidget(self.image_section)

        root_layout.addStretch(1)

    def _create_color_row(
        self, placeholder: str, on_text_edited, on_button_clicked
    ) -> tuple[QHBoxLayout, QLineEdit, QPushButton]:
        row = QHBoxLayout()
        edit = QLineEdit()
        edit.setPlaceholderText(placeholder)
        edit.textEdited.connect(on_text_edited)
        btn = QPushButton(tr("btn_pick"))
        btn.setFixedWidth(56)
        btn.clicked.connect(on_button_clicked)
        self._pick_buttons.append(btn)
        row.addWidget(edit)
        row.addWidget(btn)
        return row, edit, btn

    def retranslate_ui(self) -> None:
        """Update all visible text in PropertyPanel for the active language."""
        self.station_section.toggle_btn.setText(tr("sec_station"))
        self.font_section.toggle_btn.setText(tr("sec_font"))
        self.theme_section.toggle_btn.setText(tr("sec_theme"))
        self.line_section.toggle_btn.setText(tr("sec_line"))
        self.legend_section.toggle_btn.setText(tr("sec_legend"))
        self.text_section.toggle_btn.setText(tr("sec_text"))
        self.image_section.toggle_btn.setText(tr("sec_image"))

        for form, field, key in self._form_rows:
            lbl = form.labelForField(field)
            if isinstance(lbl, QLabel):
                lbl.setText(tr(key))

        for btn in self._pick_buttons:
            btn.setText(tr("btn_pick"))
        for btn, key in self._stadium_preset_buttons:
            btn.setText(tr(key))

        self.station_sub_name_edit.setPlaceholderText(tr("ph_sub_name"))
        self.stadium_width_spin.setSpecialValueText(tr("val_auto"))
        self.stadium_height_spin.setSpecialValueText(tr("val_auto"))
        self.stadium_offset_reset_btn.setText(tr("btn_stadium_reset"))
        self.stadium_text_rotate_check.setText(tr("chk_stadium_text_rot"))

        self.show_sub_name_check.setText(tr("chk_show_sub"))
        self.sub_font_size_spin.setSpecialValueText(tr("val_auto"))
        self.use_custom_sub_font_check.setText(tr("chk_custom_sub_font"))

        self.add_line_btn.setText(tr("btn_add_line"))
        self.delete_line_btn.setText(tr("btn_delete_line"))
        self.move_line_up_btn.setText(tr("btn_line_up"))
        self.move_line_down_btn.setText(tr("btn_line_down"))
        self.line_show_name_check.setText(tr("chk_show_on_canvas"))
        self.add_line_label_btn.setText(tr("btn_add_line_label"))
        self.line_label_border_color_edit.setPlaceholderText(tr("val_empty_line_color"))

        self.legend_visible_check.setText(tr("chk_legend_visible"))
        self.legend_title_edit.setPlaceholderText(tr("ph_legend_title"))
        self.legend_title_font_size_spin.setSpecialValueText(tr("val_auto"))
        self.legend_title_custom_font_check.setText(tr("chk_custom_sub_font"))
        self.legend_custom_font_check.setText(tr("chk_custom_sub_font"))
        self.legend_border_check.setText(tr("chk_legend_border"))
        self.legend_width_spin.setSpecialValueText(tr("val_auto"))
        self.legend_height_spin.setSpecialValueText(tr("val_auto"))
        self.legend_order_label.setText(tr("lbl_legend_order"))
        self.legend_move_up_btn.setText(tr("btn_up"))
        self.legend_move_down_btn.setText(tr("btn_down"))

        self.text_content_edit.setPlaceholderText(tr("ph_text_content"))
        self.text_bold_check.setText(tr("chk_bold"))

        self.image_browse_btn.setText(tr("btn_browse"))
        self.image_keep_aspect_check.setText(tr("chk_keep_aspect"))

        def _retranslate_combo(combo: QComboBox, mapping: dict[str, str]) -> None:
            for i in range(combo.count()):
                val = combo.itemData(i)
                if isinstance(val, str) and val in mapping:
                    combo.setItemText(i, tr(mapping[val]))

        _retranslate_combo(
            self.station_style_combo,
            {"circle": "opt_st_circle", "stadium": "opt_st_stadium", "waypoint": "opt_st_waypoint"},
        )
        _retranslate_combo(
            self.theme_target_combo,
            {"circle": "opt_st_circle", "stadium": "opt_st_stadium", "all": "opt_theme_all"},
        )
        _retranslate_combo(
            self.line_cap_combo,
            {"square": "opt_cap_square", "round": "opt_cap_round"},
        )
        _retranslate_combo(
            self.line_style_combo,
            {
                "solid": "opt_ls_solid",
                "diagonal_stripe": "opt_ls_diagonal_stripe",
                "stripe": "opt_ls_stripe",
                "double": "opt_ls_double",
                "dashed": "opt_ls_dashed",
            },
        )
        pos_map_common = {
            "top": "opt_pos_top",
            "bottom": "opt_pos_bottom",
            "left": "opt_pos_left",
            "right": "opt_pos_right",
            "top_left": "opt_pos_top_left",
            "top_right": "opt_pos_top_right",
            "bottom_left": "opt_pos_bottom_left",
            "bottom_right": "opt_pos_bottom_right",
        }
        _retranslate_combo(
            self.label_pos_combo, {"auto": "opt_pos_auto_station", **pos_map_common}
        )
        _retranslate_combo(
            self.line_station_label_pos_combo,
            {"auto": "opt_pos_auto_line", **pos_map_common},
        )
        _retranslate_combo(self.station_sub_pos_combo, pos_map_common)
        _retranslate_combo(
            self.stadium_sub_placement_combo,
            {"outside": "opt_sub_outside", "inside": "opt_sub_inside"},
        )
        _retranslate_combo(
            self.legend_shape_combo,
            {
                "line": "opt_leg_line",
                "rect": "opt_leg_rect",
                "rounded": "opt_leg_rounded",
                "circle": "opt_leg_circle",
            },
        )
        _retranslate_combo(
            self.image_layer_combo,
            {"front": "opt_img_front", "back": "opt_img_back"},
        )

        self._refresh_line_stations_list(self._current_line)
        self._rebuild_line_labels_controls(self._current_line)

    def set_map_data(self, map_data: MapData) -> None:
        """Bind a MapData instance and populate all inspector sections."""
        self._map_data = map_data
        step = float(max(1, map_data.canvas.grid_size))
        self.station_x_spin.setSingleStep(step)
        self.station_y_spin.setSingleStep(step)
        self.text_x_spin.setSingleStep(step)
        self.text_y_spin.setSingleStep(step)
        self.image_x_spin.setSingleStep(step)
        self.image_y_spin.setSingleStep(step)

        self.set_station(None)
        self.set_text_box(None)
        self.set_image_box(None)
        self._refresh_font_controls()
        self._refresh_theme_controls()
        self._refresh_line_list(
            select_line_id=map_data.lines[0].id if map_data.lines else None
        )
        self.refresh_legend_controls()

    def _refresh_font_controls(self) -> None:
        if self._map_data is None:
            return
        self.global_font_combo.blockSignals(True)
        self.circle_font_size_spin.blockSignals(True)
        self.stadium_font_size_spin.blockSignals(True)
        self.vertical_spacing_spin.blockSignals(True)
        self.line_font_size_spin.blockSignals(True)
        self.show_sub_name_check.blockSignals(True)
        self.use_custom_sub_font_check.blockSignals(True)
        self.sub_font_combo.blockSignals(True)
        self.sub_font_size_spin.blockSignals(True)
        self.global_sub_offset_x_spin.blockSignals(True)
        self.global_sub_offset_y_spin.blockSignals(True)
        try:
            font = (
                QFont(self._map_data.font_family)
                if self._map_data.font_family
                else QFont()
            )
            self.global_font_combo.setCurrentFont(font)
            self.circle_font_size_spin.setValue(self._map_data.circle_station_font_size)
            self.stadium_font_size_spin.setValue(
                self._map_data.stadium_station_font_size
            )
            self.vertical_spacing_spin.setValue(
                int(round(self._map_data.stadium_vertical_spacing))
            )
            self.line_font_size_spin.setValue(self._map_data.line_font_size)
            self.show_sub_name_check.setChecked(self._map_data.show_sub_name)
            has_custom_sub = bool(self._map_data.sub_font_family)
            self.use_custom_sub_font_check.setChecked(has_custom_sub)
            self.sub_font_combo.setEnabled(has_custom_sub)
            sub_font = (
                QFont(self._map_data.sub_font_family)
                if has_custom_sub
                else font
            )
            self.sub_font_combo.setCurrentFont(sub_font)
            self.sub_font_size_spin.setValue(
                self._map_data.sub_font_size if self._map_data.sub_font_size > 0 else 5
            )
            self.global_sub_offset_x_spin.setValue(
                int(round(self._map_data.sub_label_offset_x))
            )
            self.global_sub_offset_y_spin.setValue(
                int(round(self._map_data.sub_label_offset_y))
            )
        finally:
            self.global_font_combo.blockSignals(False)
            self.circle_font_size_spin.blockSignals(False)
            self.stadium_font_size_spin.blockSignals(False)
            self.vertical_spacing_spin.blockSignals(False)
            self.line_font_size_spin.blockSignals(False)
            self.show_sub_name_check.blockSignals(False)
            self.use_custom_sub_font_check.blockSignals(False)
            self.sub_font_combo.blockSignals(False)
            self.sub_font_size_spin.blockSignals(False)
            self.global_sub_offset_x_spin.blockSignals(False)
            self.global_sub_offset_y_spin.blockSignals(False)

    def _apply_global_font_to_line_list(self) -> None:
        if self._map_data is None:
            return
        font = (
            QFont(self._map_data.font_family)
            if self._map_data.font_family
            else QFont()
        )
        for row in range(self.line_list.count()):
            item = self.line_list.item(row)
            if item is not None:
                item.setFont(font)

    def set_station(self, station: Station | None) -> None:
        """Display the given station in the inspector, or disable if None."""
        self._current_station = station
        self.station_section.set_content_enabled(station is not None)

        self.station_name_edit.blockSignals(True)
        self.station_sub_name_edit.blockSignals(True)
        self.station_sub_pos_combo.blockSignals(True)
        self.station_sub_offset_x_spin.blockSignals(True)
        self.station_sub_offset_y_spin.blockSignals(True)
        self.station_x_spin.blockSignals(True)
        self.station_y_spin.blockSignals(True)
        self.station_style_combo.blockSignals(True)
        self.label_pos_combo.blockSignals(True)
        self.station_label_dist_spin.blockSignals(True)
        self.station_label_angle_spin.blockSignals(True)
        self.stadium_width_spin.blockSignals(True)
        self.stadium_height_spin.blockSignals(True)
        self.stadium_offset_x_spin.blockSignals(True)
        self.stadium_offset_y_spin.blockSignals(True)
        self.stadium_angle_spin.blockSignals(True)
        self.stadium_text_rotate_check.blockSignals(True)
        self.stadium_sub_placement_combo.blockSignals(True)
        try:
            if station is None:
                self.station_name_edit.clear()
                self.station_name_edit.setEnabled(False)
                self.station_sub_name_edit.clear()
                self.station_sub_name_edit.setEnabled(False)
                self.station_sub_pos_combo.setCurrentIndex(0)
                self.station_sub_pos_combo.setEnabled(False)
                self.station_sub_offset_x_spin.setValue(0)
                self.station_sub_offset_x_spin.setEnabled(False)
                self.station_sub_offset_y_spin.setValue(0)
                self.station_sub_offset_y_spin.setEnabled(False)
                self.station_x_spin.setValue(0.0)
                self.station_y_spin.setValue(0.0)
                self.station_style_combo.setCurrentIndex(0)
                self.label_pos_combo.setCurrentIndex(0)
                self.label_pos_combo.setEnabled(False)
                self.station_label_dist_spin.setValue(0)
                self.station_label_dist_spin.setEnabled(False)
                self.station_label_angle_spin.setValue(0)
                self.station_label_angle_spin.setEnabled(False)
                self.label_angle_presets_widget.setEnabled(False)
                self.stadium_width_spin.setValue(0)
                self.stadium_height_spin.setValue(0)
                self.stadium_offset_x_spin.setValue(0)
                self.stadium_offset_y_spin.setValue(0)
                self.stadium_angle_spin.setValue(0)
                self.stadium_text_rotate_check.setChecked(False)
                self.stadium_sub_placement_combo.setCurrentIndex(0)
                self.stadium_options_widget.setVisible(False)
                self._rebuild_stop_lines_controls(None)
            else:
                self.station_name_edit.setText(station.name)
                self.station_name_edit.setEnabled(station.style != "waypoint")
                self.station_sub_name_edit.setText(station.sub_name)
                self.station_sub_name_edit.setEnabled(station.style != "waypoint")
                sub_pos_idx = self.station_sub_pos_combo.findData(station.sub_label_pos)
                self.station_sub_pos_combo.setCurrentIndex(max(0, sub_pos_idx))
                self.station_sub_pos_combo.setEnabled(
                    station.style == "circle"
                    or (
                        station.style == "stadium"
                        and station.sub_label_placement == "outside"
                    )
                )
                self.station_sub_offset_x_spin.setValue(
                    int(round(station.sub_label_offset_x))
                )
                self.station_sub_offset_x_spin.setEnabled(station.style != "waypoint")
                self.station_sub_offset_y_spin.setValue(
                    int(round(station.sub_label_offset_y))
                )
                self.station_sub_offset_y_spin.setEnabled(station.style != "waypoint")
                self.station_x_spin.setValue(station.x)
                self.station_y_spin.setValue(station.y)
                style_idx = self.station_style_combo.findData(station.style)
                self.station_style_combo.setCurrentIndex(max(0, style_idx))
                label_key = station.label_pos if station.label_pos_manual else "auto"
                pos_idx = self.label_pos_combo.findData(label_key)
                self.label_pos_combo.setCurrentIndex(max(0, pos_idx))
                self.label_pos_combo.setEnabled(station.style == "circle")
                self.station_label_dist_spin.setValue(
                    int(round(station.label_distance_offset))
                )
                self.station_label_dist_spin.setEnabled(station.style == "circle")
                self.station_label_angle_spin.setValue(int(round(station.label_angle)))
                self.station_label_angle_spin.setEnabled(station.style == "circle")
                self.label_angle_presets_widget.setEnabled(station.style == "circle")
                self.stadium_width_spin.setValue(int(round(station.stadium_width)))
                self.stadium_height_spin.setValue(int(round(station.stadium_height)))
                self.stadium_offset_x_spin.setValue(int(round(station.stadium_offset_x)))
                self.stadium_offset_y_spin.setValue(int(round(station.stadium_offset_y)))
                self.stadium_angle_spin.setValue(int(round(station.stadium_angle)))
                self.stadium_text_rotate_check.setChecked(station.stadium_text_rotate)
                place_idx = self.stadium_sub_placement_combo.findData(
                    station.sub_label_placement
                )
                self.stadium_sub_placement_combo.setCurrentIndex(max(0, place_idx))
                self.stadium_options_widget.setVisible(station.style == "stadium")
                self._rebuild_stop_lines_controls(station)
        finally:
            self.station_name_edit.blockSignals(False)
            self.station_sub_name_edit.blockSignals(False)
            self.station_sub_pos_combo.blockSignals(False)
            self.station_sub_offset_x_spin.blockSignals(False)
            self.station_sub_offset_y_spin.blockSignals(False)
            self.station_x_spin.blockSignals(False)
            self.station_y_spin.blockSignals(False)
            self.station_style_combo.blockSignals(False)
            self.label_pos_combo.blockSignals(False)
            self.station_label_dist_spin.blockSignals(False)
            self.station_label_angle_spin.blockSignals(False)
            self.stadium_width_spin.blockSignals(False)
            self.stadium_height_spin.blockSignals(False)
            self.stadium_offset_x_spin.blockSignals(False)
            self.stadium_offset_y_spin.blockSignals(False)
            self.stadium_angle_spin.blockSignals(False)
            self.stadium_text_rotate_check.blockSignals(False)
            self.stadium_sub_placement_combo.blockSignals(False)
        self._sync_line_stations_selection(station.id if station is not None else None)

    def refresh_station_coords(self, station: Station) -> None:
        """Update X/Y spinboxes when the selected station is dragged on the canvas."""
        if self._current_station is None or self._current_station.id != station.id:
            return
        self.station_x_spin.blockSignals(True)
        self.station_y_spin.blockSignals(True)
        try:
            self.station_x_spin.setValue(station.x)
            self.station_y_spin.setValue(station.y)
        finally:
            self.station_x_spin.blockSignals(False)
            self.station_y_spin.blockSignals(False)

    # --- Global font slots ---

    def _on_global_font_changed(self, font: QFont) -> None:
        if self._map_data is None:
            return
        self._map_data.font_family = font.family()
        self._apply_global_font_to_line_list()
        self.global_font_updated.emit()

    def _on_circle_font_size_changed(self, value: int) -> None:
        if self._map_data is None:
            return
        self._map_data.circle_station_font_size = int(value)
        self.global_font_updated.emit()

    def _on_stadium_font_size_changed(self, value: int) -> None:
        if self._map_data is None:
            return
        self._map_data.stadium_station_font_size = int(value)
        self.global_font_updated.emit()

    def _on_vertical_spacing_changed(self, value: int) -> None:
        if self._map_data is None:
            return
        self._map_data.stadium_vertical_spacing = float(value)
        self.global_font_updated.emit()

    def _on_line_font_size_changed(self, value: int) -> None:
        if self._map_data is None:
            return
        self._map_data.line_font_size = int(value)
        self.global_font_updated.emit()

    def _on_show_sub_name_toggled(self, checked: bool) -> None:
        if self._map_data is None:
            return
        self._map_data.show_sub_name = checked
        self.global_font_updated.emit()

    def _on_use_custom_sub_font_toggled(self, checked: bool) -> None:
        if self._map_data is None:
            return
        self.sub_font_combo.setEnabled(checked)
        if checked:
            self._map_data.sub_font_family = self.sub_font_combo.currentFont().family()
        else:
            self._map_data.sub_font_family = ""
        self.global_font_updated.emit()

    def _on_sub_font_changed(self, font: QFont) -> None:
        if self._map_data is None or not self.use_custom_sub_font_check.isChecked():
            return
        self._map_data.sub_font_family = font.family()
        self.global_font_updated.emit()

    def _on_sub_font_size_changed(self, value: int) -> None:
        if self._map_data is None:
            return
        self._map_data.sub_font_size = 0 if int(value) <= 5 else int(value)
        self.global_font_updated.emit()

    def _on_global_sub_offset_changed(self, _value: int) -> None:
        if self._map_data is None:
            return
        self._map_data.sub_label_offset_x = float(self.global_sub_offset_x_spin.value())
        self._map_data.sub_label_offset_y = float(self.global_sub_offset_y_spin.value())
        self.global_font_updated.emit()

    def _on_circle_radius_changed(self, value: int) -> None:
        if self._map_data is None:
            return
        self._map_data.circle_station_radius = float(value)
        self.station_theme_updated.emit()

    def _on_circle_label_dist_changed(self, value: int) -> None:
        if self._map_data is None:
            return
        self._map_data.circle_label_distance = float(value)
        self.station_theme_updated.emit()

    # --- Bulk station style theme slots ---

    def _selected_theme_styles(self) -> tuple[str, ...]:
        target = self.theme_target_combo.currentData()
        if target == "all":
            return THEMED_STATION_STYLES
        if isinstance(target, str) and target in THEMED_STATION_STYLES:
            return (target,)
        return ("circle",)

    def _refresh_theme_controls(self) -> None:
        if self._map_data is None:
            return
        self.circle_radius_spin.blockSignals(True)
        self.circle_radius_spin.setValue(int(round(self._map_data.circle_station_radius)))
        self.circle_radius_spin.blockSignals(False)

        self.circle_label_dist_spin.blockSignals(True)
        self.circle_label_dist_spin.setValue(
            int(round(self._map_data.circle_label_distance))
        )
        self.circle_label_dist_spin.blockSignals(False)

        preview_style = self._selected_theme_styles()[0]
        theme = self._map_data.get_station_theme(preview_style)

        for edit, btn, value in (
            (self.theme_fill_edit, self.theme_fill_btn, theme.fill_color),
            (self.theme_border_edit, self.theme_border_btn, theme.border_color),
            (self.theme_text_edit, self.theme_text_btn, theme.text_color),
        ):
            edit.blockSignals(True)
            edit.setText(value)
            edit.blockSignals(False)
            self._apply_button_color(btn, value)

    def _on_theme_target_changed(self, _index: int) -> None:
        self._refresh_theme_controls()

    def _apply_theme_field(self, field_name: str, hex_color: str) -> None:
        if self._map_data is None:
            return
        for style in self._selected_theme_styles():
            theme = self._map_data.get_station_theme(style)
            setattr(theme, field_name, hex_color)
        self.station_theme_updated.emit()

    def _on_theme_color_edited(self, field_name: str, text: str) -> None:
        color = QColor(text.strip())
        if not color.isValid():
            return
        normalized = color.name().upper()
        btn_map = {
            "fill_color": self.theme_fill_btn,
            "border_color": self.theme_border_btn,
            "text_color": self.theme_text_btn,
        }
        self._apply_button_color(btn_map[field_name], normalized)
        self._apply_theme_field(field_name, normalized)

    def _on_pick_theme_color(self, field_name: str, dialog_title: str) -> None:
        if self._map_data is None:
            return
        preview_style = self._selected_theme_styles()[0]
        theme = self._map_data.get_station_theme(preview_style)
        initial = QColor(getattr(theme, field_name))
        chosen = QColorDialog.getColor(initial, self, dialog_title)
        if not chosen.isValid():
            return
        hex_color = chosen.name().upper()
        widget_map = {
            "fill_color": (self.theme_fill_edit, self.theme_fill_btn),
            "border_color": (self.theme_border_edit, self.theme_border_btn),
            "text_color": (self.theme_text_edit, self.theme_text_btn),
        }
        edit, btn = widget_map[field_name]
        edit.blockSignals(True)
        edit.setText(hex_color)
        edit.blockSignals(False)
        self._apply_button_color(btn, hex_color)
        self._apply_theme_field(field_name, hex_color)

    # --- Station slots ---

    def _on_station_name_edited(self, text: str) -> None:
        if self._current_station is None:
            return
        self._current_station.name = text
        self.station_updated.emit(self._current_station.id)

    def _on_station_sub_name_edited(self, text: str) -> None:
        if self._current_station is None:
            return
        self._current_station.sub_name = text
        self.station_updated.emit(self._current_station.id)

    def _on_station_sub_pos_changed(self, index: int) -> None:
        if self._current_station is None or index < 0:
            return
        pos = self.station_sub_pos_combo.itemData(index)
        if isinstance(pos, str):
            self._current_station.sub_label_pos = pos
            self.station_updated.emit(self._current_station.id)

    def _on_station_sub_offset_changed(self, _value: int) -> None:
        if self._current_station is None:
            return
        self._current_station.sub_label_offset_x = float(
            self.station_sub_offset_x_spin.value()
        )
        self._current_station.sub_label_offset_y = float(
            self.station_sub_offset_y_spin.value()
        )
        self.station_updated.emit(self._current_station.id)

    def _on_stadium_sub_placement_changed(self, index: int) -> None:
        if self._current_station is None or index < 0:
            return
        placement = self.stadium_sub_placement_combo.itemData(index)
        if isinstance(placement, str):
            self._current_station.sub_label_placement = placement
            self.station_sub_pos_combo.setEnabled(placement == "outside")
            self.station_updated.emit(self._current_station.id)

    def _on_station_coord_changed(self, _value: float) -> None:
        if self._current_station is None:
            return
        self._current_station.x = self.station_x_spin.value()
        self._current_station.y = self.station_y_spin.value()
        self.station_updated.emit(self._current_station.id)

    def _rebuild_stop_lines_controls(self, station: Station | None) -> None:
        """Rebuild per-line stop/pass checkboxes for a selected circle station."""
        while self.stop_lines_layout.count() > 0:
            item = self.stop_lines_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._stop_line_checkboxes.clear()

        if (
            station is None
            or station.style != "circle"
            or self._map_data is None
        ):
            self.stop_lines_widget.setVisible(False)
            return

        connected_line_ids = {
            seg.line_id
            for seg in self._map_data.segments
            if station.id in seg.station_ids
        }
        connected_lines = [
            line for line in self._map_data.lines if line.id in connected_line_ids
        ]
        if not connected_lines:
            self.stop_lines_widget.setVisible(False)
            return

        pass_set = set(station.pass_line_ids)
        for line in connected_lines:
            cb = QCheckBox(line.name)
            cb.setChecked(line.id not in pass_set)
            cb.setToolTip("チェックを外すとこの路線は通過（丸を非表示）になります")
            cb.toggled.connect(
                lambda checked, lid=line.id: self._on_station_line_stop_toggled(
                    lid, checked
                )
            )
            self.stop_lines_layout.addWidget(cb)
            self._stop_line_checkboxes[line.id] = cb
        self.stop_lines_widget.setVisible(True)

    def refresh_station_stop_lines(self) -> None:
        """Refresh stop/pass checkboxes, line station list, and individual line label list."""
        self._refresh_line_stations_list(self._current_line)
        self._rebuild_line_labels_controls(self._current_line)
        station = self._current_station
        if station is None or station.style != "circle" or self._map_data is None:
            if self._stop_line_checkboxes:
                self._rebuild_stop_lines_controls(None)
            return

        connected_line_ids = {
            seg.line_id
            for seg in self._map_data.segments
            if station.id in seg.station_ids
        }
        desired = [
            (line.id, line.name)
            for line in self._map_data.lines
            if line.id in connected_line_ids
        ]
        current = [
            (lid, cb.text()) for lid, cb in self._stop_line_checkboxes.items()
        ]
        if desired != current:
            self._rebuild_stop_lines_controls(station)

    def _on_station_line_stop_toggled(self, line_id: str, stops: bool) -> None:
        if self._current_station is None:
            return
        if stops:
            self._current_station.pass_line_ids = [
                lid for lid in self._current_station.pass_line_ids if lid != line_id
            ]
        elif line_id not in self._current_station.pass_line_ids:
            self._current_station.pass_line_ids.append(line_id)
        self.station_updated.emit(self._current_station.id)

    def _on_station_style_changed(self, index: int) -> None:
        if self._current_station is None or index < 0:
            return
        style = self.station_style_combo.itemData(index)
        if isinstance(style, str):
            self._current_station.style = style
            self.station_name_edit.setEnabled(style != "waypoint")
            self.station_sub_name_edit.setEnabled(style != "waypoint")
            self.station_sub_pos_combo.setEnabled(
                style == "circle"
                or (
                    style == "stadium"
                    and self._current_station.sub_label_placement == "outside"
                )
            )
            self.station_sub_offset_x_spin.setEnabled(style != "waypoint")
            self.station_sub_offset_y_spin.setEnabled(style != "waypoint")
            self.label_pos_combo.setEnabled(style == "circle")
            self.station_label_dist_spin.setEnabled(style == "circle")
            self.station_label_angle_spin.setEnabled(style == "circle")
            self.label_angle_presets_widget.setEnabled(style == "circle")
            self.stadium_options_widget.setVisible(style == "stadium")
            self._rebuild_stop_lines_controls(self._current_station)
            self.station_updated.emit(self._current_station.id)

    def _on_stadium_size_changed(self, _value: int) -> None:
        if self._current_station is None:
            return
        self._current_station.stadium_width = float(self.stadium_width_spin.value())
        self._current_station.stadium_height = float(self.stadium_height_spin.value())
        self.station_updated.emit(self._current_station.id)

    def _on_stadium_offset_changed(self, _value: int) -> None:
        if self._current_station is None:
            return
        self._current_station.stadium_offset_x = float(self.stadium_offset_x_spin.value())
        self._current_station.stadium_offset_y = float(self.stadium_offset_y_spin.value())
        self.station_updated.emit(self._current_station.id)

    def _on_stadium_offset_reset(self) -> None:
        if self._current_station is None:
            return
        self.stadium_offset_x_spin.blockSignals(True)
        self.stadium_offset_y_spin.blockSignals(True)
        try:
            self.stadium_offset_x_spin.setValue(0)
            self.stadium_offset_y_spin.setValue(0)
        finally:
            self.stadium_offset_x_spin.blockSignals(False)
            self.stadium_offset_y_spin.blockSignals(False)
        self._current_station.stadium_offset_x = 0.0
        self._current_station.stadium_offset_y = 0.0
        self.station_updated.emit(self._current_station.id)

    def _on_stadium_angle_changed(self, value: int) -> None:
        if self._current_station is None:
            return
        self._current_station.stadium_angle = float(value)
        self.station_updated.emit(self._current_station.id)

    def _on_stadium_text_rotate_toggled(self, checked: bool) -> None:
        if self._current_station is None:
            return
        self._current_station.stadium_text_rotate = checked
        self.station_updated.emit(self._current_station.id)

    def _on_station_label_pos_changed(self, index: int) -> None:
        if self._current_station is None or index < 0:
            return
        pos = self.label_pos_combo.itemData(index)
        if isinstance(pos, str):
            if pos == "auto":
                self._current_station.label_pos_manual = False
            else:
                self._current_station.label_pos = pos
                self._current_station.label_pos_manual = True
            self.station_updated.emit(self._current_station.id)

    def _on_station_label_dist_changed(self, value: int) -> None:
        if self._current_station is None:
            return
        self._current_station.label_distance_offset = float(value)
        self.station_updated.emit(self._current_station.id)

    def _on_station_label_angle_changed(self, value: int) -> None:
        if self._current_station is None:
            return
        self._current_station.label_angle = float(value)
        self.station_updated.emit(self._current_station.id)

    # --- Line slots ---

    def _refresh_line_list(self, select_line_id: str | None = None) -> None:
        self.line_list.blockSignals(True)
        self.line_list.clear()
        target_row = -1
        if self._map_data is not None:
            font = (
                QFont(self._map_data.font_family)
                if self._map_data.font_family
                else QFont()
            )
            for idx, line in enumerate(self._map_data.lines):
                item = QListWidgetItem(_color_swatch_icon(line.color), line.name)
                item.setData(Qt.ItemDataRole.UserRole, line.id)
                item.setFont(font)
                self.line_list.addItem(item)
                if line.id == select_line_id:
                    target_row = idx
        self.line_list.blockSignals(False)

        if target_row >= 0:
            self.line_list.setCurrentRow(target_row)
        elif self.line_list.count() > 0:
            self.line_list.setCurrentRow(0)
        else:
            self._set_current_line(None)
        self._update_line_order_buttons()

    def _update_line_order_buttons(self) -> None:
        row = self.line_list.currentRow()
        count = self.line_list.count()
        self.move_line_up_btn.setEnabled(row > 0)
        self.move_line_down_btn.setEnabled(0 <= row < count - 1)
        self.delete_line_btn.setEnabled(0 <= row < count)

    def _move_selected_line(self, delta: int) -> None:
        if self._map_data is None:
            return
        row = self.line_list.currentRow()
        new_row = row + delta
        if row < 0 or new_row < 0 or new_row >= len(self._map_data.lines):
            return
        lines = self._map_data.lines
        lines[row], lines[new_row] = lines[new_row], lines[row]
        moved_id = lines[new_row].id
        self._refresh_line_list(select_line_id=moved_id)
        self.lines_reordered.emit()

    def _on_line_selection_changed(
        self, current: QListWidgetItem | None, _previous: QListWidgetItem | None
    ) -> None:
        self._update_line_order_buttons()
        if current is None or self._map_data is None:
            self._set_current_line(None)
            return
        line_id = current.data(Qt.ItemDataRole.UserRole)
        line = self._map_data.get_line(line_id) if isinstance(line_id, str) else None
        self._set_current_line(line)
        if line is not None:
            self.active_line_changed.emit(line.id)

    def _set_current_line(self, line: Line | None) -> None:
        self._current_line = line
        self.line_editor_widget.setEnabled(line is not None)

        self.line_name_edit.blockSignals(True)
        self.line_show_name_check.blockSignals(True)
        self.line_label_text_color_edit.blockSignals(True)
        self.line_label_bg_color_edit.blockSignals(True)
        self.line_label_border_color_edit.blockSignals(True)
        self.line_station_label_pos_combo.blockSignals(True)
        self.line_color_edit.blockSignals(True)
        self.line_width_spin.blockSignals(True)
        self.line_style_combo.blockSignals(True)
        self.line_cap_combo.blockSignals(True)
        self.line_border_color_edit.blockSignals(True)
        self.line_side_border_spin.blockSignals(True)
        self.line_end_border_spin.blockSignals(True)
        try:
            if line is None:
                self.line_name_edit.clear()
                self.line_show_name_check.setChecked(True)
                self.line_label_text_color_edit.clear()
                self.line_label_bg_color_edit.clear()
                self.line_label_border_color_edit.clear()
                self.line_station_label_pos_combo.setCurrentIndex(0)
                self.line_color_edit.clear()
                self.line_width_spin.setValue(20)
                self.line_style_combo.setCurrentIndex(0)
                self.line_cap_combo.setCurrentIndex(0)
                self.line_border_color_edit.clear()
                self.line_side_border_spin.setValue(1)
                self.line_end_border_spin.setValue(2)
                self.line_color_btn.setStyleSheet("")
                self.line_border_color_btn.setStyleSheet("")
                self.line_label_text_color_btn.setStyleSheet("")
                self.line_label_bg_color_btn.setStyleSheet("")
                self.line_label_border_color_btn.setStyleSheet("")
            else:
                self.line_name_edit.setText(line.name)
                self.line_show_name_check.setChecked(line.show_name)
                self.line_label_text_color_edit.setText(line.label_text_color)
                self.line_label_bg_color_edit.setText(line.label_bg_color)
                self.line_label_border_color_edit.setText(line.label_border_color)
                pos_idx = self.line_station_label_pos_combo.findData(
                    line.station_label_pos
                )
                self.line_station_label_pos_combo.setCurrentIndex(max(0, pos_idx))
                self.line_color_edit.setText(line.color)
                self.line_width_spin.setValue(line.width)
                style_idx = self.line_style_combo.findData(line.line_style)
                self.line_style_combo.setCurrentIndex(max(0, style_idx))
                cap_idx = self.line_cap_combo.findData(line.cap_style)
                self.line_cap_combo.setCurrentIndex(max(0, cap_idx))
                self.line_border_color_edit.setText(line.border_color)
                self.line_side_border_spin.setValue(line.side_border_width)
                self.line_end_border_spin.setValue(line.end_border_width)
                self._apply_button_color(self.line_color_btn, line.color)
                self._apply_button_color(self.line_border_color_btn, line.border_color)
                self._apply_button_color(
                    self.line_label_text_color_btn, line.label_text_color
                )
                self._apply_button_color(
                    self.line_label_bg_color_btn, line.label_bg_color
                )
                self._apply_button_color(
                    self.line_label_border_color_btn,
                    line.label_border_color or line.color,
                )
        finally:
            self.line_name_edit.blockSignals(False)
            self.line_show_name_check.blockSignals(False)
            self.line_label_text_color_edit.blockSignals(False)
            self.line_label_bg_color_edit.blockSignals(False)
            self.line_label_border_color_edit.blockSignals(False)
            self.line_station_label_pos_combo.blockSignals(False)
            self.line_color_edit.blockSignals(False)
            self.line_width_spin.blockSignals(False)
            self.line_style_combo.blockSignals(False)
            self.line_cap_combo.blockSignals(False)
            self.line_border_color_edit.blockSignals(False)
            self.line_side_border_spin.blockSignals(False)
            self.line_end_border_spin.blockSignals(False)
        self._refresh_line_stations_list(line)
        self._rebuild_line_labels_controls(line)

    def _rebuild_line_labels_controls(self, line: Line | None) -> None:
        """Build per-label visibility checkboxes and remove buttons for the selected line."""
        while self.line_labels_rows_layout.count():
            item = self.line_labels_rows_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        if line is None or self._map_data is None:
            self.add_line_label_btn.setEnabled(False)
            return

        segs = [seg for seg in self._map_data.segments if seg.line_id == line.id]
        self.add_line_label_btn.setEnabled(bool(segs))
        if not segs:
            return

        label_num = 0
        for seg in segs:
            label_num += 1
            st_a = self._map_data.get_station(seg.from_station_id)
            st_b = self._map_data.get_station(seg.to_station_id)
            name_a = (st_a.name or st_a.id) if st_a is not None else seg.from_station_id
            name_b = (st_b.name or st_b.id) if st_b is not None else seg.to_station_id

            cb = QCheckBox(tr("lbl_line_label_item", num=label_num, a=name_a, b=name_b))
            cb.setChecked(bool(seg.show_label))
            cb.toggled.connect(
                lambda checked, sid=seg.id: self._on_segment_primary_label_toggled(
                    sid, checked
                )
            )
            self.line_labels_rows_layout.addWidget(cb)

            for e_idx, extra in enumerate(seg.extra_labels):
                label_num += 1
                row_widget = QWidget()
                row_layout = QHBoxLayout(row_widget)
                row_layout.setContentsMargins(0, 0, 0, 0)
                row_layout.setSpacing(4)

                ecb = QCheckBox(tr("lbl_line_label_extra", num=label_num))
                ecb.setChecked(bool(extra.visible))
                ecb.toggled.connect(
                    lambda checked, sid=seg.id, idx=e_idx: self._on_segment_extra_label_toggled(
                        sid, idx, checked
                    )
                )
                del_btn = QPushButton("×")
                del_btn.setFixedWidth(24)
                del_btn.clicked.connect(
                    lambda _checked=False, sid=seg.id, idx=e_idx: self._on_remove_extra_line_label(
                        sid, idx
                    )
                )
                row_layout.addWidget(ecb, 1)
                row_layout.addWidget(del_btn)
                self.line_labels_rows_layout.addWidget(row_widget)

    def _on_segment_primary_label_toggled(self, seg_id: str, checked: bool) -> None:
        if self._map_data is None or self._current_line is None:
            return
        seg = self._map_data.get_segment(seg_id)
        if seg is None:
            return
        seg.show_label = checked
        self.line_updated.emit(self._current_line.id)

    def _on_segment_extra_label_toggled(
        self, seg_id: str, extra_idx: int, checked: bool
    ) -> None:
        if self._map_data is None or self._current_line is None:
            return
        seg = self._map_data.get_segment(seg_id)
        if seg is None or not (0 <= extra_idx < len(seg.extra_labels)):
            return
        seg.extra_labels[extra_idx].visible = checked
        self.line_updated.emit(self._current_line.id)

    def _on_add_line_label_clicked(self) -> None:
        if self._map_data is None or self._current_line is None:
            return
        segs = [
            seg for seg in self._map_data.segments if seg.line_id == self._current_line.id
        ]
        if not segs:
            return
        target = segs[0]
        step = len(target.extra_labels) + 1
        target.extra_labels.append(
            ExtraLineLabel(
                offset_x=target.label_offset_x + 40.0 * step,
                offset_y=target.label_offset_y + 30.0 * step,
                visible=True,
            )
        )
        self._rebuild_line_labels_controls(self._current_line)
        self.line_updated.emit(self._current_line.id)

    def _on_remove_extra_line_label(self, seg_id: str, extra_idx: int) -> None:
        if self._map_data is None or self._current_line is None:
            return
        seg = self._map_data.get_segment(seg_id)
        if seg is None or not (0 <= extra_idx < len(seg.extra_labels)):
            return
        seg.extra_labels.pop(extra_idx)
        self._rebuild_line_labels_controls(self._current_line)
        self.line_updated.emit(self._current_line.id)

    def _refresh_line_stations_list(self, line: Line | None) -> None:
        """Populate the station list belonging to the currently selected line."""
        self.line_stations_list.blockSignals(True)
        self.line_stations_list.clear()
        station_count = 0
        try:
            if line is not None and self._map_data is not None:
                seen: set[str] = set()
                ordered_ids: list[str] = []
                for seg in self._map_data.segments:
                    if seg.line_id != line.id:
                        continue
                    for sid in seg.station_ids:
                        if sid not in seen:
                            seen.add(sid)
                            ordered_ids.append(sid)

                selected_id = (
                    self._current_station.id
                    if self._current_station is not None
                    else None
                )
                for sid in ordered_ids:
                    st = self._map_data.get_station(sid)
                    if st is None:
                        continue
                    if st.style == "waypoint":
                        label = f"{tr('tag_waypoint')} {st.id}"
                    else:
                        station_count += 1
                        label = st.name or st.id
                        if st.sub_name.strip():
                            label = f"{label} ({st.sub_name.strip()})"
                        if line.id in st.pass_line_ids:
                            label = f"{label} {tr('tag_pass')}"
                    item = QListWidgetItem(label)
                    item.setData(Qt.ItemDataRole.UserRole, st.id)
                    self.line_stations_list.addItem(item)
                    if st.id == selected_id:
                        self.line_stations_list.setCurrentItem(item)
        finally:
            self.line_stations_list.blockSignals(False)
        self.line_stations_label.setText(tr("lbl_line_stations", count=station_count))

    def _sync_line_stations_selection(self, station_id: str | None) -> None:
        """Highlight the given station in the line's station list without re-emitting."""
        self.line_stations_list.blockSignals(True)
        try:
            if station_id is None:
                self.line_stations_list.clearSelection()
                self.line_stations_list.setCurrentRow(-1)
                return
            for row in range(self.line_stations_list.count()):
                item = self.line_stations_list.item(row)
                if item is not None and item.data(Qt.ItemDataRole.UserRole) == station_id:
                    self.line_stations_list.setCurrentRow(row)
                    return
            self.line_stations_list.clearSelection()
            self.line_stations_list.setCurrentRow(-1)
        finally:
            self.line_stations_list.blockSignals(False)

    def _on_line_station_item_clicked(self, item: QListWidgetItem) -> None:
        station_id = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(station_id, str):
            self.station_pick_requested.emit(station_id)

    @staticmethod
    def _apply_button_color(button: QPushButton, hex_color: str) -> None:
        color = QColor(hex_color)
        if color.isValid():
            text_color = "#FFFFFF" if color.lightness() < 128 else "#111827"
            button.setStyleSheet(
                f"background-color: {color.name()}; color: {text_color};"
            )
        else:
            button.setStyleSheet("")

    def _on_add_line_clicked(self) -> None:
        if self._map_data is None:
            return
        line_id = self._map_data.next_line_id()
        num = line_id.removeprefix("line_")
        color = DEFAULT_LINE_COLORS[len(self._map_data.lines) % len(DEFAULT_LINE_COLORS)]
        new_line = Line(
            id=line_id,
            name=f"路線{num}",
            color=color,
            width=20,
            side_border_width=1,
            end_border_width=2,
        )
        self._map_data.lines.append(new_line)
        self._refresh_line_list(select_line_id=new_line.id)
        self.line_added.emit(new_line)

    def _on_delete_line_clicked(self) -> None:
        self.delete_selected_line(confirm=True)

    def delete_selected_line(self, confirm: bool = True) -> bool:
        """Delete the currently selected line (asking confirmation if it has segments)."""
        if self._map_data is None or self._current_line is None:
            return False
        line = self._current_line
        seg_count = sum(1 for seg in self._map_data.segments if seg.line_id == line.id)
        if confirm and seg_count > 0:
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Icon.Warning)
            box.setWindowTitle(tr("dlg_del_line_title"))
            box.setText(tr("dlg_del_line_body", name=line.name, count=seg_count))
            del_btn = box.addButton(tr("btn_delete"), QMessageBox.ButtonRole.DestructiveRole)
            cancel_btn = box.addButton(tr("btn_cancel"), QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(cancel_btn)
            box.exec()
            if box.clickedButton() is not del_btn:
                return False
        self.line_removed.emit(line.id)
        return True

    def _on_line_name_edited(self, text: str) -> None:
        if self._current_line is None:
            return
        self._current_line.name = text
        current_item = self.line_list.currentItem()
        if current_item is not None:
            current_item.setText(text)
        self.line_updated.emit(self._current_line.id)

    def _on_line_show_name_toggled(self, checked: bool) -> None:
        if self._current_line is None:
            return
        self._current_line.show_name = checked
        self.line_updated.emit(self._current_line.id)

    def _on_line_label_color_edited(self, field_name: str, text: str) -> None:
        if self._current_line is None:
            return
        stripped = text.strip()
        btn_map = {
            "label_text_color": self.line_label_text_color_btn,
            "label_bg_color": self.line_label_bg_color_btn,
            "label_border_color": self.line_label_border_color_btn,
        }
        if field_name == "label_border_color" and stripped == "":
            self._current_line.label_border_color = ""
            self._apply_button_color(btn_map[field_name], self._current_line.color)
            self.line_updated.emit(self._current_line.id)
            return
        color = QColor(stripped)
        if not color.isValid():
            return
        normalized = color.name().upper()
        setattr(self._current_line, field_name, normalized)
        self._apply_button_color(btn_map[field_name], normalized)
        self.line_updated.emit(self._current_line.id)

    def _on_pick_line_label_color(self, field_name: str, dialog_title: str) -> None:
        if self._current_line is None:
            return
        current_val = getattr(self._current_line, field_name)
        initial = QColor(current_val or self._current_line.color)
        chosen = QColorDialog.getColor(initial, self, dialog_title)
        if not chosen.isValid():
            return
        hex_color = chosen.name().upper()
        widget_map = {
            "label_text_color": (
                self.line_label_text_color_edit,
                self.line_label_text_color_btn,
            ),
            "label_bg_color": (
                self.line_label_bg_color_edit,
                self.line_label_bg_color_btn,
            ),
            "label_border_color": (
                self.line_label_border_color_edit,
                self.line_label_border_color_btn,
            ),
        }
        edit, btn = widget_map[field_name]
        edit.blockSignals(True)
        edit.setText(hex_color)
        edit.blockSignals(False)
        setattr(self._current_line, field_name, hex_color)
        self._apply_button_color(btn, hex_color)
        self.line_updated.emit(self._current_line.id)

    def _on_line_station_label_pos_changed(self, index: int) -> None:
        if self._current_line is None or index < 0:
            return
        pos = self.line_station_label_pos_combo.itemData(index)
        if isinstance(pos, str):
            self._current_line.station_label_pos = pos
            self.line_updated.emit(self._current_line.id)

    def _on_line_color_edited(self, text: str) -> None:
        if self._current_line is None:
            return
        color = QColor(text.strip())
        if not color.isValid():
            return
        normalized = color.name().upper()
        self._current_line.color = normalized
        self._apply_button_color(self.line_color_btn, normalized)
        current_item = self.line_list.currentItem()
        if current_item is not None:
            current_item.setIcon(_color_swatch_icon(normalized))
        self.line_updated.emit(self._current_line.id)

    def _on_pick_color_clicked(self) -> None:
        if self._current_line is None:
            return
        initial = QColor(self._current_line.color)
        chosen = QColorDialog.getColor(initial, self, "路線カラーを選択")
        if not chosen.isValid():
            return
        hex_color = chosen.name().upper()
        self.line_color_edit.blockSignals(True)
        self.line_color_edit.setText(hex_color)
        self.line_color_edit.blockSignals(False)
        self._current_line.color = hex_color
        self._apply_button_color(self.line_color_btn, hex_color)
        current_item = self.line_list.currentItem()
        if current_item is not None:
            current_item.setIcon(_color_swatch_icon(hex_color))
        self.line_updated.emit(self._current_line.id)

    def _on_line_width_changed(self, value: int) -> None:
        if self._current_line is None:
            return
        self._current_line.width = int(value)
        self.line_updated.emit(self._current_line.id)

    def _on_line_cap_changed(self, index: int) -> None:
        if self._current_line is None or index < 0:
            return
        cap_style = self.line_cap_combo.itemData(index)
        if isinstance(cap_style, str):
            self._current_line.cap_style = cap_style
            self.line_updated.emit(self._current_line.id)

    def _on_line_style_changed(self, index: int) -> None:
        if self._current_line is None or index < 0:
            return
        line_style = self.line_style_combo.itemData(index)
        if isinstance(line_style, str):
            self._current_line.line_style = line_style
            self.line_updated.emit(self._current_line.id)

    def _on_line_border_color_edited(self, text: str) -> None:
        if self._current_line is None:
            return
        color = QColor(text.strip())
        if not color.isValid():
            return
        normalized = color.name().upper()
        self._current_line.border_color = normalized
        self._apply_button_color(self.line_border_color_btn, normalized)
        self.line_updated.emit(self._current_line.id)

    def _on_pick_border_color_clicked(self) -> None:
        if self._current_line is None:
            return
        initial = QColor(self._current_line.border_color)
        chosen = QColorDialog.getColor(initial, self, "縁取りカラーを選択")
        if not chosen.isValid():
            return
        hex_color = chosen.name().upper()
        self.line_border_color_edit.blockSignals(True)
        self.line_border_color_edit.setText(hex_color)
        self.line_border_color_edit.blockSignals(False)
        self._current_line.border_color = hex_color
        self._apply_button_color(self.line_border_color_btn, hex_color)
        self.line_updated.emit(self._current_line.id)

    def _on_line_side_border_changed(self, value: int) -> None:
        if self._current_line is None:
            return
        self._current_line.side_border_width = int(value)
        self.line_updated.emit(self._current_line.id)

    def _on_line_end_border_changed(self, value: int) -> None:
        if self._current_line is None:
            return
        self._current_line.end_border_width = int(value)
        self.line_updated.emit(self._current_line.id)

    # --- Legend slots ---

    def refresh_legend_controls(self, select_line_id: str | None = None) -> None:
        if self._map_data is None:
            return
        legend = self._map_data.legend
        self.legend_visible_check.blockSignals(True)
        self.legend_title_edit.blockSignals(True)
        self.legend_title_font_size_spin.blockSignals(True)
        self.legend_title_custom_font_check.blockSignals(True)
        self.legend_title_font_combo.blockSignals(True)
        self.legend_font_size_spin.blockSignals(True)
        self.legend_custom_font_check.blockSignals(True)
        self.legend_font_combo.blockSignals(True)
        self.legend_shape_combo.blockSignals(True)
        self.legend_border_check.blockSignals(True)
        self.legend_width_spin.blockSignals(True)
        self.legend_height_spin.blockSignals(True)
        self.legend_order_list.blockSignals(True)
        try:
            self.legend_visible_check.setChecked(legend.visible)
            self.legend_title_edit.setText(legend.title)
            self.legend_title_font_size_spin.setValue(
                int(legend.title_font_size) if legend.title_font_size > 0 else 7
            )
            has_custom_title_font = bool(legend.title_font_family)
            self.legend_title_custom_font_check.setChecked(has_custom_title_font)
            self.legend_title_font_combo.setEnabled(has_custom_title_font)
            tfam = (
                legend.title_font_family
                or legend.font_family
                or self._map_data.font_family
            )
            self.legend_title_font_combo.setCurrentFont(QFont(tfam) if tfam else QFont())
            self.legend_font_size_spin.setValue(int(legend.font_size))
            has_custom_font = bool(legend.font_family)
            self.legend_custom_font_check.setChecked(has_custom_font)
            self.legend_font_combo.setEnabled(has_custom_font)
            fam = legend.font_family or self._map_data.font_family
            self.legend_font_combo.setCurrentFont(QFont(fam) if fam else QFont())
            shape_idx = self.legend_shape_combo.findData(legend.swatch_shape)
            self.legend_shape_combo.setCurrentIndex(max(0, shape_idx))
            self.legend_border_check.setChecked(legend.show_border)
            self.legend_width_spin.setValue(int(round(legend.width)))
            self.legend_height_spin.setValue(int(round(legend.height)))

            if select_line_id is None and self.legend_order_list.currentItem() is not None:
                select_line_id = self.legend_order_list.currentItem().data(
                    Qt.ItemDataRole.UserRole
                )

            self.legend_order_list.clear()
            hidden = set(legend.hidden_line_ids)
            ordered = self._map_data.ordered_legend_lines()
            target_row = -1
            for idx, line in enumerate(ordered):
                item = QListWidgetItem(_color_swatch_icon(line.color), line.name)
                item.setData(Qt.ItemDataRole.UserRole, line.id)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(
                    Qt.CheckState.Unchecked
                    if line.id in hidden
                    else Qt.CheckState.Checked
                )
                self.legend_order_list.addItem(item)
                if line.id == select_line_id:
                    target_row = idx
            if target_row >= 0:
                self.legend_order_list.setCurrentRow(target_row)
            elif self.legend_order_list.count() > 0:
                self.legend_order_list.setCurrentRow(0)
        finally:
            self.legend_visible_check.blockSignals(False)
            self.legend_title_edit.blockSignals(False)
            self.legend_title_font_size_spin.blockSignals(False)
            self.legend_title_custom_font_check.blockSignals(False)
            self.legend_title_font_combo.blockSignals(False)
            self.legend_font_size_spin.blockSignals(False)
            self.legend_custom_font_check.blockSignals(False)
            self.legend_font_combo.blockSignals(False)
            self.legend_shape_combo.blockSignals(False)
            self.legend_border_check.blockSignals(False)
            self.legend_width_spin.blockSignals(False)
            self.legend_height_spin.blockSignals(False)
            self.legend_order_list.blockSignals(False)
        self._update_legend_order_buttons()

    def _update_legend_order_buttons(self) -> None:
        row = self.legend_order_list.currentRow()
        count = self.legend_order_list.count()
        self.legend_move_up_btn.setEnabled(row > 0)
        self.legend_move_down_btn.setEnabled(0 <= row < count - 1)

    def _move_legend_line(self, delta: int) -> None:
        if self._map_data is None:
            return
        row = self.legend_order_list.currentRow()
        new_row = row + delta
        ordered_ids = [line.id for line in self._map_data.ordered_legend_lines()]
        if row < 0 or new_row < 0 or new_row >= len(ordered_ids):
            return
        ordered_ids[row], ordered_ids[new_row] = ordered_ids[new_row], ordered_ids[row]
        self._map_data.legend.line_order = ordered_ids
        self.refresh_legend_controls(select_line_id=ordered_ids[new_row])
        self.legend_updated.emit()

    def _on_legend_item_check_changed(self, item: QListWidgetItem) -> None:
        if self._map_data is None:
            return
        lid = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(lid, str):
            return
        hidden = [x for x in self._map_data.legend.hidden_line_ids if x != lid]
        if item.checkState() != Qt.CheckState.Checked:
            hidden.append(lid)
        self._map_data.legend.hidden_line_ids = hidden
        self.legend_updated.emit()

    def _on_legend_visible_toggled(self, checked: bool) -> None:
        if self._map_data is None:
            return
        self._map_data.legend.visible = checked
        self.legend_updated.emit()

    def _on_legend_title_edited(self, text: str) -> None:
        if self._map_data is None:
            return
        self._map_data.legend.title = text
        self.legend_updated.emit()

    def _on_legend_title_font_size_changed(self, value: int) -> None:
        if self._map_data is None:
            return
        self._map_data.legend.title_font_size = 0 if int(value) <= 7 else int(value)
        self.legend_updated.emit()

    def _on_legend_title_custom_font_toggled(self, checked: bool) -> None:
        if self._map_data is None:
            return
        self.legend_title_font_combo.setEnabled(checked)
        if checked:
            self._map_data.legend.title_font_family = (
                self.legend_title_font_combo.currentFont().family()
            )
        else:
            self._map_data.legend.title_font_family = ""
        self.legend_updated.emit()

    def _on_legend_title_font_changed(self, font: QFont) -> None:
        if (
            self._map_data is None
            or not self.legend_title_custom_font_check.isChecked()
        ):
            return
        self._map_data.legend.title_font_family = font.family()
        self.legend_updated.emit()

    def _on_legend_font_size_changed(self, value: int) -> None:
        if self._map_data is None:
            return
        self._map_data.legend.font_size = int(value)
        self.legend_updated.emit()

    def _on_legend_custom_font_toggled(self, checked: bool) -> None:
        if self._map_data is None:
            return
        self.legend_font_combo.setEnabled(checked)
        if checked:
            self._map_data.legend.font_family = (
                self.legend_font_combo.currentFont().family()
            )
        else:
            self._map_data.legend.font_family = ""
        self.legend_updated.emit()

    def _on_legend_font_changed(self, font: QFont) -> None:
        if self._map_data is None or not self.legend_custom_font_check.isChecked():
            return
        self._map_data.legend.font_family = font.family()
        self.legend_updated.emit()

    def _on_legend_shape_changed(self, index: int) -> None:
        if self._map_data is None or index < 0:
            return
        shape = self.legend_shape_combo.itemData(index)
        if isinstance(shape, str):
            self._map_data.legend.swatch_shape = shape
            self.legend_updated.emit()

    def _on_legend_border_toggled(self, checked: bool) -> None:
        if self._map_data is None:
            return
        self._map_data.legend.show_border = checked
        self.legend_updated.emit()

    def _on_legend_size_changed(self, _value: int) -> None:
        if self._map_data is None:
            return
        self._map_data.legend.width = float(self.legend_width_spin.value())
        self._map_data.legend.height = float(self.legend_height_spin.value())
        self.legend_updated.emit()

    # --- Free text annotation slots ---

    def set_text_box(self, text_box: TextBox | None) -> None:
        """Display the given TextBox in the inspector, or disable if None."""
        self._current_text = text_box
        self.text_section.set_content_enabled(text_box is not None)
        if text_box is not None and not self.text_section.toggle_btn.isChecked():
            self.text_section.toggle_btn.setChecked(True)

        self.text_content_edit.blockSignals(True)
        self.text_font_combo.blockSignals(True)
        self.text_font_size_spin.blockSignals(True)
        self.text_bold_check.blockSignals(True)
        self.text_color_edit.blockSignals(True)
        self.text_x_spin.blockSignals(True)
        self.text_y_spin.blockSignals(True)
        try:
            if text_box is None:
                self.text_content_edit.clear()
                self.text_font_size_spin.setValue(24)
                self.text_bold_check.setChecked(False)
                self.text_color_edit.clear()
                self.text_color_btn.setStyleSheet("")
                self.text_x_spin.setValue(0.0)
                self.text_y_spin.setValue(0.0)
            else:
                self.text_content_edit.setPlainText(text_box.text)
                fam = text_box.font_family or (
                    self._map_data.font_family if self._map_data is not None else ""
                )
                self.text_font_combo.setCurrentFont(QFont(fam) if fam else QFont())
                self.text_font_size_spin.setValue(int(text_box.font_size))
                self.text_bold_check.setChecked(bool(text_box.bold))
                self.text_color_edit.setText(text_box.color)
                self._apply_button_color(self.text_color_btn, text_box.color)
                self.text_x_spin.setValue(text_box.x)
                self.text_y_spin.setValue(text_box.y)
        finally:
            self.text_content_edit.blockSignals(False)
            self.text_font_combo.blockSignals(False)
            self.text_font_size_spin.blockSignals(False)
            self.text_bold_check.blockSignals(False)
            self.text_color_edit.blockSignals(False)
            self.text_x_spin.blockSignals(False)
            self.text_y_spin.blockSignals(False)

    def refresh_text_coords(self, text_box: TextBox) -> None:
        if self._current_text is None or self._current_text.id != text_box.id:
            return
        self.text_x_spin.blockSignals(True)
        self.text_y_spin.blockSignals(True)
        try:
            self.text_x_spin.setValue(text_box.x)
            self.text_y_spin.setValue(text_box.y)
        finally:
            self.text_x_spin.blockSignals(False)
            self.text_y_spin.blockSignals(False)

    def _on_text_content_changed(self) -> None:
        if self._current_text is None:
            return
        self._current_text.text = self.text_content_edit.toPlainText()
        self.text_updated.emit(self._current_text.id)

    def _on_text_font_changed(self, font: QFont) -> None:
        if self._current_text is None:
            return
        self._current_text.font_family = font.family()
        self.text_updated.emit(self._current_text.id)

    def _on_text_font_size_changed(self, value: int) -> None:
        if self._current_text is None:
            return
        self._current_text.font_size = int(value)
        self.text_updated.emit(self._current_text.id)

    def _on_text_bold_toggled(self, checked: bool) -> None:
        if self._current_text is None:
            return
        self._current_text.bold = checked
        self.text_updated.emit(self._current_text.id)

    def _on_text_color_edited(self, text: str) -> None:
        if self._current_text is None:
            return
        color = QColor(text.strip())
        if not color.isValid():
            return
        normalized = color.name().upper()
        self._current_text.color = normalized
        self._apply_button_color(self.text_color_btn, normalized)
        self.text_updated.emit(self._current_text.id)

    def _on_pick_text_color_clicked(self) -> None:
        if self._current_text is None:
            return
        chosen = QColorDialog.getColor(
            QColor(self._current_text.color), self, "テキスト文字色を選択"
        )
        if not chosen.isValid():
            return
        hex_color = chosen.name().upper()
        self.text_color_edit.blockSignals(True)
        self.text_color_edit.setText(hex_color)
        self.text_color_edit.blockSignals(False)
        self._current_text.color = hex_color
        self._apply_button_color(self.text_color_btn, hex_color)
        self.text_updated.emit(self._current_text.id)

    def _on_text_coord_changed(self, _value: float) -> None:
        if self._current_text is None:
            return
        self._current_text.x = float(self.text_x_spin.value())
        self._current_text.y = float(self.text_y_spin.value())
        self.text_updated.emit(self._current_text.id)

    # --- Free image annotation slots ---

    def set_image_box(self, image_box: ImageBox | None) -> None:
        """Display the given ImageBox in the inspector, or disable if None."""
        self._current_image = image_box
        self.image_section.set_content_enabled(image_box is not None)
        if image_box is not None and not self.image_section.toggle_btn.isChecked():
            self.image_section.toggle_btn.setChecked(True)

        self.image_width_spin.blockSignals(True)
        self.image_height_spin.blockSignals(True)
        self.image_opacity_spin.blockSignals(True)
        self.image_rotation_spin.blockSignals(True)
        self.image_layer_combo.blockSignals(True)
        self.image_x_spin.blockSignals(True)
        self.image_y_spin.blockSignals(True)
        try:
            if image_box is None:
                self.image_path_edit.clear()
                self.image_width_spin.setValue(200)
                self.image_height_spin.setValue(200)
                self.image_opacity_spin.setValue(100)
                self.image_rotation_spin.setValue(0)
                self.image_layer_combo.setCurrentIndex(0)
                self.image_x_spin.setValue(0.0)
                self.image_y_spin.setValue(0.0)
            else:
                self.image_path_edit.setText(image_box.path)
                self.image_width_spin.setValue(int(round(image_box.width)))
                self.image_height_spin.setValue(int(round(image_box.height)))
                self.image_opacity_spin.setValue(int(round(image_box.opacity * 100.0)))
                self.image_rotation_spin.setValue(int(round(image_box.rotation)))
                layer_idx = self.image_layer_combo.findData(image_box.layer)
                self.image_layer_combo.setCurrentIndex(max(0, layer_idx))
                self.image_x_spin.setValue(image_box.x)
                self.image_y_spin.setValue(image_box.y)
        finally:
            self.image_width_spin.blockSignals(False)
            self.image_height_spin.blockSignals(False)
            self.image_opacity_spin.blockSignals(False)
            self.image_rotation_spin.blockSignals(False)
            self.image_layer_combo.blockSignals(False)
            self.image_x_spin.blockSignals(False)
            self.image_y_spin.blockSignals(False)

    def refresh_image_coords(self, image_box: ImageBox) -> None:
        if self._current_image is None or self._current_image.id != image_box.id:
            return
        self.image_x_spin.blockSignals(True)
        self.image_y_spin.blockSignals(True)
        try:
            self.image_x_spin.setValue(image_box.x)
            self.image_y_spin.setValue(image_box.y)
        finally:
            self.image_x_spin.blockSignals(False)
            self.image_y_spin.blockSignals(False)

    def _on_browse_image_clicked(self) -> None:
        if self._current_image is None:
            return
        file_name, _ = QFileDialog.getOpenFileName(
            self,
            "画像ファイルを選択",
            self._current_image.path,
            "Image Files (*.png *.jpg *.jpeg *.bmp *.webp *.svg);;All Files (*)",
        )
        if not file_name:
            return
        self._current_image.path = file_name
        self.image_path_edit.setText(file_name)
        self.image_updated.emit(self._current_image.id)

    def _on_image_width_changed(self, value: int) -> None:
        if self._current_image is None:
            return
        old_w = max(1.0, float(self._current_image.width))
        new_w = float(value)
        self._current_image.width = new_w
        if self.image_keep_aspect_check.isChecked():
            new_h = max(10.0, min(4000.0, float(self._current_image.height) * (new_w / old_w)))
            self._current_image.height = new_h
            self.image_height_spin.blockSignals(True)
            self.image_height_spin.setValue(int(round(new_h)))
            self.image_height_spin.blockSignals(False)
        self.image_updated.emit(self._current_image.id)

    def _on_image_height_changed(self, value: int) -> None:
        if self._current_image is None:
            return
        old_h = max(1.0, float(self._current_image.height))
        new_h = float(value)
        self._current_image.height = new_h
        if self.image_keep_aspect_check.isChecked():
            new_w = max(10.0, min(4000.0, float(self._current_image.width) * (new_h / old_h)))
            self._current_image.width = new_w
            self.image_width_spin.blockSignals(True)
            self.image_width_spin.setValue(int(round(new_w)))
            self.image_width_spin.blockSignals(False)
        self.image_updated.emit(self._current_image.id)

    def _on_image_opacity_changed(self, value: int) -> None:
        if self._current_image is None:
            return
        self._current_image.opacity = max(0.05, min(1.0, float(value) / 100.0))
        self.image_updated.emit(self._current_image.id)

    def _on_image_rotation_changed(self, value: int) -> None:
        if self._current_image is None:
            return
        self._current_image.rotation = float(value)
        self.image_updated.emit(self._current_image.id)

    def _on_image_layer_changed(self, index: int) -> None:
        if self._current_image is None or index < 0:
            return
        layer = self.image_layer_combo.itemData(index)
        if isinstance(layer, str):
            self._current_image.layer = layer
            self.image_updated.emit(self._current_image.id)

    def _on_image_coord_changed(self, _value: float) -> None:
        if self._current_image is None:
            return
        self._current_image.x = float(self.image_x_spin.value())
        self._current_image.y = float(self.image_y_spin.value())
        self.image_updated.emit(self._current_image.id)
