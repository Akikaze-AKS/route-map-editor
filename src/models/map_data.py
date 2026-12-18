"""Data structures for route maps and JSON dict conversion."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

VALID_LABEL_POSITIONS: tuple[str, ...] = (
    "top",
    "bottom",
    "left",
    "right",
    "top_left",
    "top_right",
    "bottom_left",
    "bottom_right",
)
VALID_LINE_LABEL_POSITIONS: tuple[str, ...] = ("auto", *VALID_LABEL_POSITIONS)
VALID_SUB_LABEL_POSITIONS: tuple[str, ...] = ("bottom", "top", "left", "right")
VALID_STADIUM_SUB_PLACEMENTS: tuple[str, ...] = ("outside", "inside")
VALID_CAP_STYLES: tuple[str, ...] = ("round", "square")
VALID_LINE_STYLES: tuple[str, ...] = (
    "solid",
    "diagonal_stripe",
    "stripe",
    "double",
    "dashed",
)
VALID_STATION_STYLES: tuple[str, ...] = ("circle", "stadium", "waypoint")
THEMED_STATION_STYLES: tuple[str, ...] = ("circle", "stadium")
VALID_LEGEND_SHAPES: tuple[str, ...] = ("line", "rect", "rounded", "circle")
VALID_IMAGE_LAYERS: tuple[str, ...] = ("back", "front")


def _clean_number(value: float) -> int | float:
    """Return int if the float has no fractional part, otherwise float."""
    as_float = float(value)
    return int(as_float) if as_float.is_integer() else as_float


def _next_prefixed_id(existing_ids: list[str], prefix: str) -> str:
    """Generate the next sequential ID for a given prefix (e.g., 'st_3')."""
    max_num = 0
    for item_id in existing_ids:
        if item_id.startswith(prefix):
            suffix = item_id[len(prefix) :]
            if suffix.isdigit():
                max_num = max(max_num, int(suffix))
    return f"{prefix}{max_num + 1}"


@dataclass
class CanvasSettings:
    """Canvas display and snapping settings."""

    grid_size: int = 20

    def to_dict(self) -> dict[str, Any]:
        return {"grid_size": int(self.grid_size)}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CanvasSettings:
        return cls(grid_size=int(data.get("grid_size", 20)))


@dataclass
class StationStyleTheme:
    """Bulk color settings for a station rendering style."""

    fill_color: str = "#FFFFFF"
    border_color: str = "#000000"
    text_color: str = "#000000"

    def is_default(self, style: str = "circle") -> bool:
        expected = default_station_theme(style)
        return (
            self.fill_color.upper() == expected.fill_color.upper()
            and self.border_color.upper() == expected.border_color.upper()
            and self.text_color.upper() == expected.text_color.upper()
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "fill_color": self.fill_color,
            "border_color": self.border_color,
            "text_color": self.text_color,
        }

    @classmethod
    def from_dict(
        cls, data: dict[str, Any], style: str = "circle"
    ) -> StationStyleTheme:
        base = default_station_theme(style)
        return cls(
            fill_color=str(data.get("fill_color", base.fill_color)),
            border_color=str(data.get("border_color", base.border_color)),
            text_color=str(data.get("text_color", base.text_color)),
        )


def default_station_theme(style: str) -> StationStyleTheme:
    """Return the default color theme for a given station style."""
    if style == "stadium":
        return StationStyleTheme(
            fill_color="#000000",
            border_color="#000000",
            text_color="#FFFFFF",
        )
    return StationStyleTheme(
        fill_color="#FFFFFF",
        border_color="#000000",
        text_color="#000000",
    )


def _default_station_styles() -> dict[str, StationStyleTheme]:
    return {style: default_station_theme(style) for style in THEMED_STATION_STYLES}


@dataclass
class Line:
    """A transit line with display styling."""

    id: str
    name: str
    color: str = "#0072BC"
    width: int = 20
    cap_style: str = "square"
    line_style: str = "solid"
    border_color: str = "#000000"
    side_border_width: int = 1
    end_border_width: int = 2
    show_name: bool = True
    station_label_pos: str = "auto"
    label_text_color: str = "#111827"
    label_bg_color: str = "#FFFFFF"
    label_border_color: str = ""

    def __post_init__(self) -> None:
        if self.cap_style not in VALID_CAP_STYLES:
            self.cap_style = "square"
        if self.line_style not in VALID_LINE_STYLES:
            self.line_style = "solid"
        if self.station_label_pos not in VALID_LINE_LABEL_POSITIONS:
            self.station_label_pos = "auto"
        self.width = max(1, int(self.width))
        self.side_border_width = max(0, int(self.side_border_width))
        self.end_border_width = max(0, int(self.end_border_width))

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "id": self.id,
            "name": self.name,
            "color": self.color,
            "width": int(self.width),
        }
        if self.cap_style != "square":
            result["cap_style"] = self.cap_style
        if self.line_style != "solid":
            result["line_style"] = self.line_style
        if (
            self.side_border_width != 1
            or self.end_border_width != 2
            or self.border_color.upper() != "#000000"
        ):
            result["border_color"] = self.border_color
            result["side_border_width"] = int(self.side_border_width)
            result["end_border_width"] = int(self.end_border_width)
        if not self.show_name:
            result["show_name"] = False
        if self.station_label_pos != "auto":
            result["station_label_pos"] = self.station_label_pos
        if self.label_text_color.upper() != "#111827":
            result["label_text_color"] = self.label_text_color
        if self.label_bg_color.upper() != "#FFFFFF":
            result["label_bg_color"] = self.label_bg_color
        if self.label_border_color:
            result["label_border_color"] = self.label_border_color
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Line:
        return cls(
            id=str(data["id"]),
            name=str(data["name"]),
            color=str(data.get("color", "#0072BC")),
            width=int(data.get("width", 20)),
            cap_style=str(data.get("cap_style", "square")),
            line_style=str(data.get("line_style", "solid")),
            border_color=str(data.get("border_color", "#000000")),
            side_border_width=int(data.get("side_border_width", 1)),
            end_border_width=int(data.get("end_border_width", 2)),
            show_name=bool(data.get("show_name", True)),
            station_label_pos=str(data.get("station_label_pos", "auto")),
            label_text_color=str(data.get("label_text_color", "#111827")),
            label_bg_color=str(data.get("label_bg_color", "#FFFFFF")),
            label_border_color=str(data.get("label_border_color", "")),
        )


@dataclass
class Station:
    """A station node (or invisible waypoint) positioned on the canvas."""

    id: str
    name: str
    x: float
    y: float
    label_pos: str = "top"
    label_pos_manual: bool = False
    label_distance_offset: float = 0.0
    label_angle: float = 0.0
    style: str = "circle"
    sub_name: str = ""
    sub_label_pos: str = "left"
    sub_label_placement: str = "outside"
    sub_label_offset_x: float = 0.0
    sub_label_offset_y: float = 0.0
    stadium_width: float = 0.0
    stadium_height: float = 0.0
    stadium_angle: float = 0.0
    stadium_text_rotate: bool = False
    stadium_offset_x: float = 0.0
    stadium_offset_y: float = 0.0
    pass_line_ids: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.label_pos not in VALID_LABEL_POSITIONS:
            self.label_pos = "top"
        if self.style not in VALID_STATION_STYLES:
            self.style = "circle"
        if self.sub_label_pos not in VALID_SUB_LABEL_POSITIONS:
            self.sub_label_pos = "left"
        if self.sub_label_placement not in VALID_STADIUM_SUB_PLACEMENTS:
            self.sub_label_placement = "outside"
        self.stadium_width = max(0.0, float(self.stadium_width))
        self.stadium_height = max(0.0, float(self.stadium_height))
        self.stadium_angle = max(-180.0, min(180.0, float(self.stadium_angle)))
        self.label_angle = max(-180.0, min(180.0, float(self.label_angle)))
        self.stadium_offset_x = float(self.stadium_offset_x)
        self.stadium_offset_y = float(self.stadium_offset_y)
        self.sub_label_offset_x = float(self.sub_label_offset_x)
        self.sub_label_offset_y = float(self.sub_label_offset_y)

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "id": self.id,
            "name": self.name,
            "x": _clean_number(self.x),
            "y": _clean_number(self.y),
            "label_pos": self.label_pos,
        }
        if self.label_pos_manual:
            result["label_pos_manual"] = True
        if self.label_distance_offset != 0.0:
            result["label_distance_offset"] = _clean_number(self.label_distance_offset)
        if self.label_angle != 0.0:
            result["label_angle"] = _clean_number(self.label_angle)
        if self.style != "circle":
            result["style"] = self.style
        if self.sub_name:
            result["sub_name"] = self.sub_name
        if self.sub_label_pos != "left":
            result["sub_label_pos"] = self.sub_label_pos
        if self.sub_label_placement != "outside":
            result["sub_label_placement"] = self.sub_label_placement
        if self.sub_label_offset_x != 0.0:
            result["sub_label_offset_x"] = _clean_number(self.sub_label_offset_x)
        if self.sub_label_offset_y != 0.0:
            result["sub_label_offset_y"] = _clean_number(self.sub_label_offset_y)
        if self.stadium_width > 0.0:
            result["stadium_width"] = _clean_number(self.stadium_width)
        if self.stadium_height > 0.0:
            result["stadium_height"] = _clean_number(self.stadium_height)
        if self.stadium_angle != 0.0:
            result["stadium_angle"] = _clean_number(self.stadium_angle)
        if self.stadium_text_rotate:
            result["stadium_text_rotate"] = True
        if self.stadium_offset_x != 0.0:
            result["stadium_offset_x"] = _clean_number(self.stadium_offset_x)
        if self.stadium_offset_y != 0.0:
            result["stadium_offset_y"] = _clean_number(self.stadium_offset_y)
        if self.pass_line_ids:
            result["pass_line_ids"] = list(self.pass_line_ids)
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Station:
        return cls(
            id=str(data["id"]),
            name=str(data["name"]),
            x=float(data["x"]),
            y=float(data["y"]),
            label_pos=str(data.get("label_pos", "top")),
            label_pos_manual=bool(data.get("label_pos_manual", False)),
            label_distance_offset=float(data.get("label_distance_offset", 0.0)),
            label_angle=float(data.get("label_angle", 0.0)),
            style=str(data.get("style", "circle")),
            sub_name=str(data.get("sub_name", "")),
            sub_label_pos=str(data.get("sub_label_pos", "left")),
            sub_label_placement=str(data.get("sub_label_placement", "outside")),
            sub_label_offset_x=float(data.get("sub_label_offset_x", 0.0)),
            sub_label_offset_y=float(data.get("sub_label_offset_y", 0.0)),
            stadium_width=float(data.get("stadium_width", 0.0)),
            stadium_height=float(data.get("stadium_height", 0.0)),
            stadium_angle=float(data.get("stadium_angle", 0.0)),
            stadium_text_rotate=bool(data.get("stadium_text_rotate", False)),
            stadium_offset_x=float(data.get("stadium_offset_x", 0.0)),
            stadium_offset_y=float(data.get("stadium_offset_y", 0.0)),
            pass_line_ids=[str(lid) for lid in data.get("pass_line_ids", [])],
        )


@dataclass
class ExtraLineLabel:
    """An additional draggable line-name label attached to a segment."""

    offset_x: float = 0.0
    offset_y: float = 0.0
    visible: bool = True

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "offset_x": _clean_number(self.offset_x),
            "offset_y": _clean_number(self.offset_y),
        }
        if not self.visible:
            result["visible"] = False
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ExtraLineLabel:
        return cls(
            offset_x=float(data.get("offset_x", 0.0)),
            offset_y=float(data.get("offset_y", 0.0)),
            visible=bool(data.get("visible", True)),
        )


@dataclass
class Segment:
    """A straight or curved segment connecting two or more stations on a line."""

    id: str
    line_id: str
    from_station_id: str
    to_station_id: str
    via_station_ids: list[str] = field(default_factory=list)
    label_offset_x: float = 0.0
    label_offset_y: float = 0.0
    show_label: bool = True
    extra_labels: list[ExtraLineLabel] = field(default_factory=list)

    @property
    def station_ids(self) -> list[str]:
        return [self.from_station_id, *self.via_station_ids, self.to_station_id]

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "id": self.id,
            "line_id": self.line_id,
            "from_station_id": self.from_station_id,
            "to_station_id": self.to_station_id,
        }
        if self.via_station_ids:
            result["via_station_ids"] = list(self.via_station_ids)
        if self.label_offset_x != 0.0 or self.label_offset_y != 0.0:
            result["label_offset_x"] = _clean_number(self.label_offset_x)
            result["label_offset_y"] = _clean_number(self.label_offset_y)
        if not self.show_label:
            result["show_label"] = False
        if self.extra_labels:
            result["extra_labels"] = [lbl.to_dict() for lbl in self.extra_labels]
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Segment:
        return cls(
            id=str(data["id"]),
            line_id=str(data["line_id"]),
            from_station_id=str(data["from_station_id"]),
            to_station_id=str(data["to_station_id"]),
            via_station_ids=[str(sid) for sid in data.get("via_station_ids", [])],
            label_offset_x=float(data.get("label_offset_x", 0.0)),
            label_offset_y=float(data.get("label_offset_y", 0.0)),
            show_label=bool(data.get("show_label", True)),
            extra_labels=[
                ExtraLineLabel.from_dict(item)
                for item in data.get("extra_labels", [])
                if isinstance(item, dict)
            ],
        )


@dataclass
class LegendSettings:
    """Configuration for the optional route map legend box."""

    visible: bool = False
    title: str = "路線案内"
    x: float = 40.0
    y: float = 40.0
    font_size: int = 16
    font_family: str = ""
    title_font_size: int = 0
    title_font_family: str = ""
    swatch_shape: str = "line"
    show_border: bool = True
    width: float = 0.0
    height: float = 0.0
    line_order: list[str] = field(default_factory=list)
    hidden_line_ids: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.x = float(self.x)
        self.y = float(self.y)
        self.font_size = max(8, min(48, int(self.font_size)))
        raw_tfs = int(self.title_font_size)
        self.title_font_size = 0 if raw_tfs <= 0 else max(8, min(64, raw_tfs))
        self.width = max(0.0, min(2000.0, float(self.width)))
        self.height = max(0.0, min(2000.0, float(self.height)))
        if self.swatch_shape not in VALID_LEGEND_SHAPES:
            self.swatch_shape = "line"

    def is_default(self) -> bool:
        return (
            not self.visible
            and self.title == "路線案内"
            and self.x == 40.0
            and self.y == 40.0
            and self.font_size == 16
            and not self.font_family
            and self.title_font_size == 0
            and not self.title_font_family
            and self.swatch_shape == "line"
            and self.show_border is True
            and self.width == 0.0
            and self.height == 0.0
            and not self.line_order
            and not self.hidden_line_ids
        )

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "visible": bool(self.visible),
            "title": self.title,
            "x": _clean_number(self.x),
            "y": _clean_number(self.y),
            "font_size": int(self.font_size),
            "swatch_shape": self.swatch_shape,
            "show_border": bool(self.show_border),
        }
        if self.font_family:
            result["font_family"] = self.font_family
        if self.title_font_size > 0:
            result["title_font_size"] = int(self.title_font_size)
        if self.title_font_family:
            result["title_font_family"] = self.title_font_family
        if self.width > 0.0:
            result["width"] = _clean_number(self.width)
        if self.height > 0.0:
            result["height"] = _clean_number(self.height)
        if self.line_order:
            result["line_order"] = list(self.line_order)
        if self.hidden_line_ids:
            result["hidden_line_ids"] = list(self.hidden_line_ids)
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LegendSettings:
        return cls(
            visible=bool(data.get("visible", False)),
            title=str(data.get("title", "路線案内")),
            x=float(data.get("x", 40.0)),
            y=float(data.get("y", 40.0)),
            font_size=int(data.get("font_size", 16)),
            font_family=str(data.get("font_family", "")),
            title_font_size=int(data.get("title_font_size", 0)),
            title_font_family=str(data.get("title_font_family", "")),
            swatch_shape=str(data.get("swatch_shape", "line")),
            show_border=bool(data.get("show_border", True)),
            width=float(data.get("width", 0.0)),
            height=float(data.get("height", 0.0)),
            line_order=[str(lid) for lid in data.get("line_order", [])],
            hidden_line_ids=[str(lid) for lid in data.get("hidden_line_ids", [])],
        )


@dataclass
class TextBox:
    """A free-standing text annotation with individual font styling."""

    id: str
    text: str = "テキスト"
    x: float = 0.0
    y: float = 0.0
    font_family: str = ""
    font_size: int = 24
    bold: bool = False
    color: str = "#111827"

    def __post_init__(self) -> None:
        self.x = float(self.x)
        self.y = float(self.y)
        self.font_size = max(6, min(120, int(self.font_size)))

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "id": self.id,
            "text": self.text,
            "x": _clean_number(self.x),
            "y": _clean_number(self.y),
            "font_size": int(self.font_size),
        }
        if self.font_family:
            result["font_family"] = self.font_family
        if self.bold:
            result["bold"] = True
        if self.color.upper() != "#111827":
            result["color"] = self.color
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TextBox:
        return cls(
            id=str(data["id"]),
            text=str(data.get("text", "")),
            x=float(data.get("x", 0.0)),
            y=float(data.get("y", 0.0)),
            font_family=str(data.get("font_family", "")),
            font_size=int(data.get("font_size", 24)),
            bold=bool(data.get("bold", False)),
            color=str(data.get("color", "#111827")),
        )


@dataclass
class ImageBox:
    """A free-standing image annotation placed on the canvas."""

    id: str
    path: str
    x: float = 0.0
    y: float = 0.0
    width: float = 200.0
    height: float = 200.0
    opacity: float = 1.0
    rotation: float = 0.0
    layer: str = "front"

    def __post_init__(self) -> None:
        self.x = float(self.x)
        self.y = float(self.y)
        self.width = max(10.0, min(4000.0, float(self.width)))
        self.height = max(10.0, min(4000.0, float(self.height)))
        self.opacity = max(0.05, min(1.0, float(self.opacity)))
        self.rotation = max(-180.0, min(180.0, float(self.rotation)))
        if self.layer not in VALID_IMAGE_LAYERS:
            self.layer = "front"

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "id": self.id,
            "path": self.path,
            "x": _clean_number(self.x),
            "y": _clean_number(self.y),
            "width": _clean_number(self.width),
            "height": _clean_number(self.height),
        }
        if self.opacity != 1.0:
            result["opacity"] = round(self.opacity, 3)
        if self.rotation != 0.0:
            result["rotation"] = _clean_number(self.rotation)
        if self.layer != "front":
            result["layer"] = self.layer
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ImageBox:
        return cls(
            id=str(data["id"]),
            path=str(data.get("path", "")),
            x=float(data.get("x", 0.0)),
            y=float(data.get("y", 0.0)),
            width=float(data.get("width", 200.0)),
            height=float(data.get("height", 200.0)),
            opacity=float(data.get("opacity", 1.0)),
            rotation=float(data.get("rotation", 0.0)),
            layer=str(data.get("layer", "front")),
        )


@dataclass
class MapData:
    """Root container representing a complete route map document."""

    version: str = "0.1"
    canvas: CanvasSettings = field(default_factory=CanvasSettings)
    lines: list[Line] = field(default_factory=list)
    stations: list[Station] = field(default_factory=list)
    segments: list[Segment] = field(default_factory=list)
    station_styles: dict[str, StationStyleTheme] = field(
        default_factory=_default_station_styles
    )
    font_family: str = ""
    sub_font_family: str = ""
    sub_font_size: int = 0
    circle_station_font_size: int = 20
    stadium_station_font_size: int = 24
    line_font_size: int = 20
    circle_station_radius: float = 6.0
    circle_label_distance: float = -30.0
    show_sub_name: bool = True
    sub_label_offset_x: float = 0.0
    sub_label_offset_y: float = 0.0
    stadium_vertical_spacing: float = 0.0
    legend: LegendSettings = field(default_factory=LegendSettings)
    texts: list[TextBox] = field(default_factory=list)
    images: list[ImageBox] = field(default_factory=list)

    def __post_init__(self) -> None:
        for style in THEMED_STATION_STYLES:
            if style not in self.station_styles:
                self.station_styles[style] = default_station_theme(style)
        self.circle_station_font_size = max(6, min(48, int(self.circle_station_font_size)))
        self.stadium_station_font_size = max(6, min(48, int(self.stadium_station_font_size)))
        self.line_font_size = max(6, min(48, int(self.line_font_size)))
        raw_sub_size = int(self.sub_font_size)
        self.sub_font_size = 0 if raw_sub_size <= 0 else max(6, min(48, raw_sub_size))
        self.circle_station_radius = max(3.0, min(30.0, float(self.circle_station_radius)))
        self.circle_label_distance = max(-500.0, min(1000.0, float(self.circle_label_distance)))
        self.sub_label_offset_x = max(-1000.0, min(1000.0, float(self.sub_label_offset_x)))
        self.sub_label_offset_y = max(-1000.0, min(1000.0, float(self.sub_label_offset_y)))
        self.stadium_vertical_spacing = max(-20.0, min(40.0, float(self.stadium_vertical_spacing)))

    def get_station_theme(self, style: str) -> StationStyleTheme:
        if style not in self.station_styles:
            self.station_styles[style] = default_station_theme(style)
        return self.station_styles[style]

    @classmethod
    def create_default(cls) -> MapData:
        """Create a new empty map initialized with one default line."""
        return cls(
            version="0.1",
            canvas=CanvasSettings(grid_size=20),
            lines=[
                Line(
                    id="line_1",
                    name="本線",
                    color="#0072BC",
                    width=20,
                    side_border_width=1,
                    end_border_width=2,
                )
            ],
            stations=[],
            segments=[],
        )

    def next_line_id(self) -> str:
        return _next_prefixed_id([line.id for line in self.lines], "line_")

    def next_station_id(self) -> str:
        return _next_prefixed_id([st.id for st in self.stations], "st_")

    def next_segment_id(self) -> str:
        return _next_prefixed_id([seg.id for seg in self.segments], "seg_")

    def next_text_id(self) -> str:
        return _next_prefixed_id([txt.id for txt in self.texts], "txt_")

    def next_image_id(self) -> str:
        return _next_prefixed_id([img.id for img in self.images], "img_")

    def get_line(self, line_id: str) -> Line | None:
        return next((line for line in self.lines if line.id == line_id), None)

    def get_station(self, station_id: str) -> Station | None:
        return next((st for st in self.stations if st.id == station_id), None)

    def get_segment(self, segment_id: str) -> Segment | None:
        return next((seg for seg in self.segments if seg.id == segment_id), None)

    def get_text(self, text_id: str) -> TextBox | None:
        return next((txt for txt in self.texts if txt.id == text_id), None)

    def remove_text(self, text_id: str) -> bool:
        before = len(self.texts)
        self.texts = [txt for txt in self.texts if txt.id != text_id]
        return len(self.texts) < before

    def get_image(self, image_id: str) -> ImageBox | None:
        return next((img for img in self.images if img.id == image_id), None)

    def remove_image(self, image_id: str) -> bool:
        before = len(self.images)
        self.images = [img for img in self.images if img.id != image_id]
        return len(self.images) < before

    def ordered_legend_lines(self) -> list[Line]:
        """Return lines ordered according to legend.line_order, appending any remaining lines."""
        by_id = {line.id: line for line in self.lines}
        ordered: list[Line] = []
        seen: set[str] = set()
        for lid in self.legend.line_order:
            if lid in by_id and lid not in seen:
                ordered.append(by_id[lid])
                seen.add(lid)
        for line in self.lines:
            if line.id not in seen:
                ordered.append(line)
                seen.add(line.id)
        return ordered

    def has_segment(self, line_id: str, station_a_id: str, station_b_id: str) -> bool:
        """Return True if the same line already connects the two stations directly."""
        return self.has_segment_chain(line_id, [station_a_id, station_b_id])

    def has_segment_chain(self, line_id: str, station_ids: list[str]) -> bool:
        """Return True if the same line already connects the exact same station sequence."""
        reversed_ids = list(reversed(station_ids))
        for seg in self.segments:
            if seg.line_id == line_id and (
                seg.station_ids == station_ids or seg.station_ids == reversed_ids
            ):
                return True
        return False

    def remove_station(self, station_id: str) -> list[str]:
        """Remove a station and all connected segments, returning removed segment IDs."""
        self.stations = [st for st in self.stations if st.id != station_id]
        removed_seg_ids: list[str] = []
        remaining_segments: list[Segment] = []
        for seg in self.segments:
            if station_id in seg.station_ids:
                removed_seg_ids.append(seg.id)
            else:
                remaining_segments.append(seg)
        self.segments = remaining_segments
        return removed_seg_ids

    def remove_segment(self, segment_id: str) -> bool:
        """Remove a segment by ID. Returns True if removed."""
        before = len(self.segments)
        self.segments = [seg for seg in self.segments if seg.id != segment_id]
        return len(self.segments) < before

    def remove_line(self, line_id: str) -> list[str]:
        """Remove a line, its segments, pass references, and legend references.

        Returns the list of removed segment IDs.
        """
        self.lines = [line for line in self.lines if line.id != line_id]
        removed_seg_ids: list[str] = []
        remaining_segments: list[Segment] = []
        for seg in self.segments:
            if seg.line_id == line_id:
                removed_seg_ids.append(seg.id)
            else:
                remaining_segments.append(seg)
        self.segments = remaining_segments

        for st in self.stations:
            if line_id in st.pass_line_ids:
                st.pass_line_ids = [lid for lid in st.pass_line_ids if lid != line_id]

        if line_id in self.legend.line_order:
            self.legend.line_order = [
                lid for lid in self.legend.line_order if lid != line_id
            ]
        if line_id in self.legend.hidden_line_ids:
            self.legend.hidden_line_ids = [
                lid for lid in self.legend.hidden_line_ids if lid != line_id
            ]
        return removed_seg_ids

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "version": self.version,
            "canvas": self.canvas.to_dict(),
            "lines": [line.to_dict() for line in self.lines],
            "stations": [station.to_dict() for station in self.stations],
            "segments": [segment.to_dict() for segment in self.segments],
        }
        if any(
            not self.get_station_theme(style).is_default(style)
            for style in THEMED_STATION_STYLES
        ):
            result["station_styles"] = {
                style: self.get_station_theme(style).to_dict()
                for style in THEMED_STATION_STYLES
            }
        if self.font_family:
            result["font_family"] = self.font_family
        if self.sub_font_family:
            result["sub_font_family"] = self.sub_font_family
        if self.sub_font_size > 0:
            result["sub_font_size"] = int(self.sub_font_size)
        if self.circle_station_font_size != 20:
            result["circle_station_font_size"] = int(self.circle_station_font_size)
        if self.stadium_station_font_size != 24:
            result["stadium_station_font_size"] = int(self.stadium_station_font_size)
        if self.line_font_size != 20:
            result["line_font_size"] = int(self.line_font_size)
        if self.circle_station_radius != 6.0:
            result["circle_station_radius"] = _clean_number(self.circle_station_radius)
        if self.circle_label_distance != -30.0:
            result["circle_label_distance"] = _clean_number(self.circle_label_distance)
        if not self.show_sub_name:
            result["show_sub_name"] = False
        if self.sub_label_offset_x != 0.0:
            result["sub_label_offset_x"] = _clean_number(self.sub_label_offset_x)
        if self.sub_label_offset_y != 0.0:
            result["sub_label_offset_y"] = _clean_number(self.sub_label_offset_y)
        if self.stadium_vertical_spacing != 0.0:
            result["stadium_vertical_spacing"] = _clean_number(self.stadium_vertical_spacing)
        if not self.legend.is_default():
            result["legend"] = self.legend.to_dict()
        if self.texts:
            result["texts"] = [txt.to_dict() for txt in self.texts]
        if self.images:
            result["images"] = [img.to_dict() for img in self.images]
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MapData:
        raw_styles = data.get("station_styles", {})
        styles = _default_station_styles()
        if isinstance(raw_styles, dict):
            for style in THEMED_STATION_STYLES:
                if style in raw_styles and isinstance(raw_styles[style], dict):
                    styles[style] = StationStyleTheme.from_dict(
                        raw_styles[style], style=style
                    )
        legacy_size = data.get("station_font_size")
        circle_size = int(
            data.get("circle_station_font_size", legacy_size if legacy_size is not None else 20)
        )
        stadium_size = int(
            data.get("stadium_station_font_size", legacy_size if legacy_size is not None else 24)
        )
        return cls(
            version=str(data.get("version", "0.1")),
            canvas=CanvasSettings.from_dict(data.get("canvas", {})),
            lines=[Line.from_dict(item) for item in data.get("lines", [])],
            stations=[Station.from_dict(item) for item in data.get("stations", [])],
            segments=[Segment.from_dict(item) for item in data.get("segments", [])],
            station_styles=styles,
            font_family=str(data.get("font_family", "")),
            sub_font_family=str(data.get("sub_font_family", "")),
            sub_font_size=int(data.get("sub_font_size", 0)),
            circle_station_font_size=circle_size,
            stadium_station_font_size=stadium_size,
            line_font_size=int(data.get("line_font_size", 20)),
            circle_station_radius=float(data.get("circle_station_radius", 6.0)),
            circle_label_distance=float(data.get("circle_label_distance", -30.0)),
            show_sub_name=bool(data.get("show_sub_name", True)),
            sub_label_offset_x=float(data.get("sub_label_offset_x", 0.0)),
            sub_label_offset_y=float(data.get("sub_label_offset_y", 0.0)),
            stadium_vertical_spacing=float(data.get("stadium_vertical_spacing", 0.0)),
            legend=(
                LegendSettings.from_dict(data["legend"])
                if isinstance(data.get("legend"), dict)
                else LegendSettings()
            ),
            texts=[
                TextBox.from_dict(item)
                for item in data.get("texts", [])
                if isinstance(item, dict)
            ],
            images=[
                ImageBox.from_dict(item)
                for item in data.get("images", [])
                if isinstance(item, dict)
            ],
        )
