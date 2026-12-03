#!/usr/bin/env python3
"""Refresh every card's data-updated in index.html with its repo's last push.

Needs the GitHub CLI (`gh`) authenticated (locally, or GH_TOKEN in CI).
Card -> repo: github.com/<owner>/<repo> and <owner>.github.io/<repo> URLs are
mapped automatically; any other URL needs data-repo="<repo>" on the card.
Prints the cards whose date changed; rewrites the file only if something did.
"""
import json, re, subprocess, sys
from pathlib import Path

OWNER = "doccaz"
INDEX = Path(__file__).resolve().parent.parent / "index.html"

out = subprocess.run(
    ["gh", "repo", "list", OWNER, "--limit", "1000", "--json", "name,pushedAt"],
    capture_output=True, text=True, check=True).stdout
pushed = {r["name"]: r["pushedAt"] for r in json.loads(out)}

html = INDEX.read_text(encoding="utf-8")
problems = []

def repo_of(tag):
    m = re.search(r'data-repo="([^"]+)"', tag)
    if m:
        return m.group(1)
    m = re.search(r'href="https://(?:github\.com/%s|%s\.github\.io)/([^/"]+)' % (OWNER, OWNER), tag)
    return m.group(1) if m else None

def update(m):
    tag = m.group(0)
    repo = repo_of(tag)
    if repo not in pushed:
        problems.append(f"no repo found for card: {tag[:90]}...")
        return tag
    new = pushed[repo]
    old = re.search(r'data-updated="([^"]*)"', tag)
    if old is None:
        problems.append(f"card for {repo} has no data-updated")
        return tag
    if old.group(1) != new:
        print(f"{repo}: {old.group(1)} -> {new}")
        return tag.replace(old.group(0), f'data-updated="{new}"')
    return tag

new_html = re.sub(r'<a class="card"[^>]*>', update, html)
if new_html != html:
    INDEX.write_text(new_html, encoding="utf-8")
for p in problems:
    print("WARNING:", p, file=sys.stderr)
sys.exit(1 if problems else 0)
