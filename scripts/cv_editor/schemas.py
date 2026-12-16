"""
Per-section field schemas. Each schema drives form generation,
validation, list-view columns, and the structure-aware navigation in
sections.py.

Field types understood by the form renderer:

    text          - single-line input
    textarea      - multi-line input (titles can wrap)
    int           - numeric input
    string        - quoted-string input (PMID, volume, issue — kept as
                    YAML string even when numeric)
    bool          - checkbox
    select        - dropdown of choices
    string_list   - editable list of strings (one per row)
    audiences_set - checkbox set over a data-driven vocabulary (`choices`).
                    Used for `audiences`/`hide-from` and for publications
                    `tags`. When `choices` is EMPTY the handler leaves the
                    stored value alone instead of clearing it — see
                    field_handlers._apply_audiences_set.
    grant_amount  - text input; display strips a leading "\\$", store
                    re-adds it (single-quoted YAML)
    author_list   - dynamic author list editor (publications)
    typed_notes   - rich notes editor with type dropdown (publications)
    simple_notes  - simpler notes editor: list of {text, highlighted?}
    open_access_dict - paper/code/data toggles + URLs (publications)

Schema dict keys:

    file              - path under typst/
    label             - human-readable section name
    structure         - one of sections.STRUCTURES
    list_columns      - which fields show in the list-view table
    fields            - per-leaf-entry field schema
    cluster_fields    - per-cluster field schema (clusters /
                        subsections_of_clusters only)
    subsections       - allowed subsection names (list_of_subsections /
                        subsections_of_clusters only)
    default_subsection - default for "manual add" picker
    target_help       - one-line tooltip explaining the target picker
"""

from __future__ import annotations

from cv_editor import build_variants as _bv

# Audience vocabulary for the entry `audiences:` / `hide-from:` allowlists.
# DATA-DRIVEN: starts as the generic base set and is widened at import with
# every audience the corpus actually uses (see _widen_audiences_from_data at
# the end of this module), so the user's own audiences always validate and the
# edit form offers them. No personal/institution audience is hardcoded here.
# EDITOR-ONLY — the renderer's visible() (lib/flags.typ) is fully data-driven.
AUDIENCES = list(_bv.BASE_AUDIENCES)

# Topic-tag vocabulary for the publications `tags:` field. HOST-DECLARED: unlike
# AUDIENCES there is no generic base set, because a topic taxonomy is inherently
# personal — it comes from `data/meta.yml`'s `tags:` block, widened at import with
# every tag the corpus already uses (see _widen_tags_from_data at the end of this
# module). A host that declares none simply gets an empty checkbox group; the
# empty-`choices` guard in field_handlers keeps that state non-destructive rather
# than letting it delete the field. EDITOR-ONLY — the renderer never reads tags.
TAGS: list[str] = []

# ---- shared field bits ----

