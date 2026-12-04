---
name: docx
description: >-
  Use when creating, reading, inspecting, converting, or editing Microsoft Word
  (.docx) documents programmatically (reports, contracts, proposals, templates).
---

# DOCX Workflow

Create, parse, and modify `.docx` files reliably with Python and clean visual verification.

## Preflight

Check available tools in the environment:
- Python: `python -c "import docx"` (`python-docx`) or `mammoth` / `lxml` (for direct OOXML edits).
- Conversion / visual check: `pandoc --version` or `soffice --headless` (LibreOffice) + `pdftoppm` when installed.
- Install missing Python lib only after confirming (`pip install python-docx`).

## Reading / Extracting

- Use `python-docx` to extract paragraphs, headings, tables, headers/footers, and styles cleanly; or `pandoc input.docx -t markdown` for quick text review.
- For tracked changes, comments, or custom XML fields not exposed by `python-docx`, inspect `word/document.xml`, `word/comments.xml` inside the `.docx` ZIP via `zipfile` + `lxml`.

## Authoring Rules

1. **Consistent typography & styles**: Configure `Normal`, `Heading 1-3`, margins, and page size explicitly instead of ad-hoc inline formatting everywhere.
2. **Tables**: Set explicit column widths, header row repeat (`w:tblHeader`), cell padding, and clean borders; avoid `cantSplit` omission on multi-line rows.
3. **Headers/footers & page breaks**: Use `keep_with_next = True` on headings so headings never orphan at page bottoms.
4. **Preserve existing templates**: When editing an existing `.docx`, modify runs/placeholders in-place to preserve corporate styles, logos, and numbering.

## Verification

1. Re-open generated `.docx` with `python-docx` to verify non-empty content and table structure.
2. If LibreOffice (`soffice`) is available, convert to PDF (`soffice --headless --convert-to pdf`) and inspect pages visually for clipping or awkward breaks.

