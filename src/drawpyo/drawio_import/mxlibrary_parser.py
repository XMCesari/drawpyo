import json
import base64
import html
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
import urllib.parse
import zlib
from typing import Dict, Any, List, Tuple
import logging

from ..diagram import Edge, Object, Point
from .drawio_parser import _parse_cells
from .raw import RawMxCell

logger = logging.getLogger(__name__)


def _decode_library_xml(xml_encoded: str) -> str:
    """Decode the XML payload stored in a draw.io mxlibrary item."""
    xml_str = html.unescape(xml_encoded)

    if xml_str.lstrip().startswith("<"):
        return xml_str

    try:
        compressed = base64.b64decode(xml_str, validate=True)
    except Exception:
        return urllib.parse.unquote(xml_str)

    for window_bits in (-15, zlib.MAX_WBITS):
        try:
            decoded = zlib.decompress(compressed, window_bits).decode("utf-8")
            return urllib.parse.unquote(decoded)
        except Exception:
            continue

    return xml_str


def _is_structural(cell: Any) -> bool:
    """True for the graph-model root cell (id 0) and default layer (id 1, parent 0).

    A cell marked as vertex or edge is real content and never structural, even
    with those ids. Accepts an ``ET.Element`` or a ``RawMxCell``.
    """
    if isinstance(cell, ET.Element):
        cell_id, parent = cell.get("id"), cell.get("parent")
        is_shape = cell.get("vertex") == "1" or cell.get("edge") == "1"
    else:
        cell_id, parent = cell.id, cell.parent
        is_shape = cell.is_vertex or cell.is_edge
    if is_shape:
        return False
    return (cell_id == "0" and parent is None) or (cell_id == "1" and parent == "0")


def parse_mxlibrary(content: str) -> Tuple[Dict[str, Dict[str, Any]], List[str]]:
    """
    Parses an mxlibrary file content and extracts shape definitions.

    Args:
        content: The string content of the mxlibrary file.

    Returns:
        A tuple of (shapes_dict, errors_list) where:
        - shapes_dict: Dictionary with keys as titles and values as dicts containing
          properties like baseStyle, width, height, and xml_class. ``cells`` lists
          every cell of the item as a ``RawMxCell`` (the draw.io importer's
          representation), except the graph-model root cell and default layer.
          It is metadata and is not applied as a style attribute.
        - errors_list: List of error messages for shapes that couldn't be parsed.
    """
    errors: List[str] = []
    clean_content = (
        content.replace("<mxlibrary>", "").replace("</mxlibrary>", "").strip()
    )

    try:
        data = json.loads(clean_content)
    except json.JSONDecodeError as e:
        # Try to extract JSON array from content
        start = content.find("[")
        end = content.rfind("]")
        if start != -1 and end != -1:
            try:
                data = json.loads(content[start : end + 1])
            except json.JSONDecodeError:
                errors.append(f"Failed to parse JSON content: {str(e)}")
                return {}, errors
        else:
            errors.append(f"No valid JSON array found in content: {str(e)}")
            return {}, errors

    shapes: Dict[str, Dict[str, Any]] = {}

    if not isinstance(data, list):
        errors.append(f"Expected JSON array, got {type(data).__name__}")
        return {}, errors

    for idx, item in enumerate(data):
        if not isinstance(item, dict):
            errors.append(f"Item {idx}: Expected dict, got {type(item).__name__}")
            continue

        title = item.get("title", "Untitled")
        w = item.get("w", 0)
        h = item.get("h", 0)
        xml_encoded = item.get("xml")

        if not xml_encoded:
            errors.append(f"Item {idx} ({title}): Missing 'xml' field")
            continue

        xml_str = _decode_library_xml(xml_encoded)

        try:
            try:
                root_element = ET.fromstring(xml_str)
            except ET.ParseError:
                root_element = ET.fromstring(f"<root>{xml_str}</root>")

            container = ET.Element("root")
            container.append(root_element)
            elements = [c for c in container.iter("mxCell") if not _is_structural(c)]

            main_cell = next((c for c in elements if c.get("vertex") == "1"), None)
            if main_cell is None and elements:
                main_cell = elements[0]

            if main_cell is not None:
                # Reuse the draw.io importer so edge waypoints and object/UserObject
                # wrappers are kept.
                # shortcut: cells without an id are skipped by the importer, so
                # they only contribute to baseStyle; revisit if such items matter.
                shapes[title] = {
                    "baseStyle": main_cell.get("style", ""),
                    "width": w,
                    "height": h,
                    "xml_class": "mxCell",
                    "cells": [
                        c
                        for c in _parse_cells(container).values()
                        if not _is_structural(c)
                    ],
                }
            else:
                errors.append(f"Item {idx} ({title}): No valid mxCell found in XML")

        except ET.ParseError as e:
            errors.append(f"Item {idx} ({title}): XML parse error - {str(e)}")
        except Exception as e:
            errors.append(f"Item {idx} ({title}): Unexpected error - {str(e)}")

    return shapes, errors