_AUDIENCES_FIELD = {
    "name": "audiences",
    "type": "audiences_set",
    "label": "Audiences (allowlist; empty = visible to all)",
    "choices": AUDIENCES,
}
_HIDE_FROM_FIELD = {
    "name": "hide-from",
    "type": "audiences_set",
    "label": "Hide from (blocklist; wins over audiences)",
    "choices": AUDIENCES,
}
_HIGHLIGHTED_FIELD = {
    "name": "highlighted",
    "type": "bool",
    "label": "Hidden by default (gated by --input show_highlighted=true)",
}
# Website-export fields (read only by an external site exporter; inert in the
# Typst renderer). Text fields of this kind carry `"website_only": True` (1.7.0), which
# exempts them from data_check's bare-`$` build-breaker scan: no template evaluates
# them, so a `$` in a URL is just a character. `web` is a select (NOT a bool: a bool deletes the key when
# unchecked, so it can't express "force hide" — only "force show" / unset).
_WEB_FIELD = {
    "name": "web",
    "type": "select",
    "choices": ["", "show", "hide"],
    "label": "Show on website (blank = automatic)",
}
_SLIDES_FIELD = {
    "name": "slides",
    "type": "text",
    "website_only": True,
    "label": "Slides URL/path (website)",
    "placeholder": "site-root-relative, e.g. talks/my_talk.pdf",
}
_HOSTED_PDF_FIELD = {
    "name": "paper_pdf",
    "type": "text",
    "website_only": True,
    "label": "Hosted paper PDF path (website)",
    "placeholder": "site-root-relative, e.g. papers/my_paper.pdf",
}
# The paper's supplement or appendix, hosted beside `paper_pdf`. Declared (1.6.0)
# so a publications save that MOVES the entry keeps it: that branch rebuilds the
# entry from declared fields only, so an undeclared key is silently dropped.
_HOSTED_SUPPLEMENT_FIELD = {
    "name": "supplement_pdf",
    "type": "text",
    "website_only": True,
    "label": "Hosted appendix PDF path (website)",
    "placeholder": "site-root-relative, e.g. papers/my_paper_supp.pdf",
}
# A companion site or web app for the paper (an interactive explorer, a dashboard),
# for a website chip. Filled by hand, never derived (1.7.0). The label is optional;
# a site exporter shows "Web app" when it is blank. Declared for the same reason as
# the two fields around it: a save that moves the entry keeps only declared fields.
_COMPANION_URL_FIELD = {
    "name": "companion_url",
    "type": "text",
    "website_only": True,
    "regex": r"^https?://\S+$",
    "label": "Companion site / web app URL (website)",
    "placeholder": "https://... (a chip beside the paper on the website)",
}
_COMPANION_LABEL_FIELD = {
    "name": "companion_label",
    "type": "text",
    "website_only": True,
    "label": "Companion chip label (website; blank = Web app)",
    "placeholder": "Web app",
}
# The DOI of the paper's preprint (medRxiv, arXiv, SSRN, ...), for a website
# preprint link. Same reason for declaring it (1.6.0). Once declared, the view
# page shows it through the doi.org branch `entry_view.html` already had for it.
# The pattern is stricter than `doi`'s (a whole bare DOI, no spaces), matching
# what a site exporter accepts, so the editor cannot save a value a sync rejects.
_PREPRINT_DOI_FIELD = {
    "name": "preprint_doi",
    "type": "text",
    "website_only": True,
    "regex": r"^10\.\d{4,9}/\S+$",
    "label": "Preprint DOI (website)",
    "placeholder": "10.NNNN/... of this paper's preprint",
}
# Topic tags. Reuses `audiences_set` deliberately rather than adding a type: every
# site of that type is generic over `name`/`choices`, and everything SEMANTIC about
# audiences keys on the field NAME, so a differently-named field of the same type
# is inert for visibility. Reuse also keeps `JSON_FIELD_TYPES` unchanged.
_TAGS_FIELD = {
    "name": "tags",
    "type": "audiences_set",
    "label": "Topic tags (website; empty = untagged)",
    "choices": TAGS,
}


# ---------- Publications ----------

