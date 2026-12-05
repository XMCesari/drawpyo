# Object links

Drawpyo can attach hyperlinks to diagram objects (and edges) through the
`link` / `link_target` properties. Links are serialized with Draw.io's
`UserObject` wrapper, alongside optional `tag` and `tooltip` metadata.

## External URL

```python
import drawpyo
from drawpyo.diagram import Object

file = drawpyo.File()
page = drawpyo.Page(file=file)
Object(
    value="Docs",
    page=page,
    link="https://example.com/docs",
    link_target="_blank",
)
```

## Internal page link

Internal navigation uses Draw.io's `data:page/id,<diagram_id>` form. The id
must be the destination **page's diagram id** (`page.diagram.id`), which is
what Draw.io writes on the `<diagram>` element:

```python
overview = drawpyo.Page(file=file, name="Overview")
details = drawpyo.Page(file=file, name="Details")
Object(
    value="Open details",
    page=overview,
    link=f"data:page/id,{details.diagram.id}",
)
```

## Metadata ownership

`tag`, `tooltip`, `link`, and `link_target` are the source of truth. When an
object also carries `user_object_attributes` / `object_attributes` for custom
keys, those custom keys are preserved, but the owned fields above always
follow the properties on export (including clearing a link by setting
`obj.link = None`).
