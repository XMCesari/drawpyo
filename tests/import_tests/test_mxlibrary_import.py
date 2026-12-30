from unittest.mock import patch, mock_open
import base64
import urllib.parse
import zlib
import xml.etree.ElementTree as ET
import pytest
import os
from pathlib import Path
from drawpyo.drawio_import.mxlibrary_parser import parse_mxlibrary, load_mxlibrary
import drawpyo

# Path to test fixtures
FIXTURES_DIR = Path(__file__).parent / "fixtures"
SAMPLE_LIBRARY_PATH = FIXTURES_DIR / "sample_library.xml"

# Path to test output directory
OUTPUT_DIR = Path(__file__).parent.parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)


class TestParseMxlibrary:
    """Tests for parse_mxlibrary function"""

    def test_parse_mxlibrary_parsed_correctly(self):
        """Test parsing a valid mxlibrary XML content"""
        xml_content = r"""<mxlibrary>[
  {"h":48,"xml":"&lt;mxGraphModel&gt;&lt;root&gt;&lt;mxCell id=\"0\"/&gt;&lt;mxCell id=\"1\" parent=\"0\"/&gt;&lt;mxCell id=\"2\" value=\"\" style=\"shape=image;verticalLabelPosition=bottom;verticalAlign=top;imageAspect=0;aspect=fixed;image=data:image/svg+xml,PHN2ZyB4...\" vertex=\"1\" parent=\"1\"&gt;&lt;mxGeometry width=\"48\" height=\"48\" as=\"geometry\"/&gt;&lt;/mxCell&gt;&lt;/root&gt;&lt;/mxGraphModel&gt;","w":48,"title":"Test Icon"}
]</mxlibrary>"""

        shapes, errors = parse_mxlibrary(xml_content)

        assert "Test Icon" in shapes
        icon = shapes["Test Icon"]
        assert icon["width"] == 48
        assert icon["height"] == 48
        assert "shape=image" in icon["baseStyle"]
        assert "verticalLabelPosition=bottom" in icon["baseStyle"]
        assert icon["xml_class"] == "mxCell"
        assert len(errors) == 0

    def test_parse_mxlibrary_invalid_json(self):
        """Test parsing mxlibrary with invalid JSON"""
        xml_content = "<mxlibrary>not valid json</mxlibrary>"
        shapes, errors = parse_mxlibrary(xml_content)

        assert len(shapes) == 0
        assert len(errors) > 0
        assert "Failed to parse JSON" in errors[0] or "No valid JSON array" in errors[0]

    def test_parse_mxlibrary_missing_xml_field(self):
        """Test parsing mxlibrary with missing xml field"""
        xml_content = r"""<mxlibrary>[{"h":10,"w":10,"title":"NoXML"}]</mxlibrary>"""
        shapes, errors = parse_mxlibrary(xml_content)

        assert "NoXML" not in shapes
        assert len(errors) == 1
        assert "Missing 'xml' field" in errors[0]

    def test_parse_mxlibrary_decodes_compressed_single_cell_item(self):
        """A compressed mxGraphModel with one shape loads its style."""
        graph_xml = (
            '<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
            '<mxCell id="2" vertex="1" style="shape=stencil(payload);" parent="1">'
            '<mxGeometry width="82" height="71" as="geometry"/>'
            "</mxCell></root></mxGraphModel>"
        )
        compressed = zlib.compress(urllib.parse.quote(graph_xml).encode("utf-8"))[2:-4]
        encoded_xml = base64.b64encode(compressed).decode("ascii")
        xml_content = (
            '<mxlibrary>[{"h":71,"w":82,"title":"Compressed Icon",'
            f'"xml":"{encoded_xml}"'
            "}]</mxlibrary>"
        )

        shapes, errors = parse_mxlibrary(xml_content)

        assert errors == []
        assert shapes["Compressed Icon"]["baseStyle"] == "shape=stencil(payload);"
        assert shapes["Compressed Icon"]["width"] == 82
        assert shapes["Compressed Icon"]["height"] == 71


