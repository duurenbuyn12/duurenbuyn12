"""Draw one Saturn ring per owned public repository and one moon per indexed commit."""
from math import cos, pi, sin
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
<desc id="d">{len(repos)} golden rings, each with a gold dot for its repository, and {commits} blue moons for indexed commits authored by {OWNER} in those repositories.</desc>
<defs>
<radialGradient id="sky"><stop stop-color="#1e2538"/><stop offset="1" stop-color="#0a101a"/></radialGradient>
<radialGradient id="body" cx=".26" cy=".18" r=".92"><stop stop-color="#fff1b0"/><stop offset=".38" stop-color="#f1cf7d"/><stop offset=".7" stop-color="#bb964f"/><stop offset=".94" stop-color="#746036"/><stop offset="1" stop-color="#3e3948"/></radialGradient>
<linearGradient id="ice"><stop stop-color="#72687b"/><stop offset=".23" stop-color="#f6d6ac"/><stop offset=".52" stop-color="#fff0cb"/><stop offset=".83" stop-color="#bea39d"/><stop offset="1" stop-color="#6f6578"/></linearGradient>
<clipPath id="sphere"><circle r="46"/></clipPath>
<clipPath id="card"><rect width="960" height="330" rx="17"/></clipPath></defs>
<g clip-path="url(#card)"><rect width="960" height="330" fill="url(#sky)"/>''']
    for _ in range(95):
        out.append(f'<circle cx="{rng.randrange(960)}" cy="{rng.randrange(330)}" r=".6" fill="#bad3ff" opacity="{rng.uniform(.18,.52):.2f}"/>')
    out.append(f'''<g font-family="system-ui,sans-serif"><text x="30" y="39" font-size="22" fill="#f5e8d8">Saturn</text><text x="929" y="39" text-anchor="end" font-size="17" fill="#d4dceb">{len(repos)} rings · {commits} moons</text></g>''')
    # Each owned repository gets a single orbit outside the visible globe.
    def orbit_axes(index):
        fraction = index / max(7, len(repos)-1)
        return 131 + 216*fraction, 61 + 47*fraction
    keyframes=''.join(f'{i*100/48:.3f}%{{transform:translate({cos(i*2*pi/48):.6f}px,{sin(i*2*pi/48):.6f}px)}}' for i in range(49))
    out.append('<style>@keyframes around{'+keyframes+'}.moon{animation:around var(--period) linear infinite;animation-delay:var(--delay)}@media(prefers-reduced-motion:reduce){.moon{animation:none}}</style><g transform="translate(480 166) rotate(-7)">')
    for j,name in enumerate(repos):
        a,b = orbit_axes(j)
        out.append(f'<ellipse rx="{a:.2f}" ry="{b:.2f}" fill="none" stroke="url(#ice)" stroke-width="1" opacity=".55"><title>{escape(name)}</title></ellipse>')
    def dot(j, phase, color, rad, kind):
        a,b = orbit_axes(j)
        t=2*pi*phase; period=44+11*j
        out.append(f'<g data-kind="{kind}" transform="scale({a:.2f} {b:.2f})"><g class="moon" style="--period:{period}s;--delay:{-period*phase:.4f}s" transform="translate({cos(t):.6f} {sin(t):.6f})"><g transform="scale({1/a:.8f} {1/b:.8f})"><circle r="{rad*1.7:.2f}" fill="{color}" opacity=".12"/><circle r="{rad}" fill="{color}"/></g></g></g>')

    for i in range(commits):
        dot(i % max(1,len(repos)), (i*.61803398875+.03)%1, "#90caff", 2.35, "commit")
    # Keep the markers at full pixel size and at a real position even without CSS.
    for j, name in enumerate(repos):
        a, b = orbit_axes(j)
        start = 2*pi*((j*.61803398875+.49)%1)
        x, y = a*cos(start), b*sin(start)
        frames = []
        for step in range(49):
            angle = start + 2*pi*step/48
            dx, dy = a*cos(angle)-x, b*sin(angle)-y
            frames.append(f'{100*step/48:.3f}%{{transform:translate({dx:.2f}px,{dy:.2f}px)}}')
        out.append(f'<style>@keyframes repo{j}{{{"".join(frames)}}}@media(prefers-reduced-motion:no-preference){{.repo{j}{{animation:repo{j} {44+11*j}s linear infinite}}}}</style>')
        out.append(f'<g data-kind="repository" transform="translate({x:.2f} {y:.2f})"><g class="repo{j}"><title>{escape(name)}</title><circle r="13" fill="#ffcb26" opacity=".18"/><circle r="8.6" fill="#161829"/><circle r="7" fill="#ffcf24" stroke="#fff5a0" stroke-width="1.5"/><circle cx="-1.8" cy="-2" r="2" fill="#fff8bf"/></g></g>')
    out.append('<g transform="rotate(-8)">')
    out.append('<circle r="46" fill="url(#body)"/><g clip-path="url(#sphere)" fill="none">')
    for j in range(15):
        y=-44+j*6
        out.append(f'<path d="M-51 {y}q47 15 102 -1" stroke="{("#fff0c9","#996f69","#d3ac94")[j%3]}" stroke-width="{2+j%3}" opacity=".27"/>')
    out.append('</g>')
    out.append(f'''</g></g><g font-family="system-ui,sans-serif" font-size="14" fill="#cfdae9"><circle cx="32" cy="302" r="6" fill="#ffcf24"/><text x="44" y="307">{len(repos)} repositories</text><circle cx="198" cy="302" r="3" fill="#90caff"/><text x="210" y="307">{commits} commit moons</text></g></g><rect x=".5" y=".5" width="959" height="329" rx="17" fill="none" stroke="#303b50"/></svg>''')
    return '\n'.join(out)+'\n'

if __name__ == "__main__":
    repos, commits = counts()
    Path(sys.argv[1]).write_text(render(repos,commits),encoding="utf-8")
    print(repos, commits)
