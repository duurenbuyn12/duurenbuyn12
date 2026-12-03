"""Render a comet from the public contribution streak and a project-tracking satellite."""
from base64 import b64encode
from hashlib import sha256
import struct
import zlib
import json
import math
import os
import random
import sys
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from html import escape
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


OWNER = "duurenbuyn12"
PROJECTS = ["CafeWeb", "Muushig", "DeerShop-interface-java"]

def fetch(url):
    request = Request(url, headers={"User-Agent": "profile-orbits", "Accept-Language": "en"})
    if os.environ.get("GITHUB_TOKEN") and url.startswith("https://api.github.com/"):
        request.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    with urlopen(request, timeout=30) as response:
        return response.read().decode()

LOCAL_ZONE = ZoneInfo("Asia/Ulaanbaatar")

def daily_activity(now):
    """Yield one GitHub contribution flag per local day, newest first."""
    token = os.environ["GITHUB_TOKEN"]
    day = now.astimezone(LOCAL_ZONE).date()
    while True:
        fields = []
        for index in range(7):
            start = datetime.combine(day, time.min, LOCAL_ZONE)
            end = min(start + timedelta(days=1, seconds=-1), now)
            first, last = (dt.astimezone(timezone.utc).isoformat(timespec="seconds") for dt in (start, end))
            fields.append(f'd{index}: contributionsCollection(from:"{first}", to:"{last}") {{ hasAnyContributions }}')
            day -= timedelta(days=1)
        query = 'query { user(login: "' + OWNER + '") { ' + ' '.join(fields) + ' } }'
        req = Request("https://api.github.com/graphql", json.dumps({"query": query}).encode(),
                      headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                               "User-Agent": "profile-orbits"})
        with urlopen(req, timeout=30) as response:
            result = json.load(response)
        if result.get("errors"):
            raise ValueError(result["errors"])
        for index in range(len(fields)):
            yield result["data"]["user"][f"d{index}"]["hasAnyContributions"]

def public_search(kind, query, limit=1):
    """Iterate complete GitHub search pages, refusing silently truncated results."""
    page = 1
    while True:
        params = urlencode({"q": query, "per_page": limit, "page": page})
        result = json.loads(fetch(f"https://api.github.com/search/{kind}?{params}"))
        if result.get("incomplete_results"):
            raise ValueError("Incomplete GitHub search")
        yield from result["items"]
        if page * limit >= result["total_count"]:
            return
        if page * limit >= 1000:
            raise ValueError("GitHub search limit exceeded")
        page += 1

