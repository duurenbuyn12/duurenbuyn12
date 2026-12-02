"""Draw one Saturn ring per owned public repository and one moon per indexed commit."""
from math import ceil, cos, pi, sin
from pathlib import Path
from urllib.request import Request, urlopen
from html import escape
import json
import random
import sys

OWNER = "duurenbuyn12"

def fetch(url):
    request = Request("https://api.github.com/" + url, headers={
        "Accept": "application/vnd.github+json", "User-Agent": "saturn-profile"})
    with urlopen(request, timeout=30) as response:
        return json.load(response)

def counts():
    repos = []
    page = 1
    while True:
        batch = fetch(f"users/{OWNER}/repos?type=owner&sort=created&direction=asc&per_page=100&page={page}")
        repos.extend(item["name"] for item in batch)
        if len(batch) < 100:
            break
        page += 1
    result = fetch(f"search/commits?q=author:{OWNER}+user:{OWNER}+is:public&per_page=1")
    if result["incomplete_results"]:
        raise ValueError("Incomplete commit count")
    return repos, result["total_count"]

def render(repos, commits):
    rng = random.Random(106)
    out = [f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 330" role="img" aria-labelledby="t d">
<title id="t">Saturn · {len(repos)} rings · {commits} moons</title>
<desc id="d">{len(repos)} golden rings for public repositories and {commits} blue moons for indexed commits authored by {OWNER} in those repositories.</desc>
<defs>
<radialGradient id="sky"><stop stop-color="#1e2538"/><stop offset="1" stop-color="#0a101a"/></radialGradient>
<radialGradient id="body" cx=".26" cy=".18" r=".92"><stop stop-color="#ffeac0"/><stop offset=".38" stop-color="#ecc599"/><stop offset=".7" stop-color="#bd8f76"/><stop offset=".94" stop-color="#5f5061"/><stop offset="1" stop-color="#3e3948"/></radialGradient>
<linearGradient id="ice"><stop stop-color="#72687b"/><stop offset=".23" stop-color="#f6d6ac"/><stop offset=".52" stop-color="#fff0cb"/><stop offset=".83" stop-color="#bea39d"/><stop offset="1" stop-color="#6f6578"/></linearGradient>
<clipPath id="sphere"><circle r="46"/></clipPath>
<clipPath id="card"><rect width="960" height="330" rx="17"/></clipPath></defs>
<g clip-path="url(#card)"><rect width="960" height="330" fill="url(#sky)"/>''']
    for _ in range(95):
        out.append(f'<circle cx="{rng.randrange(960)}" cy="{rng.randrange(330)}" r=".6" fill="#bad3ff" opacity="{rng.uniform(.18,.52):.2f}"/>')
    out.append(f'''<g font-family="system-ui,sans-serif"><text x="30" y="39" font-size="22" fill="#f5e8d8">Saturn</text><text x="929" y="39" text-anchor="end" font-size="17" fill="#d4dceb">{len(repos)} rings · {commits} moons</text></g>''')
    # Nested ellipses let the moon field grow while keeping the planet clear.
    levels = max(4,ceil(commits/90))
    keyframes=''.join(f'{i*100/48:.3f}%{{transform:translate({cos(i*2*pi/48):.6f}px,{sin(i*2*pi/48):.6f}px)}}' for i in range(49))
    out.append('<style>@keyframes around{'+keyframes+'}.moon{animation:around var(--period) linear infinite;animation-delay:var(--delay)}@media(prefers-reduced-motion:reduce){.moon{animation:none}}</style><g transform="translate(480 166) rotate(-7)">')
    for j in range(levels):
        a=125+204*j/(levels-1); b=59+46*j/(levels-1)
        out.append(f'<ellipse rx="{a:.2f}" ry="{b:.2f}" fill="none" stroke="#96a5c8" stroke-width=".7" opacity=".19"/>')
    for i in range(commits):
        j=i%levels
        a=125+204*j/(levels-1); b=59+46*j/(levels-1)
        phase=(i*.61803398875+.03)%1
        t=2*pi*phase; period=44+11*j
        color,rad=("#90caff",2.35)
        out.append(f'<g transform="scale({a:.2f} {b:.2f})"><g class="moon" style="--period:{period}s;--delay:{-period*phase:.4f}s" transform="translate({cos(t):.6f} {sin(t):.6f})"><g transform="scale({1/a:.8f} {1/b:.8f})"><circle r="{rad*1.7:.2f}" fill="{color}" opacity=".12"/><circle r="{rad}" fill="{color}"/></g></g></g>')
    out.append('<g transform="rotate(-8)">')
    spacing = min(6, 63/max(1,len(repos)))
    rings = [(name, 55+(i+1)*spacing) for i,name in enumerate(repos)]
    w = min(2.6, spacing*.48)
    for name,a in rings:
        b=a*.23
        out.append(f'<ellipse rx="{a}" ry="{b}" fill="none" stroke="url(#ice)" stroke-width="{w}" opacity=".88"><title>{escape(name)}</title></ellipse>')
    out.append('<circle r="46" fill="url(#body)"/><g clip-path="url(#sphere)" fill="none">')
    for j in range(15):
        y=-44+j*6
        out.append(f'<path d="M-51 {y}q47 15 102 -1" stroke="{("#fff0c9","#996f69","#d3ac94")[j%3]}" stroke-width="{2+j%3}" opacity=".27"/>')
    out.append('</g>')
    for name,a in rings:
        b=a*.23
        out.append(f'<path d="M{-a} 0a{a} {b} 0 0 0 {2*a} 0" fill="none" stroke="url(#ice)" stroke-width="{w}" opacity=".92"><title>{escape(name)}</title></path>')
    out.append(f'''</g></g><g font-family="system-ui,sans-serif" font-size="14" fill="#cfdae9"><circle cx="32" cy="302" r="4" fill="#ffd08d"/><text x="44" y="307">{len(repos)} repo rings</text><circle cx="198" cy="302" r="3" fill="#90caff"/><text x="210" y="307">{commits} commit moons</text></g></g><rect x=".5" y=".5" width="959" height="329" rx="17" fill="none" stroke="#303b50"/></svg>''')
    return '\n'.join(out)+'\n'

if __name__ == "__main__":
    repos, commits = counts()
    Path(sys.argv[1]).write_text(render(repos,commits),encoding="utf-8")
    print(repos, commits)