def load_mxlibrary(file_path_or_url: str) -> Dict[str, Dict[str, Any]]:
    """
    Loads an mxlibrary from a file path or URL and parses it.

    Args:
        file_path_or_url: Local file path or HTTP/HTTPS URL.

    Returns:
        Dictionary of shapes.

    Raises:
        ValueError: If the file/URL cannot be loaded or parsed.
        FileNotFoundError: If the local file doesn't exist.
        urllib.error.URLError: If the URL cannot be accessed.
    """
    content = ""

    try:
        if file_path_or_url.lower().startswith(("http://", "https://")):
            try:
                with urllib.request.urlopen(file_path_or_url, timeout=30) as response:
                    content = response.read().decode("utf-8")
            except urllib.error.HTTPError as e:
                raise ValueError(
                    f"Failed to fetch mxlibrary from URL '{file_path_or_url}': "
                    f"HTTP {e.code} - {e.reason}"
                ) from e
            except urllib.error.URLError as e:
                raise ValueError(
                    f"Failed to access URL '{file_path_or_url}': {str(e.reason)}"
                ) from e
            except Exception as e:
                raise ValueError(
                    f"Unexpected error fetching URL '{file_path_or_url}': {str(e)}"
                ) from e
        else:
            try:
                with open(file_path_or_url, "r", encoding="utf-8") as f:
                    content = f.read()
            except FileNotFoundError:
                raise FileNotFoundError(
                    f"mxlibrary file not found: '{file_path_or_url}'"
                )
            except PermissionError:
                raise ValueError(
                    f"Permission denied reading file: '{file_path_or_url}'"
                )
            except Exception as e:
                raise ValueError(
                    f"Error reading file '{file_path_or_url}': {str(e)}"
                ) from e

        shapes, errors = parse_mxlibrary(content)

        if errors:
            logger.warning(
                f"Encountered {len(errors)} error(s) while parsing mxlibrary "
                f"from '{file_path_or_url}': {'; '.join(errors[:5])}"
                + (" ..." if len(errors) > 5 else "")
            )

        if not shapes:
            logger.warning(
                f"No valid shapes found in mxlibrary '{file_path_or_url}'. "
                f"Errors: {'; '.join(errors)}"
            )
            return {}

        return shapes

    except (ValueError, FileNotFoundError) as e:
        # Re-raise our custom errors
        raise
    except Exception as e:
        # Catch any unexpected errors
        raise ValueError(
            f"Unexpected error loading mxlibrary from '{file_path_or_url}': {str(e)}"
        ) from e


class _LibraryEdge(Edge):
    """Keep the original mxGraph style, including options outside the Edge presets."""

    def __init__(self, cell: RawMxCell, parent: Object, **kwargs: Any):
        super().__init__(label=cell.value, **kwargs)
        self._library_style = cell.style or ""
        # The XML parent owns the coordinate system, not a child vertex.
        self._xml_parent = parent
        geo = cell.geometry
        if geo:
            self.label_position, self.label_offset = geo.x, geo.y
            self.geometry.width, self.geometry.height = geo.width, geo.height
            self.geometry.relative = int(geo.relative)
            for x, y in geo.points:
                self.add_point(x, y)

    @property
    def style(self) -> str:
        return self._library_style

    @property
    def attributes(self) -> Dict[str, Any]:
        attrs = super().attributes
        # Free endpoints use sourcePoint / targetPoint, not a link to the layer.
        if self.source is None:
            attrs.pop("source")
        if self.target is None:
            attrs.pop("target")
        return attrs


