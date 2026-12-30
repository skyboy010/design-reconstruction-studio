#!/usr/bin/env python3
"""Check local img/src and link/href references in HTML; never modifies files."""
import argparse
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse, unquote

class RefParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "img" and a.get("src"):
            self.refs.append(("img", a["src"]))
        elif tag in {"script", "source", "video", "audio"} and a.get("src"):
            self.refs.append((tag, a["src"]))
        elif tag == "link" and a.get("href"):
            self.refs.append(("link", a["href"]))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("html")
    args = ap.parse_args()
    html = Path(args.html).expanduser().resolve()
    if not html.is_file():
        raise SystemExit(f"HTML not found: {html}")
    parser = RefParser()
    parser.feed(html.read_text(encoding="utf-8", errors="replace"))
    missing, external, ok = [], [], []
    for kind, ref in parser.refs:
        parsed = urlparse(ref)
        if parsed.scheme or ref.startswith("//") or ref.startswith("data:"):
            external.append((kind, ref))
            continue
        path = unquote(parsed.path)
        if path.startswith(("/", "\\")) or ":" in path:
            external.append((kind, ref))
            continue
        target = (html.parent / path).resolve()
        if not target.is_relative_to(html.parent):
            external.append((kind, ref))
            continue
        (ok if target.exists() else missing).append((kind, ref, str(target)))
    print(f"HTML: {html}")
    print(f"Existing local: {len(ok)}; missing local: {len(missing)}; external/data: {len(external)}")
    for kind, ref, target in missing:
        print(f"MISSING [{kind}] {ref} -> {target}")
    return 1 if missing else 0

if __name__ == "__main__":
    raise SystemExit(main())
