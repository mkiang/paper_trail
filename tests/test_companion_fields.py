"""Pin the publications `companion_url` and `companion_label` fields (1.7.0).

A hand-filled link to a paper's companion site or web app, for a website chip.
Inert in every template. Declared so that a save which MOVES the entry keeps them:
that branch of `sections_routes.entry_save` rebuilds the entry from declared fields
only (see test_supplement_preprint_fields.py for the same reasoning).

Every test runs against conftest's per-test tmp copy of `data/`.
"""

from __future__ import annotations

import json

import pytest
from cv_editor import paths, schemas, sections, yaml_io
from cv_editor.app import create_app
from cv_editor.field_handlers import FIELD_HANDLERS

URL = "https://example.org/companion/explorer/"
LABEL = "Companion site"


def _fields(key):
    return {f["name"]: f for f in schemas.SCHEMAS[key]["fields"]}


def _names(key):
    return [f["name"] for f in schemas.SCHEMAS[key]["fields"]]


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


def _pubs():
    sch = schemas.get("publications")
    return paths.data_root() / sch["file"], sch


def _set_fields(idx: int, **values):
    path, sch = _pubs()
    header, data = yaml_io.load(path)
    entry = sections.locate(data, sch["structure"], idx)["entry"]
    for k, v in values.items():
        entry[k] = v
    yaml_io.write_with_backup(path, header, data, expected_mtime_ns=yaml_io.mtime_ns(path))
    return entry


def _save_form(entry, *, subsection: str, title: str, **extra) -> dict:
    form = {
        "mode": "edit",
        "global_idx": "0",
        "mtime_ns": str(yaml_io.mtime_ns(_pubs()[0])),
        "subsection": subsection,
        "title": title,
        "journal": str(entry["journal"]),
        "year": str(entry["year"]),
        "authors_json": json.dumps([{"name": "Public JQ"}, {"name": "Example AB"}]),
        "notes_json": "[]",
        "audiences_json": "[]",
        "hide-from_json": "[]",
        "open_access_json": "{}",
        "tags_json": json.dumps([str(t) for t in (entry.get("tags") or [])]),
    }
    form.update(extra)
    return form


def _find_by_title(title: str):
    path, sch = _pubs()
    _, data = yaml_io.load(path)
    return [r for r in sections.flatten(data, sch["structure"]) if r["entry"].get("title") == title]


def test_both_fields_come_right_after_supplement_pdf():
    names = _names("publications")
    i = names.index("supplement_pdf")
    assert names[i + 1 : i + 3] == ["companion_url", "companion_label"]
    f = _fields("publications")
    assert f["companion_url"]["type"] == "text" and f["companion_label"]["type"] == "text"
    assert not f["companion_url"].get("required") and not f["companion_label"].get("required")
    assert "regex" not in f["companion_label"]


def test_no_other_section_declares_them():
    for key in schemas.SCHEMAS:
        if key == "publications":
            continue
        names = set(_names(key))
        assert "companion_url" not in names and "companion_label" not in names, key


def test_the_url_must_be_a_whole_web_address():
    f = _fields("publications")["companion_url"]
    check = FIELD_HANDLERS[f["type"]].validate
    for ok in (URL, "http://example.org/x", "https://example.org"):
        assert check(ok, f) is None, ok
    for bad in (
        "javascript:alert(1)",
        "example.org/explorer",
        "/companion/explorer/",
        "ftp://example.org/x",
        "https://",
        "https://example.org/a b",
    ):
        assert check(bad, f), bad


def test_a_save_that_moves_the_entry_keeps_both(client):
    entry = _set_fields(0, companion_url=URL, companion_label=LABEL)
    path, sch = _pubs()
    _, data = yaml_io.load(path)
    src = sections.locate(data, sch["structure"], 0)["ctx"]["subsection"]
    target = next(s for s in sch["subsections"] if s != src)
    title = "A moved entry keeps its companion link"
    resp = client.post(
        "/publications/save",
        data=_save_form(
            entry, subsection=target, title=title, companion_url=URL, companion_label=LABEL
        ),
        follow_redirects=False,
    )
    assert resp.status_code in (302, 303), resp.get_data(as_text=True)[:500]
    moved = _find_by_title(title)
    assert len(moved) == 1 and moved[0]["ctx"]["subsection"] == target
    assert moved[0]["entry"].get("companion_url") == URL
    assert moved[0]["entry"].get("companion_label") == LABEL


def test_the_edit_form_carries_both_values(client):
    _set_fields(0, companion_url=URL, companion_label=LABEL)
    body = client.get("/publications/0/edit").get_data(as_text=True)
    assert 'id="f-companion_url" name="companion_url"' in body
    assert f'value="{URL}"' in body and f'value="{LABEL}"' in body


def test_a_malformed_url_is_refused_and_nothing_is_written(client):
    entry = _set_fields(0, companion_url=URL)
    path, sch = _pubs()
    before = path.read_bytes()
    _, data = yaml_io.load(path)
    src = sections.locate(data, sch["structure"], 0)["ctx"]["subsection"]
    resp = client.post(
        "/publications/save",
        data=_save_form(
            entry, subsection=src, title="Refused", companion_url="javascript:alert(1)"
        ),
        follow_redirects=False,
    )
    assert path.read_bytes() == before
    assert resp.status_code == 400
    body = resp.get_data(as_text=True)
    assert body.count('<div class="error">') == 1
    start = body.index('id="f-companion_url"')
    assert '<div class="error">must match' in body[start : body.index('id="f-', start + 1)]


def test_website_only_fields_are_exempt_from_the_bare_dollar_scan(tmp_path):
    """No template evaluates them, so a `$` in a URL or label is a character, not
    Typst math mode. A rendered text field (the title) is still scanned."""
    from cv_editor import data_check

    _set_fields(0, companion_url="https://example.org/app?$view=map", companion_label="$0 explorer")
    path, _sch = _pubs()
    issues = data_check.check_file("publications", path)
    flagged = {i.field for i in issues if "math mode" in i.message}
    assert not flagged & {"companion_url", "companion_label"}
    _set_fields(0, title="Costs $5 per unit")
    issues = data_check.check_file("publications", path)
    assert "title" in {i.field for i in issues if "math mode" in i.message}


def test_every_website_only_field_is_a_known_inert_one():
    """The exemption is only safe for fields no template renders; adding the flag to a
    rendered field would hide a real build-breaker."""
    marked = {
        (key, f["name"])
        for key, sch in schemas.SCHEMAS.items()
        for f in sch["fields"]
        if f.get("website_only")
    }
    assert marked == {
        ("publications", "paper_pdf"),
        ("publications", "supplement_pdf"),
        ("publications", "preprint_doi"),
        ("publications", "companion_url"),
        ("publications", "companion_label"),
        ("presentations", "slides"),
    }
