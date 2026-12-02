"""Render a comet from the public contribution streak and a project-tracking satellite."""
from hashlib import sha256
import json
import math
import random
import sys
from datetime import timedelta
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen
from render_constellation import Calendar

OWNER = "duurenbuyn12"
PROJECTS = ["CafeWeb", "Muushig", "DeerShop-interface-java"]

def fetch(url):
    request = Request(url, headers={"User-Agent": "profile-orbits", "Accept-Language": "en"})
    with urlopen(request, timeout=30) as response:
        return response.read().decode()

def live():
    calendar = Calendar()
    calendar.feed(fetch(f"https://github.com/users/{OWNER}/contributions"))
    days = {day: calendar.counts[key] for key, day in calendar.dates.items()}
    if len(days) < 365:
        raise ValueError("Incomplete public calendar")
    end = max(days)
    if not days[end]:  # An unfinished day does not break yesterday's run.
        end -= timedelta(days=1)
    streak = 0
    while days.get(end):
        streak += 1
        end -= timedelta(days=1)
    query = f"author%3A{OWNER}+user%3A{OWNER}"
    results = json.loads(fetch(f"https://api.github.com/search/commits?q={query}&sort=committer-date&order=desc&per_page=1"))
    if results.get("incomplete_results"):
        raise ValueError("Incomplete commit search")
    items = results["items"]
    return streak, items[0] if items else None

def orbit(t):
    a = 2*math.pi*(t-.12)
    return 41*math.cos(a), 17*math.sin(a)

