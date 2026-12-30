"""
Tests for the File class.

A File is a Draw.io file (.drawio), which can contain one or more diagram pages.
"""

import os
import drawpyo
from pathlib import Path
import xml.etree.ElementTree as ET
import pytest


class TestFileInit:
    """File object initialization tests"""

    def test_default_values(self, empty_file: drawpyo.File) -> None:
        """Checks default values when creating an empty file"""
        user_path = Path.home() / "Drawpyo Charts"
        assert empty_file.file_path == str(user_path)
        assert len(empty_file.pages) == 0
        assert empty_file.host == "Drawpyo"
        assert empty_file.type == "device"
        assert empty_file.xml_class == "mxfile"

    def test_with_custom_name(self, file_with_name: drawpyo.File) -> None:
        """Checks if a file with a custom name is created"""
        assert file_with_name.file_name == "Test Name.drawio"

    def test_with_custom_path(self, tmp_path: Path) -> None:
        """Checks if a file with a custom path has been created"""
        file = drawpyo.File(file_name="test.drawio", file_path=tmp_path)
        assert str(file.file_path) == str(tmp_path)

    def test_version_attribute(self, empty_file: drawpyo.File) -> None:
        """Checks for the presence of the version attribute"""
        assert hasattr(empty_file, "version")
        assert empty_file.version == "21.6.5"


class TestFileAddPage:
    """Tests adding pages to a file"""

    def test_add_page_basic(self, empty_file: drawpyo.File) -> None:
        """Checks basic page addition"""
        page = drawpyo.Page()
        empty_file.add_page(page)

        assert page.file == empty_file
        assert len(empty_file.pages) == 1
        assert empty_file.pages[0] == page

    def test_create_page_with_file(self, empty_file: drawpyo.File) -> None:
        """Checks if a page is created with a file link"""
        page = drawpyo.Page(file=empty_file, name="Page-2")

        assert page.file == empty_file
        assert len(empty_file.pages) == 1
        assert page.name == "Page-2"

    def test_add_multiple_pages(self, empty_file: drawpyo.File) -> None:
        """Checks for adding multiple pages"""
        page_1 = drawpyo.Page(file=empty_file, name="Page-1")
        page_2 = drawpyo.Page(file=empty_file, name="Page-2")
        page_3 = drawpyo.Page(file=empty_file, name="Page-3")

        assert len(empty_file.pages) == 3
        assert empty_file.pages[0] == page_1
        assert empty_file.pages[1] == page_2
        assert empty_file.pages[2] == page_3


class TestFileRemovePage:
    """Tests for deleting pages from a file"""

    def test_remove_page_by_object(self, empty_file: drawpyo.File) -> None:
        """Checks for page deletion by object"""
        page_1 = drawpyo.Page(file=empty_file)
        page_2 = drawpyo.Page(file=empty_file)
        page_3 = drawpyo.Page(file=empty_file)

        assert len(empty_file.pages) == 3

        empty_file.remove_page(page_1)
        assert len(empty_file.pages) == 2
        assert page_2 in empty_file.pages
        assert page_3 in empty_file.pages

    def test_remove_page_by_name(self, empty_file: drawpyo.File) -> None:
        """Checks for deletion of a page by name"""
        drawpyo.Page(file=empty_file, name="Page-1")
        drawpyo.Page(file=empty_file, name="Page-2")

        assert len(empty_file.pages) == 2

        empty_file.remove_page("Page-1")
        assert len(empty_file.pages) == 1
        assert empty_file.pages[0].name == "Page-2"

    def test_remove_page_by_index(self, empty_file: drawpyo.File) -> None:
        """Checks for page deletion by index"""
        page_1 = drawpyo.Page(file=empty_file)
        page_2 = drawpyo.Page(file=empty_file)

        assert len(empty_file.pages) == 2

        empty_file.remove_page(0)
        assert len(empty_file.pages) == 1
        assert empty_file.pages[0] == page_2

    def test_page_remove_from_file(self, empty_file: drawpyo.File) -> None:
        """Checks if a page has been deleted via the page method"""
        page = drawpyo.Page(file=empty_file)

        assert len(empty_file.pages) == 1

        page.remove()
        assert len(empty_file.pages) == 0

    def test_remove_all_pages(self, empty_file: drawpyo.File) -> None:
        """Checks if all pages have been deleted"""
        drawpyo.Page(file=empty_file, name="Page-1")
        drawpyo.Page(file=empty_file, name="Page-2")
        drawpyo.Page(file=empty_file, name="Page-3")

        assert len(empty_file.pages) == 3

        empty_file.remove_page(0)
        empty_file.remove_page(0)
        empty_file.remove_page(0)

        assert len(empty_file.pages) == 0


