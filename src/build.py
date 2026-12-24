#!/usr/bin/env python3
"""Render the Markdown pages in src/content/ through src/layout.html.

Usage (from the site repo root, i.e. the folder that contains index.html):

    python3 src/build.py            # build all pages
    python3 src/build.py --serve    # build, then preview at http://localhost:4000/

Dependencies: pip3 install markdown  (see src/requirements.txt)

Each page is a Markdown file with a small front-matter header:

    ---
    output: Publications/index.html # required: where the generated HTML goes
    page_title: Relevant Materials  # optional: <h1> in the page header
    page_lead: ...                  # optional: intro line under the page title
    title: ...                      # optional: <title> (default: page title | name)
    article_class: home             # optional: class on <article> (default: page)
    ---

Everything else in the file is ordinary Markdown; raw HTML is passed through,
which is how the portrait, hero and link buttons are written.

Two conventions are handled by the build:

* A list item written as `- [MM/YYYY]: text` becomes a dated entry: the date
  is shown as e.g. "Dec 2026" in the left column of a `<ul class="dated">`.
* Every `## Heading` gets `class="section"` so it picks up the heading rule.

The header navigation is generated from NAV below; the entry whose output
path matches the page gets `aria-current="page"`.
"""

import argparse
import datetime
import html as htmllib
import re
import sys
from pathlib import Path

try:
    import markdown
except ImportError:
    sys.exit("Missing dependency: pip3 install markdown  (see src/requirements.txt)")

SRC = Path(__file__).resolve().parent
SITE = SRC.parent
CONTENT = SRC / "content"

FRONT_MATTER = re.compile(r"\A---[ \t]*\n(.*?)\n---[ \t]*\n?", re.S)

# Header navigation: (href, label, path of the page that owns it)
NAV = [
    ("/", "Home", "index.html"),
    ("/Media/", "Media", "Media/index.html"),
    ("/Publications/", "Publications", "Publications/index.html"),
]

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

MONTHS_FULL = ["January", "February", "March", "April", "May", "June",
               "July", "August", "September", "October", "November", "December"]

DATED_ITEM = re.compile(r"^([ \t]*[-*][ \t]+)\[(\d{1,2})/(\d{4})\]\s*:\s*", re.M)


def parse_front_matter(text):
    """Split a leading `---` block into a dict; return (meta, body)."""
    match = FRONT_MATTER.match(text)
    if not match:
        return {}, text
    meta = {}
    for line in match.group(1).splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip().strip("'\"")
    return meta, text[match.end():]


def slugify(value, separator="-"):
    """Heading ids in lower case with hyphens (e.g. "research-interests")."""
    value = re.sub(r"[^\w\s\-]", "", value, flags=re.UNICODE)
    return re.sub(r"\s+", separator, value.strip()).lower()


def enhance_dated_lists(text):
    """`- [12/2026]: text` -> `- <span class="when">Dec 2026</span> text`."""
    def repl(match):
        month = int(match.group(2))
        if not 1 <= month <= 12:
            return match.group(0)
        return (f'{match.group(1)}<span class="when">'
                f'{MONTHS[month - 1]} {match.group(3)}</span> ')

    return DATED_ITEM.sub(repl, text)


def finish_dated_lists(html):
    """Wrap the text after each date in a <span> and class the list .dated.

    The two columns of the grid must both be single grid items: the date
    span, and one span around everything that follows it.
    """
    html = re.sub(
        r'(<li><span class="when">[^<]*</span>)\s*(.*?)(</li>)',
        r"\1<span>\2</span>\3",
        html,
        flags=re.S,
    )
    return re.sub(r'<ul>\s*(?=<li><span class="when">)', '<ul class="dated">\n', html)


def mark_sections(html):
    """Give every generated <h2> the shared `section` class."""
    return re.sub(r"<h2(?![^>]*\bclass=)", '<h2 class="section"', html)


def render_nav(output):
    links = []
    for href, label, target in NAV:
        current = ' aria-current="page"' if output == target else ""
        links.append(f'<a href="{href}"{current}>{label}</a>')
    return "\n".join(links)


def render_page_head(meta):
    title = meta.get("page_title", "").strip()
    if not title:
        return ""
    head = f'<header class="page-head"><h1>{htmllib.escape(title)}</h1>'
    lead = meta.get("page_lead", "").strip()
    if lead:
        head += f'<p class="lead">{lead}</p>'
    return head + "</header>"


def render_title(meta):
    """<title>: explicit `title:` or "Page title | Xuanlong QIN（秦宣龙）"."""
    site_title = "Xuanlong QIN（秦宣龙）"
    explicit = meta.get("title", "").strip()
    if explicit:
        return htmllib.escape(explicit)
    page_title = meta.get("page_title", "").strip()
    if page_title:
        return f"{htmllib.escape(page_title)} | {site_title}"
    return site_title


def render(page):
    meta, body = parse_front_matter(page.read_text(encoding="utf-8"))

    output = meta.get("output")
    if not output:
        sys.exit(f"{page.relative_to(SITE)}: missing 'output' in front matter")

    body = enhance_dated_lists(body)
    converter = markdown.Markdown(
        extensions=["extra", "toc"],
        extension_configs={"toc": {"slugify": slugify}},
    )
    content = converter.convert(body)
    content = finish_dated_lists(mark_sections(content))

    today = datetime.date.today()
    layout = (SRC / "layout.html").read_text(encoding="utf-8")
    html = (
        layout.replace("{{title}}", render_title(meta))
        .replace("{{nav}}", render_nav(output))
        .replace("{{page_head}}", render_page_head(meta))
        .replace("{{article_class}}", meta.get("article_class", "page"))
        .replace("{{content}}", content)
        .replace("{{year}}", str(today.year))
        .replace("{{updated}}", f"{MONTHS_FULL[today.month - 1]} {today.year}")
    )

    target = SITE / output
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html, encoding="utf-8")
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--serve", action="store_true", help="serve the built site on http://localhost:4000/")
    parser.add_argument("--port", type=int, default=4000, help="port for --serve (default: 4000)")
    args = parser.parse_args()

    pages = sorted(CONTENT.glob("*.md"))
    if not pages:
        sys.exit(f"No Markdown pages found in {CONTENT}")

    for page in pages:
        target = render(page)
        print(f"built {target.relative_to(SITE)}")

    if args.serve:
        import functools
        import http.server

        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SITE))
        with http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
            print(f"serving {SITE} at http://localhost:{args.port}/  (Ctrl+C to stop)")
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
