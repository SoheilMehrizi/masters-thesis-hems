# Portable project data and commands

Use Python 3 and the helper path relative to the installed skill:

```text
python scripts/project.py init --output <new-project-folder> --name <project-name> --topic <project-topic>
python <project-folder>/build.py build --output <project-folder>
python <project-folder>/build.py check --output <project-folder>
python <project-folder>/build.py zip --output <project-folder> --archive <new-archive.zip>
```

Initialization creates `project.json`, `articles/`, `sources/`, `assets/`, and a portable `build.py`. It requires an empty destination and copies only reusable design resources. On subsequent uploads read the existing manifest and reviewed records; do not reinitialize.

`project.json`: `schema_version` (1), `name`, `topic`, `language` (`en` by default), and `synthesis` (list of bilingual paragraphs with evidence links and reviewer assessments). Synthesis can also be maintained in a richer separate JSON file if the renderer is extended consistently.

Each `articles/article-001.json` has:

```json
{
  "id": "article-001",
  "title": {"en": "Exact paper title", "fa": "عنوان مقاله"},
  "citation": "Full bibliographic identity as printed",
  "doi": "",
  "category": {"en": "Topic category", "fa": "دسته موضوعی"},
  "status": "reviewed",
  "source": "sources/article-001.pdf",
  "original_filename": "uploaded-paper.pdf",
  "received_date": "YYYY-MM-DD",
  "sha256": "actual source file hash",
  "page_count": 1,
  "preview": "assets/article-001/figure-01.png",
  "sections": [
    {"id": "method", "title": {"en": "Method", "fa": "روش"},
     "paragraphs": [{"en": "Source-based explanation", "fa": "توضیح مبتنی بر منبع", "pages": [1]}]}
  ],
  "figures": [
    {"title": {"en": "Figure 1", "fa": "شکل ۱"},
     "image": "assets/article-001/figure-01.png",
     "caption": {"en": "Caption translation or summary, labeled accordingly", "fa": "خلاصه شرح شکل"},
     "original_caption": "Verbatim original caption",
     "explanation": {"en": "Reading guide and evidence limits", "fa": "راهنمای خواندن و محدودیت‌ها"},
     "pages": [1]}
  ],
  "references": ["Exact bibliography entry"],
  "coverage": {"en": "Scope, omissions and evidence limitations", "fa": "دامنه و محدودیت‌ها"}
}
```

The example shows structure, not a sufficient analysis. Sections must cover the analysis standard. `preview` is optional, figures/references can be empty only with an explanation. Use source-page images for table evidence as figure records with an appropriate bilingual title, plus discussion/transcription in relevant sections. Render all PDF pages as `assets/<article-id>/page-001.png`, etc.; the builder cites those if available, otherwise the PDF page fragment.

Additional canonical fields should hold structured table values, visual comparisons, source coverage, version/duplicate history and evidence provenance as needed. Update the project's builder to render these; unknown fields alone do not add visible features. Store source hashes and preserve stable article IDs across additions. No absolute host paths should be needed to read the exported dashboard.

The baseline builder escapes prose as text; paragraphs do not accept executable HTML. Extend rendering deliberately for equations/structured tables/diagrams. The checker verifies local links/assets, duplicate IDs, source hashes and citation bounds; it does not certify scientific quality, actual PDF page count, translations or visual appearance. Verify these separately against the source.
