"""Pin the publications `supplement_pdf` and `preprint_doi` fields (1.6.0).

Both are website-export fields, inert in the Typst renderer, so — like
`web`/`slides`/`paper_pdf` in test_web_export_fields.py — nothing else would
notice if a refactor dropped them.

They are DECLARED for one reason. A publications save that moves the entry to
another subsection takes the rebuild branch of `sections_routes.entry_save`:
`_form_to_entry(form_data, sch)` with no `existing=`, so the entry starts empty
and only declared fields are written back. An undeclared key is dropped without
a word, and before 1.6.0 that is what happened to `preprint_doi`. The move test
below fails if either field leaves the schema.

Every test here runs against the per-test tmp copy of `data/` that conftest's
`_workspace_isolation` sets up, so the writes never reach the real corpus.
"""

from __future__ import annotations

import json
import re

import pytest
from cv_editor import capabilities, paths, schemas, sections, yaml_io
from cv_editor.app import create_app
from cv_editor.field_handlers import FIELD_HANDLERS

PRE = "10.9999/preprint.2099.0001"
SUPP = "papers/example_paper_supp.pdf"


def _fields(key):
    return {f["name"]: f for f in schemas.SCHEMAS[key]["fields"]}


def _names(key):
    return [f["name"] for f in schemas.SCHEMAS[key]["fields"]]


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


@pytest.fixture
def altmetric_client(monkeypatch):
    """An app whose active template grants the altmetric capability, which the
    engine's own `modern` template does not, so the one-link guard is exercised
    here instead of being skipped."""
    monkeypatch.setattr(capabilities, "current", lambda: capabilities.Capabilities(altmetric=True))
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


def _pubs():
    sch = schemas.get("publications")
    return paths.data_root() / sch["file"], sch


def _set_fields(idx: int, **values):
    """Write `values` onto publication `idx` in the tmp corpus. A value of
    None deletes the key. Returns the entry as written."""
    path, sch = _pubs()
    header, data = yaml_io.load(path)
    entry = sections.locate(data, sch["structure"], idx)["entry"]
    for k, v in values.items():
        if v is None:
            entry.pop(k, None)
        else:
            entry[k] = v
    yaml_io.write_with_backup(path, header, data, expected_mtime_ns=yaml_io.mtime_ns(path))
    return entry


def _input_value(body: str, name: str) -> str | None:
    """The value of the edit form's text input called `name`, or None."""
    m = re.search(
        rf'<input type="text" id="f-{re.escape(name)}" name="{re.escape(name)}"[^>]*>', body
    )
    if not m:
        return None
    v = re.search(r'value="([^"]*)"', m.group(0))
    return v.group(1) if v else None


# ---- the fields themselves --------------------------------------------------


def test_supplement_pdf_is_a_plain_text_field_right_after_paper_pdf():
    names = _names("publications")
    assert names.index("supplement_pdf") == names.index("paper_pdf") + 1
    f = _fields("publications")["supplement_pdf"]
    assert f["type"] == "text"
    assert "regex" not in f and not f.get("required")


def test_preprint_doi_is_a_doi_shaped_text_field_right_after_doi():
    names = _names("publications")
    assert names.index("preprint_doi") == names.index("doi") + 1
    f = _fields("publications")
    assert f["preprint_doi"]["type"] == "text"
    # A whole bare DOI, stricter than `doi`'s prefix check, so the editor cannot
    # save a value a site exporter would refuse at sync time.
    assert f["preprint_doi"]["regex"] == r"^10\.\d{4,9}/\S+$"
    assert not f["preprint_doi"].get("required")


def test_no_other_section_declares_them():
    for key in schemas.SCHEMAS:
        if key == "publications":
            continue
        names = set(_names(key))
        assert "supplement_pdf" not in names and "preprint_doi" not in names, key


def test_preprint_doi_validation_accepts_dois_and_refuses_the_rest():
    f = _fields("publications")["preprint_doi"]
    check = FIELD_HANDLERS[f["type"]].validate
    for ok in (PRE, "10.9999/arxiv.2099.00001", "10.9999/osf.io/abcde", "10.9999/ssrn.0000000"):
        assert check(ok, f) is None, ok
    for bad in (
        "arXiv:2099.00001",
        "https://doi.org/10.9999/x",
        "doi:10.9999/x",
        "2099.00001",
        "10.9999/",  # a prefix with no suffix
        "10.9999/2099.01 01",  # a space inside
    ):
        assert check(bad, f), bad


# ---- the edit form round-trips them ----------------------------------------


