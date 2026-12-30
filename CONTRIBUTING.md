## Contribution Guide

Welcome to `drawpyo`! We're always interested in new contributors. This document contains information on the project goals and infrastructure.

### Working with the Project

Contributions can be made in one of two areas. `src/drawpyo` contains the core logic for generating any arbitrary Draw.io diagram. `src/drawpyo/diagram_types` contains subfunctions that use those core functions to automate the generation of common diagram types. A good first contribution is implementing a diagram_type before modifying the core functionality. Issues related to this are labeled with [the 'diagramType' tag](https://github.com/XMCesari/drawpyo/issues?q=is%3Aissue%20state%3Aopen%20label%3AdiagramType).

We prioritize keeping the absolute minimum dependencies. Currently we only have one dependency and that's the `toml` library. TOML reading functionality was added to the standard library in Python 3.11 so once we end support for 3.10 and 3.11 is the MRV we'll hopefully go down to zero dependencies!

### Working with the Codebase

We recommend [uv](https://docs.astral.sh/uv/) for working with the codebase. This cargo-like package and build manager handles creating venvs, downloading dependencies, and running scripts all in one tool. Prepending most commands (including `pip`) with `uv run` will run that command in the local uv-controlled venv and dependencies. `uv` checks the `pyproject.toml` file for dependencies and configuration, including both the package's dependencies and the development dependencies for building docs, testing, or deploying.

#### Docs

The docs are generated with `mkdocs`. To launch a docs server enter into your terminal:

```shell
uv run mkdocs serve
```

This will start a localhost instance of the documentation that will watch the `docs/` folder and update with any file changes. Make sure to update the docs with any new features added!

#### Testing

Drawpyo uses [tox](https://tox.wiki/) as a test manager. The `tox.ini` file mirrors the CI checks: it validates formatting with Black (`format-check`, without modifying files), builds the documentation in strict mode (`docs`), builds and validates package distributions (`build`), and runs `pytest` across the supported Python versions (`py310`–`py315`, skipping any versions not installed locally).

To run the full local validation suite:

```shell
uv run tox
```

You can also run individual checks directly with `uv run` (or `uv run tox -e <env>`):

```shell
# Check formatting with the pinned Black version (without modifying files)
uv run black --check .

# Format code in place (or: uv run tox -e format)
uv run black .

# Run tests with pytest
uv run pytest --maxfail=1 --disable-warnings -q

# Build docs in strict mode (or: uv run tox -e docs)
NO_MKDOCS_2_WARNING=1 uv run mkdocs build --strict

# Build distributions and validate metadata (or: uv run tox -e build)
uv run python -m build && uv run twine check --strict dist/*
```

#### Pull Requests

Ensure there is an existing issue describing the bug, feature, or improvement. If not, create one and discuss the approach before starting work. Fork the repository and create a feature branch from the `dev` branch.

CI runs automatically on pushes and pull requests targeting both `dev` and `main`.

**PR Requirements:**
- Code builds successfully and all tests pass across supported Python versions (Python 3.10–3.15).
- Code passes the pinned Black formatting check (`uv run black --check .` / `black==25.11.0`). Run `uv run black .` to format changes before pushing.
- The docs build cleanly in strict mode (`NO_MKDOCS_2_WARNING=1 uv run mkdocs build --strict`).
- Source and wheel distributions build and pass `twine check --strict`.
- New functionality includes appropriate tests.
- Documentation is updated if behavior or usage has changed.
- No unnecessary formatting or unrelated refactoring is included.

#### Building

Building can also be done with `uv`! The build system (flit) is specified in the `pyproject.toml` file and should have been installed automatically by `uv`. To build the wheels enter in your terminal:

```shell
uv build
```

All builds and publishing to PyPI is handled by GitHub Actions through Trusted Publishing. So builds need only be ran locally as verification.

#### Publishing

Releases are published by GitHub Actions using PyPI Trusted Publishing, so no API tokens are stored anywhere.

1. Open a PR that bumps `__version__` in `src/drawpyo/__init__.py`.
2. When it merges into `main`, that version is uploaded to TestPyPI automatically. Merges that don't change the version skip the upload.
3. A maintainer pushes a tag on the release commit that exactly matches `__version__` (e.g. `0.3.0`, no leading `v`). This publishes the docs and starts the PyPI release, which goes out after a maintainer approves the deployment.