class TestLoadMxlibrary:
    """Tests for load_mxlibrary function"""

    def test_load_mxlibrary_from_local_file(self):
        """Test loading mxlibrary from an actual local file"""
        shapes = drawpyo.load_mxlibrary(str(SAMPLE_LIBRARY_PATH))

        assert len(shapes) == 4
        assert "Test-Icon-1" in shapes
        assert "Test-Icon-2" in shapes
        assert "Simple-Box" in shapes
        assert "firewall" in shapes

        # Verify Test-Icon-1
        icon1 = shapes["Test-Icon-1"]
        assert icon1["width"] == 50
        assert icon1["height"] == 50
        assert "shape=image" in icon1["baseStyle"]

        # Verify Test-Icon-2
        icon2 = shapes["Test-Icon-2"]
        assert icon2["width"] == 60
        assert icon2["height"] == 60

        # Verify Simple-Box
        box = shapes["Simple-Box"]
        assert box["width"] == 120
        assert box["height"] == 60
        assert "rounded=1" in box["baseStyle"]
        assert "fillColor=#dae8fc" in box["baseStyle"]

        firewall = shapes["firewall"]
        assert firewall["width"] == 48
        assert firewall["height"] == 48
        assert "shape=image" in firewall["baseStyle"]

    def test_load_mxlibrary_file(self):
        """Test loading mxlibrary from a file path"""
        content = r"""<mxlibrary>[{"h":10,"xml":"&lt;mxCell vertex=\"1\" style=\"s1\" /&gt;","w":10,"title":"FileIcon"}]</mxlibrary>"""
        with patch("builtins.open", mock_open(read_data=content)) as mocked_file:
            shapes = load_mxlibrary("fake_path.xml")
            assert "FileIcon" in shapes
            assert shapes["FileIcon"]["baseStyle"] == "s1"
            assert shapes["FileIcon"]["width"] == 10
            mocked_file.assert_called_with("fake_path.xml", "r", encoding="utf-8")

    def test_load_mxlibrary_url(self):
        """Test loading mxlibrary from a URL"""
        content = r"""<mxlibrary>[{"h":10,"xml":"&lt;mxCell vertex=\"1\" style=\"s2\" /&gt;","w":10,"title":"UrlIcon"}]</mxlibrary>"""
        with patch("urllib.request.urlopen") as mock_urlopen:
            mock_response = mock_urlopen.return_value.__enter__.return_value
            mock_response.read.return_value = content.encode("utf-8")

            shapes = load_mxlibrary("http://example.com/lib.xml")
            assert "UrlIcon" in shapes
            assert shapes["UrlIcon"]["baseStyle"] == "s2"

    def test_load_mxlibrary_file_not_found(self):
        """Test loading from a non-existent file"""
        with pytest.raises(FileNotFoundError) as exc_info:
            load_mxlibrary("/nonexistent/path/file.xml")
        assert "not found" in str(exc_info.value)

    def test_load_mxlibrary_url_http_error(self):
        """Test loading from a URL that returns HTTP error"""
        with patch("urllib.request.urlopen") as mock_urlopen:
            from urllib.error import HTTPError

            mock_urlopen.side_effect = HTTPError(
                "http://example.com/lib.xml", 404, "Not Found", {}, None
            )

            with pytest.raises(ValueError) as exc_info:
                load_mxlibrary("http://example.com/lib.xml")
            assert "HTTP 404" in str(exc_info.value)

    def test_load_mxlibrary_empty_library(self):
        """Test loading an empty library returns empty dict with warning logged"""
        content = r"""<mxlibrary>[]</mxlibrary>"""
        with patch("urllib.request.urlopen") as mock_urlopen:
            mock_response = mock_urlopen.return_value.__enter__.return_value
            mock_response.read.return_value = content.encode("utf-8")

            shapes = load_mxlibrary("http://example.com/empty.xml")
            assert shapes == {}
            assert len(shapes) == 0


