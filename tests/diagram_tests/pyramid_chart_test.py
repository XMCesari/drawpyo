import xml.etree.ElementTree as ET

import pytest

from drawpyo.diagram.objects import Object
from drawpyo.diagram.text_format import TextFormat
from drawpyo.diagram_types import PyramidChart
from drawpyo.file import File
from drawpyo.page import Page
from drawpyo.utils.color_scheme import ColorScheme
from drawpyo.utils.standard_colors import StandardColor


class TestPyramidChartInitialization:
    """Test PyramidChart initialization and input validation."""

    def test_empty_dict_raises_error(self):
        with pytest.raises(ValueError, match="Data cannot be empty"):
            PyramidChart({})

    def test_empty_list_raises_error(self):
        with pytest.raises(ValueError, match="Data cannot be empty"):
            PyramidChart([])

    def test_invalid_data_type_raises_error(self):
        with pytest.raises(TypeError, match="Data must be a dict or a list"):
            PyramidChart(("A", "B"))

    def test_non_string_list_items_raise_error(self):
        with pytest.raises(TypeError, match="All symbolic labels must be strings"):
            PyramidChart(["Top", 2, "Bottom"])

    def test_non_string_dict_keys_raise_error(self):
        with pytest.raises(TypeError, match="All keys must be strings"):
            PyramidChart({1: 10, 2: 20})

    def test_non_numeric_dict_values_raise_error(self):
        with pytest.raises(TypeError, match="Values must be numeric"):
            PyramidChart({"A": 10, "B": "20"})

    def test_boolean_dict_values_raise_error(self):
        with pytest.raises(TypeError, match="Values must be numeric"):
            PyramidChart({"A": True, "B": 10})

    def test_negative_dict_values_raise_error(self):
        with pytest.raises(ValueError, match="Values must be non-negative"):
            PyramidChart({"A": 10, "B": -5})

    def test_invalid_dimensions_raise_error(self):
        with pytest.raises(ValueError, match="Width must be positive"):
            PyramidChart(["A"], width=0)
        with pytest.raises(ValueError, match="Height must be positive"):
            PyramidChart(["A"], height=-10)
        with pytest.raises(ValueError, match="Segment spacing cannot be negative"):
            PyramidChart(["A"], segment_spacing=-1)

    def test_color_cycling_and_empty_colors(self):
        chart = PyramidChart(["A", "B", "C"], segment_colors=["#ff0000", "#00ff00"])
        assert chart._segment_colors == ["#ff0000", "#00ff00", "#ff0000"]

        default_chart = PyramidChart(["A", "B"], segment_colors=[])
        assert default_chart._segment_colors == ["#66ccff", "#66ccff"]

    def test_standard_color_and_color_scheme(self):
        scheme = ColorScheme(
            fill_color="#ff0000", stroke_color="#000000", font_color=StandardColor.WHITE
        )
        chart = PyramidChart(
            ["Top", "Bottom"], segment_colors=[StandardColor.RED1, scheme]
        )
        assert chart._segment_colors[0] == StandardColor.RED1
        assert chart._segment_colors[1] is scheme


