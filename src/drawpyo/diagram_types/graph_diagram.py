"""Build a Draw.io diagram from an adjacency list of existing objects."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from os import PathLike

from ..diagram.edges import Edge
from ..diagram.extended_objects import Table
from ..diagram.objects import Object
from ..file import File
from ..page import Page
from ._graph_layout import ROUTING_FRAME_MARGIN, layout_directed_graph, route_edges


class GraphDiagram:
    """A graph of Draw.io objects with optional automatic layout."""

    def __init__(
        self,
        *,
        file_name: str = "Graph.drawio",
        file_path: str | PathLike[str] = ".",
    ) -> None:
        self.file = File(file_name=file_name, file_path=str(file_path))
        self.page = Page(file=self.file, name="Graph")
        self.objects: list[Object] = []
        self.edges: list[Edge] = []

    @classmethod
    def from_adjacency_list(
        cls,
        adjacency_list: Mapping[Object, Iterable[Object]],
        *,
        directed: bool = True,
        file_name: str = "Graph.drawio",
        file_path: str | PathLike[str] = ".",
    ) -> GraphDiagram:
        """Attach the supplied objects to a new page without moving them.

        Each directed entry creates an edge. For undirected graphs, only the
        first occurrence of each unordered pair creates an edge.
        """
        # Collect and validate the entire graph before changing any object's page.
        nodes = dict.fromkeys(adjacency_list)
        pairs = []
        seen = set()
        for source, targets in adjacency_list.items():
            for target in targets:
                nodes[target] = None
                if not directed:
                    pair = frozenset((source, target))
                    if pair in seen:
                        continue
                    seen.add(pair)
                pairs.append((source, target))

        # Draw.io reserves 0 and 1 for the root and its default layer.
        ids = {"0", "1"}
        for node in nodes:
            if not isinstance(node, Object):
                raise TypeError("Graph nodes must be Object instances")
            if (
                node.page is not None
                or node.parent is not None
                or node.xml_parent is not None
            ):
                raise ValueError("Graph nodes must be unattached objects")
            # A compound node can attach extra cells or leave its children behind.
            if (
                isinstance(node, Table)
                or node.children
                or getattr(node, "_library_parts", None)
            ):
                raise ValueError("Graph nodes must be single-cell objects")

            node_id = str(node.id)
            if node.id is None or not node_id.strip():
                raise ValueError("Graph nodes must have a non-empty ID")
            if node_id in ids:
                raise ValueError(f"Duplicate or reserved node ID: {node.id}")
            # Edges use node.id, but a wrapper can override the ID in the XML.
            wrapper = node.user_object_attributes or node.object_attributes
            wrapper_id = wrapper.get("id")
            if wrapper_id is not None and str(wrapper_id) != node_id:
                raise ValueError("Wrapper ID must match the node ID")
            ids.add(node_id)

        diagram = cls(file_name=file_name, file_path=file_path)
        diagram.objects = list(nodes)
        for node in diagram.objects:
            node.page = diagram.page
        diagram.edges = [
            Edge(
                page=diagram.page,
                source=source,
                target=target,
                line_end_target="classic" if directed else "none",
                endFill_target=directed,
            )
            for source, target in pairs
        ]
        return diagram

    def auto_layout(self) -> None:
        """Place nodes and route edges in input order, independent of memory IDs."""
        if not self.objects:
            return

        keys = {obj: f"node:{i:08d}" for i, obj in enumerate(self.objects)}
        sizes = {key: (int(obj.width), int(obj.height)) for obj, key in keys.items()}
        edges = [(keys[e.source], keys[e.target], e) for e in self.edges]
        positions = layout_directed_graph(
            list(keys.values()),
            [(source, target) for source, target, _ in edges],
            sizes,
            direction="down",
            layer_spacing=80,
            node_spacing=40,
            component_spacing=100,
        )
        padding = 40
        offset = padding + ROUTING_FRAME_MARGIN
        for obj, key in keys.items():
            x, y = positions[key]
            obj.position = (x + offset, y + offset)

        route_edges({key: obj for obj, key in keys.items()}, edges, direction="down")
        bounds = [
            (o.position[0] + o.width, o.position[1] + o.height) for o in self.objects
        ]
        bounds.extend((p.x, p.y) for e in self.edges for p in e.geometry.points)
        self.page.width = max(850, max(x for x, _ in bounds) + padding)
        self.page.height = max(1100, max(y for _, y in bounds) + padding)

    def write(self, **kwargs: object) -> str:
        """Write the current layout and return the path to the Draw.io file."""
        return self.file.write(**kwargs)
