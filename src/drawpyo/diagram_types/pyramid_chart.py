from copy import deepcopy
from typing import Callable, Optional, Union

from ..diagram.objects import Group, Object
from ..diagram.text_format import TextFormat
from ..page import Page
from ..utils.color_scheme import ColorScheme
from ..utils.standard_colors import StandardColor


class PyramidChart:
    """A configurable pyramid (or inverted funnel) chart built from Object and Group.

    Supports both proportional numeric datasets (``dict[str, int | float]``) and
    symbolic hierarchical levels (``list[str]``). Setting ``inverted=True`` renders
    an inverted pyramid (funnel chart).
    """

    # Layout constants
    DEFAULT_WIDTH = 300
    DEFAULT_HEIGHT = 240
    DEFAULT_SEGMENT_SPACING = 0
    TITLE_BOTTOM_MARGIN = 15
    BACKGROUND_PADDING = 20

    def __init__(
        self,
        data: Union[dict[str, Union[int, float]], list[str]],
        **kwargs,
    ):
        """
        Args:
            data (dict[str, int | float] | list[str]): Either a mapping of segment
                labels to non-negative numeric values (ordered top-to-bottom), or
                a list of label strings for an equal-height symbolic pyramid.

        Keyword Args:
            position (tuple[int, int]): Top-left chart position. Default: (0, 0)
            width (int | float): Base width of the pyramid (or top width when inverted). Default: 300
            height (int | float): Total height of the pyramid segments (excluding spacing). Default: 240
            segment_spacing (int | float): Vertical gap between adjacent segments. Default: 0
            inverted (bool): If True, renders an inverted pyramid (funnel chart). Default: False
            proportional (bool): If True and ``data`` is a dict with positive values,
                segment heights are proportional to values; if False, segments have
                equal height. Default: True
            segment_colors (list[str | StandardColor | ColorScheme]): Colors cycled
                across segments. Default: ["#66ccff"]
            title (str): Optional chart title. Default: None
            title_text_format (TextFormat): Formatting for the title. Default: TextFormat()
            label_text_format (TextFormat): Formatting for segment labels. Default: TextFormat()
            background_color (str | StandardColor): Optional background fill color. Default: None
            label_formatter (Callable[[str, Optional[float], float], str]): Custom
                formatter for segment labels. Default: ``default_label_formatter``
        """
        self._is_symbolic: bool = False
        self._data: Union[dict[str, Union[int, float]], list[str]] = (
            self._validate_and_copy_data(data)
        )

        # Position and dimensions
        self._position: tuple[Union[int, float], Union[int, float]] = kwargs.get(
            "position", (0, 0)
        )
        self._width: Union[int, float] = kwargs.get("width", self.DEFAULT_WIDTH)
        self._height: Union[int, float] = kwargs.get("height", self.DEFAULT_HEIGHT)
        self._segment_spacing: Union[int, float] = kwargs.get(
            "segment_spacing", self.DEFAULT_SEGMENT_SPACING
        )
        if self._width <= 0:
            raise ValueError("Width must be positive.")
        if self._height <= 0:
            raise ValueError("Height must be positive.")
        if self._segment_spacing < 0:
            raise ValueError("Segment spacing cannot be negative.")

        # Chart mode
        self._inverted: bool = bool(kwargs.get("inverted", False))
        self._proportional: bool = bool(kwargs.get("proportional", True))

        # Text formats
        self._title_text_format: TextFormat = deepcopy(
            kwargs.get("title_text_format", TextFormat())
        )
        self._label_text_format: TextFormat = deepcopy(
            kwargs.get("label_text_format", TextFormat())
        )

        # Title and background
        self._title: Optional[str] = kwargs.get("title")
        self._background_color: Optional[Union[str, StandardColor]] = kwargs.get(
            "background_color"
        )

        # Colors
        segment_colors: list[Union[str, StandardColor, ColorScheme]] = kwargs.get(
            "segment_colors", ["#66ccff"]
        )
        self._original_segment_colors = segment_colors
        self._segment_colors: list[Union[str, StandardColor, ColorScheme]] = (
            self._normalize_colors(segment_colors, len(self._data))
        )

        # Label formatter
        self._label_formatter: Callable[[str, Optional[float], float], str] = (
            kwargs.get("label_formatter", self.default_label_formatter)
        )

        # Build
        self._pages: list[Page] = []
        self._group: Group = Group()
        self._build_chart()

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def data(self) -> Union[dict[str, Union[int, float]], list[str]]:
        """Return a shallow copy of the chart data."""
        return self._data.copy()

    @property
    def position(self) -> tuple[Union[int, float], Union[int, float]]:
        """Return the top-left position of the chart."""
        return self._position

    @property
    def group(self) -> Group:
        """Return the Group containing all chart objects."""
        return self._group

    @property
    def inverted(self) -> bool:
        """Whether the chart is rendered as an inverted pyramid (funnel chart)."""
        return self._inverted

    @property
    def proportional(self) -> bool:
        """Whether numeric segment heights are proportional to their values."""
        return self._proportional

    # ------------------------------------------------------------------
    # Public methods
    # ------------------------------------------------------------------

    def update_data(self, data: Union[dict[str, Union[int, float]], list[str]]) -> None:
        """Replace the chart data and rebuild all segments."""
        self._data = self._validate_and_copy_data(data)
        self._segment_colors = self._normalize_colors(
            self._original_segment_colors, len(self._data)
        )
        self._rebuild()

    def update_colors(
        self, segment_colors: list[Union[str, StandardColor, ColorScheme]]
    ) -> None:
        """Replace segment colors and rebuild the chart."""
        self._original_segment_colors = segment_colors
        self._segment_colors = self._normalize_colors(segment_colors, len(self._data))
        self._rebuild()

    def move(self, new_position: tuple[Union[int, float], Union[int, float]]) -> None:
        """Translate all chart objects to a new top-left position."""
        new_x, new_y = new_position
        old_x, old_y = self._position
        dx = new_x - old_x
        dy = new_y - old_y

        for obj in self._group.objects:
            ox, oy = obj.position
            obj.position = (ox + dx, oy + dy)

        self._position = new_position
        self._group.update_geometry()

    def add_to_page(self, page: Page) -> None:
        """Attach all objects in this chart to a Page."""
        if page not in self._pages:
            self._pages.append(page)
        for obj in self._group.objects:
            page.add_object(obj)

    def default_label_formatter(
        self, label: str, value: Optional[float], total: float
    ) -> str:
        """Default segment label formatter."""
        if value is None:
            return label
        if total > 0:
            return f"{label}: {value / total * 100:.1f}%"
        return f"{label}: {value}"

    # ------------------------------------------------------------------
    # Private methods
    # ------------------------------------------------------------------

    def _validate_and_copy_data(
        self, data: Union[dict[str, Union[int, float]], list[str]]
    ) -> Union[dict[str, Union[int, float]], list[str]]:
        if isinstance(data, list):
            if not data:
                raise ValueError("Data cannot be empty.")
            invalid = [item for item in data if not isinstance(item, str)]
            if invalid:
                raise TypeError(f"All symbolic labels must be strings: {invalid}")
            self._is_symbolic = True
            return data.copy()

        if isinstance(data, dict):
            if not data:
                raise ValueError("Data cannot be empty.")
            invalid_keys = [k for k in data if not isinstance(k, str)]
            if invalid_keys:
                raise TypeError(f"All keys must be strings: {invalid_keys}")
            invalid_values = [
                k
                for k, v in data.items()
                if isinstance(v, bool) or not isinstance(v, (int, float))
            ]
            if invalid_values:
                raise TypeError(f"Values must be numeric: {invalid_values}")
            negative_values = [k for k, v in data.items() if v < 0]
            if negative_values:
                raise ValueError(f"Values must be non-negative: {negative_values}")
            self._is_symbolic = False
            return data.copy()

        raise TypeError("Data must be a dict or a list of strings.")

    def _normalize_colors(
        self,
        colors: list[Union[str, StandardColor, ColorScheme]],
        count: int,
    ) -> list[Union[str, StandardColor, ColorScheme]]:
        if not colors:
            return ["#66ccff"] * count
        return [colors[i % len(colors)] for i in range(count)]

    def _rebuild(self) -> None:
        old_objects = self._group.objects.copy()
        self._group.objects.clear()
        try:
            self._build_chart()
            self._sync_pages(old_objects)
        except Exception:
            self._group.objects[:] = old_objects
            self._group.update_geometry()
            raise

    def _sync_pages(self, old_objects: list[Object]) -> None:
        """Replace this chart's objects on every attached page."""
        for page in self._pages:
            indices = [i for i, obj in enumerate(page.objects) if obj in old_objects]
            if not indices:
                for obj in self._group.objects:
                    page.add_object(obj)
                continue

            new_objects = self._group.objects
            shared = min(len(indices), len(new_objects))
            for index, obj in zip(indices[:shared], new_objects[:shared]):
                page.objects[index] = obj

            if len(new_objects) > shared:
                page.objects[indices[shared - 1] + 1 : indices[shared - 1] + 1] = (
                    new_objects[shared:]
                )
            elif len(indices) > shared:
                for index in reversed(indices[shared:]):
                    del page.objects[index]

    def _compute_fractions(
        self,
    ) -> tuple[list[tuple[str, Optional[float]]], list[float], float]:
        if isinstance(self._data, list):
            items: list[tuple[str, Optional[float]]] = [
                (label, None) for label in self._data
            ]
            count = len(items)
            return items, [1.0 / count] * count, 0.0

        items = [(label, float(val)) for label, val in self._data.items()]
        total = sum(val for _, val in items if val is not None)
        count = len(items)
        if self._proportional and total > 0:
            fractions = [(val or 0.0) / total for _, val in items]
        else:
            fractions = [1.0 / count] * count
        return items, fractions, total

    def _build_chart(self) -> None:
        x, y = self._position

        title_h = (
            (self._title_text_format.fontSize or 16) + self.TITLE_BOTTOM_MARGIN
            if self._title
            else 0
        )
        chart_y = y + title_h

        items, fractions, total = self._compute_fractions()
        count = len(items)
        total_spacing = self._segment_spacing * max(count - 1, 0)

        if self._background_color:
            self._add_background(title_h, total_spacing)
        if self._title:
            self._add_title()

        t_start = 0.0
        for i, ((label, value), frac) in enumerate(zip(items, fractions)):
            t_end = min(1.0, t_start + frac)
            seg_height = frac * self._height

            if self._inverted:
                w_top = self._width * (1.0 - t_start)
                w_bot = self._width * (1.0 - t_end)
                seg_width = w_top
                inset = (w_top - w_bot) / 2.0
            else:
                w_top = self._width * t_start
                w_bot = self._width * t_end
                seg_width = w_bot
                inset = (w_bot - w_top) / 2.0

            seg_x = x + (self._width - seg_width) / 2.0
            seg_y = chart_y + t_start * self._height + i * self._segment_spacing

            seg_color = self._segment_colors[i]
            seg_text = self._label_formatter(label, value, total)

            segment = Object(
                value=seg_text,
                position=(seg_x, seg_y),
                width=seg_width,
                height=seg_height,
                fillColor=None if isinstance(seg_color, ColorScheme) else seg_color,
                color_scheme=(
                    seg_color if isinstance(seg_color, ColorScheme) else None
                ),
            )
            style_attrs = {
                "shape": "trapezoid",
                "perimeter": "trapezoidPerimeter",
                "fixedSize": 1,
                "size": round(inset, 2),
                "whiteSpace": "wrap",
            }
            if self._inverted:
                style_attrs["flipV"] = 1
            segment.apply_attribute_dict(style_attrs)
            segment.text_format = deepcopy(self._label_text_format)

            self._group.add_object(segment)
            t_start = t_end

        self._group.update_geometry()

    def _add_background(
        self, title_h: Union[int, float], total_spacing: Union[int, float]
    ) -> None:
        x, y = self._position
        bg = Object(
            value="",
            position=(x - self.BACKGROUND_PADDING, y - self.BACKGROUND_PADDING),
            width=self._width + 2 * self.BACKGROUND_PADDING,
            height=self._height + total_spacing + title_h + 2 * self.BACKGROUND_PADDING,
            fillColor=self._background_color,
            strokeColor=None,
        )
        self._group.add_object(bg)

    def _add_title(self) -> None:
        x, y = self._position
        title_height = (self._title_text_format.fontSize or 16) + 4

        title_obj = Object(
            value=self._title,
            position=(x, y),
            width=self._width,
            height=title_height,
            fillColor="none",
            strokeColor="none",
        )
        title_obj.text_format = deepcopy(self._title_text_format)
        title_obj.text_format.align = "center"
        title_obj.text_format.verticalAlign = "top"

        self._group.add_object(title_obj)

    def __repr__(self) -> str:
        kind = "inverted=True" if self._inverted else "inverted=False"
        return (
            f"PyramidChart(segments={len(self._data)}, {kind}, "
            f"position={self._position})"
        )