PUBLICATIONS = {
    "file": "data/publications.yml",
    "label": "Publications",
    "structure": "list_of_subsections",
    "list_columns": ["year", "title", "first_author", "subsection", "web"],
    "subsections": [
        "Peer-Reviewed Original Research",
        "Other Peer-reviewed Publications",
        "Other Scholarly Work (Not Peer-reviewed)",
    ],
    "default_subsection": "Peer-Reviewed Original Research",
    "fields": [
        {
            "name": "title",
            "type": "textarea",
            "required": True,
            "label": "Title",
            "placeholder": "Sentence case. Use _italics_, *bold*, --- for em-dash, -- for en-dash.",
        },
        {"name": "authors", "type": "author_list", "required": True, "label": "Authors"},
        {
            "name": "journal",
            "type": "text",
            "required": True,
            "label": "Journal",
            "placeholder": "e.g., JAMA Internal Medicine",
        },
        {"name": "year", "type": "int", "required": True, "label": "Year"},
        {
            "name": "month",
            "type": "int",
            "min": 1,
            "max": 12,
            "label": "Month",
            "placeholder": "1-12",
        },
        {"name": "day", "type": "int", "min": 1, "max": 31, "label": "Day", "placeholder": "1-31"},
        {"name": "volume", "type": "string", "label": "Volume"},
        {"name": "issue", "type": "string", "label": "Issue"},
        {
            "name": "pages",
            "type": "text",
            "label": "Pages",
            "placeholder": "e.g., 300-12 or e069008 or 776-778; In press sorts first in its year",
        },
        {
            "name": "doi",
            "type": "text",
            "regex": r"^10\.\d{4,9}/",
            "label": "DOI",
            "placeholder": "10.NNNN/...",
        },
        _PREPRINT_DOI_FIELD,
        {
            "name": "epub_date",
            "type": "text",
            "label": "Epub date",
            "placeholder": "e.g., 2025 Sep 18  (free-form YYYY Mon DD)",
        },
        {
            "name": "pmid",
            "type": "string",
            "regex": r"^\d+$",
            "label": "PMID",
            "placeholder": "8-digit PubMed ID",
        },
        {
            "name": "pmcid",
            "type": "text",
            "regex": r"^PMC\d+$",
            "label": "PMCID",
            "placeholder": "PMC followed by digits",
        },
        {
            "name": "date_qualifier",
            "type": "text",
            "label": "Date qualifier",
            "placeholder": "rare; e.g., 'Special Issue' or 'Supplement'",
        },
        {"name": "open_access", "type": "open_access_dict", "label": "Open access"},
        {"name": "notes", "type": "typed_notes", "label": "Notes"},
        _WEB_FIELD,
        _HOSTED_PDF_FIELD,
        _HOSTED_SUPPLEMENT_FIELD,
        _COMPANION_URL_FIELD,
        _COMPANION_LABEL_FIELD,
        _TAGS_FIELD,
        _HIGHLIGHTED_FIELD,
    ],
}


# ---------- Presentations ----------

PRESENTATIONS = {
    "file": "data/presentations.yml",
    "label": "Presentations",
    "structure": "list_of_subsections",
    "list_columns": ["date", "title", "venue", "subsection", "web"],
    # These ARE the section headings that render on the CV (the renderer reads
    # subsection names from the data, and these must match them exactly — see the
    # drift guard test_schema_subsections_cover_data). This is the single source
    # of truth: the edit-form dropdown, the bulk-move target list, and save
    # validation all read this list. To add/rename a subsection, edit it here AND
    # move any existing entries to the new name (the dropdown + validation adapt
    # automatically; insert_entry creates a new subsection group on first use).
    "subsections": [
        "Invited Presentations",
        "International Meetings (Podium Presentations)",
        "National and Regional Meetings (Podium Presentations)",
        "National and Regional Meetings (Poster Presentations)",
        "Non-Research Presentations",
    ],
    "default_subsection": "National and Regional Meetings (Podium Presentations)",
    "fields": [
        {
            "name": "date",
            "type": "text",
            "required": True,
            "label": "Date",
            "placeholder": "MM/YYYY (a future date hides the talk until it arrives)",
        },
        {
            "name": "authors",
            "type": "text",
            "label": "Authors",
            "placeholder": "Comma-separated; auto-bolds your name (use plain form, e.g. `Public JQ`)",
        },
        {
            "name": "title",
            "type": "textarea",
            "label": "Title",
            "placeholder": "Sentence case (optional)",
        },
        {
            "name": "venue",
            "type": "textarea",
            "required": True,
            "label": "Venue",
            "placeholder": "Conference name (auto-italicized) or institution",
        },
        {
            "name": "italic_venue",
            "type": "bool",
            "label": "Italicize venue (default true; uncheck for institution names)",
        },
        {
            "name": "location",
            "type": "text",
            "label": "Location",
            "placeholder": "City, State (used for invited presentations)",
        },
        {"name": "notes", "type": "simple_notes", "label": "Notes (sub-bullets)"},
        _WEB_FIELD,
        _SLIDES_FIELD,
        _AUDIENCES_FIELD,
        _HIDE_FROM_FIELD,
        _HIGHLIGHTED_FIELD,
    ],
}


