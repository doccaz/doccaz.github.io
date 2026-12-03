#!/usr/bin/env python3
"""Render a 1280x640 social card (cards/<repo>.png) for every card in index.html.

Uses headless Chrome to screenshot an HTML template in the portal's style.
Usage: scripts/make-cards.py [--skip repo1,repo2] [--only repo1,repo2]
Skip repos that already have a hand-made social card on GitHub, so the portal
falls back to theirs. Upload the PNGs in repo Settings -> Social preview.
"""
import argparse, html, re, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "cards"
OWNER = "doccaz"
CHROME = next((c for c in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")
               if shutil.which(c)), None)

TAGS = {  # same chips as the portal; 'web' is not shown
    "suse": ("SUSE", "#22d3a5"), "kubernetes": ("K8S", "#60a5fa"), "virtualization": ("VIRT", "#f59e0b"),
    "security": ("SECURITY", "#fb7185"), "ai-mcp": ("AI/MCP", "#a78bfa"), "monitoring": ("MONITORING", "#a78bfa"),
    "linux": ("LINUX", "#60a5fa"), "fun": ("FUN", "#f59e0b"), "embedded": ("EMBEDDED", "#f59e0b"),
    "aws": ("AWS", "#f59e0b"),
}

TEMPLATE = """<!DOCTYPE html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Azeret+Mono:wght@400;500;700&family=DM+Sans:wght@300;400&display=swap" rel="stylesheet">
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:1280px;height:640px;overflow:hidden}}
body{{background:#070c14;color:#dce8f5;font-family:'DM Sans',sans-serif;position:relative;
  background-image:radial-gradient(rgba(34,211,165,.07) 1.5px,transparent 1.5px);background-size:34px 34px}}
.glow{{position:absolute;width:760px;height:760px;border-radius:50%;filter:blur(120px);background:rgba(34,211,165,.10);top:-380px;left:-300px}}
.glow2{{position:absolute;width:520px;height:520px;border-radius:50%;filter:blur(110px);background:rgba(96,165,250,.07);bottom:-260px;right:-160px}}
.bar{{position:absolute;left:0;top:0;bottom:0;width:10px;background:{accent}}}
.wrap{{position:absolute;inset:0;padding:64px 88px 56px 96px;display:flex;flex-direction:column}}
.top{{display:flex;align-items:center;justify-content:space-between}}
.eyebrow{{font-family:'Azeret Mono',monospace;font-size:22px;letter-spacing:.22em;text-transform:uppercase;color:#22d3a5}}
.eyebrow:before{{content:'// ';opacity:.4}}
.pill{{font-family:'Azeret Mono',monospace;font-size:20px;letter-spacing:.12em;text-transform:uppercase;padding:6px 16px;border-radius:24px;
  color:{pillc};border:2px solid {pillb};background:{pillbg}}}
.main{{flex:1;display:flex;flex-direction:column;justify-content:center;gap:26px}}
.row{{display:flex;align-items:center;gap:30px}}
.icon{{font-size:{iconsz}px;line-height:1}}
.name{{font-family:'Azeret Mono',monospace;font-weight:700;font-size:{namesz}px;line-height:1.1;letter-spacing:-.01em;overflow-wrap:anywhere}}
.desc{{font-size:34px;line-height:1.45;color:#8aa3bd;font-weight:300;max-width:1060px}}
.foot{{display:flex;align-items:center;justify-content:space-between;padding-top:22px;border-top:2px solid #19273d}}
.chips{{display:flex;gap:10px}}
.chip{{font-family:'Azeret Mono',monospace;font-size:18px;letter-spacing:.08em;padding:5px 14px;border-radius:5px}}
.right{{font-family:'Azeret Mono',monospace;font-size:21px;color:#5e7a96;text-align:right}}
.right b{{display:block;color:#dce8f5;font-weight:500;font-size:23px;margin-bottom:4px}}
</style></head><body>
<div class="glow"></div><div class="glow2"></div><div class="bar"></div>
<div class="wrap">
  <div class="top"><div class="eyebrow">doccaz / projects</div><div class="pill">{kind}</div></div>
  <div class="main">
    <div class="row"><div class="icon">{icon}</div><div class="name">{name}</div></div>
    <div class="desc">{desc}</div>
  </div>
  <div class="foot"><div class="chips">{chips}</div>
    <div class="right"><b>{path}</b>{stack}</div></div>
</div></body></html>"""

