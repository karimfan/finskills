"""Shared fixtures: import paths for each skill's scripts and a LibreOffice
recalculation helper for checking that workbook formulas match the Python
engine. Tests needing LibreOffice skip when `soffice` is not installed."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
SOFFICE = shutil.which("soffice") or shutil.which("libreoffice")


def load_script(skill: str, name: str):
    """Import <skill>/scripts/<name>.py as its own module, with that
    scripts directory first on sys.path so sibling imports resolve to
    the skill's own copies."""
    scripts = ROOT / skill / "scripts"
    sys.path.insert(0, str(scripts))
    try:
        for sibling in ("fincalc", "xlsx_style"):
            sys.modules.pop(sibling, None)
        spec = importlib.util.spec_from_file_location(f"{skill.replace('-', '_')}_{name}", scripts / f"{name}.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.path.remove(str(scripts))


@pytest.fixture(scope="session")
def recalc(tmp_path_factory):
    """Return a function that recalculates an .xlsx with LibreOffice and
    opens the result with cached values (data_only=True)."""
    if not SOFFICE:
        pytest.skip("LibreOffice (soffice) not installed")
    from openpyxl import load_workbook

    profile = tmp_path_factory.mktemp("lo-profile")

    def _recalc(path: Path):
        out = path.parent / "recalc"
        out.mkdir(exist_ok=True)
        subprocess.run(
            [SOFFICE, f"-env:UserInstallation=file://{profile}", "--headless",
             "--convert-to", "xlsx", "--outdir", str(out), str(path)],
            check=True, capture_output=True, timeout=180,
        )
        return load_workbook(out / path.name, data_only=True)

    return _recalc