class TestRegisterMxlibrary:
    """Integration tests for register_mxlibrary function"""

    def test_register_mxlibrary_from_local_file(self):
        """Test registering an mxlibrary from a local file"""
        drawpyo.register_mxlibrary("test_lib", str(SAMPLE_LIBRARY_PATH))

        from drawpyo.diagram.objects import base_libraries

        assert "test_lib" in base_libraries
        assert "Test-Icon-1" in base_libraries["test_lib"]
        assert "Test-Icon-2" in base_libraries["test_lib"]
        assert "Simple-Box" in base_libraries["test_lib"]

        # Verify the shapes were loaded correctly
        icon1 = base_libraries["test_lib"]["Test-Icon-1"]
        assert icon1["width"] == 50
        assert icon1["height"] == 50

    def test_register_mxlibrary_url(self):
        """Test registering an mxlibrary from a mocked URL"""
        content = r"""<mxlibrary>[
  {"h":50,"xml":"&lt;mxGraphModel&gt;&lt;root&gt;&lt;mxCell id=\"0\"/&gt;&lt;mxCell id=\"1\" parent=\"0\"/&gt;&lt;mxCell id=\"2\" value=\"\" style=\"shape=image;verticalLabelPosition=bottom;verticalAlign=top;imageAspect=0;aspect=fixed;image=data:image/svg+xml,PHN2ZyB3aWR0aD0iNTAiIGhlaWdodD0iNTAiIHZpZXdCb3g9IjAgMCA1MCA1MCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48cmVjdCB3aWR0aD0iNTAiIGhlaWdodD0iNTAiIGZpbGw9IiMwMDc4ZDQiLz48L3N2Zz4=\" vertex=\"1\" parent=\"1\"&gt;&lt;mxGeometry width=\"50\" height=\"50\" as=\"geometry\"/&gt;&lt;/mxCell&gt;&lt;/root&gt;&lt;/mxGraphModel&gt;","w":50,"title":"Azure-VM"},
  {"h":50,"xml":"&lt;mxGraphModel&gt;&lt;root&gt;&lt;mxCell id=\"0\"/&gt;&lt;mxCell id=\"1\" parent=\"0\"/&gt;&lt;mxCell id=\"2\" value=\"\" style=\"shape=image;verticalLabelPosition=bottom;verticalAlign=top;imageAspect=0;aspect=fixed;image=data:image/svg+xml,PHN2ZyB3aWR0aD0iNTAiIGhlaWdodD0iNTAiIHZpZXdCb3g9IjAgMCA1MCA1MCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48Y2lyY2xlIGN4PSIyNSIgY3k9IjI1IiByPSIyNSIgZmlsbD0iI2ZmYjkwMCIvPjwvc3ZnPg==\" vertex=\"1\" parent=\"1\"&gt;&lt;mxGeometry width=\"50\" height=\"50\" as=\"geometry\"/&gt;&lt;/mxCell&gt;&lt;/root&gt;&lt;/mxGraphModel&gt;","w":50,"title":"Azure-Storage"}
]</mxlibrary>"""

        with patch("urllib.request.urlopen") as mock_urlopen:
            mock_response = mock_urlopen.return_value.__enter__.return_value
            mock_response.read.return_value = content.encode("utf-8")

            drawpyo.register_mxlibrary("azure", "https://example.com/azure-icons.xml")

            from drawpyo.diagram.objects import base_libraries

            assert "azure" in base_libraries
            assert "Azure-VM" in base_libraries["azure"]
            assert "Azure-Storage" in base_libraries["azure"]

    def test_register_mxlibrary_and_create_object(self):
        """Test the full workflow: register library, create object, save diagram"""
        content = r"""<mxlibrary>[
  {"h":60,"xml":"&lt;mxGraphModel&gt;&lt;root&gt;&lt;mxCell id=\"0\"/&gt;&lt;mxCell id=\"1\" parent=\"0\"/&gt;&lt;mxCell id=\"2\" value=\"\" style=\"shape=image;verticalLabelPosition=bottom;verticalAlign=top;imageAspect=0;aspect=fixed;image=data:image/svg+xml,PHN2ZyB3aWR0aD0iNjAiIGhlaWdodD0iNjAiIHZpZXdCb3g9IjAgMCA2MCA2MCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48cmVjdCB3aWR0aD0iNjAiIGhlaWdodD0iNjAiIGZpbGw9IiNmZjY2MDAiLz48L3N2Zz4=\" vertex=\"1\" parent=\"1\"&gt;&lt;mxGeometry width=\"60\" height=\"60\" as=\"geometry\"/&gt;&lt;/mxCell&gt;&lt;/root&gt;&lt;/mxGraphModel&gt;","w":60,"title":"Custom-Icon"}
]</mxlibrary>"""

        with patch("urllib.request.urlopen") as mock_urlopen:
            mock_response = mock_urlopen.return_value.__enter__.return_value
            mock_response.read.return_value = content.encode("utf-8")

            drawpyo.register_mxlibrary("custom", "https://example.com/custom.xml")

            file = drawpyo.File()
            page = drawpyo.Page(file=file)

            icon = drawpyo.diagram.object_from_library(
                library="custom",
                obj_name="Custom-Icon",
                page=page,
                position=(100, 100),
            )

            assert icon is not None
            assert icon.width == 60
            assert icon.height == 60
            assert "shape=image" in icon.baseStyle
            assert "image=data:image/svg+xml" in icon.baseStyle

            file.file_path = str(OUTPUT_DIR)
            file.file_name = "test_diagram.drawio"
            file.write()

            output_path = OUTPUT_DIR / "test_diagram.drawio"
            assert output_path.exists()

            with open(output_path, "r") as f:
                content = f.read()
                assert "shape=image" in content
                assert "image=data:image/svg+xml" in content

    def test_register_mxlibrary_invalid_library(self):
        """Test that registering an empty library logs warning but doesn't raise"""
        content = r"""<mxlibrary>[]</mxlibrary>"""

        with patch("urllib.request.urlopen") as mock_urlopen:
            mock_response = mock_urlopen.return_value.__enter__.return_value
            mock_response.read.return_value = content.encode("utf-8")

            # Should not raise an exception, just log warning
            drawpyo.register_mxlibrary("empty", "https://example.com/empty.xml")

            from drawpyo.diagram.objects import base_libraries

            # Empty library should not be registered
            assert "empty" not in base_libraries


