"""Contribution terms: a Meta-page list that pre-fills new contributions notes (1.5.0).

`meta.yml` `contribution_terms` is an ordered list the owner edits on the Meta
page (the string_list editor: add / remove / move up-down). When a note's type
becomes `contributions` with an empty body, the edit form pre-fills every term
("Term. Term.") and the owner deletes what does not apply. With no list set the
editor keeps its built-in CRediT template, byte-unchanged.

The terms here are fictional on purpose: the public repo carries no one's real
vocabulary.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from _engine_guards import cv_editor_pkg_dir, entry_edit_data, form_body_from_get
from cv_editor import paths, schemas, yaml_io
from cv_editor.app import create_app

TERMS = ["Ideation", "Fieldwork", "Number crunching", "Polishing"]
CREDIT_HEAD = '"Conceptualization; methodology; data curation; formal analysis; "'


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


def _meta_path() -> Path:
    return paths.data_dir() / "meta.yml"


def _set_terms(value) -> None:
    """Write `contribution_terms` into the (per-test, isolated) meta.yml body."""
    p = _meta_path()
    meta = yaml.safe_load(p.read_text()) or {}  # plain types; this is the per-test tmp copy
    if value is _ABSENT:
        meta.pop("contribution_terms", None)
    else:
        meta["contribution_terms"] = value
    p.write_text(yaml.safe_dump(meta, sort_keys=False, allow_unicode=True))


_ABSENT = object()


def _edit_terms(client) -> list:
    resp = client.get("/publications/0/edit")
    assert resp.status_code == 200
    return entry_edit_data(resp.get_data(as_text=True))["contribution_terms"]


# ---------- schema ----------


def test_meta_schema_declares_an_optional_string_list():
    field = next(f for f in schemas.META["fields"] if f["name"] == "contribution_terms")
    assert field["type"] == "string_list"
    assert field["type"] in schemas.META_ALLOWED_FIELD_TYPES
    # Empty must mean ABSENT (-> the CRediT default), so neither flag may be set.
    assert not field.get("required") and not field.get("renderer_required")


# ---------- the edit form carries the terms ----------


def test_edit_form_carries_the_terms_in_order(client):
    _set_terms(TERMS)
    assert _edit_terms(client) == TERMS


def test_terms_are_normalized_like_the_build_warning(client):
    """Same rule as the private build warning's load_terms: strings only, strip,
    drop ONE trailing period, drop empties and repeats (first occurrence wins)."""
    _set_terms(
        ["Ideation.", "  Fieldwork ", "", 7, {"x": 1}, ".", "Polishing", "Ideation", "Wrap up.."]
    )
    assert _edit_terms(client) == ["Ideation", "Fieldwork", "Polishing", "Wrap up."]


@pytest.mark.parametrize("value", [_ABSENT, "Ideation. Fieldwork.", {"a": "b"}, [], None])
def test_a_missing_or_malformed_list_gives_no_terms_and_still_renders(client, value):
    _set_terms(value)
    assert _edit_terms(client) == []


def test_an_edit_applies_without_a_restart(client):
    _set_terms(["Ideation"])
    assert _edit_terms(client) == ["Ideation"]
    _set_terms(["Fieldwork", "Ideation"])
    assert _edit_terms(client) == ["Fieldwork", "Ideation"]


# ---------- the Meta page edits the list ----------


def _meta_save(client, *, terms_json=None):
    meta = _meta_path()
    body = client.get("/meta/edit").get_data(as_text=True)
    form = form_body_from_get(body)
    if terms_json is not None:
        form["contribution_terms_json"] = terms_json
    form["mtime_ns"] = str(yaml_io.mtime_ns(meta))
    form["mode"] = "edit"
    resp = client.post("/meta/save", data=form, follow_redirects=False)
    assert resp.status_code in (302, 303), resp.status_code
    return yaml_io.load(meta)[1]


def test_a_meta_save_with_the_list_empty_does_not_add_the_key(client):
    _set_terms(_ABSENT)
    saved = _meta_save(client)
    assert "contribution_terms" not in saved


def test_a_meta_save_round_trips_an_edited_list_in_order(client):
    _set_terms(_ABSENT)
    saved = _meta_save(client, terms_json='["Polishing", "Ideation", "Fieldwork"]')
    assert list(saved["contribution_terms"]) == ["Polishing", "Ideation", "Fieldwork"]
    # ...and the next GET of the Meta page and the edit form both see it.
    assert "Polishing" in client.get("/meta").get_data(as_text=True)
    assert _edit_terms(client) == ["Polishing", "Ideation", "Fieldwork"]


# ---------- the pre-fill (runs in the browser; pinned literally) ----------


def test_prefill_uses_the_terms_and_keeps_the_credit_fallback():
    """The pre-fill runs in the BROWSER, so no server-side test can execute it;
    the expression is pinned literally (the 1.2.6 web-filter precedent)."""
    js = (cv_editor_pkg_dir() / "static" / "entry_edit.js").read_text()
    assert (
        "const CONTRIBUTION_TERMS = Array.isArray(DATA.contribution_terms) ? DATA.contribution_terms : [];"
        in js
    )
    assert "const CONTRIBUTIONS_DEFAULT = CONTRIBUTION_TERMS.length" in js
    assert '? CONTRIBUTION_TERMS.map(t => t + ".").join(" ")' in js
    assert CREDIT_HEAD in js  # the fallback is byte-unchanged
    assert "notes[i].text = CONTRIBUTIONS_DEFAULT;" in js


def test_an_unreadable_meta_never_breaks_the_edit_form(client, monkeypatch):
    """`_contribution_terms` must NEVER raise: the edit form (and /meta/edit, the
    screen that repairs meta.yml) has to render even when meta.yml cannot be read."""
    real_load = yaml_io.load

    def flaky_load(path, *a, **kw):
        if Path(path).name == "meta.yml":
            raise RuntimeError("simulated unreadable meta.yml")
        return real_load(path, *a, **kw)

    monkeypatch.setattr(yaml_io, "load", flaky_load)
    resp = client.get("/publications/0/edit")
    assert resp.status_code == 200
    assert entry_edit_data(resp.get_data(as_text=True))["contribution_terms"] == []