def _instantiate_compound(
    entry: Dict[str, Any], cls: type[Object], **kwargs: Any
) -> Object:
    """Build one independent graph, keeping the source IDs only for lookup."""
    cells = entry["cells"]
    ids = {c.id for c in cells}
    roots = [c for c in cells if c.parent not in ids]
    if not roots:
        raise ValueError("The library item has no top-level cell")
    # Constructing the icon can attach it to an existing parent.
    vertex_ids = {cell.id for cell in cells if not cell.is_edge}
    for cell in cells:
        if cell.is_edge:
            for ref in (cell.source, cell.target):
                if ref is not None and ref not in vertex_ids:
                    raise ValueError(
                        f"Unknown endpoint '{ref}' for library edge '{cell.id}'"
                    )
    root = roots[0] if len(roots) == 1 and not roots[0].is_edge else None
    if root and root.geometry and (root.geometry.x or root.geometry.y):
        # Its offset is part of the drawing, independent of the insertion point.
        root = None
    page = kwargs.pop("page", None)

    # Reuse a single group root. Siblings need an enclosing group so callers
    # can move the whole icon or attach an external edge to it.
    kwargs.setdefault("width", entry["width"])
    kwargs.setdefault("height", entry["height"])
    kwargs.setdefault("baseStyle", (root.style or "").rstrip(";") if root else "group")
    kwargs.setdefault("rounded", None)
    kwargs.setdefault("whiteSpace", None)
    if root:
        kwargs.setdefault("connectable", root.connectable)
    value_overridden = "value" in kwargs
    kwargs.setdefault("value", root.value if root else "")
    icon = cls(**kwargs)
    if "line_pattern" not in kwargs:
        icon.dashed = None
    # Keep arbitrary draw.io styles without reapplying constructor arguments
    # such as parent, which would register the same child twice.
    icon.apply_attribute_dict(
        {
            key: value
            for key, value in kwargs.items()
            if key in ("dashed", "dashPattern")
            or (key != "gradient" and not hasattr(icon, key))
        }
    )

    # A connector may precede its endpoints in the library.
    vertices: Dict[str, Object] = {}
    for cell in cells:
        if cell.is_edge:
            continue
        if cell is root:
            obj = icon
        else:
            obj = Object(
                baseStyle=(cell.style or "").rstrip(";"),
                value=cell.value or "",
                rounded=None,
                whiteSpace=None,
            )
            obj.dashed = None
            obj.connectable = cell.connectable
            if cell.geometry:
                geo = cell.geometry
                obj.position_rel_to_parent = (geo.x or 0, geo.y or 0)
                obj.width, obj.height = geo.width, geo.height
        if cell.geometry:
            obj.geometry.relative = cell.geometry.relative
        vertices[cell.id] = obj

    # Keep the drawing order, including edges and wrapped cells.
    icon._library_parts = []
    for cell in cells:
        parent = vertices.get(cell.parent, icon)
        if cell.is_edge:
            part = _LibraryEdge(
                cell,
                parent,
                source=vertices.get(cell.source),
                target=vertices.get(cell.target),
            )
        else:
            part = vertices[cell.id]
            if cell is not root:
                parent.add_object(part)
        if cell.geometry:
            for name, (x, y) in cell.geometry.named_points.items():
                part.geometry.named_points.append(Point(x=x, y=y, as_attribute=name))
        for name in ("object_attributes", "user_object_attributes"):
            attrs = getattr(cell, name).copy()
            attrs.pop("id", None)
            if cell is root and value_overridden and "label" in attrs:
                attrs["label"] = icon.value
            getattr(part, name).update(attrs)
        if part is not icon:
            icon._library_parts.append(part)

    icon.page = page
    return icon
