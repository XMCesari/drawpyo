"""Remove a graph of dependent cells before the next serialization."""

from collections import defaultdict

from .base_diagram import DiagramBase
from .edges import Edge
from .objects import Object


def remove_element(element: DiagramBase, *, cascade: bool = True, page=None) -> None:
    pending = [element]
    removed = {}
    pages = set()
    dependents = defaultdict(list)

    def index_page(owner):
        if owner is None or owner in pages:
            return
        pages.add(owner)
        for cell in owner.objects:
            if isinstance(cell, DiagramBase) and cell.xml_parent is not None:
                dependents[id(cell.xml_parent)].append(cell)
            if isinstance(cell, Object) and cell.parent is not None:
                dependents[id(cell.parent)].append(cell)
            if isinstance(cell, Edge):
                for endpoint in (cell.source, cell.target):
                    if endpoint is not None:
                        dependents[id(endpoint)].append(cell)

    index_page(page)
    while pending:
        cell = pending.pop()
        key = id(cell)
        if key in removed:
            continue
        removed[key] = cell
        index_page(cell.page)
        children = dependents[key]
        if isinstance(cell, Object):
            children.extend((*cell.children, *cell.in_edges, *cell.out_edges))
            if children and not cascade:
                raise ValueError(
                    f"Cannot remove {cell.value!r} with children or connected edges. "
                    "Use cascade=True or remove the dependencies first."
                )
        pending.extend(children)

    vertices = {
        cell for owner in pages for cell in owner.objects if isinstance(cell, Object)
    }
    for cell in removed.values():
        if isinstance(cell, Edge):
            vertices.update(v for v in (cell.source, cell.target) if v is not None)
            cell._source = cell._target = None
    for vertex in vertices:
        vertex.in_edges[:] = [e for e in vertex.in_edges if id(e) not in removed]
        vertex.out_edges[:] = [e for e in vertex.out_edges if id(e) not in removed]

    resize = set()
    for cell in removed.values():
        for parent in (getattr(cell, "parent", None), cell.xml_parent):
            if isinstance(parent, Object) and cell in parent.children:
                parent.children.remove(cell)
                if id(parent) not in removed and parent.autosize_to_children:
                    resize.add(parent)
        if isinstance(cell, Object):
            cell.parent = None
            cell.children.clear()
            cell.in_edges.clear()
            cell.out_edges.clear()
        cell.xml_parent = None
        cell.page = None

    for owner in pages:
        owner.objects[:] = [cell for cell in owner.objects if id(cell) not in removed]
    for parent in resize:
        parent.resize_to_children()