class TestObjectFromLibraryDict:
    """Tests for creating objects from library dictionaries"""

    def test_object_from_library_dict_with_mxlibrary(self):
        """Test creating an object from an mxlibrary dict directly (without registering)"""
        content = r"""<mxlibrary>[
  {"h":40,"xml":"&lt;mxCell vertex=\"1\" style=\"shape=ellipse;fillColor=#ff0000;strokeColor=#000000\" /&gt;","w":40,"title":"Red-Circle"}
]</mxlibrary>"""

        with patch("urllib.request.urlopen") as mock_urlopen:
            mock_response = mock_urlopen.return_value.__enter__.return_value
            mock_response.read.return_value = content.encode("utf-8")

            shapes = drawpyo.load_mxlibrary("https://example.com/lib.xml")

            file = drawpyo.File()
            page = drawpyo.Page(file=file)

            obj = drawpyo.diagram.object_from_library(
                library=shapes, obj_name="Red-Circle", page=page, position=(50, 50)
            )

            assert obj is not None
            assert obj.width == 40
            assert obj.height == 40
            assert "shape=ellipse" in obj.baseStyle
            assert "fillColor=#ff0000" in obj.baseStyle


class TestLocalFileIntegration:
    """Integration tests using real local fixture files"""

    def test_full_workflow_with_local_file(self):
        """Test complete workflow: register local file, create objects, save diagram"""
        # Register library from local file
        drawpyo.register_mxlibrary("local_test", str(SAMPLE_LIBRARY_PATH))

        # Create diagram
        file = drawpyo.File()
        page = drawpyo.Page(file=file)

        # Create objects from the registered library
        icon1 = drawpyo.diagram.object_from_library(
            library="local_test",
            obj_name="Test-Icon-1",
            page=page,
            position=(50, 50),
        )

        icon2 = drawpyo.diagram.object_from_library(
            library="local_test",
            obj_name="Test-Icon-2",
            page=page,
            position=(150, 50),
        )

        box = drawpyo.diagram.object_from_library(
            library="local_test",
            obj_name="Simple-Box",
            page=page,
            position=(50, 150),
        )
        firewall = drawpyo.diagram.object_from_library(
            library="local_test",
            obj_name="firewall",
            page=page,
            position=(250, 100),
        )
        # Verify objects were created correctly
        assert icon1 is not None
        assert icon1.width == 50
        assert icon1.height == 50
        assert "shape=image" in icon1.baseStyle

        assert icon2 is not None
        assert icon2.width == 60
        assert icon2.height == 60

        assert box is not None
        assert box.width == 120
        assert box.height == 60
        assert "rounded=1" in box.baseStyle

        assert firewall is not None
        assert firewall.width == 48
        assert firewall.height == 48
        assert "shape=image" in firewall.baseStyle

        # Save and verify the diagram
        file.file_path = str(OUTPUT_DIR)
        file.file_name = "test_local_diagram.drawio"
        file.write()

        output_path = OUTPUT_DIR / "test_local_diagram.drawio"
        assert output_path.exists()

        with open(output_path, "r") as f:
            content = f.read()
            assert "shape=image" in content
            assert "rounded=1" in content
            assert "fillColor=#dae8fc" in content

    def test_load_library_dict_from_local_file(self):
        """Test loading library as dict from local file and using directly"""
        shapes = drawpyo.load_mxlibrary(str(SAMPLE_LIBRARY_PATH))

        file = drawpyo.File()
        page = drawpyo.Page(file=file)

        # Use the shapes dict directly without registering
        obj = drawpyo.diagram.object_from_library(
            library=shapes, obj_name="Simple-Box", page=page, position=(100, 100)
        )

        assert obj is not None
        assert obj.width == 120
        assert obj.height == 60
        assert "fillColor=#dae8fc" in obj.baseStyle


