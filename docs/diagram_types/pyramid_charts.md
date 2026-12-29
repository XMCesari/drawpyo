# Pyramid Charts

A pyramid chart visualizes hierarchical levels, workflows, or single-series datasets as stacked horizontal bands forming a triangle. Setting `inverted=True` flips the pyramid into a funnel chart.

## Create a Symbolic Pyramid Chart

Pass a list of labels (ordered from top to bottom) to create an equal-height symbolic pyramid:

```python
import drawpyo
from drawpyo.diagram_types import PyramidChart

page = drawpyo.Page()
chart = PyramidChart(
    ["Vision", "Strategy", "Tactics", "Execution"],
    title="Planning Hierarchy",
    segment_colors=["#4e79a7", "#59a14f", "#f28e2b", "#e15759"],
)
chart.add_to_page(page)
```

## Create a Proportional Pyramid or Funnel Chart

Pass a dictionary mapping labels to non-negative numeric values. By default (`proportional=True`), each segment's height is proportional to its value. Set `inverted=True` for a funnel chart:

```python
funnel = PyramidChart(
    {
        "Visitors": 1000,
        "Signups": 400,
        "Active Users": 200,
        "Customers": 80,
    },
    title="Conversion Funnel",
    inverted=True,
    width=360,
    height=260,
    segment_spacing=4,
)
```

## Parameters

| Parameter | Effect | Default |
| --- | --- | --- |
| `position` | Top-left chart position as `(x, y)` | `(0, 0)` |
| `width` | Base width (or top width when `inverted=True`) | `300` |
| `height` | Total height of segments (excluding spacing) | `240` |
| `segment_spacing` | Vertical gap between segments | `0` |
| `inverted` | Render an inverted pyramid (funnel chart) | `False` |
| `proportional` | Size dict segments proportionally to values | `True` |
| `segment_colors` | List of colors or `ColorScheme` objects (cycled if shorter than data) | `["#66ccff"]` |
| `title` | Optional chart title | `None` |
| `title_text_format` | `TextFormat` applied to the title | `TextFormat()` |
| `label_text_format` | `TextFormat` applied to segment labels | `TextFormat()` |
| `background_color` | Optional background rectangle fill color | `None` |
| `label_formatter` | Callable `(label, value, total) -> str` for segment text | `default_label_formatter` |