class TestPyramidChartGeometry:
    """Test upright pyramid and inverted funnel geometry."""

    def test_symbolic_upright_pyramid_geometry(self):
        chart = PyramidChart(["Top", "Middle", "Base"], width=300, height=300)
        segments = chart.group.objects
        assert len(segments) == 3

        # Segment widths widen from 100 -> 200 -> 300, centered at x=150
        assert [s.width for s in segments] == pytest.approx([100.0, 200.0, 300.0])
        assert [s.height for s in segments] == pytest.approx([100.0, 100.0, 100.0])
        assert [s.position[0] for s in segments] == pytest.approx([100.0, 50.0, 0.0])
        assert [s.position[1] for s in segments] == pytest.approx([0.0, 100.0, 200.0])
        assert [s.value for s in segments] == ["Top", "Middle", "Base"]
        assert all(s.shape == "trapezoid" for s in segments)
        assert all(getattr(s, "flipV", None) is None for s in segments)

    def test_inverted_funnel_geometry(self):
        chart = PyramidChart(
            ["Top", "Middle", "Tip"], width=300, height=300, inverted=True
        )
        segments = chart.group.objects
        assert chart.inverted is True
        assert [s.width for s in segments] == pytest.approx([300.0, 200.0, 100.0])
        assert [s.position[0] for s in segments] == pytest.approx([0.0, 50.0, 100.0])
        assert all(getattr(s, "flipV", None) == 1 for s in segments)

    def test_proportional_vs_symbolic_dict_heights(self):
        data = {"Small": 10, "Large": 30}
        prop_chart = PyramidChart(data, width=200, height=200, proportional=True)
        assert [s.height for s in prop_chart.group.objects] == pytest.approx(
            [50.0, 150.0]
        )
        assert prop_chart.group.objects[0].value == "Small: 25.0%"
        assert prop_chart.group.objects[1].value == "Large: 75.0%"

        sym_chart = PyramidChart(data, width=200, height=200, proportional=False)
        assert [s.height for s in sym_chart.group.objects] == pytest.approx(
            [100.0, 100.0]
        )

    def test_all_zero_values_fall_back_to_equal_height(self):
        chart = PyramidChart({"A": 0, "B": 0}, width=200, height=100)
        assert [s.height for s in chart.group.objects] == pytest.approx([50.0, 50.0])
        assert chart.group.objects[0].value == "A: 0.0"

    def test_segment_spacing_offsets_y_positions(self):
        chart = PyramidChart(["A", "B", "C"], width=300, height=300, segment_spacing=10)
        assert [s.position[1] for s in chart.group.objects] == pytest.approx(
            [0.0, 110.0, 220.0]
        )


class TestPyramidChartFeaturesAndUpdates:
    """Test title, background, formatting, movement, updates, and XML output."""

    def test_title_background_and_text_formats(self):
        title_fmt = TextFormat(fontSize=20, fontColor="#112233")
        label_fmt = TextFormat(fontSize=14, fontColor="#ffffff")
        chart = PyramidChart(
            ["Vision", "Execution"],
            title="Strategy",
            title_text_format=title_fmt,
            label_text_format=label_fmt,
            background_color="#f5f5f5",
            label_formatter=lambda lbl, val, total: lbl.upper(),
        )
        # 1 background + 1 title + 2 segments
        assert len(chart.group.objects) == 4
        bg, title_obj, seg0, seg1 = chart.group.objects
        assert bg.fillColor == "#f5f5f5"
        assert title_obj.value == "Strategy"
        assert title_obj.text_format.fontSize == 20
        assert seg0.value == "VISION"
        assert seg1.value == "EXECUTION"
        assert seg0.text_format.fontSize == 14
        assert seg0.text_format.fontColor == "#ffffff"

    def test_move_translates_all_objects(self):
        chart = PyramidChart(["A", "B"], position=(10, 20), width=200, height=100)
        initial_positions = [obj.position for obj in chart.group.objects]
        chart.move((60, 100))
        assert chart.position == (60, 100)
        for (ox, oy), obj in zip(initial_positions, chart.group.objects):
            assert obj.position == pytest.approx((ox + 50, oy + 80))

    def test_add_to_page_update_data_and_update_colors(self):
        file = File()
        page = Page(file=file)
        unrelated = Object(page=page, value="Keep me")

        chart = PyramidChart(["A", "B"], segment_colors=["#111111"])
        chart.add_to_page(page)
        assert unrelated in page.objects
        assert len(chart.group.objects) == 2

        chart.update_data({"X": 1, "Y": 2, "Z": 3})
        assert len(chart.group.objects) == 3
        assert unrelated in page.objects
        for obj in chart.group.objects:
            assert obj in page.objects

        chart.update_colors(["#aa0000", "#00aa00"])
        assert [obj.fillColor for obj in chart.group.objects] == [
            "#aa0000",
            "#00aa00",
            "#aa0000",
        ]

        # Verify generated XML parses cleanly
        xml_str = file.xml
        root = ET.fromstring(xml_str)
        assert root.tag == "mxfile"

    def test_repr(self):
        chart = PyramidChart(["A", "B"], inverted=True, position=(5, 10))
        assert (
            repr(chart) == "PyramidChart(segments=2, inverted=True, position=(5, 10))"
        )