class TestMultiCellItems:
    """Compound library icons keep every cell; undecodable entries are reported."""

    GRAPH_XML = (
        '<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
        '<mxCell id="2" vertex="1" style="shape=mxgraph.group;" parent="1">'
        '<mxGeometry width="80" height="80" as="geometry"/></mxCell>'
        '<mxCell id="3" vertex="1" style="shape=stencil(aaa);" parent="2">'
        '<mxGeometry x="5" y="5" width="30" height="30" as="geometry"/></mxCell>'
        '<mxCell id="4" vertex="1" style="shape=stencil(bbb);" parent="2">'
        '<mxGeometry x="40" y="5" width="30" height="30" as="geometry"/></mxCell>'
        '<mxCell id="5" edge="1" style="endArrow=none;" parent="2" source="3" target="4">'
        '<mxGeometry relative="1" as="geometry"/></mxCell>'
        "</root></mxGraphModel>"
    )

    @staticmethod
    def _library(xml: str) -> str:
        import json

        return (
            "<mxlibrary>"
            + json.dumps([{"title": "Multi", "w": 80, "h": 80, "xml": xml}])
            + "</mxlibrary>"
        )

    def _check(self, xml: str):
        shapes, errors = parse_mxlibrary(self._library(xml))
        assert errors == []
        cells = {c.id: c for c in shapes["Multi"]["cells"]}
        assert sorted(cells) == ["2", "3", "4", "5"]
        assert cells["3"].parent == "2"
        assert cells["3"].style == "shape=stencil(aaa);"
        assert cells["3"].geometry.x == 5.0
        assert cells["5"].source == "3" and cells["5"].target == "4"
        assert cells["5"].is_edge and cells["3"].is_vertex

    def test_plain_xml(self):
        self._check(self.GRAPH_XML)

    def test_escaped_xml(self):
        import html

        self._check(html.escape(self.GRAPH_XML))

    def test_compressed_xml(self):
        raw = zlib.compress(urllib.parse.quote(self.GRAPH_XML).encode())[2:-4]
        self._check(base64.b64encode(raw).decode("ascii"))

    def test_undecodable_entry_reported(self):
        shapes, errors = parse_mxlibrary(self._library("AAAA!!not-xml"))
        assert "Multi" not in shapes
        assert len(errors) == 1 and "Multi" in errors[0]

    def test_cells_without_vertex_or_edge_kept(self):
        xml = (
            '<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
            '<mxCell id="2" value="" style="shape=mxgraph.a;" parent="1">'
            '<mxGeometry width="10" height="10" as="geometry"/></mxCell>'
            '<mxCell id="3" style="shape=mxgraph.b;" parent="1"/>'
            "</root></mxGraphModel>"
        )
        shapes, errors = parse_mxlibrary(self._library(xml))
        assert errors == []
        ids = [c.id for c in shapes["Multi"]["cells"]]
        assert ids == ["2", "3"]

    def test_base_style_skips_root_cells_without_vertex(self):
        xml = (
            '<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
            '<mxCell id="2" style="fillColor=none;strokeColor=none;" parent="1">'
            '<mxGeometry x="10" width="84" height="73"/></mxCell>'
            '<mxCell id="3" style="fillColor=#FFFFFF;shape=stencil(lVbb...);" parent="2">'
            '<mxGeometry width="82" height="71"/></mxCell>'
            "</root></mxGraphModel>"
        )
        shapes, errors = parse_mxlibrary(self._library(xml))
        assert errors == []
        assert shapes["Multi"]["baseStyle"] == "fillColor=none;strokeColor=none;"

    def test_waypoints_and_wrappers_kept(self):
        xml = (
            '<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
            '<object label="L" id="2" foo="bar"><mxCell vertex="1" style="a;" parent="1">'
            '<mxGeometry width="10" height="10" as="geometry"/></mxCell></object>'
            '<mxCell id="3" vertex="1" style="b;" parent="1"/>'
            '<mxCell id="4" edge="1" source="2" target="3" parent="1">'
            '<mxGeometry relative="1" as="geometry"><Array as="points">'
            '<mxPoint x="7" y="9"/></Array></mxGeometry></mxCell>'
            "</root></mxGraphModel>"
        )
        shapes, errors = parse_mxlibrary(self._library(xml))
        assert errors == []
        cells = {c.id: c for c in shapes["Multi"]["cells"]}
        assert cells["2"].object_attributes["foo"] == "bar"
        assert cells["4"].geometry.points == [(7.0, 9.0)]

    def test_standalone_cells_with_id_0_or_1_kept(self):
        # Only the graph-model root (id 0) and default layer (id 1, parent 0) are
        # structural, and only when they are not marked vertex/edge.
        for cell_id, parent in (("1", "9"), ("0", None), ("1", "0")):
            attrs = f' parent="{parent}"' if parent is not None else ""
            xml = f'<mxCell id="{cell_id}" vertex="1" style="s1;"{attrs}/>'
            shapes, errors = parse_mxlibrary(self._library(xml))
            assert errors == [], (cell_id, parent)
            assert [c.id for c in shapes["Multi"]["cells"]] == [cell_id]
            assert shapes["Multi"]["baseStyle"] == "s1;"

    def test_structural_cells_still_dropped(self):
        xml = (
            '<mxCell id="0"/><mxCell id="1" parent="0"/>'
            '<mxCell id="2" vertex="1" style="s2;" parent="1"/>'
        )
        shapes, errors = parse_mxlibrary(self._library(xml))
        assert errors == []
        assert [c.id for c in shapes["Multi"]["cells"]] == ["2"]

    def test_insert_twice_and_attach_later(self):
        shapes, errors = parse_mxlibrary(self._library(self.GRAPH_XML))
        assert not errors
        page = drawpyo.Page()
        first = drawpyo.diagram.object_from_library(
            shapes, "Multi", page=page, position=(50, 60)
        )
        second = drawpyo.diagram.Object.create_from_library(shapes, "Multi")
        second.position = (200, 100)
        second.page = page

        cells = ET.fromstring(page.xml).findall(".//mxCell")
        assert len({cell.get("id") for cell in cells}) == len(cells)
        for icon in (first, second):
            left, right = icon.children
            assert left.position == (icon.position[0] + 5, icon.position[1] + 5)
            assert left.style == "shape=stencil(aaa);"
            assert right.style == "shape=stencil(bbb);"
            assert left.page is right.page is page
            (edge,) = left.out_edges
            assert isinstance(edge, drawpyo.diagram.Edge)
            assert edge.target is right and edge in right.in_edges
            assert edge.page is page
            saved = next(c for c in cells if c.get("id") == str(edge.id))
            assert saved.get("source") == str(left.id)
            assert saved.get("target") == str(right.id)
            assert saved.get("parent") == str(icon.id)
            assert saved.get("style") == "endArrow=none;"
            assert saved.find("mxGeometry").get("relative") == "1"

        first.children[0].width = 99
        assert second.children[0].width == 30
        assert shapes["Multi"]["cells"][1].geometry.width == 30

    def test_remove_compound_includes_internal_cells_and_edges(self):
        shapes, errors = parse_mxlibrary(self._library(self.GRAPH_XML))
        assert not errors
        page = drawpyo.Page()
        drawpyo.diagram.object_from_library(shapes, "Multi", page=page)
        before = page.xml
        icon = drawpyo.diagram.object_from_library(shapes, "Multi", page=page)

        page.remove_object(icon)

        assert page.xml == before

    @pytest.mark.parametrize("tag", ["object", "UserObject"])
    @pytest.mark.parametrize("value", ["A & B", ""])
    def test_wrapped_root_value_override(self, tag, value):
        xml = (
            f'<{tag} id="2" label="Original" custom="keep">'
            f'<mxCell vertex="1" parent="1" style="group;"/></{tag}>'
            '<object id="3" label="Child">'
            '<mxCell vertex="1" parent="2" style="ellipse;"/></object>'
        )
        shapes, errors = parse_mxlibrary(self._library(xml))
        assert not errors
        icon = drawpyo.diagram.object_from_library(shapes, "Multi", value=value)
        wrapper = ET.fromstring(icon.xml)
        assert wrapper.tag == tag
        assert wrapper.get("label") == value
        assert wrapper.get("custom") == "keep"
        assert ET.fromstring(icon.children[0].xml).get("label") == "Child"

        original = drawpyo.diagram.object_from_library(shapes, "Multi")
        assert ET.fromstring(original.xml).get("label") == "Original"

    def test_multiple_roots_keep_stencils_and_relative_geometry(self, monkeypatch):
        from drawpyo.diagram.objects import base_libraries

        stencil = (
            '<shape name="Box" w="10" h="10"><foreground>'
            '<rect x="0" y="0" w="10" h="10"/><fillstroke/></foreground></shape>'
        )
        data = zlib.compress(urllib.parse.quote(stencil).encode())[2:-4]
        style = f"rounded=1;shape=stencil({base64.b64encode(data).decode()});"
        xml = (
            '<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
            '<mxCell id="2" parent="1" style="group;">'
            '<mxGeometry x="10" width="60" height="40" as="geometry"/></mxCell>'
            f'<mxCell id="3" parent="2" style="{style}" connectable="0">'
            '<mxGeometry x="0.5" width="20" height="20" relative="1" as="geometry">'
            '<mxPoint as="offset" x="-10"/></mxGeometry>'
            '</mxCell><UserObject id="4" label="Caption" custom="test">'
            '<mxCell parent="1" vertex="1" style="text;">'
            '<mxGeometry y="40" width="80" height="40" as="geometry"/></mxCell>'
            "</UserObject></root></mxGraphModel>"
        )
        shapes, errors = parse_mxlibrary(self._library(xml))
        assert not errors
        monkeypatch.setitem(base_libraries, "compound", shapes)
        page = drawpyo.Page()
        group = drawpyo.diagram.object_from_library(
            "compound", "Multi", position=(80, 40), page=page
        )
        assert group.baseStyle == "group"
        root = ET.fromstring(page.xml)
        wrapper = root.find(".//UserObject")
        assert wrapper.get("id") != "4"
        assert wrapper.get("custom") == "test"
        # The caption follows the stencil in the original stacking order.
        assert list(root.find(".//root"))[-1] is wrapper
        assert wrapper.find("mxCell").get("parent") == str(group.id)
        box = root.find(f".//mxCell[@style='{style}']")
        assert box.get("connectable") == "0"
        parent = root.find(f".//mxCell[@id='{box.get('parent')}']")
        assert parent.get("parent") == str(group.id)
        assert float(parent.find("mxGeometry").get("x")) == 10
        assert box.find("mxGeometry").get("relative") == "1"
        assert float(box.find("mxGeometry").get("x")) == 0.5
        offset = box.find('mxGeometry/mxPoint[@as="offset"]')
        assert float(offset.get("x")) == -10
        wrapped = next(c for c in shapes["Multi"]["cells"] if c.id == "4")
        assert wrapped.user_object_attributes["id"] == "4"

    def test_compound_style_overrides_apply_only_to_the_root(self):
        xml = self.GRAPH_XML.replace('id="2"', 'id="2" connectable="0"')
        shapes, errors = parse_mxlibrary(self._library(xml))
        assert not errors
        parent = drawpyo.diagram.Object()
        icon = drawpyo.diagram.object_from_library(
            shapes,
            "Multi",
            parent=parent,
            strokeWidth=3,
            fontSize=18,
            rotation=90,
            dashed=True,
            connectable="1",
        )
        assert parent.children == [icon]
        cell = ET.fromstring(icon.xml)
        assert cell.get("connectable") == "1"
        style = cell.get("style").split(";")
        assert "strokeWidth=3" in style
        assert "fontSize=18" in style
        assert "rotation=90" in style
        assert "dashed=1" in style
        assert icon.children[0].style == "shape=stencil(aaa);"
        original = drawpyo.diagram.object_from_library(shapes, "Multi")
        assert original.connectable == "0"
        assert original.style == "shape=mxgraph.group;"

    @pytest.mark.parametrize("wrapper", ["object", "UserObject"])
    @pytest.mark.parametrize("option", ["tooltip", "tag"])
    def test_wrapped_root_keeps_metadata(self, wrapper, option):
        xml = (
            f'<{wrapper} id="2" label="Original" custom="keep" tags="old" tooltip="tip">'
            f'<mxCell vertex="1" parent="1" style="group;"/></{wrapper}>'
            '<mxCell id="3" vertex="1" parent="2" style="ellipse;"/>'
        )
        shapes, errors = parse_mxlibrary(self._library(xml))
        assert not errors
        icon = drawpyo.diagram.object_from_library(shapes, "Multi", **{option: "A & B"})
        saved = ET.fromstring(icon.xml)
        assert saved.tag == wrapper
        assert saved.get("id") == str(icon.id)
        assert saved.get("label") == "Original"
        assert saved.get("custom") == "keep"
        assert saved.get("tags") == ("A & B" if option == "tag" else "old")
        assert saved.get("tooltip") == ("A & B" if option == "tooltip" else "tip")
        assert saved.find("mxCell").get("id") is None

    def test_edge_label_waypoints_and_free_endpoint(self):
        xml = (
            '<mxCell id="3" edge="1" source="2" parent="1" value="A &amp;amp; B" '
            'style="endArrow=open;rounded=1;"><mxGeometry x="0.2" y="-3" '
            'width="4" height="8" as="geometry">'
            '<mxPoint x="14.5" y="16" as="targetPoint"/>'
            '<Array as="points"><mxPoint x="7.5" y="9"/><mxPoint y="12"/>'
            "</Array></mxGeometry></mxCell>"
            '<mxCell id="2" parent="1" vertex="1" style="ellipse;"/>'
        )
        shapes, errors = parse_mxlibrary(self._library(xml))
        assert not errors
        page = drawpyo.Page()
        group = drawpyo.diagram.object_from_library(shapes, "Multi", page=page)
        saved = ET.fromstring(page.xml).find('.//mxCell[@edge="1"]')
        assert saved.get("parent") == str(group.id)
        assert saved.get("value") == "A & B"
        assert saved.get("source") == str(group.children[0].id)
        assert "target" not in saved.attrib
        geometry = saved.find("mxGeometry")
        assert float(geometry.get("x")) == 0.2
        assert float(geometry.get("height")) == 8
        assert [
            (float(p.get("x")), float(p.get("y")))
            for p in geometry.findall("Array/mxPoint")
        ] == [(7.5, 9), (0, 12)]
        assert float(geometry.find('mxPoint[@as="targetPoint"]').get("x")) == 14.5

    def test_offset_inside_a_single_root_is_preserved(self):
        xml = (
            '<mxCell id="2" vertex="1" parent="1" style="group">'
            '<mxGeometry y="3.32" width="80" height="76.68" as="geometry"/></mxCell>'
            '<mxCell id="3" vertex="1" parent="2" style="ellipse;">'
            '<mxGeometry y="-3.32" width="10" height="10" as="geometry"/></mxCell>'
        )
        shapes, errors = parse_mxlibrary(self._library(xml))
        assert not errors
        icon = drawpyo.diagram.object_from_library(shapes, "Multi", position=(10, 20))
        (group,) = icon.children
        assert group.position_rel_to_parent == (0, 3.32)
        assert group.height == 76.68
        assert group.children[0].position == pytest.approx((10, 20))

    def test_unknown_edge_endpoint_does_not_add_a_partial_icon(self):
        xml = self.GRAPH_XML.replace('target="4"', 'target="missing"')
        shapes, errors = parse_mxlibrary(self._library(xml))
        assert not errors
        page = drawpyo.Page()
        parent = drawpyo.diagram.Object(page=page)
        sibling = drawpyo.diagram.Object(parent=parent, page=page)
        before = list(page.objects)
        with pytest.raises(ValueError, match="missing"):
            drawpyo.diagram.object_from_library(
                shapes, "Multi", page=page, parent=parent
            )
        assert page.objects == before
        assert parent.children == [sibling]

    def test_cells_not_leaked_into_object_style(self):
        from drawpyo.diagram.objects import object_from_library

        for xml in (
            self.GRAPH_XML,
            '<mxCell id="2" vertex="1" style="fillColor=#fff;" parent="1"/>',
        ):
            shapes, errors = parse_mxlibrary(self._library(xml))
            assert errors == []
            obj = object_from_library(shapes, "Multi")
            assert "cells" not in obj.style_attributes
            assert "cells" not in obj.style