def text(fragment):
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()

def short(desc, limit=150):
    sents = re.split(r"(?<=[.!?])\s+", desc)
    out = sents[0]
    for s in sents[1:]:
        if len(out) + 1 + len(s) > limit: break
        out += " " + s
    if len(out) > limit:
        out = out[:limit].rsplit(" ", 1)[0].rstrip(",;:—– -") + "…"
    return out

def parse(index_html):
    cards = []
    for m in re.finditer(r'<a class="card"([^>]*)>(.*?)</a>', index_html, re.S):
        attrs, body = m.groups()
        g = lambda pat: (re.search(pat, body, re.S) or [None, ""])[1]
        href = re.search(r'href="([^"]+)"', attrs).group(1)
        repo = (re.search(r'data-repo="([^"]+)"', attrs) or
                re.search(r'href="https://(?:github\.com/%s|%s\.github\.io)/([^/"]+)' % (OWNER, OWNER), attrs))[1]
        cards.append(dict(
            repo=repo, web="type-web" in body,
            tags=re.search(r'data-tags="([^"]*)"', attrs).group(1).split(","),
            icon=text(g(r'class="card-icon">(.*?)</div>')), name=text(g(r'class="card-name">(.*?)</div>')),
            desc=text(g(r'class="card-desc">(.*?)</div>')), stack=text(g(r'class="card-stack">(.*?)</span>'))))
    return cards

def page(c):
    n = len(c["name"])
    namesz = 80 if n <= 16 else 64 if n <= 24 else 50 if n <= 32 else 42
    accent, pillc, pillb, pillbg = (("#22d3a5",) * 2 + ("rgba(34,211,165,.35)", "rgba(34,211,165,.12)")) if c["web"] \
        else ("#60a5fa", "#60a5fa", "rgba(96,165,250,.35)", "rgba(96,165,250,.10)")
    chips = "".join(
        '<span class="chip" style="color:%s;border:2px solid %s33;background:%s14">%s</span>' % (col, col, col, lab)
        for t in c["tags"] if t in TAGS for lab, col in [TAGS[t]])
    path = ("doccaz.github.io/" if c["web"] else "github.com/doccaz/") + c["repo"]
    return TEMPLATE.format(accent=accent, pillc=pillc, pillb=pillb, pillbg=pillbg, kind="live tool" if c["web"] else "repo",
        icon=html.escape(c["icon"]), iconsz=namesz + 8, namesz=namesz, name=html.escape(c["name"]),
        desc=html.escape(short(c["desc"])), chips=chips, path=html.escape(path), stack=html.escape(c["stack"]))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip", default=""); ap.add_argument("--only", default="")
    a = ap.parse_args()
    skip, only = set(filter(None, a.skip.split(","))), set(filter(None, a.only.split(",")))
    if not CHROME: sys.exit("Chrome/Chromium not found")
    OUT.mkdir(exist_ok=True)
    cards = parse((ROOT / "index.html").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        for c in cards:
            if c["repo"] in skip or (only and c["repo"] not in only): continue
            src = Path(tmp) / (c["repo"] + ".html"); src.write_text(page(c), encoding="utf-8")
            dst = OUT / (c["repo"] + ".png")
            subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                            "--virtual-time-budget=8000", "--window-size=1280,640",
                            f"--screenshot={dst}", src.as_uri()], capture_output=True, check=True)
            print("wrote", dst.relative_to(ROOT))

main()
