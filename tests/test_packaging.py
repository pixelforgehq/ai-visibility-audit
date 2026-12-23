"""Packaging invariants: version sync + uvx-compatible entry points."""

import os
import re
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

from ai_visibility_audit import __version__


def _pyproject() -> str:
    with open(os.path.join(ROOT, "pyproject.toml"), encoding="utf-8") as f:
        return f.read()


def test_version_in_sync():
    m = re.search(r'^version = "([^"]+)"', _pyproject(), re.M)
    assert m and m.group(1) == __version__


def test_entry_points_uvx_compatible():
    text = _pyproject()
    # Script name == distribution name => `uvx ai-visibility-audit <url>`.
    assert 'name = "ai-visibility-audit"' in text
    assert 'ai-visibility-audit = "ai_visibility_audit.cli:main"' in text
    assert ('ai-visibility-audit-mcp = '
            '"ai_visibility_audit.mcp_server:main"') in text


def test_zero_runtime_dependencies():
    assert "dependencies = []" in _pyproject()


def test_action_and_skill_surfaces_exist():
    for rel in ("action.yml",
                os.path.join("skills", "ai-visibility-audit", "SKILL.md"),
                os.path.join("examples", "github-action.yml")):
        assert os.path.isfile(os.path.join(ROOT, rel)), rel
