"""Regression tests for link/tag/tooltip metadata ownership (#157)."""

from __future__ import annotations

import xml.etree.ElementTree as ET

import drawpyo
import pytest
from drawpyo.diagram import Object
from drawpyo.drawio_import.drawio_parser import ParsedDiagram, _update_page_links


def test_clearing_imported_link_removes_it_from_serialized_xml():
    obj = Object(
        value="Node",
        link="https://example.test/a",
        user_object_attributes={"custom": "meta", "link": "https://example.test/a"},
    )
    assert "link=" in obj.xml
    obj.link = None
    xml = obj.xml
    assert "link=" not in xml
    assert 'custom="meta"' in xml
    assert "link" not in obj.user_object_attributes


def test_replacing_link_and_custom_link_target():
    obj = Object(value="Node", link="https://example.test/a", link_target="_blank")
    obj.link = "https://example.test/b"
    obj.link_target = "_self"
    xml = obj.xml
    assert 'link="https://example.test/b"' in xml
    assert 'linkTarget="_self"' in xml


def test_updating_wrapper_dict_does_not_override_property_on_export():
    obj = Object(
        value="Node",
        link="https://property.test",
        user_object_attributes={"link": "https://dict.test", "custom": "x"},
    )
    # Property is source of truth for export.
    assert 'link="https://property.test"' in obj.xml
    assert 'custom="x"' in obj.xml


def test_combined_link_tag_tooltip_and_custom_attrs():
    obj = Object(
        value="Node",
        tag="group-a",
        tooltip="Hello",
        link="https://example.test",
        link_target="_blank",
        user_object_attributes={"custom": "meta"},
    )
    xml = obj.xml
    assert 'tags="group-a"' in xml
    assert 'tooltip="Hello"' in xml
    assert 'link="https://example.test"' in xml
    assert 'linkTarget="_blank"' in xml
    assert 'custom="meta"' in xml
    assert xml.count("<UserObject") == 1


def test_modifying_imported_label_updates_wrapper():
    obj = Object(
        value="Old",
        user_object_attributes={"label": "Old", "custom": "meta"},
    )
    obj.value = "New"
    assert obj.user_object_attributes["label"] == "New"
    assert 'label="New"' in obj.xml


def test_page_link_remap_only_rewrites_source_page():
    dest = drawpyo.Page(name="Dest")
    other_id = "other-diagram-id"
    source_id = "source-diagram-id"
    obj = Object(
        value="Jump",
        link=f"data:page/id,{other_id}",
        user_object_attributes={"link": f"data:page/id,{other_id}"},
    )
    _update_page_links(obj, dest, source_page_id=source_id)
    assert obj.link == f"data:page/id,{other_id}"

    obj.link = f"data:page/id,{source_id}"
    _update_page_links(obj, dest, source_page_id=source_id)
    assert obj.link == f"data:page/id,{dest.diagram.id}"


def test_multi_page_link_preservation_roundtrip(tmp_path):
    file = drawpyo.File(file_path=str(tmp_path), file_name="links.drawio")
    overview = drawpyo.Page(file=file, name="Overview")
    details = drawpyo.Page(file=file, name="Details")
    Object(
        value="Go to Details",
        page=overview,
        link=f"data:page/id,{details.diagram.id}",
    )
    Object(value="Details body", page=details)

    root = ET.fromstring(file.xml)
    target = root.find(f".//diagram[@id='{details.diagram.id}']")
    assert target is not None
    linked = root.find(".//UserObject")
    assert linked is not None
    assert linked.get("link") == f"data:page/id,{details.diagram.id}"


def test_import_modify_export_reimport_link(tmp_path):
    file = drawpyo.File(file_path=str(tmp_path), file_name="roundtrip.drawio")
    page = drawpyo.Page(file=file, name="Main")
    obj = Object(
        value="Linked",
        page=page,
        link="https://example.test/start",
        tag="t1",
        tooltip="tip",
        user_object_attributes={"custom": "keep"},
    )
    xml = file.xml
    # Modify after first export snapshot
    obj.link = "https://example.test/next"
    obj.value = "Linked2"
    xml2 = file.xml
    assert 'link="https://example.test/next"' in xml2
    assert 'label="Linked2"' in xml2
    assert 'custom="keep"' in xml2
    assert 'link="https://example.test/start"' in xml  # prior snapshot unchanged