# ---------- Research Support (grants) ----------

RESEARCH_SUPPORT = {
    "file": "data/research_support.yml",
    "label": "Research Support (Grants)",
    "structure": "flat_list",
    "list_columns": ["status", "date", "agency", "title", "role"],
    "fields": [
        {
            "name": "status",
            "type": "select",
            "required": True,
            "label": "Status",
            "choices": ["active", "pending", "previous"],
            "placeholder": "active grants must have an end date >= today (build will panic otherwise)",
        },
        {
            "name": "date",
            "type": "text",
            "required": True,
            "label": "Date range",
            "placeholder": "MM/YYYY - MM/YYYY  (or 'MM/YYYY -' for open-ended)",
        },
        {"name": "agency", "type": "text", "required": True, "label": "Funding agency"},
        {
            "name": "project",
            "type": "text",
            "label": "Project / grant number",
            "placeholder": "e.g., R01AB123456 (quote bare-numeric IDs)",
        },
        {
            "name": "pi",
            "type": "text",
            "label": "PI name (when not sole PI)",
            "placeholder": "Surname only; combine with PI label below",
        },
        {
            "name": "pi_label",
            "type": "select",
            "label": "PI label (default 'PI')",
            "choices": ["", "PI", "MPI", "Co-PI", "Contact PI", "Sub-PI"],
        },
        {"name": "title", "type": "textarea", "required": True, "label": "Project title"},
        {
            "name": "role",
            "type": "text",
            "required": True,
            "label": "Your role",
            "placeholder": "e.g., Principal Investigator, Co-Investigator, Consultant",
        },
        {
            "name": "amount",
            "type": "grant_amount",
            "label": "Amount",
            "placeholder": "Type without the leading backslash; stored as '\\$XXX,XXX' in YAML",
        },
        _AUDIENCES_FIELD,
        _HIDE_FROM_FIELD,
        _HIGHLIGHTED_FIELD,
    ],
}


# ---------- Service ----------

SERVICE = {
    "file": "data/service.yml",
    "label": "Professional Service",
    "structure": "list_of_subsections",
    "list_columns": ["date", "role", "venue", "subsection"],
    "subsections": [
        "Editorial Service",
        "Service to Funding Agencies",
        "Service to National Organizations",
        "Service to Professional Organizations",
        "Service to the University",
        "Service to the Community",
    ],
    "default_subsection": "Service to Professional Organizations",
    "fields": [
        {
            "name": "date",
            "type": "text",
            "required": True,
            "label": "Date",
            "placeholder": "MM/YYYY  or  MM/YYYY - MM/YYYY  or  MM/YYYY -  (raw '*' for footnotes; future start hides it, future end renders open-ended until it passes)",
        },
        {
            "name": "role",
            "type": "text",
            "required": True,
            "label": "Role",
            "placeholder": "Italicized; use \\* for literal asterisk",
        },
        {
            "name": "venue",
            "type": "text",
            "label": "Venue",
            "placeholder": "Journal (editorial), agency (funding), organization (service)",
        },
        {
            "name": "extras",
            "type": "string_list",
            "label": "Inline continuations (extras)",
            "placeholder": "Each item renders as a continuation line in the same row (use \\* for asterisks)",
        },
        {"name": "notes", "type": "simple_notes", "label": "Notes (sub-bullets below the row)"},
        _AUDIENCES_FIELD,
        _HIDE_FROM_FIELD,
        _HIGHLIGHTED_FIELD,
    ],
}


# ---------- Teaching ----------

