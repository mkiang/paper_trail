// In-press sort probe for the `modern` template (1.4.1). Compiled by
// tests/test_in_press_sort.py; a wrong order fails the #assert.eq, so the
// compile fails. No PDF text is read (CI's test job has no pdftotext).
#import "../src/modern/render.typ": pub-sort-key

#let entries = (
  (title: "Probedatedold", year: 2025, month: 6),
  (title: "Probepressedold", year: 2025, pages: "In press"),
  (title: "Probenomonthnew", year: 2026),
  (title: "Probedatednew", year: 2026, month: 12, day: 1),
  (title: "Probepressednew", year: 2026, pages: "In press"),
)

#assert.eq(
  entries.sorted(key: pub-sort-key).map(e => e.title),
  ("Probepressednew", "Probedatednew", "Probenomonthnew", "Probepressedold", "Probedatedold"),
)