def test_the_edit_form_carries_both_stored_values(client):
    _set_fields(0, preprint_doi=PRE, supplement_pdf=SUPP)
    body = client.get("/publications/0/edit").get_data(as_text=True)
    assert _input_value(body, "preprint_doi") == PRE
    assert _input_value(body, "supplement_pdf") == SUPP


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


def test_a_save_that_moves_the_entry_keeps_both(client):
    """THE reason for 1.6.0. The move branch rebuilds the entry from declared
    fields only; with either field undeclared, its value is dropped here."""
    entry = _set_fields(0, preprint_doi=PRE, supplement_pdf=SUPP)
    path, sch = _pubs()
    _, data = yaml_io.load(path)
    src = sections.locate(data, sch["structure"], 0)["ctx"]["subsection"]
    target = next(s for s in sch["subsections"] if s != src)
    title = "A moved entry keeps its website fields"

    resp = client.post(
        "/publications/save",
        data=_save_form(
            entry, subsection=target, title=title, preprint_doi=PRE, supplement_pdf=SUPP
        ),
        follow_redirects=False,
    )
    assert resp.status_code in (302, 303), resp.get_data(as_text=True)[:500]

    moved = _find_by_title(title)
    assert len(moved) == 1
    assert moved[0]["ctx"]["subsection"] == target, "the save did not take the move branch"
    assert moved[0]["entry"].get("preprint_doi") == PRE
    assert moved[0]["entry"].get("supplement_pdf") == SUPP


def test_an_emptied_input_clears_the_value_like_paper_pdf(client):
    entry = _set_fields(0, preprint_doi=PRE, supplement_pdf=SUPP)
    path, sch = _pubs()
    _, data = yaml_io.load(path)
    src = sections.locate(data, sch["structure"], 0)["ctx"]["subsection"]
    title = "An entry whose website fields were cleared"

    resp = client.post(
        "/publications/save",
        data=_save_form(entry, subsection=src, title=title, preprint_doi="", supplement_pdf=""),
        follow_redirects=False,
    )
    assert resp.status_code in (302, 303), resp.get_data(as_text=True)[:500]

    saved = _find_by_title(title)
    assert len(saved) == 1
    assert "preprint_doi" not in saved[0]["entry"]
    assert "supplement_pdf" not in saved[0]["entry"]


def test_a_malformed_preprint_doi_is_refused_and_nothing_is_written(client):
    entry = _set_fields(0, preprint_doi=PRE)
    path, sch = _pubs()
    before = path.read_bytes()
    _, data = yaml_io.load(path)
    src = sections.locate(data, sch["structure"], 0)["ctx"]["subsection"]

    resp = client.post(
        "/publications/save",
        data=_save_form(entry, subsection=src, title="Refused", preprint_doi="arXiv:2099.00001"),
        follow_redirects=False,
    )
    assert path.read_bytes() == before
    assert resp.status_code == 400
    body = resp.get_data(as_text=True)
    # The refusal is preprint_doi's own, not some other field's: exactly one field
    # error on the page, and it sits in the preprint_doi block of the form.
    assert body.count('<div class="error">') == 1, "another field failed validation too"
    start = body.index('id="f-preprint_doi"')
    block = body[start : body.index('id="f-', start + 1)]
    assert '<div class="error">must match' in block


# ---- the view page ----------------------------------------------------------


def test_the_view_links_the_preprint_doi(client):
    _set_fields(0, preprint_doi=PRE)
    body = client.get("/publications/0").get_data(as_text=True)
    assert f'href="https://doi.org/{PRE}"' in body


def test_one_altmetric_link_when_the_entry_has_both_dois(altmetric_client):
    entry = _set_fields(0, preprint_doi=PRE)
    assert entry.get("doi"), "entry 0 of the engine corpus is expected to carry a DOI"
    body = altmetric_client.get("/publications/0").get_data(as_text=True)
    assert body.count('class="altmetric-link"') == 1
    # ...and it sits beside the DOI: after the DOI's link, before the preprint's.
    link = body.index('class="altmetric-link"')
    assert body.index(f'href="https://doi.org/{entry["doi"]}"') < link
    assert link < body.index(f'href="https://doi.org/{PRE}"')


def test_the_altmetric_link_moves_to_the_preprint_doi_when_there_is_no_doi(altmetric_client):
    _set_fields(0, doi=None, preprint_doi=PRE)
    body = altmetric_client.get("/publications/0").get_data(as_text=True)
    assert body.count('class="altmetric-link"') == 1
    # ...and it sits in the preprint DOI's row, after its link.
    assert body.index(f'href="https://doi.org/{PRE}"') < body.index('class="altmetric-link"')
