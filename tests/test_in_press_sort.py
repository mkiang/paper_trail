"""In-press papers lead their year (1.4.1).

A publication whose `pages` is exactly `In press` has a year but usually no
month. The sort key was (year, month, day), so it counted as month 0 and sorted
BELOW every dated paper of its year: in the editor's list view, in the
Markdown/HTML export, and in the `modern` template. The key now puts in-press
first within its year, matching the predicate the Typst templates use.

The probe entries are synthetic, so these tests do not depend on any corpus
carrying an in-press paper.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from cv_editor import export_core as ec
from cv_editor import sort_keys
from cv_editor.app import create_app
from cv_editor.export_core import ExportFlags

ROOT = Path(__file__).resolve().parent.parent
PROBE = ROOT / "tests" / "pub_sort_probe.typ"
RENDER = ROOT / "src" / "modern" / "render.typ"

# Newest first, the order every surface must produce.
EXPECTED = (
    "Probepressednew",
    "Probedatednew",
    "Probenomonthnew",
    "Probepressedold",
    "Probedatedold",
)


def _entries():
    """Deliberately NOT in expected order, so a no-op sort cannot pass."""
    return [
        {
            "title": "Probedatedold",
            "authors": ["Public JQ"],
            "journal": "J",
            "year": 2025,
            "month": 6,
        },
        {
            "title": "Probepressedold",
            "authors": ["Public JQ"],
            "journal": "J",
            "year": 2025,
            "pages": "In press",
        },
        {"title": "Probenomonthnew", "authors": ["Public JQ"], "journal": "J", "year": 2026},
        {
            "title": "Probedatednew",
            "authors": ["Public JQ"],
            "journal": "J",
            "year": 2026,
            "month": 12,
            "day": 1,
        },
        {
            "title": "Probepressednew",
            "authors": ["Public JQ"],
            "journal": "J",
            "year": 2026,
            "pages": "In press",
        },
    ]


# ---------- sort_keys ----------


def test_is_in_press_is_exact():
    assert sort_keys.is_in_press({"pages": "In press"})
    for pages in ("in press", "In Press", " In press", "In press ", "e123", None):
        assert not sort_keys.is_in_press({"pages": pages}), pages
    assert not sort_keys.is_in_press({})
    assert not sort_keys.is_in_press(None)


def test_in_press_key_leads_its_year_and_trails_the_next():
    key = sort_keys.year_month_sort_norm
    assert key(2026, in_press=True) == "20269999"
    assert key("2026", in_press=True) == "20269999"  # string years are supported input
    assert key(None, in_press=True) == "00009999"  # garbage coerces like the dated path
    assert key(2026, 3, in_press=True) == "20269999"  # month/day ignored when in press
    assert key(2026, in_press=True) > key(2026, 12, 31)
    assert key(2026, in_press=True) < key(2027)
    assert key(2026, 3, 15) == "20260315"  # the default path is unchanged


def test_key_orders_the_probe_entries():
    got = sorted(
        _entries(),
        key=lambda e: sort_keys.year_month_sort_norm(
            e.get("year"), e.get("month"), e.get("day"), in_press=sort_keys.is_in_press(e)
        ),
        reverse=True,
    )
    assert tuple(e["title"] for e in got) == EXPECTED


# ---------- editor list view ----------


def _write_publications(ws: Path) -> None:
    import yaml

    data = [{"subsection": "Peer-Reviewed Original Research", "entries": _entries()}]
    (ws / "data" / "publications.yml").write_text(yaml.safe_dump(data, sort_keys=False))


def test_list_view_puts_in_press_first_and_labels_it(_workspace_isolation):
    _write_publications(_workspace_isolation)
    app = create_app()
    app.config["TESTING"] = True
    resp = app.test_client().get("/publications")
    assert resp.status_code == 200
    body = resp.data.decode("utf-8")
    positions = [body.index(t) for t in EXPECTED]
    assert positions == sorted(positions), "server-side default sort is not newest-first"
    # The label, and its title attribute, exist only in the in-press branch.
    assert body.count('title="In press: listed first within its year"> · in press</span>') == 2
    assert 'data-sort-value="20269999"' in body
    assert " · 99<" not in body


# ---------- Markdown/HTML export ----------


def test_export_puts_in_press_first():
    data = [{"subsection": "Peer-Reviewed Original Research", "entries": _entries()}]
    sec = ec.build_publications(data, "md", "public-health", ["Public JQ"], ExportFlags())
    bodies = [e.body for sub in sec.subsections for e in sub.entries]
    order = [next(t for t in EXPECTED if t in b) for b in bodies]
    assert tuple(order) == EXPECTED


# ---------- modern template ----------


def test_modern_render_publications_uses_the_shared_key():
    """The probe below tests pub-sort-key on its own; this pins the call site, so
    a mutant restoring an inline key in render-publications cannot pass."""
    src = RENDER.read_text()
    start = src.index("#let render-publications(")
    nxt = re.search(r"^#let ", src[start + 1 :], flags=re.M)
    body = src[start : start + 1 + nxt.start()] if nxt else src[start:]
    assert ".sorted(key: pub-sort-key)" in body
    assert src.index("#let pub-sort-key(") < start  # Typst has no forward references


@pytest.mark.skipif(shutil.which("typst") is None, reason="typst required")
def test_modern_pub_sort_key_orders_the_probe(tmp_path):
    """Gated on typst ONLY (public CI has typst and no bespoke template)."""
    proc = subprocess.run(
        ["typst", "compile", "--root", str(ROOT), str(PROBE), str(tmp_path / "probe.pdf")],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"probe assertion failed:\n{proc.stderr}"
