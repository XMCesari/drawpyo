# Graphs from adjacency lists

Use `GraphDiagram.from_adjacency_list()` to connect existing Draw.io objects.
Each key is a source and its values are the targets. A target does not need
its own key. Use an empty list for an isolated node.

```python
from drawpyo.diagram import Object
from drawpyo.diagram_types import GraphDiagram

start = Object(value="Start", fillColor="#dae8fc")
review = Object(value="Review")
done = Object(value="Done")
note = Object(value="Notes")

graph = GraphDiagram.from_adjacency_list(
    {start: [review], review: [start, done], note: []},
    file_name="review.drawio",
)
graph.auto_layout()
graph.edges[0].strokeColor = "#0050ef"
graph.write()
```

The graph accepts unattached, single-cell objects. A node cannot already
belong to a page or parent. Tables, multi-cell library icons and objects
with children are not supported. For example, a `List` can be a node only
when it has no items.

Use unique, non-empty IDs other than `0` and `1`. If you set an
ID in `object_attributes` or `user_object_attributes`, it must match the
node ID so edges can reference the exported cell.

The graph adds the objects to a new page, preserving their styles and positions.
If you set positions yourself, skip `auto_layout()`. Calling it places the
nodes and routes the edges again. Use the same key and target order for
repeatable layouts.

By default, each entry in a target list creates a directed edge. Pass
`directed=False` for undirected graphs. For example, `{a: [b, b], b: [a]}`
then creates one edge without an arrowhead.

`graph.objects` lists the keys first, followed by target-only nodes in
order of discovery. `graph.edges` contains the generated [edges](../usage/edges.md)
in input order, so you can style them before writing the file.
