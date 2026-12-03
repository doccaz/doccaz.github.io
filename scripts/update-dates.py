#!/usr/bin/env python3
"""Refresh every card's data-updated (last push) and data-social in index.html.

data-social="custom" marks repos with a hand-made social preview on GitHub; the
portal shows that image, and draws a generic card for the others.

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
    ["gh", "repo", "list", OWNER, "--limit", "1000", "--json", "name,pushedAt,usesCustomOpenGraphImage"],
    capture_output=True, text=True, check=True).stdout
repos = {r["name"]: r for r in json.loads(out)}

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
    if repo not in repos:
        problems.append(f"no repo found for card: {tag[:90]}...")
        return tag
    old = re.search(r'data-updated="([^"]*)"', tag)
    if old is None:
        problems.append(f"card for {repo} has no data-updated")
        return tag
    new = tag
    pushed = repos[repo]["pushedAt"]
    if old.group(1) != pushed:
        print(f"{repo}: {old.group(1)} -> {pushed}")
        new = new.replace(old.group(0), f'data-updated="{pushed}"')
    custom = repos[repo]["usesCustomOpenGraphImage"]
    has = ' data-social="custom"' in new
    if custom and not has:
        print(f"{repo}: custom social card")
        new = new.replace(f'data-updated="{pushed}"', f'data-updated="{pushed}" data-social="custom"')
    elif has and not custom:
        print(f"{repo}: no custom social card any more")
        new = new.replace(' data-social="custom"', "")
    return new

new_html = re.sub(r'<a class="card"[^>]*>', update, html)
if new_html != html:
    INDEX.write_text(new_html, encoding="utf-8")
for p in problems:
    print("WARNING:", p, file=sys.stderr)
sys.exit(1 if problems else 0)