TEACHING = {
    "file": "data/teaching.yml",
    "label": "Teaching",
    "structure": "clusters",
    "list_columns": ["date", "role", "course", "institution", "web"],
    "show_hidden_default": True,
    "fields": [
        {
            "name": "date",
            "type": "text",
            "required": True,
            "label": "Date",
            "placeholder": "MM/YYYY  or  MM/YYYY - MM/YYYY  or  YYYY  or  YYYY -  (future start hides it, future end renders open-ended until it passes)",
        },
        {
            "name": "role",
            "type": "text",
            "required": True,
            "label": "Role",
            "placeholder": "e.g., Faculty Mentor, Guest Lecturer (italicized)",
        },
        {"name": "course", "type": "textarea", "required": True, "label": "Course / activity name"},
        _WEB_FIELD,
        _AUDIENCES_FIELD,
        _HIDE_FROM_FIELD,
        _HIGHLIGHTED_FIELD,
    ],
    "cluster_fields": [
        {"name": "institution", "type": "text", "required": True, "label": "Institution"},
        {
            "name": "city",
            "type": "text",
            "label": "City",
            "placeholder": "City, State or City, COUNTRY",
        },
    ],
}


# ---------- Mentees ----------

MENTEES = {
    "file": "data/mentees.yml",
    "label": "Mentees",
    "structure": "flat_list",
    "list_columns": ["date", "role", "name", "institution"],
    "show_hidden_default": True,
    "fields": [
        {
            "name": "date",
            "type": "text",
            "required": True,
            "label": "Date",
            "placeholder": "Year or 'YYYY - YYYY' or 'YYYY -' (quote bare years like \"2025\"; future start hides it, future end renders open-ended until it passes)",
        },
        {
            "name": "role",
            "type": "text",
            "required": True,
            "label": "Role",
            "placeholder": "e.g., Doctoral Advisor, Dissertation Committee (italicized)",
        },
        {"name": "name", "type": "text", "required": True, "label": "Mentee name"},
        {
            "name": "institution",
            "type": "text",
            "required": True,
            "label": "Institution",
            "placeholder": "Wrapped in (parentheses) by the renderer",
        },
        _AUDIENCES_FIELD,
        _HIDE_FROM_FIELD,
        _HIGHLIGHTED_FIELD,
    ],
}


# ---------- Honors ----------

HONORS = {
    "file": "data/honors.yml",
    "label": "Honors & Awards",
    "structure": "flat_list",
    "list_columns": ["date", "award", "institution"],
    "fields": [
        {
            "name": "date",
            "type": "text",
            "required": True,
            "label": "Date",
            "placeholder": "Year or 'YYYY - YYYY' (quote bare years like \"2026\"; a future date hides the entry until it arrives)",
        },
        {
            "name": "award",
            "type": "textarea",
            "required": True,
            "label": "Award",
            "placeholder": "Italicized at render time",
        },
        {"name": "institution", "type": "text", "required": True, "label": "Awarding institution"},
        _AUDIENCES_FIELD,
        _HIDE_FROM_FIELD,
        _HIGHLIGHTED_FIELD,
    ],
}


# ---------- Education ----------

EDUCATION = {
    "file": "data/education.yml",
    "label": "Education",
    "structure": "clusters",
    "list_columns": ["date", "degree", "title", "institution"],
    "fields": [
        {
            "name": "date",
            "type": "text",
            "required": True,
            "label": "Date",
            "placeholder": "MM/YYYY or YYYY (a future date hides the entry until it arrives)",
        },
        {
            "name": "degree",
            "type": "text",
            "required": True,
            "label": "Degree",
            "placeholder": "e.g., ScD, MPH, BA  (italicized at render time)",
        },
        {"name": "title", "type": "text", "label": "Concentration / field"},
        {
            "name": "department",
            "type": "text",
            "label": "Department",
            "placeholder": "Optional second line below the degree row",
        },
        _AUDIENCES_FIELD,
        _HIDE_FROM_FIELD,
        _HIGHLIGHTED_FIELD,
    ],
    "cluster_fields": [
        {"name": "institution", "type": "text", "required": True, "label": "Institution"},
        {"name": "city", "type": "text", "label": "City"},
    ],
}


