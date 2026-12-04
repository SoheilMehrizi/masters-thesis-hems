"""Portable literature project scaffolding, baseline rendering and packaging."""
import argparse
import hashlib
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
from urllib.parse import unquote, urlsplit
import zipfile


def esc(value):
    return html.escape(str(value), quote=True)


def bi(value):
    return (f'<span class="en">{esc(value["en"])}</span>'
            f'<span class="fa" lang="fa" dir="rtl">{esc(value["fa"])}</span>')


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def local(root, value):
    path = (root / value).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError(f"Path leaves project: {value}")
    return path


def records(root):
    result = [read(p) for p in sorted((root / "articles").glob("*.json"))]
    ids = set()
    for article in result:
        identity = article["id"]
        if not re.fullmatch(r"article-\d+", identity) or identity in ids:
            raise ValueError(f"Invalid or duplicate ID: {identity}")
        ids.add(identity)
        source = local(root, article["source"])
        if hashlib.sha256(source.read_bytes()).hexdigest() != article["sha256"]:
            raise ValueError(f"Source hash mismatch: {identity}")
        if not isinstance(article["page_count"], int) or article["page_count"] < 1:
            raise ValueError(f"Invalid page count: {identity}")
        def verify(value):
            if isinstance(value, dict):
                if "pages" in value:
                    for page in value["pages"]:
                        if type(page) is not int or not 1 <= page <= article["page_count"]:
                            raise ValueError(f"Citation outside PDF: {identity} / {page}")
                for child in value.values():
                    verify(child)
            elif isinstance(value, list):
                for child in value:
                    verify(child)
        verify(article)
    return result


def citations(root, article, pages):
    links = []
    for page in pages:
        view = f'assets/{article["id"]}/page-{page:03}.png'
        target = view if local(root, view).is_file() else f'{article["source"]}#page={page}'
        links.append(f'<a class="cite" href="{esc(target)}">PDF · {page}</a>')
    return " ".join(links)


def document(project, title, body):
    styles = "".join(f'<link rel="stylesheet" href="assets/ui/{name}.css">'
                     for name in ("style", "design", "theme", "figures", "analysis-visuals"))
    scripts = "".join(f'<script src="assets/ui/{name}.js"></script>'
                      for name in ("dashboard", "experience", "analysis-visuals"))
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{esc(title)} · {esc(project["name"])}</title>{styles}</head>'
            f'<body data-lang="{esc(project.get("language", "en"))}"><nav><div>'
            f'<b>{esc(project["name"])}</b><a href="index.html">Library / کتابخانه</a>'
            '<a href="research-map.html">Research map / نقشه پژوهش</a>'
            '<label>Language / زبان <select id="language"><option value="en">English</option>'
            '<option value="fa">فارسی</option><option value="both">Both / هر دو</option>'
            f'</select></label></div></nav><main>{body}</main>{scripts}</body></html>')


