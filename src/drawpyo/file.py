from typing import List, Optional, Any, Union, Dict
from .xml_base import XMLBase
from datetime import datetime
from .utils import logger
from errno import ELOOP, EISDIR, ENOTDIR
from os import W_OK, access, makedirs, path, readlink, stat, strerror
from pathlib import Path
from shutil import copymode
from stat import S_ISDIR
from sys import version_info
from tempfile import TemporaryDirectory
from .page import Page


def _resolve_write_target(destination: str) -> Path:
    """Resolve a regular-file write target without collapsing missing parents."""
    current = destination
    for _ in range(40):
        parent_str, leaf = path.split(current)
        if leaf in ("", ".", ".."):
            raise IsADirectoryError(EISDIR, strerror(EISDIR), destination)
        parent = parent_str or "."
        if not S_ISDIR(stat(parent).st_mode):
            raise NotADirectoryError(ENOTDIR, strerror(ENOTDIR), destination)
        parent_path = Path(parent).resolve(strict=True)
        candidate = parent_path / leaf
        if not candidate.is_symlink():
            if candidate.is_dir():
                raise IsADirectoryError(EISDIR, strerror(EISDIR), destination)
            return candidate
        link_target = readlink(candidate)
        current = (
            link_target
            if path.isabs(link_target)
            else path.join(str(parent_path), link_target)
        )
    raise OSError(ELOOP, strerror(ELOOP), destination)


class File(XMLBase):
    """The File class defines a Draw.io file, its properties, and the methods required for saving it."""

    def __init__(
        self,
        file_name: str = "Drawpyo Diagram.drawio",
        file_path: str = path.join(path.expanduser("~"), "Drawpyo Charts"),
    ) -> None:
        """To initiate a File object, pass in a name and path or leave it to the defaults.

        Args:
            file_name (str, optional): The name of the file.
            file_path (str, optional): The location where the file will be saved.
        """

        super().__init__()

        self.pages: List[Page] = []
        self.file_name: str = file_name
        self.file_path: str = file_path

        # Attributes
        self.host: str = "Drawpyo"
        self.type: str = "device"
        self.version: str = "21.6.5"  # This is the version of the Draw.io spec
        self.xml_class: str = "mxfile"

        logger.info(f"🗃️ File created: '{self.__repr__()}'")

    def __repr__(self) -> str:
        return f"drawpyo File - {self.file_name}"

    @property
    def attributes(self) -> Dict[str, Optional[str]]:
        return {
            "host": self.host,
            "modified": self.modified,
            "agent": self.agent,
            "etag": self.etag,
            "version": self.version,
            "type": self.type,
        }

    def add_page(self, page: Page) -> None:
        """Add a page to the file.

        Args:
            page (drawpyo.diagram.Page): A Page object
        """
        page._file = self
        self.pages.append(page)

    def remove_page(self, page: Union[Page, str, int]) -> None:
        """Remove a page from the file. The page argument can be either a Page object, the integer number of the page, or the string name of the page.

        Args:
            page (drawpyo.diagram.Page or str or int): A Page object that's currently contained in the file
        """
        logger.info(f"🗑️ Page deleted: '{page.__repr__()}'")
        target = None
        if isinstance(page, int):
            target = self.pages[page]
            del self.pages[page]
        elif isinstance(page, str):
            for pg in list(self.pages):
                if pg.name == page:
                    target = pg
                    self.pages.remove(pg)
                    break
        elif isinstance(page, Page):
            target = page
            self.pages.remove(page)
        if target is not None:
            target._file = None

    def stats(self) -> str:
        """This function returns a string summarizing the file's properties.

        Returns:
            str: A summary of the file's properties
        """
        object_count = 0
        for page in self.pages:
            object_count += len(page.objects)
        return f"Pages: {len(self.pages)} | Objects: {object_count}"

    ###########################################################
    # File Properties
    ###########################################################

    @property
    def modified(self) -> str:
        return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

    @property
    def agent(self) -> str:
        python_version = f"{version_info.major}.{version_info.minor}"
        drawpyo_version = f"0.23"
        return f"Python {python_version}, Drawpyo {drawpyo_version}"

    @property
    def etag(self) -> None:
        # etag is in the Draw.io spec but not sure how it's used or if I need to create it
        return None

    ###########################################################
    # XML Generation
    ###########################################################

    @property
    def xml(self) -> str:
        """This function goes through each page in the file, retrieves its XML, and appends it to a list, then wraps that list in the file's open and close tags.

        Returns:
            str: The XML data for the file and all the pages in it
        """
        xml_string = self.xml_open_tag
        for diag in self.pages:
            xml_string = xml_string + "\n  " + diag.xml
        xml_string = xml_string + "\n" + self.xml_close_tag
        return xml_string

    ###########################################################
    # File Handling
    ###########################################################
    def write(self, **kwargs: Any) -> str:
        """Write the diagram to disk, replacing an existing file only after a successful write.

        Args:
            file_path (str, opt): The path to save the file in
            file_name (str, opt): The name of the file
            overwrite (bool, opt): Whether to overwrite an existing file or not

        Returns:
            str: The full path to the written file
        """

        # Check if file_path or file_name were passed in, or are preexisting
        self.file_path = kwargs.get("file_path", self.file_path)

        self.file_name = kwargs.get("file_name", self.file_name)

        overwrite: bool = kwargs.get("overwrite", True)
        makedirs(self.file_path, exist_ok=True)
        destination = path.join(self.file_path, self.file_name)
        _, leaf = path.split(destination)
        # Keep exclusive creation, directory-like paths, and writes to devices
        # such as os.devnull on the original open() path. Only replace regular files.
        if (
            not overwrite
            or leaf in ("", ".", "..")
            or (path.exists(destination) and not path.isfile(destination))
        ):
            with open(destination, "w" if overwrite else "x", encoding="utf-8") as f:
                f.write(self.xml)
        else:
            # Follow symlinks as open() does without collapsing missing parents.
            target = _resolve_write_target(destination)
            if target.exists() and not access(target, W_OK):
                raise PermissionError(f"Cannot overwrite read-only file: {target}")
            with TemporaryDirectory(dir=target.parent) as directory:
                staged = Path(directory) / "diagram.drawio"
                staged.write_text(self.xml, encoding="utf-8")
                if target.exists():
                    copymode(target, staged)
                staged.replace(target)

        logger.info(f"📈 File contents: '{self.stats()}'")
        logger.info(f"💾 Saved file: '{self.file_name}' at '{self.file_path}'")
        return destination