# ---------- Appointments ----------

APPOINTMENTS = {
    "file": "data/appointments.yml",
    "label": "Appointments",
    "structure": "subsections_of_clusters",
    "list_columns": ["date", "role", "program", "institution", "subsection"],
    "subsections": [
        "Faculty Appointments",
        "Academic Affiliations",
        "Postdoctoral and Fellowship Appointments",
    ],
    "default_subsection": "Academic Affiliations",
    "fields": [
        {
            "name": "date",
            "type": "text",
            "required": True,
            "label": "Date",
            "placeholder": "MM/YYYY or MM/YYYY - MM/YYYY or MM/YYYY - (future start hides it, future end renders open-ended until it passes)",
        },
        {
            "name": "role",
            "type": "text",
            "required": True,
            "label": "Role",
            "placeholder": "e.g., Assistant Professor (italicized)",
        },
        {"name": "program", "type": "text", "label": "Program / department / center"},
        _AUDIENCES_FIELD,
        _HIDE_FROM_FIELD,
        _HIGHLIGHTED_FIELD,
    ],
    "cluster_fields": [
        {"name": "institution", "type": "text", "required": True, "label": "Institution"},
        {"name": "city", "type": "text", "label": "City"},
    ],
}


# ---------- Meta (single-record header / footer / sections / build_variants) ----------
#
# The build_variants block deliberately stays in the schema as a raw
# textarea hint until V4 (Style/Variant editor). Header / contacts /
# self_bold / sections list are first-class in V2.

META = {
    "file": "data/meta.yml",
    "label": "Meta (header / footer / sections)",
    "structure": "single_record",
    "list_columns": [],
    "fields": [
        {
            "name": "name",
            "type": "text",
            "required": True,
            "label": "Name",
            "placeholder": "e.g., Jane Q Public",
        },
        {
            # required: the renderer hard-accesses it at
            # templates/bespoke/render.typ:333-335, so an empty submission pops
            # the key and produces no PDF -- with the form looking fine. Safe to
            # mark required because scaffold._blank_meta_body fills all three
            # from BLANK_META_PLACEHOLDERS, so a blank tree still validates.
            "name": "position",
            "type": "text",
            "required": True,
            "label": "Position",
            "placeholder": "e.g., Assistant Professor",
        },
        {"name": "department", "type": "text", "required": True, "label": "Department"},
        {"name": "institution", "type": "text", "required": True, "label": "Institution"},
        {
            # A YAML LIST of lines, one per address row -- NOT a scalar. It was
            # declared `textarea` until 1.3.0, which made entry_edit.html render
            # the list's Python repr into the widget and the next save store that
            # repr as a string; `..meta.address` is a Typst spread, so the build
            # failed with no PDF at all. `renderer_required` keeps an empty
            # submission from POPPING the key, which is equally fatal.
            "name": "address",
            "type": "string_list",
            "label": "Address (one line per row)",
            "renderer_required": True,
            "placeholder": "One postal address line per row",
        },
        {"name": "email", "type": "text", "label": "Email"},
        {"name": "phone", "type": "text", "label": "Phone"},
        {"name": "website", "type": "text", "label": "Website"},
        {
            "name": "self_bold",
            "type": "text",
            "required": True,
            "label": "Self-bold name",
            "placeholder": "Exact author name to auto-bold across the CV (e.g., 'Public JQ')",
        },
        {
            "name": "sections",
            "type": "string_list",
            "renderer_required": True,
            "label": "Section order (one per line)",
            "placeholder": "e.g., education, appointments, publications, ...",
        },
        {
            # 1.5.0. The owner's contribution vocabulary, in order. A new
            # `contributions` note is pre-filled with every term ("Term. Term.")
            # and the owner deletes what does not apply. Deliberately neither
            # `required` nor `renderer_required`: empty means ABSENT, and absent
            # means the editor keeps its built-in CRediT default. Read per
            # request by app._contribution_terms, so an edit here takes effect
            # on the next edit-form load without a restart.
            "name": "contribution_terms",
            "type": "string_list",
            "label": "Contribution terms (pre-fill order)",
            "placeholder": (
                "One term per row, in the order contribution notes should list them. "
                "A new contributions note is pre-filled with all of them; delete what "
                "does not apply. Leave empty for the default CRediT list."
            ),
        },
    ],
}