def build(root):
    project = read(root / "project.json")
    articles = records(root)
    cards = []
    for article in articles:
        identity = article["id"]
        sections = []
        toc = []
        section_ids = set()
        for section in article["sections"]:
            key = section["id"]
            if not re.fullmatch(r"[a-z][a-z0-9-]*", key) or key in section_ids or key in {"figures", "bibliography"}:
                raise ValueError(f"Invalid or reserved section ID: {key}")
            section_ids.add(key)
            toc.append(f'<a href="#{key}">{bi(section["title"])}</a>')
            paragraphs = "".join('<p>' + bi(p) + ' ' + citations(root, article, p.get("pages", [])) + '</p>' for p in section["paragraphs"])
            sections.append(f'<section class="panel" id="{key}"><h2>{bi(section["title"])}</h2>{paragraphs}</section>')
        figures = []
        for index, figure in enumerate(article.get("figures", []), 1):
            local(root, figure["image"])
            figures.append(f'<figure id="figure-{index}"><h3>{bi(figure["title"])}</h3>'
                           f'<a class="figure-image-link" href="{esc(figure["image"])}">'
                           f'<img loading="lazy" src="{esc(figure["image"])}" alt="{esc(figure["title"]["en"])}"></a>'
                           f'<figcaption>{bi(figure["caption"])}</figcaption><p>{bi(figure["explanation"])}</p>'
                           f'<details><summary>Original caption / شرح اصلی</summary>{esc(figure.get("original_caption", ""))}</details>'
                           f'{citations(root, article, figure["pages"])}</figure>')
        if figures:
            toc.append('<a href="#figures">Figures & tables / شکل‌ها و جدول‌ها</a>')
            sections.append('<section class="panel" id="figures"><h2>Figures & tables / شکل‌ها و جدول‌ها</h2>' + ''.join(figures) + '</section>')
        refs = ''.join(f'<div class="reference">{esc(ref)}</div>' for ref in article.get("references", []))
        sections.append(f'<section class="panel" id="bibliography"><h2>Bibliography / کتاب‌نامه</h2>{refs}</section>')
        toc.append('<a href="#bibliography">Bibliography / کتاب‌نامه</a>')
        hero = (f'<header class="hero"><h1>{bi(article["title"])}</h1><p>{esc(article["citation"])}</p>'
                f'<p class="pill">{esc(article["status"])}</p><p>{bi(article["coverage"])}</p>'
                f'<a href="{esc(article["source"])}">Source PDF / فایل اصلی</a></header>')
        body = hero + '<div class="layout"><aside class="toc">' + ''.join(toc) + '</aside><article class="report">' + ''.join(sections) + '</article></div>'
        (root / f'{identity}.html').write_text(document(project, article["title"]["en"], body), encoding="utf-8")
        preview = f'<img class="cover" src="{esc(article["preview"])}" alt="{esc(article["title"]["en"])}">' if article.get("preview") else ''
        search = f'{article["title"]["en"]} {article["title"]["fa"]} {article.get("doi", "")}'
        cards.append(f'<article class="card" data-search="{esc(search.lower())}" data-category="{esc(article["category"]["en"])}">'
                     f'{preview}<span class="pill">{bi(article["category"])}</span><h3>{bi(article["title"])}</h3>'
                     f'<small>{esc(article["status"])}</small><a class="btn" href="{identity}.html">Read analysis / تحلیل مقاله</a></article>')
    categories = sorted({a["category"]["en"] for a in articles})
    options = ''.join(f'<option>{esc(category)}</option>' for category in categories)
    body = (f'<header class="hero"><h1>{esc(project["name"])}</h1><p class="sub">{esc(project["topic"])}</p>'
            f'<p>{len(articles)} articles / مقاله</p></header><div class="toolbar">'
            '<input id="search" aria-label="Search titles or DOI" placeholder="Search / جست‌وجو">'
            f'<select id="category" aria-label="Category"><option value="">All / همه</option>{options}</select></div>'
            '<div class="grid">' + ''.join(cards) + '</div>')
    (root / 'index.html').write_text(document(project, "Articles", body), encoding="utf-8")
    synthesis = ''.join('<p>' + bi(p) + '</p>' for p in project.get("synthesis", []))
    if not synthesis:
        synthesis = '<p>Project synthesis pending article review. / جمع‌بندی پروژه در انتظار بررسی مقاله است.</p>'
    links = ''.join(f'<p><a href="{a["id"]}.html">{bi(a["title"])}</a></p>' for a in articles)
    (root / 'research-map.html').write_text(document(project, "Research map", '<section class="panel">' + synthesis + links + '</section>'), encoding="utf-8")


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.ids = [], set()

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if "id" in data:
            if data["id"] in self.ids:
                raise ValueError(f'Duplicate HTML ID: {data["id"]}')
            self.ids.add(data["id"])
        for key in ("href", "src"):
            if data.get(key):
                self.links.append(data[key])


def check(root):
    articles = records(root)
    for expected in ["index.html", "research-map.html"] + [a["id"] + ".html" for a in articles]:
        if not (root / expected).is_file():
            raise ValueError(f"Missing page: {expected}")
    parsed = {}
    for path in root.glob("*.html"):
        parser = Links()
        parser.feed(path.read_text(encoding="utf-8"))
        parsed[path.resolve()] = parser
    for path, parser in parsed.items():
        for link in parser.links:
            parts = urlsplit(link)
            if parts.scheme or parts.netloc:
                continue
            target = local(root, unquote(parts.path)) if parts.path else path
            if not target.is_file():
                raise ValueError(f"Broken link in {path.name}: {link}")
            if parts.fragment and target in parsed and unquote(parts.fragment) not in parsed[target].ids:
                raise ValueError(f"Broken anchor: {link}")
    print(f"Checked {len(articles)} article records and {len(parsed)} HTML pages")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init", "build", "check", "zip"])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--name")
    parser.add_argument("--topic")
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    root = args.output.resolve()
    if args.command == "init":
        if not args.name or not args.topic:
            parser.error("init requires --name and --topic")
        if root.exists() and any(root.iterdir()):
            parser.error("init requires an empty destination")
        assets = Path(__file__).resolve().parents[1] / "assets/dashboard"
        if not assets.is_dir():
            parser.error("Initialize with the installed skill helper")
        for folder in ("articles", "sources", "assets"):
            (root / folder).mkdir(parents=True, exist_ok=True)
        shutil.copytree(assets, root / "assets/ui")
        shutil.copy2(__file__, root / "build.py")
        (root / "project.json").write_text(json.dumps({"schema_version": 1, "name": args.name, "topic": args.topic, "language": "en", "synthesis": []}, ensure_ascii=False, indent=2), encoding="utf-8")
        build(root)
        check(root)
    elif args.command == "build":
        build(root)
        check(root)
    elif args.command == "check":
        check(root)
    else:
        if not args.archive:
            parser.error("zip requires --archive")
        archive = args.archive.resolve()
        if archive.exists() or archive.is_relative_to(root):
            parser.error("Use a new archive path outside the project")
        check(root)
        files = [p for p in root.rglob("*") if p.is_file()]
        for path in files:
            if not path.resolve().is_relative_to(root):
                raise ValueError(f"External file link: {path}")
        archive.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED) as output:
            for path in files:
                output.write(path, Path(root.name) / path.relative_to(root))
        print(archive)


if __name__ == "__main__":
    main()
