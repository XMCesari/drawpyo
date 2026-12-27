from xml.etree import ElementTree

import pytest

from drawpyo import Page
from drawpyo.diagram import DiagramBase, Edge, Object


def test_remove_edge_also_removes_its_label():
    page = Page()
    left, right = Object(page=page), Object(page=page)
    edge = Edge(page=page, source=left, target=right)
    label = DiagramBase(xml_parent=edge, xml_class="mxCell")
    assert label in page.objects
    edge.remove()
    edge.remove()
    assert left.out_edges == right.in_edges == []
    assert edge.page is edge.source is edge.target is None
    assert label.xml_parent is None
    assert page.objects[2:] == [left, right]


def test_remove_subtree_keeps_unrelated_cells_and_edges():
    page = Page()
    outer = Object(page=page)
    parent = Object(page=page, parent=outer)
    child = Object(page=page, parent=parent)
    leaf = Object(page=page, parent=child)
    other = Object(page=page)
    keep = Edge(page=page, source=outer, target=other)
    edges = [
        Edge(page=page, source=leaf, target=leaf),
        Edge(page=page, source=other, target=child),
        Edge(page=page, source=parent, target=other),
        Edge(page=page, source=parent, target=leaf),
    ]
    before = page.xml
    with pytest.raises(ValueError, match="cascade"):
        page.remove_object(parent, cascade=False)
    assert page.xml == before
    page.remove_object(parent)
    parent.remove()
    assert outer.children == []
    assert other.in_edges == outer.out_edges == [keep]
    assert other.out_edges == []
    assert page.objects[2:] == [outer, other, keep]
    ids = {cell.get("id") for cell in ElementTree.fromstring(page.xml).iter("mxCell")}
    for cell in [parent, child, leaf, *edges]:
        assert cell.page is None
        assert str(cell.id) not in ids
    for vertex in (parent, child, leaf):
        assert vertex.parent is None
        assert vertex.children == vertex.in_edges == vertex.out_edges == []


def test_detached_elements_and_disconnected_edges():
    parent = Object()
    child = Object(parent=parent)
    edge = Edge(source=child)
    parent.remove()
    assert child.parent is edge.source is None
    edge.remove()
    Edge().remove()


def test_unlinking_preserves_the_element():
    page = Page()
    parent = Object(page=page)
    child = Object(page=page, parent=parent)
    edge = Edge(page=page, source=child, target=parent)
    parent.remove_object(child)
    assert child in page.objects and child.parent is None
    del edge.source
    assert edge in page.objects and edge.target is parent
    del parent.page
    assert edge.target is parent and edge in page.objects


def test_structural_cells_cannot_be_removed():
    page = Page()
    before = page.xml
    for structural in list(page.objects):
        with pytest.raises(ValueError, match="root or default layer"):
            page.remove_object(structural)
    assert page.xml == before


def test_wrong_page_refuses_removal():
    page = Page()
    other = Page()
    vertex = Object(page=page)
    before = page.xml, other.xml
    with pytest.raises(ValueError, match="another page"):
        other.remove_object(vertex)
    assert (page.xml, other.xml) == before


def test_page_finds_edge_even_with_missing_reverse_reference():
    page = Page()
    vertex = Object(page=page)
    edge = Edge(page=page, source=vertex)
    vertex.out_edges.clear()
    vertex.remove()
    assert edge not in page.objects and edge.source is None


def test_cyclic_child_relationship_is_processed_once():
    page = Page()
    a = Object(page=page, autosize_to_children=False)
    b = Object(page=page, parent=a, autosize_to_children=False)
    a.parent = b
    a.remove()
    assert len(page.objects) == 2
    assert a.parent is b.parent is None
    assert a.children == b.children == []


def test_detaching_child_resizes_surviving_container():
    page = Page()
    parent = Object(page=page, autosize_to_children=True, autocontract=True)
    Object(page=page, parent=parent, position=(0, 0))
    far = Object(page=page, parent=parent, position=(400, 0))
    parent.resize_to_children()
    width = parent.width
    far.remove()
    assert parent.width < width