def public_daily_activity(now):
    """Timestamp-based public REST lookup for the existing tokenless refresh."""
    day = now.astimezone(LOCAL_ZONE).date()
    while True:
        start = datetime.combine(day, time.min, LOCAL_ZONE)
        end = min(start + timedelta(days=1, seconds=-1), now)
        first, last = (dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") for dt in (start, end))
        span = first + ".." + last
        queries = (("commits", f"author:{OWNER} author-date:{span}"),
                   ("issues", f"author:{OWNER} created:{span}"),
                   ("repositories", f"user:{OWNER} fork:true created:{span}"))
        active = any(next(public_search(kind, query), None) for kind, query in queries)
        if not active:
            # A PR can be updated again after the review, so only use a lower
            # update bound. Its submitted review timestamp decides the local day.
            prs = public_search("issues", f"is:pr reviewed-by:{OWNER} updated:>={first}", 100)
            for pr in prs:
                page = 1
                while True:
                    url = pr["pull_request"]["url"] + f"/reviews?per_page=100&page={page}"
                    reviews = json.loads(fetch(url))
                    active = any((r.get("user") or {}).get("login", "").lower() == OWNER
                                 and first <= (r.get("submitted_at") or "") <= last for r in reviews)
                    if active or len(reviews) < 100:
                        break
                    page += 1
                if active:
                    break
        yield active
        day -= timedelta(days=1)

def current_streak(activity):
    flags = iter(activity)
    count = int(next(flags))  # Today can still receive its first contribution.
    for contributed in flags:
        if not contributed:
            break
        count += 1
    return count

def latest_project():
    query = f"author%3A{OWNER}+user%3A{OWNER}"
    results = json.loads(fetch(f"https://api.github.com/search/commits?q={query}&sort=committer-date&order=desc&per_page=1"))
    if results.get("incomplete_results"):
        raise ValueError("Incomplete commit search")
    items = results["items"]
    return items[0] if items else None

def orbit(t):
    a = 2*math.pi*(t-.12)
    return 41*math.cos(a), 17*math.sin(a)

def comet(n):
    if not n:
        return '<circle cx="43" cy="162" r="3" fill="#72819b"/>'
    stops = [(3, (255, 192, 67)), (14, (240, 132, 152)), (60, (170, 105, 255))]
    color = stops[-1][1]
    for (low, start), (high, end) in zip(stops, stops[1:]):
        if n <= high:
            t = max(0, (n-low)/(high-low))
            color = tuple(round(a + (b-a)*t) for a,b in zip(start,end))
            break
    length = 44 + 315 * (n-1)/(n+9)
    max_radius = 4 + 47 * length/326
    # A transparent sprite preserves the stars beneath the faint outer glow.
    # Two samples per SVG unit keep the small, pointed core sharp on retina screens.
    scale = 2
    height = 2 * math.ceil(3 * max_radius)
    w, h = math.ceil(length * scale), height * scale
    pixels = bytearray((1 + w*4)*h)
    for x in range(w):
        u = (x + .5)/scale
        t = min(1, u/length)
        radius = (4 + (max_radius-4)*t**.88) * min(1, u/15)**.51
        fade = (1-t**1.55)**1.55
        for y in range(max(0, int(h/2-3*radius*scale)), min(h, math.ceil(h/2+3*radius*scale))):
            d2 = ((y+.5-h/2)/(scale*radius))**2
            halo = .18 * math.exp(-.5*d2) * fade
            edge = math.exp(-2*d2) * fade
            core = (math.exp(-5.8*d2) * fade * (1-.55*t))**1.5
            alpha = core + (1-core)*(edge + (1-edge)*halo)
            if alpha < .5/255:
                continue
            white = core/alpha
            offset = y*(1+4*w) + 1 + 4*x
            pixels[offset:offset+4] = bytes([round(v+(255-v)*white) for v in color] + [round(255*alpha)])

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag+data))

    png = (bytes.fromhex("89504e470d0a1a0a")
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(pixels, 9)) + chunk(b"IEND", b""))
    data = b64encode(png).decode("ascii")
    return (f'<image transform="translate(43 162) rotate(-20)" y="{-height/2}" '
            f'width="{w/scale}" height="{height}" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'xlink:href="data:image/png;base64,{data}"/>')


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
    out.append('<g font-family="DejaVu Sans,Arial,sans-serif" fill="#eaf1ff"><text x="28" y="36" font-size="16">Streak Comet</text><text x="432" y="36" font-size="16">Project Orbits</text></g><path d="M400 25v205" stroke="#35415f"/>')
    out.append(comet(n))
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
    now = datetime.now(timezone.utc)
    activity = daily_activity if os.environ.get("GITHUB_TOKEN") else public_daily_activity
    if len(sys.argv) > 3:
        # Use the same completed snapshot as the stars, even across local midnight.
        from xml.etree import ElementTree
        calendar = ElementTree.parse(sys.argv[3])
        titles = calendar.findall(".//{http://www.w3.org/2000/svg}g/{http://www.w3.org/2000/svg}title")
        counts = [int(node.text.split(": ")[1].split()[0]) for node in titles]
        if len(counts) != 365:
            raise ValueError("Incomplete local-day calendar")
        streak = current_streak(bool(n) for n in reversed(counts))
        if all(counts[:-1]):
            streak = current_streak(activity(now))  # May extend beyond the displayed year.
    else:
        streak = current_streak(activity(now))
    item = latest_project()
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
        image = f'<img src="https://raw.githubusercontent.com/{OWNER}/{OWNER}/main/assets/project-orbits.svg?v={version}" width="100%" alt="Streak Comet and latest project satellite" title="{escape(tooltip)}">'
        link = f'<a href="{escape(url)}" title="{escape(tooltip)}">{image}</a>' if item else image
        readme.write_text(f"{before}{start}\n{link}\n{end}{after}",encoding="utf-8")
    print(streak,project)
