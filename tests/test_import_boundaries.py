"""Dependencies point inward only (SPEC "Modules"; CLAUDE.md: the Engine knows no file format)."""
import ast
from pathlib import Path

import audiosequencer

PACKAGE = Path(audiosequencer.__file__).parent
FORBIDDEN_FOR_ENGINE = ("audiosequencer.showformat", "audiosequencer.repair", "audiosequencer.gui",
                        "xml", "lxml", "defusedxml", "PySide6", "librosa", "numba")


def imports_of(package_dir: Path) -> set[str]:
    """Absolute names of every module imported anywhere under ``package_dir``."""
    names = set()
    for file in package_dir.rglob("*.py"):
        parts = file.relative_to(PACKAGE.parent).with_suffix("").parts
        current = parts[:-1]  # the package containing this file
        tree = ast.parse(file.read_text(), filename=str(file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                base = current[: len(current) - node.level + 1] if node.level else ()
                names.add(".".join([*base, *([node.module] if node.module else [])]))
    return names


def test_tokens_import_only_the_standard_library_basics():
    """The design tokens are plain data both Repair and the GUI read: no Qt, GUI, format or package imports."""
    tree = ast.parse((PACKAGE / "tokens.py").read_text())
    names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    names |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert names <= {"__future__", "dataclasses", "typing"}


def violations(package: str, forbidden: tuple[str, ...]) -> list[str]:
    return sorted(n for n in imports_of(PACKAGE / package)
                  if any(n == f or n.startswith(f + ".") for f in forbidden))


def test_engine_imports_no_format_repair_gui_or_xml():
    assert violations("engine", FORBIDDEN_FOR_ENGINE) == []


def test_the_app_does_not_need_scipy():
    """scipy's Windows build alone would put the app over 150 MB; the engine resamples with
    numpy. Tests may still use scipy as the reference."""
    assert violations("", ("scipy",)) == []


def test_showformat_does_not_import_repair_or_gui():
    assert violations("showformat", ("audiosequencer.repair", "audiosequencer.gui")) == []


def test_repair_does_not_import_gui():
    assert violations("repair", ("audiosequencer.gui",)) == []


def test_only_the_show_format_module_touches_xml():
    xml = ("xml", "lxml", "defusedxml")
    assert violations("repair", xml) == [] and violations("gui", xml) == []


def test_gui_calls_only_the_repair_seam():
    """The GUI imports the package only through ``audiosequencer.repair``, plus the design tokens
    it styles itself with (SPEC "Modules" 4, "Design tokens")."""
    imports = imports_of(PACKAGE / "gui")
    own = sorted(n for n in imports if n.startswith("audiosequencer")
                 and n not in ("audiosequencer.repair", "audiosequencer.tokens")
                 and not n.startswith("audiosequencer.gui"))
    assert own == []
    assert violations("gui", ("numpy", "scipy", "soundfile")) == []
