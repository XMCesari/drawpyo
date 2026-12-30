from itertools import combinations
from xml.etree import ElementTree

import pytest

from drawpyo import Page
from drawpyo.diagram import List, Object, Table
from drawpyo.diagram_types import GraphDiagram
from drawpyo.drawio_import.raw import RawMxCell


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


def assert_rejected_without_changes(target, match, *related):
    source = Object(id="source", position=(10, 20))
    objects = (source, target, *related)

    def snapshot():
        return [(obj.page, obj.parent, obj.xml, tuple(obj.children)) for obj in objects]

    before = snapshot()
    with pytest.raises(ValueError, match=match):
        GraphDiagram.from_adjacency_list({source: [target]})
    assert snapshot() == before


def test_rejects_parented_target_without_changing_existing_page():
    page = Page()
    parent = Object(page=page)
    child = Object(parent=parent)
    before = page.xml
    assert_rejected_without_changes(child, "unattached", parent)
    assert page.xml == before


@pytest.mark.parametrize("node_id", [None, "", "  ", 0, "1", "source"])
def test_rejects_invalid_node_id(node_id):
    assert_rejected_without_changes(Object(id=node_id), "ID")


@pytest.mark.parametrize("wrapper", ["object_attributes", "user_object_attributes"])
@pytest.mark.parametrize("override", ["source", "other", "", "0", "1"])
def test_rejects_wrapper_id_that_breaks_edge_references(wrapper, override):
    target = Object(id="target", **{wrapper: {"id": override}})
    assert_rejected_without_changes(target, "ID")


def test_wrapped_nodes_keep_matching_edge_references():
    a = Object(id=42, object_attributes={"id": "42"})
    b = Object(id="b", user_object_attributes={"label": "B"})
    graph = GraphDiagram.from_adjacency_list({a: [b]})
    root = ElementTree.fromstring(graph.page.xml)
    edge = root.find(".//mxCell[@edge='1']")
    assert edge.get("source") == root.find(".//object").get("id") == "42"
    assert edge.get("target") == root.find(".//UserObject").get("id") == "b"


def test_rejects_populated_list_without_detaching_items():
    node = List(list_items=["First", "Second"])
    assert_rejected_without_changes(node, "single-cell", *node.children)


def test_rejects_object_with_children():
    parent = Object()
    child = Object(parent=parent)
    assert_rejected_without_changes(parent, "single-cell", child)


def test_empty_list_is_a_single_cell():
    node = List()
    graph = GraphDiagram.from_adjacency_list({node: []})
    root = ElementTree.fromstring(graph.page.xml)
    (vertex,) = root.findall(".//mxCell[@vertex='1']")
    assert vertex.get("id") == str(node.id)


def test_rejects_table_without_moving_its_cells():
    table = Table(rows=[["A"]])
    row = table.children[0]
    page = Page()
    cell = row.children[0]
    cell.page = page
    before = page.xml
    assert_rejected_without_changes(table, "single-cell", row, cell)
    assert page.xml == before


def test_rejects_compound_library_object_without_attaching_parts():
    cells = [RawMxCell(id="a", is_vertex=True), RawMxCell(id="b", is_vertex=True)]
    library = {"icon": {"width": 80, "height": 80, "cells": cells}}
    icon = Object.create_from_library(library, "icon")
    assert_rejected_without_changes(icon, "single-cell", *icon.children)