class TestFileWrite:
    """Tests for writing a file to disk"""

    def test_write_basic(self, test_output_dir: Path) -> None:
        """Checks the base record of a file"""
        test_file = drawpyo.File(
            file_name="test_file.drawio",
            file_path=test_output_dir,
        )
        drawpyo.Page(file=test_file)

        file_path = test_file.write()
        assert Path(file_path).is_file()
        assert file_path == str(test_output_dir / "test_file.drawio")

    def test_write_xml_structure(self, test_output_dir: Path) -> None:
        """Checks the correctness of the XML structure of the written file"""
        test_file = drawpyo.File(
            file_name="test_file.drawio",
            file_path=test_output_dir,
        )
        drawpyo.Page(file=test_file)

        file_path = test_file.write()

        with open(file_path) as f:
            tree = ET.parse(f)
            root = tree.getroot()
            assert root.tag == "mxfile"

    def test_write_with_multiple_pages(self, test_output_dir: Path) -> None:
        """Checks a file record with multiple pages"""
        test_file = drawpyo.File(
            file_name="multi_page.drawio",
            file_path=test_output_dir,
        )
        drawpyo.Page(file=test_file, name="Page-1")
        drawpyo.Page(file=test_file, name="Page-2")
        drawpyo.Page(file=test_file, name="Page-3")

        file_path = test_file.write()
        assert Path(file_path).is_file()

        with open(file_path) as f:
            tree = ET.parse(f)
            root = tree.getroot()
            diagrams = root.findall("diagram")
            assert len(diagrams) == 3

    def test_write_creates_directory(self, tmp_path: Path) -> None:
        """Checks for directory creation when writing a file"""
        new_dir = tmp_path / "new" / "nested" / "dir"
        test_file = drawpyo.File(
            file_name="test.drawio",
            file_path=new_dir,
        )
        drawpyo.Page(file=test_file)

        file_path = test_file.write()
        assert Path(file_path).is_file()
        assert Path(file_path).parent == new_dir

    def test_overwrite_preserves_file_on_xml_error(self, tmp_path: Path) -> None:
        target = tmp_path / "diagram.drawio"
        target.write_bytes(b"<mxfile/>")
        diagram = drawpyo.File(file_path=tmp_path, file_name=target.name)
        page = drawpyo.Page(file=diagram)
        page.add_object(object())  # No xml property

        with pytest.raises(AttributeError, match="xml"):
            diagram.write()

        assert target.read_bytes() == b"<mxfile/>"
        assert list(tmp_path.iterdir()) == [target]

    def test_overwrite_preserves_file_on_encoding_error(self, tmp_path: Path) -> None:
        target = tmp_path / "diagram.drawio"
        target.write_bytes(b"<mxfile/>")
        diagram = drawpyo.File(file_path=tmp_path, file_name=target.name)
        drawpyo.Page(file=diagram, name="invalid\ud800")

        with pytest.raises(UnicodeEncodeError):
            diagram.write()

        assert target.read_bytes() == b"<mxfile/>"
        assert list(tmp_path.iterdir()) == [target]

    def test_overwrite_cleans_up_after_replace_failure(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        target = tmp_path / "diagram.drawio"
        target.write_bytes(b"<mxfile/>")
        diagram = drawpyo.File(file_path=tmp_path, file_name=target.name)

        def fail_replace(src, dst):
            raise PermissionError("Destination is locked")

        monkeypatch.setattr(Path, "replace", fail_replace)
        with pytest.raises(PermissionError, match="Destination is locked"):
            diagram.write()

        assert target.read_bytes() == b"<mxfile/>"
        assert list(tmp_path.iterdir()) == [target]

    def test_write_overwrite_and_exclusive_create(self, tmp_path: Path) -> None:
        diagram = drawpyo.File(file_path=tmp_path, file_name="diagram.drawio")
        page = drawpyo.Page(file=diagram, name="Original")
        target = Path(diagram.write(overwrite=False))
        original = target.read_bytes()

        page.name = "Updated ✓"
        with pytest.raises(FileExistsError):
            diagram.write(overwrite=False)
        assert target.read_bytes() == original

        assert diagram.write() == str(target)
        assert ET.parse(target).find("diagram").get("name") == page.name
        assert list(tmp_path.iterdir()) == [target]

    @pytest.mark.skipif(
        os.name != "posix", reason="POSIX rejects non-existent parent before '..'"
    )
    def test_overwrite_preserves_file_on_missing_parent_dotdot(
        self, tmp_path: Path
    ) -> None:
        target = tmp_path / "saved.drawio"
        target.write_bytes(b"<mxfile/>")
        diagram = drawpyo.File(file_path=tmp_path, file_name=target.name)
        drawpyo.Page(file=diagram)

        with pytest.raises(FileNotFoundError):
            diagram.write(file_name="missing/../saved.drawio")

        assert target.read_bytes() == b"<mxfile/>"
        assert list(tmp_path.iterdir()) == [target]

    @pytest.mark.skipif(
        os.name != "posix", reason="POSIX rejects regular-file parent before '..'"
    )
    def test_overwrite_preserves_file_when_file_parent_precedes_dotdot(
        self, tmp_path: Path
    ) -> None:
        regular = tmp_path / "regular"
        regular.write_bytes(b"not a dir")
        target = tmp_path / "saved.drawio"
        target.write_bytes(b"<mxfile/>")
        diagram = drawpyo.File(file_path=tmp_path, file_name=target.name)
        drawpyo.Page(file=diagram)

        with pytest.raises(NotADirectoryError):
            diagram.write(file_name="regular/../saved.drawio")

        assert target.read_bytes() == b"<mxfile/>"
        assert set(tmp_path.iterdir()) == {regular, target}

    def test_overwrite_preserves_file_on_trailing_slash(self, tmp_path: Path) -> None:
        target = tmp_path / "saved.drawio"
        target.write_bytes(b"<mxfile/>")
        diagram = drawpyo.File(file_path=tmp_path, file_name=target.name)
        drawpyo.Page(file=diagram)

        expected_exc = (
            (IsADirectoryError, NotADirectoryError) if os.name == "posix" else OSError
        )
        with pytest.raises(expected_exc):
            diagram.write(file_name="saved.drawio/")

        assert target.read_bytes() == b"<mxfile/>"
        assert list(tmp_path.iterdir()) == [target]

    def test_overwrite_preserves_file_when_parent_is_file(self, tmp_path: Path) -> None:
        target = tmp_path / "saved.drawio"
        target.write_bytes(b"<mxfile/>")
        diagram = drawpyo.File(file_path=tmp_path, file_name=target.name)
        drawpyo.Page(file=diagram)

        with pytest.raises(NotADirectoryError):
            diagram.write(file_name="saved.drawio/nested.drawio")

        assert target.read_bytes() == b"<mxfile/>"
        assert list(tmp_path.iterdir()) == [target]

    def test_overwrite_follows_valid_symlink(self, tmp_path: Path) -> None:
        real_dir = tmp_path / "real"
        real_dir.mkdir()
        target = real_dir / "saved.drawio"
        target.write_bytes(b"<mxfile/>")
        link = tmp_path / "link.drawio"
        try:
            link.symlink_to(target)
        except OSError:
            pytest.skip("symlinks unavailable in this environment")

        diagram = drawpyo.File(file_path=tmp_path, file_name="link.drawio")
        drawpyo.Page(file=diagram, name="Updated")

        diagram.write()
        assert link.is_symlink()
        assert ET.parse(target).find("diagram").get("name") == "Updated"

    @pytest.mark.skipif(
        os.name != "posix", reason="POSIX rejects non-existent parent before '..'"
    )
    def test_overwrite_rejects_broken_dotdot_symlink(self, tmp_path: Path) -> None:
        real_dir = tmp_path / "real"
        real_dir.mkdir()
        target = real_dir / "saved.drawio"
        target.write_bytes(b"<mxfile/>")
        broken_link = tmp_path / "broken.drawio"
        try:
            broken_link.symlink_to(real_dir / "missing" / ".." / "saved.drawio")
        except OSError:
            pytest.skip("symlinks unavailable in this environment")

        diagram = drawpyo.File(file_path=tmp_path, file_name="broken.drawio")
        drawpyo.Page(file=diagram, name="Updated")

        with pytest.raises(FileNotFoundError):
            diagram.write()
        assert target.read_bytes() == b"<mxfile/>"
