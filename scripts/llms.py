# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Trent Nelson
"""Build llms.txt from Quarto's public listings and rendered page metadata."""

import argparse
import json
import os
import re
from html.parser import HTMLParser
from pathlib import Path

SITE = "https://trent.me"
SECTIONS = {"posts": "Posts", "articles": "Articles", "decks": "Slide decks"}
INTRO = """# Trent Nelson — trent.me

> Trent Nelson writes about systems performance, perfect hashing, GPU computing, SIMD and free-threaded Python. His posts include benchmarks, implementation details and crash investigations.

## Site and projects

- [About Trent Nelson](https://trent.me/)
- [Projects and repositories](https://trent.me/projects/)
- [Tools and references](https://trent.me/tools/)
- [Snakebite archive](https://trent.me/snakebite/)
- [PerfectHash user guide and configuration advisor](https://perfecthash.trent.me/llms.txt)
"""


class Page(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.fields = {}
        self.feed(page.read_text(encoding="utf-8").partition("</head>")[0])

    def handle_starttag(self, tag, attrs):
        if tag == "meta":
            meta = dict(attrs)
            key = meta.get("property") or meta.get("name")
            self.fields[key] = " ".join(meta.get("content", "").split())

    @property
    def public(self):
        # Quarto writes an empty HTML shell for hidden drafts and marks visible ones.
        return bool(self.fields.get("og:title")) and self.fields.get("quarto:status") != "draft"


def check_listing(output, section, paths):
    # A single-page render can leave the section listing unchanged.
    sources = {f"/{p.with_suffix('.html')}" for p in Path(section).glob("*/index.qmd")}
    listed = set(paths)
    if len(listed) != len(paths):
        raise SystemExit(f"Duplicate entries in the {section} listing.")
    for path in sources - listed:
        page = output / path.lstrip("/")
        if not page.exists():
            raise SystemExit(f"Render {page.relative_to(output).with_suffix('.qmd')} first.")
        if Page(page).public:
            raise SystemExit(f"{path} missing from listing. Render {section}/index.qmd.")
    for path in listed - sources:
        raise SystemExit(f"{path} has no source. Render {section}/index.qmd.")


def render(output, check):
    listings = json.loads((output / "listings.json").read_text(encoding="utf-8"))
    sections = {entry["listing"]: entry["items"] for entry in listings}
    lines = [INTRO]
    for section, heading in SECTIONS.items():
        paths = sections[f"/{section}/index.html"]
        if check:
            check_listing(output, section, paths)
        lines.extend([f"## {heading}", ""])
        for path in paths:
            page = Page(output / path.lstrip("/"))
            if not page.public:
                if check:
                    raise SystemExit(f"Check the listing and Open Graph title for {path}.")
                continue
            title = page.fields["og:title"].removesuffix(" – trent.me")
            title = re.sub(r"([\\\[\]])", r"\\\1", title)
            url = SITE + path.removesuffix("index.html")
            description = page.fields.get("og:description")
            note = f": {description}" if description else ""
            lines.append(f"- [{title}]({url}){note}")
        lines.append("")

    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if the index is stale")
    args = parser.parse_args()
    output = Path(os.environ.get("QUARTO_PROJECT_OUTPUT_DIR", "docs"))
    target = output / "llms.txt"
    text = render(output, args.check)
    if args.check:
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            raise SystemExit(f"{target} is stale. Run python3 scripts/llms.py.")
    else:
        target.write_text(text, encoding="utf-8")