# `meta_view.html` renders a field with one of exactly two branches
# (`string_list`, `textarea`) and an `<code>{{ v }}</code>` else, so any other
# type in META prints its Python repr on the page the owner lands on -- which is
# how gotcha #96 started. `footer` is edited by its own /meta/footer route
# precisely so no scalar widget can render over a mapping again. Keep this set
# tight rather than widening meta_view's chain.
META_ALLOWED_FIELD_TYPES = frozenset({"text", "string_list"})

SCHEMAS = {
    "publications": PUBLICATIONS,
    "presentations": PRESENTATIONS,
    "research_support": RESEARCH_SUPPORT,
    "service": SERVICE,
    "teaching": TEACHING,
    "mentees": MENTEES,
    "honors": HONORS,
    "education": EDUCATION,
    "appointments": APPOINTMENTS,
    "meta": META,
}


def get(name: str) -> dict:
    return SCHEMAS[name]


def all_sections() -> list[str]:
    return list(SCHEMAS.keys())


# V20 (2026-05-18): fail-fast at import. Every `type:` referenced in
# any schema must have a registered FieldHandler. Catches typos before
# any route fires (used to silently fall through to `text` semantics).
from cv_editor.field_handlers import assert_schemas_covered  # noqa: E402

assert_schemas_covered(SCHEMAS)


def _widen_audiences_from_data() -> None:
    """Widen AUDIENCES in place with every audience the data actually uses
    (build-variant inputs + entry `audiences:`/`hide-from:`), so an audience
    the user already has always validates and the edit-form checkboxes offer
    it. Runs once at import against the configured data dir; falls back
    silently to the base set on any error (missing/malformed data). Mutates the
    list in place so the field dicts that hold `"choices": AUDIENCES` update
    too. EDITOR-ONLY — the renderer's visible() ignores this list."""
    try:
        from pathlib import Path

        from cv_editor import paths, yaml_io

        base = paths.data_dir()
        _, meta = yaml_io.load(base / "meta.yml")

        def _load(key):
            return yaml_io.load(base / Path(get(key)["file"]).name)[1]

        AUDIENCES[:] = list(_bv.audience_choices(meta or {}, _load))
    except Exception:
        pass


def _widen_tags_from_data() -> None:
    """Fill TAGS in place from `meta.tags` ∪ every tag the corpus already uses.

    Mirrors the audiences twin, with one deliberate difference: it LOGS on
    failure instead of passing silently. That twin's silence is defensible only
    because its fallback is a valid non-empty base set; TAGS has no base, so a
    failure here leaves the vocabulary EMPTY, and an empty vocabulary means the
    edit form renders no checkboxes for a field the corpus may already populate.
    The field_handlers empty-`choices` guard keeps that state from deleting
    anything, and this log is how the operator finds out why the checkboxes
    vanished. An import-time raise is not an option — it would brick the editor
    over a typo in one YAML key.
    """
    try:
        from pathlib import Path

        from cv_editor import paths, yaml_io

        base = paths.data_dir()
        _, meta = yaml_io.load(base / "meta.yml")

        def _load(key):
            return yaml_io.load(base / Path(get(key)["file"]).name)[1]

        TAGS[:] = list(_bv.tag_choices(meta or {}, _load))
    except Exception as exc:  # noqa: BLE001 — see the docstring; must not raise
        import sys

        print(
            f"cv_editor.schemas: could not resolve the topic-tag vocabulary "
            f"({type(exc).__name__}: {exc}). The Tags checkboxes will be empty; "
            f"existing tags are left untouched.",
            file=sys.stderr,
        )


_widen_audiences_from_data()
_widen_tags_from_data()
