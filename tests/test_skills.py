"""Skill structure: frontmatter, referenced files exist, shared copies in sync,
examples valid."""

import json
import re
import subprocess
import sys

import pytest
import yaml

from conftest import EXAMPLES, ROOT, load_script

SKILLS = ["equity-research", "private-deal-analysis", "opportunity-scout"]


def frontmatter(skill):
    text = (ROOT / skill / "SKILL.md").read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    assert m, f"{skill}/SKILL.md has no frontmatter"
    return yaml.safe_load(m.group(1)), text[m.end():]


@pytest.mark.parametrize("skill", SKILLS)
def test_frontmatter(skill):
    fm, _ = frontmatter(skill)
    assert fm["name"] == skill
    assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", fm["name"]) and len(fm["name"]) <= 64
    assert 50 <= len(fm["description"]) <= 1024


@pytest.mark.parametrize("skill", SKILLS)
def test_referenced_files_exist(skill):
    _, body = frontmatter(skill)
    refs = set(re.findall(r"`((?:scripts|references)/[\w.\-]+)`", body))
    refs |= set(re.findall(r"python ((?:scripts)/[\w.\-]+)", body))
    assert refs, "expected the skill to reference its scripts and references"
    missing = [r for r in refs if not (ROOT / skill / r).exists()]
    assert not missing, missing


@pytest.mark.parametrize("skill", SKILLS)
def test_reference_cross_links_resolve(skill):
    # references mention each other by bare file name (e.g. "business-quality.md §3")
    names = {p.name for p in (ROOT / skill / "references").glob("*.md")}
    for p in [ROOT / skill / "SKILL.md", *(ROOT / skill / "references").glob("*.md")]:
        for ref in re.findall(r"\b([a-z][a-z0-9\-]+\.md)\b", p.read_text(encoding="utf-8")):
            if ref in {"SKILL.md", "README.md"}:
                continue
            assert ref in names, f"{p.relative_to(ROOT)} mentions {ref}, which {skill} does not ship"


def test_shared_copies_in_sync():
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "sync_shared.py"), "--check"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_examples_are_valid():
    em = load_script("equity-research", "equity_model")
    dm = load_script("private-deal-analysis", "deal_model")
    om = load_script("opportunity-scout", "opportunity_model")
    for f in EXAMPLES.glob("*.json"):
        data = json.loads(f.read_text())
        if "candidates" in data:
            om.normalize(data)
        elif "deal_type" in data:
            dm.normalize(data)
        else:
            em.normalize(data)
