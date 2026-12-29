from itertools import combinations
from xml.etree import ElementTree

import pytest

from drawpyo import Page
from drawpyo.diagram import Object
from drawpyo.diagram_types import GraphDiagram


def test_write_preserves_objects_and_manual_layout(tmp_path):
    a = Object(value="A", position=(10, 20), fillColor="#abcdef")
    b = Object(value="B", position=(200, 20))
    graph = GraphDiagram.from_adjacency_list(
        {a: [b]}, file_name="example.drawio", file_path=tmp_path
    )
    assert graph.objects == [a, b]
    assert all(node.page is graph.page for node in graph.objects)
    graph.edges[0].strokeColor = "#123456"
    graph.write()

    root = ElementTree.parse(tmp_path / "example.drawio")
    vertices = {c.get("id"): c for c in root.findall(".//mxCell[@vertex='1']")}
    assert set(vertices) == {str(a.id), str(b.id)}
    cell = vertices[str(a.id)]
    assert "fillColor=#abcdef;" in cell.get("style")
    geometry = cell.find("mxGeometry")
    assert (geometry.get("x"), geometry.get("y")) == ("10", "20")
    (edge,) = root.findall(".//mxCell[@edge='1']")
    assert (edge.get("source"), edge.get("target")) == (str(a.id), str(b.id))
    assert "strokeColor=#123456;" in edge.get("style")
    assert "endArrow=classic;" in edge.get("style")


def test_undirected_graph_deduplicates_mirrors_repeats_and_loops():
    a, b, c = (Object(value=v) for v in "ABC")
    graph = GraphDiagram.from_adjacency_list(
        {a: [b, b], b: [a, c], c: [b, c, c]}, directed=False
    )
    assert [(e.source, e.target) for e in graph.edges] == [(a, b), (b, c), (c, c)]
    graph.auto_layout()
    cells = ElementTree.fromstring(graph.page.xml).findall(".//mxCell[@edge='1']")
    assert len(cells) == 3
    assert all("endArrow=none;" in cell.get("style") for cell in cells)


def test_directed_cycle_and_disconnected_components_have_stable_layout():
    def layout():
        a, b, c, d, e, f = (Object(value=v) for v in "ABCDEF")
        graph = GraphDiagram.from_adjacency_list(
            {a: [b, c], b: [a, c], c: [a], d: [], e: iter([f])}
        )
        assert graph.objects == [a, b, c, d, e, f]
        assert [(e.source, e.target) for e in graph.edges] == [
            (a, b),
            (a, c),
            (b, a),
            (b, c),
            (c, a),
            (e, f),
        ]
        graph.auto_layout()
        for first, second in combinations(graph.objects, 2):
            x, y = first.position
            u, v = second.position
            assert (
                x + first.width <= u
                or u + second.width <= x
                or y + first.height <= v
                or v + second.height <= y
            )
        xml = graph.page.xml
        graph.auto_layout()
        assert graph.page.xml == xml
        return [node.position for node in graph.objects]

    assert layout() == layout()


def test_invalid_input_does_not_partially_attach_nodes():
    a = Object()
    page = Page()
    b = Object(page=page)
    with pytest.raises(ValueError, match="unattached"):
        GraphDiagram.from_adjacency_list({a: [b]})
    with pytest.raises(TypeError, match="Object"):
        GraphDiagram.from_adjacency_list({a: ["B"]})
    with pytest.raises(ValueError, match="ID"):
        GraphDiagram.from_adjacency_list({a: [Object(id=a.id)]})
    assert a.page is None
    assert b.page is page