def render(n, active, phase=0, animated=True, tooltip="Latest commit", url=""):
    projects = PROJECTS.copy()
    if active and active not in projects:
        projects[-1] = active
    rng = random.Random(872)
    keyframes = ''.join(f'{i/48*100:.4f}%{{transform:translate({orbit(i/48)[0]:.2f}px,{orbit(i/48)[1]:.2f}px)}}' for i in range(49))
    out = [f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 256" role="img" aria-labelledby="t">
<title id="t">{n}-day contribution streak. Latest active project: {escape(active or "none")}.</title>
<defs>
<linearGradient id="bg" x2="1" y2=".35"><stop stop-color="#0a1129"/><stop offset=".55" stop-color="#101930"/><stop offset="1" stop-color="#111225"/></linearGradient>
<linearGradient id="trail"><stop stop-color="#6954dd" stop-opacity="0"/><stop offset=".48" stop-color="#9b99ff" stop-opacity=".65"/><stop offset="1" stop-color="#b9f5ff"/></linearGradient>
<radialGradient id="coma"><stop stop-color="#ffffff"/><stop offset=".17" stop-color="#b5ffff"/><stop offset=".4" stop-color="#72c7ff" stop-opacity=".7"/><stop offset="1" stop-color="#84aaff" stop-opacity="0"/></radialGradient>
<filter id="blur"><feGaussianBlur stdDeviation="3"/></filter>
''']
    palettes=[("#ffe7aa","#dc9867","#704959","#29233b"),("#d8ddff","#9294ed","#67459d","#291e48"),("#bbf7df","#64bda8","#386c79","#1d2e46")]
    for i,(light,mid,dark,edge) in enumerate(palettes):
        out.append(f'<radialGradient id="p{i}" cx=".29" cy=".21" r=".85"><stop stop-color="{light}"/><stop offset=".4" stop-color="{mid}"/><stop offset=".8" stop-color="{dark}"/><stop offset="1" stop-color="{edge}"/></radialGradient>')
    out.append('</defs>')
    if animated:
        out.append('<style>@keyframes orbit{'+keyframes+'}.craft{animation:orbit 6s linear infinite}@media(prefers-reduced-motion:reduce){.craft{animation:none}}</style>')
    out.append('<rect x=".5" y=".5" width="959" height="255" rx="18" fill="url(#bg)" stroke="#34415a"/>')
    for _ in range(115):
        x,y=rng.randrange(10,950),rng.randrange(9,248)
        out.append(f'<circle cx="{x}" cy="{y}" r="{rng.uniform(.4,1.1):.2f}" fill="#c2d5ff" opacity="{rng.uniform(.21,.62):.2f}"/>')
    out.append('<g font-family="DejaVu Sans,Arial,sans-serif" fill="#eaf1ff"><text x="28" y="36" font-size="16">Streak comet</text><text x="432" y="36" font-size="16">Project orbits</text></g><path d="M400 25v205" stroke="#35415f"/>')
    hx, hy = 298, 95
    if n:
        # A fixed flight path keeps length independent of the daily streak.
        intensity = 1 - math.exp(-(n - 1) / 10)
        width = 6 + 30 * intensity
        halo = 16 + 37 * intensity
        for k in range(-8, 9):
            offset = k / 8 * width
            path = f'M84 {164+offset:.2f} Q170 {161+offset*.85:.2f} 242 {119+offset*.35:.2f} Q281 {99+offset*.16:.2f} {hx} {hy}'
            out.append(f'<path d="{path}" fill="none" stroke="url(#trail)" stroke-width="{1+2.5*intensity:.2f}" opacity="{.36+.46*intensity:.2f}"/>')
        out.append(f'<circle cx="{hx}" cy="{hy}" r="{halo:.2f}" fill="url(#coma)" opacity="{.56+.44*intensity:.2f}"/>')
        out.append(f'<circle cx="{hx}" cy="{hy}" r="{2.8+4.4*intensity:.2f}" fill="#f3ffff"/>')
    else:
        out.append(f'<circle cx="{hx}" cy="{hy}" r="3" fill="#72819b"/>')
    out.append(f'<text x="28" y="211" font-family="DejaVu Sans,Arial" font-size="32" font-weight="bold" fill="#f0f4ff">{n}-day streak</text>')
    for i,name in enumerate(projects):
        x=497+i*171;y=119;rad=[21,25,20][i]
        out.append(f'<g transform="translate({x} {y})"><circle r="{rad}" fill="url(#p{i})"/>')
        if i==0:
            out.append('<ellipse rx="32" ry="6" transform="rotate(-22)" fill="none" stroke="#e6b992" stroke-width="2.8"/>')
        if active==name:
            px,py=orbit(phase)
            out.append(f'<ellipse rx="41" ry="17" stroke="#a6b4e1" opacity=".58" stroke-width="1" fill="none"/><g class="craft" transform="translate({px:.2f} {py:.2f})"><a href="{escape(url)}"><title>{escape(tooltip)}</title><circle r="16" fill="transparent"/><g transform="rotate(-24)"><path d="M-10 0H10" stroke="#f4e8bd" stroke-width="2"/><path d="M-13 -4h8v8h-8zM5 -4h8v8H5z" fill="#639df4" stroke="#c4d8ff"/><rect x="-3" y="-4" width="6" height="8" rx="1" fill="#ffe49f"/><path d="M0 -4v-4" stroke="#fcf7dc"/></g></a></g>')
        label="DeerShop" if name=="DeerShop-interface-java" else name
        out.append(f'<text text-anchor="middle" y="77" font-family="DejaVu Sans,Arial" font-size="{14 if len(label)<16 else 11}" fill="#e5edff">{escape(label)}</text>')
        if name==active:
            out.append('<text text-anchor="middle" y="98" font-family="DejaVu Sans,Arial" font-size="10" fill="#a4b8e4" letter-spacing="1.5">LATEST COMMIT</text>')
        out.append('</g>')
    return ''.join(out)+'</svg>\n'

if __name__=="__main__":
    streak,item=live()
    project = item["repository"]["name"] if item else None
    url = item["html_url"] if item else ""
    tooltip = f'{project} · {item["sha"][:7]} · {item["commit"]["message"].splitlines()[0]}' if item else "No public commits"
    svg = render(streak,project,tooltip=tooltip,url=url)
    Path(sys.argv[1]).write_text(svg,encoding="utf-8")
    if len(sys.argv) > 2:
        readme = Path(sys.argv[2])
        start, end = "<!-- project-orbits:start -->", "<!-- project-orbits:end -->"
        before, block = readme.read_text(encoding="utf-8").split(start)
        _, after = block.split(end)
        version = sha256(svg.encode()).hexdigest()[:12]
        image = f'<img src="https://raw.githubusercontent.com/{OWNER}/{OWNER}/main/assets/project-orbits.svg?v={version}" width="100%" alt="Streak comet and latest project satellite" title="{escape(tooltip)}">'
        link = f'<a href="{escape(url)}" title="{escape(tooltip)}">{image}</a>' if item else image
        readme.write_text(f"{before}{start}\n{link}\n{end}{after}",encoding="utf-8")
    print(streak,project)
