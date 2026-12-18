"""Unit tests for JSON serialization and MapData model operations."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.io.serializer import load_map, save_map
from src.models.map_data import (
    ExtraLineLabel,
    ImageBox,
    LegendSettings,
    Line,
    MapData,
    Segment,
    Station,
    StationStyleTheme,
    TextBox,
)

SAMPLE_MAP_PATH = PROJECT_ROOT / "samples" / "sample_map.json"


def test_load_sample_map() -> None:
    map_data = load_map(SAMPLE_MAP_PATH)

    assert map_data.version == "0.1"
    assert map_data.canvas.grid_size == 20

    assert len(map_data.lines) == 3
    assert map_data.lines[0] == Line(
        id="line_1",
        name="中央本線",
        color="#0072BC",
        width=20,
        label_text_color="#FFFFFF",
        label_bg_color="#0072BC",
        label_border_color="#000000",
    )
    assert map_data.lines[2].cap_style == "round"

    assert len(map_data.stations) == 7
    assert map_data.stations[0].style == "stadium"
    assert map_data.stations[0].sub_name == "Chuo"
    assert map_data.stations[1].pass_line_ids == ["line_2"]
    assert map_data.stations[5].stadium_angle == 90.0
    assert map_data.stations[6].style == "waypoint"

    assert len(map_data.segments) == 3
    assert map_data.segments[0].station_ids == ["st_1", "st_2", "st_3", "st_4"]
    assert map_data.segments[1].station_ids == ["st_1", "st_2", "st_3", "st_5"]
    assert map_data.segments[2].station_ids == ["st_1", "st_7", "st_6", "st_3"]


def test_save_and_reload_roundtrip(tmp_path: Path) -> None:
    original = load_map(SAMPLE_MAP_PATH)
    output_path = tmp_path / "exported_map.json"

    save_map(original, output_path)
    reloaded = load_map(output_path)

    assert reloaded == original

    with SAMPLE_MAP_PATH.open("r", encoding="utf-8") as fh:
        expected_json = json.load(fh)
    with output_path.open("r", encoding="utf-8") as fh:
        actual_json = json.load(fh)

    assert actual_json == expected_json


def test_remove_station_removes_connected_segments() -> None:
    map_data = MapData.create_default()
    map_data.stations.extend(
        [
            Station(id="st_1", name="A", x=0, y=0),
            Station(id="st_2", name="B", x=100, y=0),
            Station(id="st_3", name="C", x=200, y=0),
        ]
    )
    map_data.segments.extend(
        [
            Segment(id="seg_1", line_id="line_1", from_station_id="st_1", to_station_id="st_2"),
            Segment(id="seg_2", line_id="line_1", from_station_id="st_2", to_station_id="st_3"),
        ]
    )

    removed_seg_ids = map_data.remove_station("st_1")

    assert removed_seg_ids == ["seg_1"]
    assert [s.id for s in map_data.stations] == ["st_2", "st_3"]
    assert [seg.id for seg in map_data.segments] == ["seg_2"]


def test_id_generation_and_duplicate_segment_check() -> None:
    map_data = load_map(SAMPLE_MAP_PATH)

    assert map_data.next_line_id() == "line_4"
    assert map_data.next_station_id() == "st_8"
    assert map_data.next_segment_id() == "seg_4"

    assert map_data.has_segment_chain("line_1", ["st_1", "st_2", "st_3", "st_4"]) is True
    assert map_data.has_segment_chain("line_1", ["st_4", "st_3", "st_2", "st_1"]) is True
    assert map_data.has_segment_chain("line_2", ["st_1", "st_2", "st_3", "st_4"]) is False


def test_extended_line_and_station_style_roundtrip(tmp_path: Path) -> None:
    map_data = MapData.create_default()
    map_data.lines[0] = Line(
        id="line_1",
        name="急行線",
        color="#E60012",
        width=10,
        cap_style="square",
        border_color="#111111",
        side_border_width=2,
        end_border_width=5,
    )
    map_data.stations.extend(
        [
            Station(id="st_1", name="東京", x=100, y=100, label_pos="top", style="stadium"),
            Station(id="st_2", name="品川", x=300, y=100, label_pos="bottom", style="circle"),
        ]
    )
    map_data.segments.append(
        Segment(id="seg_1", line_id="line_1", from_station_id="st_1", to_station_id="st_2")
    )

    out_path = tmp_path / "styled_map.json"
    save_map(map_data, out_path)
    reloaded = load_map(out_path)

    assert reloaded == map_data
    assert reloaded.lines[0].cap_style == "square"
    assert reloaded.lines[0].border_color == "#111111"
    assert reloaded.lines[0].side_border_width == 2
    assert reloaded.lines[0].end_border_width == 5
    assert reloaded.stations[0].style == "stadium"
    assert reloaded.stations[1].style == "circle"


def test_curved_segment_and_font_roundtrip(tmp_path: Path) -> None:
    map_data = MapData.create_default()
    map_data.font_family = "Meiryo"
    map_data.circle_station_font_size = 12
    map_data.stadium_station_font_size = 16
    map_data.lines[0].show_name = False
    map_data.stations.extend(
        [
            Station(id="st_1", name="渋谷", x=0, y=0),
            Station(id="st_2", name="原宿", x=100, y=60),
            Station(id="st_3", name="新宿", x=220, y=20),
        ]
    )
    map_data.segments.append(
        Segment(
            id="seg_1",
            line_id="line_1",
            from_station_id="st_1",
            to_station_id="st_3",
            via_station_ids=["st_2"],
        )
    )

    out_path = tmp_path / "curved_map.json"
    save_map(map_data, out_path)
    reloaded = load_map(out_path)

    assert reloaded == map_data
    assert reloaded.font_family == "Meiryo"
    assert reloaded.circle_station_font_size == 12
    assert reloaded.stadium_station_font_size == 16
    assert reloaded.lines[0].show_name is False
    assert reloaded.segments[0].station_ids == ["st_1", "st_2", "st_3"]

    # Deleting a via station also removes the curved segment
    removed = reloaded.remove_station("st_2")
    assert removed == ["seg_1"]
    assert reloaded.segments == []


def test_station_style_themes_and_line_label_offset_roundtrip(tmp_path: Path) -> None:
    map_data = MapData.create_default()
    map_data.station_styles["circle"] = StationStyleTheme(
        fill_color="#FFFBEB",
        border_color="#D97706",
        text_color="#92400E",
    )
    map_data.station_styles["stadium"] = StationStyleTheme(
        fill_color="#1E3A8A",
        border_color="#93C5FD",
        text_color="#FFFFFF",
    )
    map_data.stations.extend(
        [
            Station(id="st_1", name="中央", x=100, y=100, style="circle"),
            Station(id="st_2", name="総合駅", x=300, y=100, style="stadium"),
        ]
    )
    map_data.segments.append(
        Segment(
            id="seg_1",
            line_id="line_1",
            from_station_id="st_1",
            to_station_id="st_2",
            label_offset_x=25.5,
            label_offset_y=-30.0,
        )
    )

    out_path = tmp_path / "themed_map.json"
    save_map(map_data, out_path)
    reloaded = load_map(out_path)

    assert reloaded == map_data
    assert reloaded.get_station_theme("circle").fill_color == "#FFFBEB"
    assert reloaded.get_station_theme("stadium").text_color == "#FFFFFF"
    assert reloaded.segments[0].label_offset_x == 25.5
    assert reloaded.segments[0].label_offset_y == -30.0


def test_waypoint_and_custom_stadium_geometry_roundtrip(tmp_path: Path) -> None:
    map_data = MapData.create_default()
    map_data.stations.extend(
        [
            Station(
                id="st_1",
                name="新宿",
                x=100,
                y=100,
                style="stadium",
                stadium_width=140,
                stadium_height=42,
                stadium_angle=90,
                stadium_text_rotate=True,
            ),
            Station(id="st_2", name="", x=200, y=100, style="waypoint"),
            Station(id="st_3", name="渋谷", x=200, y=240, style="circle"),
        ]
    )
    map_data.segments.append(
        Segment(
            id="seg_1",
            line_id="line_1",
            from_station_id="st_1",
            to_station_id="st_3",
            via_station_ids=["st_2"],
        )
    )

    out_path = tmp_path / "waypoint_stadium_map.json"
    save_map(map_data, out_path)
    reloaded = load_map(out_path)

    assert reloaded == map_data
    assert reloaded.stations[0].stadium_width == 140.0
    assert reloaded.stations[0].stadium_height == 42.0
    assert reloaded.stations[0].stadium_angle == 90.0
    assert reloaded.stations[0].stadium_text_rotate is True
    assert reloaded.stations[1].style == "waypoint"


def test_line_label_pos_circle_radius_and_line_font_size_roundtrip(
    tmp_path: Path,
) -> None:
    map_data = MapData.create_default()
    map_data.circle_station_radius = 12.0
    map_data.line_font_size = 15
    map_data.lines[0].station_label_pos = "bottom"
    map_data.stations.append(
        Station(
            id="st_1",
            name="中央",
            x=100,
            y=100,
            label_pos="left",
            label_pos_manual=True,
        )
    )

    out_path = tmp_path / "label_radius_font.json"
    save_map(map_data, out_path)
    reloaded = load_map(out_path)

    assert reloaded == map_data
    assert reloaded.circle_station_radius == 12.0
    assert reloaded.line_font_size == 15
    assert reloaded.lines[0].station_label_pos == "bottom"
    assert reloaded.stations[0].label_pos == "left"
    assert reloaded.stations[0].label_pos_manual is True


def test_default_station_style_colors() -> None:
    map_data = MapData.create_default()
    circle = map_data.get_station_theme("circle")
    stadium = map_data.get_station_theme("stadium")

    assert (circle.fill_color, circle.border_color, circle.text_color) == (
        "#FFFFFF",
        "#000000",
        "#000000",
    )
    assert (stadium.fill_color, stadium.border_color, stadium.text_color) == (
        "#000000",
        "#000000",
        "#FFFFFF",
    )


def test_station_pass_line_ids_roundtrip(tmp_path: Path) -> None:
    map_data = MapData.create_default()
    map_data.lines.append(Line(id="line_2", name="急行", color="#E60012", width=6))
    map_data.stations.append(
        Station(
            id="st_1",
            name="通過テスト駅",
            x=120,
            y=100,
            style="circle",
            pass_line_ids=["line_2"],
        )
    )

    out_path = tmp_path / "pass_lines.json"
    save_map(map_data, out_path)
    reloaded = load_map(out_path)

    assert reloaded == map_data
    assert reloaded.stations[0].pass_line_ids == ["line_2"]


def test_diagonal_label_positions_roundtrip(tmp_path: Path) -> None:
    map_data = MapData.create_default()
    map_data.lines[0].station_label_pos = "bottom_right"
    map_data.stations.extend(
        [
            Station(id="st_1", name="左上駅", x=0, y=0, label_pos="top_left", label_pos_manual=True),
            Station(id="st_2", name="右上駅", x=100, y=0, label_pos="top_right", label_pos_manual=True),
            Station(id="st_3", name="左下駅", x=0, y=100, label_pos="bottom_left", label_pos_manual=True),
            Station(id="st_4", name="右下駅", x=100, y=100, label_pos="bottom_right", label_pos_manual=True),
        ]
    )

    out_path = tmp_path / "diag_labels.json"
    save_map(map_data, out_path)
    reloaded = load_map(out_path)

    assert reloaded == map_data
    assert reloaded.lines[0].station_label_pos == "bottom_right"
    assert [s.label_pos for s in reloaded.stations] == [
        "top_left",
        "top_right",
        "bottom_left",
        "bottom_right",
    ]


def test_circle_label_distance_roundtrip(tmp_path: Path) -> None:
    map_data = MapData.create_default()
    map_data.circle_label_distance = 12.0
    map_data.stations.append(
        Station(
            id="st_1",
            name="距離調整駅",
            x=100,
            y=100,
            label_distance_offset=-4.0,
        )
    )

    out_path = tmp_path / "label_dist.json"
    save_map(map_data, out_path)
    reloaded = load_map(out_path)

    assert reloaded == map_data
    assert reloaded.circle_label_distance == 12.0
    assert reloaded.stations[0].label_distance_offset == -4.0


def test_default_map_and_line_settings() -> None:
    map_data = MapData.create_default()
    assert map_data.circle_station_radius == 6.0
    assert map_data.circle_label_distance == -30.0
    assert map_data.circle_station_font_size == 20
    assert map_data.stadium_station_font_size == 24
    assert map_data.line_font_size == 20

    default_line = map_data.lines[0]
    assert default_line.width == 20
    assert default_line.cap_style == "square"
    assert default_line.side_border_width == 1
    assert default_line.end_border_width == 2


def test_bilingual_sub_name_and_global_toggle_roundtrip(tmp_path: Path) -> None:
    map_data = MapData.create_default()
    map_data.show_sub_name = False
    map_data.stations.extend(
        [
            Station(
                id="st_1",
                name="東京",
                sub_name="Tokyo",
                sub_label_placement="inside",
                x=100,
                y=100,
                style="stadium",
            ),
            Station(
                id="st_2",
                name="神田",
                sub_name="Kanda",
                sub_label_pos="right",
                x=240,
                y=100,
                style="circle",
            ),
        ]
    )

    out_path = tmp_path / "bilingual_map.json"
    save_map(map_data, out_path)
    reloaded = load_map(out_path)

    assert reloaded == map_data
    assert reloaded.show_sub_name is False
    assert reloaded.stations[0].sub_name == "Tokyo"
    assert reloaded.stations[0].sub_label_pos == "left"
    assert reloaded.stations[0].sub_label_placement == "inside"
    assert reloaded.stations[1].sub_name == "Kanda"
    assert reloaded.stations[1].sub_label_pos == "right"
    # Default stadium placement is outside
    assert Station(id="st_3", name="品川", x=0, y=0, style="stadium").sub_label_placement == "outside"


def test_line_label_colors_default_and_roundtrip(tmp_path: Path) -> None:
    map_data = MapData.create_default()
    line = map_data.lines[0]
    assert line.label_text_color == "#111827"
    assert line.label_bg_color == "#FFFFFF"
    assert line.label_border_color == ""

    line.label_text_color = "#FFFFFF"
    line.label_bg_color = "#0072BC"
    line.label_border_color = "#000000"

    out_path = tmp_path / "line_label_colors.json"
    save_map(map_data, out_path)
    reloaded = load_map(out_path)

    assert reloaded == map_data
    assert reloaded.lines[0].label_text_color == "#FFFFFF"
    assert reloaded.lines[0].label_bg_color == "#0072BC"
    assert reloaded.lines[0].label_border_color == "#000000"


def test_additional_sample_maps_roundtrip(tmp_path: Path) -> None:
    for name in ("sample_loop_line.json", "sample_coastal_express.json"):
        sample_path = PROJECT_ROOT / "samples" / name
        assert sample_path.exists()
        original = load_map(sample_path)
        assert len(original.lines) == 3
        assert len(original.stations) >= 6
        assert len(original.segments) >= 3

        out_path = tmp_path / name
        save_map(original, out_path)
        reloaded = load_map(out_path)
        assert reloaded == original


def test_stadium_vertical_spacing_roundtrip(tmp_path: Path) -> None:
    map_data = MapData.create_default()
    map_data.stadium_vertical_spacing = 8.0
    map_data.font_family = "Meiryo"
    map_data.sub_font_family = "Arial"
    map_data.sub_font_size = 16

    out_path = tmp_path / "vspacing.json"
    save_map(map_data, out_path)
    reloaded = load_map(out_path)

    assert reloaded == map_data
    assert reloaded.stadium_vertical_spacing == 8.0
    assert reloaded.font_family == "Meiryo"
    assert reloaded.sub_font_family == "Arial"
    assert reloaded.sub_font_size == 16


def test_stadium_offset_roundtrip(tmp_path: Path) -> None:
    map_data = MapData.create_default()
    map_data.stations.append(
        Station(
            id="st_1",
            name="東京",
            x=200.0,
            y=160.0,
            style="stadium",
            stadium_offset_x=25.0,
            stadium_offset_y=-15.0,
        )
    )

    out_path = tmp_path / "stadium_offset.json"
    save_map(map_data, out_path)
    reloaded = load_map(out_path)

    assert reloaded == map_data
    assert reloaded.stations[0].stadium_offset_x == 25.0
    assert reloaded.stations[0].stadium_offset_y == -15.0


def test_line_style_roundtrip(tmp_path: Path) -> None:
    map_data = MapData.create_default()
    map_data.lines = [
        Line(id="line_1", name="実線", line_style="solid"),
        Line(id="line_2", name="斜め縞", line_style="diagonal_stripe"),
        Line(id="line_3", name="交互縞", line_style="stripe"),
        Line(id="line_4", name="二重線", line_style="double"),
        Line(id="line_5", name="破線", line_style="dashed"),
        Line(id="line_6", name="不正値", line_style="unknown_style"),
    ]
    assert map_data.lines[5].line_style == "solid"

    out_path = tmp_path / "line_styles.json"
    save_map(map_data, out_path)
    reloaded = load_map(out_path)

    assert reloaded == map_data
    assert [l.line_style for l in reloaded.lines] == [
        "solid",
        "diagonal_stripe",
        "stripe",
        "double",
        "dashed",
        "solid",
    ]


def test_sub_label_offset_roundtrip(tmp_path: Path) -> None:
    map_data = MapData.create_default()
    map_data.sub_label_offset_x = -6.0
    map_data.sub_label_offset_y = 4.0
    map_data.stations.append(
        Station(
            id="st_1",
            name="東京",
            sub_name="Tokyo",
            x=100.0,
            y=100.0,
            sub_label_offset_x=10.0,
            sub_label_offset_y=-5.0,
        )
    )

    out_path = tmp_path / "sub_offset.json"
    save_map(map_data, out_path)
    reloaded = load_map(out_path)

    assert reloaded == map_data
    assert reloaded.sub_label_offset_x == -6.0
    assert reloaded.sub_label_offset_y == 4.0
    assert reloaded.stations[0].sub_label_offset_x == 10.0
    assert reloaded.stations[0].sub_label_offset_y == -5.0


def test_legend_and_text_boxes_roundtrip(tmp_path: Path) -> None:
    map_data = MapData.create_default()
    map_data.lines.append(Line(id="line_2", name="急行線", color="#E60012"))
    map_data.legend = LegendSettings(
        visible=True,
        title="サハリン鉄道路線図",
        x=120.0,
        y=80.0,
        font_size=18,
        font_family="Meiryo",
        title_font_size=26,
        title_font_family="Arial",
        swatch_shape="circle",
        show_border=False,
        line_order=["line_2", "line_1"],
        hidden_line_ids=["line_1"],
    )
    map_data.texts.append(
        TextBox(
            id="txt_1",
            text="2026年12月現在\n作成テスト",
            x=300.0,
            y=-120.0,
            font_family="Arial",
            font_size=32,
            bold=True,
            color="#1E3A8A",
        )
    )

    out_path = tmp_path / "legend_and_texts.json"
    save_map(map_data, out_path)
    reloaded = load_map(out_path)

    assert reloaded == map_data
    assert reloaded.legend.visible is True
    assert reloaded.legend.title == "サハリン鉄道路線図"
    assert reloaded.legend.font_size == 18
    assert reloaded.legend.font_family == "Meiryo"
    assert reloaded.legend.title_font_size == 26
    assert reloaded.legend.title_font_family == "Arial"
    assert reloaded.legend.swatch_shape == "circle"
    assert reloaded.legend.show_border is False
    assert reloaded.legend.line_order == ["line_2", "line_1"]
    assert reloaded.legend.hidden_line_ids == ["line_1"]
    assert [l.id for l in reloaded.ordered_legend_lines()] == ["line_2", "line_1"]
    assert len(reloaded.texts) == 1
    assert reloaded.texts[0].font_family == "Arial"
    assert reloaded.texts[0].font_size == 32
    assert reloaded.texts[0].bold is True
    assert reloaded.texts[0].color == "#1E3A8A"


def test_circle_station_label_angle_roundtrip(tmp_path: Path) -> None:
    map_data = MapData.create_default()
    map_data.stations.append(
        Station(
            id="st_1",
            name="東京",
            sub_name="Tokyo",
            x=100.0,
            y=100.0,
            style="circle",
            label_angle=-45.0,
        )
    )

    out_path = tmp_path / "label_angle.json"
    save_map(map_data, out_path)
    reloaded = load_map(out_path)

    assert reloaded == map_data
    assert reloaded.stations[0].label_angle == -45.0


def test_legend_size_and_image_boxes_roundtrip(tmp_path: Path) -> None:
    map_data = MapData.create_default()
    map_data.legend = LegendSettings(
        visible=True,
        width=320.0,
        height=240.0,
    )
    map_data.images.append(
        ImageBox(
            id="img_1",
            path="assets/app_icon.png",
            x=-100.0,
            y=50.0,
            width=180.0,
            height=180.0,
            opacity=0.75,
            rotation=15.0,
            layer="back",
        )
    )

    out_path = tmp_path / "legend_size_and_images.json"
    save_map(map_data, out_path)
    reloaded = load_map(out_path)

    assert reloaded == map_data
    assert reloaded.legend.width == 320.0
    assert reloaded.legend.height == 240.0
    assert len(reloaded.images) == 1
    assert reloaded.images[0].path == "assets/app_icon.png"
    assert reloaded.images[0].width == 180.0
    assert reloaded.images[0].height == 180.0
    assert reloaded.images[0].opacity == 0.75
    assert reloaded.images[0].rotation == 15.0
    assert reloaded.images[0].layer == "back"


def test_segment_individual_and_extra_line_labels_roundtrip(tmp_path: Path) -> None:
    map_data = MapData.create_default()
    map_data.stations.extend(
        [
            Station(id="st_1", name="A", x=0.0, y=0.0),
            Station(id="st_2", name="B", x=200.0, y=0.0),
        ]
    )
    map_data.segments.append(
        Segment(
            id="seg_1",
            line_id="line_1",
            from_station_id="st_1",
            to_station_id="st_2",
            show_label=False,
            extra_labels=[
                ExtraLineLabel(offset_x=40.0, offset_y=-30.0, visible=True),
                ExtraLineLabel(offset_x=-50.0, offset_y=25.0, visible=False),
            ],
        )
    )

    out_path = tmp_path / "extra_line_labels.json"
    save_map(map_data, out_path)
    reloaded = load_map(out_path)

    assert reloaded == map_data
    assert reloaded.segments[0].show_label is False
    assert len(reloaded.segments[0].extra_labels) == 2
    assert reloaded.segments[0].extra_labels[0].offset_x == 40.0
    assert reloaded.segments[0].extra_labels[0].visible is True
    assert reloaded.segments[0].extra_labels[1].visible is False


def test_remove_line_cleans_segments_pass_ids_and_legend() -> None:
    map_data = load_map(SAMPLE_MAP_PATH)
    map_data.legend.line_order = ["line_2", "line_1", "line_3"]
    map_data.legend.hidden_line_ids = ["line_2"]

    removed = map_data.remove_line("line_2")

    assert removed == ["seg_2"]
    assert [line.id for line in map_data.lines] == ["line_1", "line_3"]
    assert all(seg.line_id != "line_2" for seg in map_data.segments)
    assert all("line_2" not in st.pass_line_ids for st in map_data.stations)
    assert map_data.legend.line_order == ["line_1", "line_3"]
    assert map_data.legend.hidden_line_ids == []
