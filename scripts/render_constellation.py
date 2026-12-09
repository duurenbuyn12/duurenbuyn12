"""Draw the public GitHub contribution calendar as an SVG star map."""
import datetime as dt
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.dates = {}
        self.counts = {}
        self.tip = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "td" and "data-date" in attrs:
            self.dates[attrs["id"]] = dt.date.fromisoformat(attrs["data-date"])
        if tag == "tool-tip":
            self.tip = attrs.get("for")

    def handle_data(self, value):
        if self.tip:
            match = re.match(r"\s*(No|[\d,]+) contributions? on\b", value)
            if match:
                raw = match[1]
                self.counts[self.tip] = 0 if raw == "No" else int(raw.replace(",", ""))

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.tip = None

def star_level(n):
    return sum(n >= start for start in (1, 5, 10, 15, 20))

def count_glow(x, y, count, color):
    if not count:
        return ""
    strength = count / (count + 15)
    return (f'<circle cx="{x}" cy="{y}" r="{3 + 4.6*strength:.3f}" fill="{color}" '
            f'opacity="{.06 + .44*strength:.4f}"/>')

def render(days):
    first, last = min(days), max(days)
    first -= dt.timedelta(days=(first.weekday() + 1) % 7)
    pitch = 16
    def position(day):
        col, row = divmod((day - first).days, 7)
        return 65 + pitch * col, 82 + pitch * row

    width = position(last)[0] + 35
    colors = ["#344155", "#edf2fa", "#ffdc67", "#ff686f", "#619fff", "#c574ff"]
    radii = [1.2, 2.2, 2.9, 3.45, 4.05, 4.6]
    total = sum(days.values())
    pieces = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 231" role="img" aria-labelledby="title desc">',
              f'<title id="title">Contribution Constellation · {total} contributions</title>',
              '<desc id="desc">One star per calendar day. Brightness and size increase at 1, 5, 10, 15 and 20 contributions. Lines join consecutive active days.</desc>',
              '<style>.peak{animation:glimmer 4.5s ease-in-out infinite alternate}@keyframes glimmer{from{opacity:.48}to{opacity:1}}@media(prefers-reduced-motion:reduce){.peak{animation:none}}</style>',
              f'<rect x=".5" y=".5" width="{width-1}" height="230" rx="16" fill="#0b111c" stroke="#263245"/>',
              '<g font-family="system-ui,sans-serif" fill="#a2b2c9">',
              f'<text x="28" y="31" font-size="17" font-weight="600" fill="#dde8f7">{total} contributions</text>',
              f'<text x="{width-28}" y="31" text-anchor="end" font-size="12">{min(days):%b %Y} – {last:%b %Y}</text>']
    prior_month_x = -100
    for day in sorted(days):
        x, _ = position(day)
        if day.day == 1 and x - prior_month_x >= 44 and width - x > 35:
            pieces.append(f'<text x="{x-4}" y="59" font-size="11">{day:%b}</text>')
            prior_month_x = x
    for i, label in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        pieces.append(f'<text x="28" y="{86+i*pitch}" font-size="10">{label}</text>')
    pieces.append('</g><g fill="none" stroke="#8199bc" stroke-width="1" opacity=".57">')
    for day, count in days.items():
        previous = day - dt.timedelta(days=1)
        if count and days.get(previous):
            xx, yy = position(previous)
            x, y = position(day)
            if x != xx:
                # The bend between week columns keeps the other five rows clear.
                path = f'M{xx} {yy} Q{xx+8} {yy} {xx+8} {yy-7} V{y+7} Q{xx+8} {y} {x} {y}'
            else:
                path = f'M{xx} {yy} L{x} {y}'
            pieces.append(f'<path d="{path}"/>')
    pieces.append('</g>')
    def star(x, y, level, pulse=False, count=0):
        rad = radii[level]
        c = colors[level]
        result = [count_glow(x, y, count, c)]
        if level >= 2:
            result.append(f'<circle cx="{x}" cy="{y}" r="{rad+2.4}" fill="{c}" opacity=".12"/>')
        if level >= 3:
            extent = rad + 2.4
            result.append(f'<path transform="translate({x} {y})" d="M0 {-extent} Q1 -1 {extent} 0 Q1 1 0 {extent} Q-1 1 {-extent} 0 Q-1 -1 0 {-extent}" fill="{c}"/>')
        if level >= 4:
            ray = rad + 1.1
            result.append(f'<path transform="translate({x} {y})" d="M{-ray} {-ray} L{ray} {ray} M{-ray} {ray} L{ray} {-ray}" stroke="{c}" stroke-width=".9" opacity=".8"/>')
        result.append(f'<circle cx="{x}" cy="{y}" r="{rad}" fill="{c}"/>')
        if level >= 3:
            result.append(f'<circle cx="{x}" cy="{y}" r="1.75" fill="#fff5e5"/>')
        if pulse:
            result.append(f'<circle class="peak" cx="{x}" cy="{y}" r="7.4" stroke="{c}" fill="none" stroke-width=".8"/>')
        return ''.join(result)
    for day, count in sorted(days.items()):
        x, y = position(day)
        pieces.append(f'<g><title>{day}: {count} contributions</title>{star(x,y,star_level(count),count >= 20,count)}</g>')
    for index, label in enumerate(("0", "1–4", "5–9", "10–14", "15–19", "20+")):
        x = width-414 + index*65
        pieces.append(star(x,209,index)+f'<text x="{x+11}" y="213" font-family="system-ui,sans-serif" font-size="11" fill="#b0bed2">{label}</text>')
    pieces.append('</svg>')
    return '\n'.join(pieces) + '\n'

def update_readme(days, readme, svg_path):
    """Use native HTML image titles so each star can be hovered on the profile."""
    first = min(days)
    first -= dt.timedelta(days=(first.weekday()+1)%7)
    last = max(days)
    one = dt.timedelta(days=1)
    weeks = (last-first).days//7+1
    cell_width = 92/weeks
    base = "assets/constellation-stars"
    asset_dir = svg_path.parent / "constellation-stars"
    asset_dir.mkdir(exist_ok=True)

    def save_icon(name,body,view="0 0 16 16"):
        (asset_dir / (name+".svg")).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view}">{body}</svg>\n',encoding="utf-8")

    axis=[]
    for day in sorted(days):
        if day.day==1:
            pct=6+cell_width*((day-first).days//7+.5)
            axis.append(f'<text x="{min(98,pct)*10:.1f}" y="13" text-anchor="middle">{day:%b}</text>')
    save_icon("months",'<g fill="#8396ae" font-family="system-ui,sans-serif" font-size="12">'+''.join(axis)+'</g>',"0 0 1000 18")
    icon_bodies = {}
    for level in range(6):
        c=["#344155","#edf2fa","#ffdc67","#ff686f","#619fff","#c574ff"][level]
        radius=[1.2,2.2,2.9,3.45,4.05,4.6][level]
        for mask in range(4 if level else 1):
            parts=['<rect width="16" height="16" fill="#0b111c"/>']
            if mask&1: parts.append('<path d="M8 0V8" stroke="#7b8ba6"/>')
            if mask&2: parts.append('<path d="M8 8v8" stroke="#7b8ba6"/>')
            if level>=2: parts.append(f'<circle cx="8" cy="8" r="{radius+2}" fill="{c}" opacity=".16"/>')
            if level>=3: parts.append(f'<path d="M8 1.2 10 6 15 8 10 10 8 15 6 10 1 8 6 6Z" fill="{c}"/>')
            if level>=4: parts.append(f'<path d="m3 3 10 10m0-10L3 13" stroke="{c}"/>')
            parts.append(f'<circle cx="8" cy="8" r="{radius}" fill="{c}"/>')
            if level>=3: parts.append('<circle cx="8" cy="8" r="1.6" fill="white"/>')
            if level==5: parts.append('<style>@keyframes glow{to{opacity:.35}}@media(prefers-reduced-motion:no-preference){.halo{animation:glow 2s ease-in-out infinite alternate}}</style><circle class="halo" cx="8" cy="8" r="7.35" fill="none" stroke="#c574ff" stroke-width=".8"/>')
            icon_bodies[level, mask] = (c, parts)
            save_icon(f"{level}-{mask}",''.join(parts))
    rows=[f'**{sum(days.values())} contributions** · {min(days):%b %Y} – {last:%b %Y}', '', f'<img src="./{base}/months.svg" width="100%" alt="Months">', '', '<p>']
    for row,label in enumerate(("Sun","Mon","Tue","Wed","Thu","Fri","Sat")):
        save_icon(label,f'<text x="2" y="12" fill="#8396ae" font-family="system-ui,sans-serif" font-size="10">{label}</text>',"0 0 52 16")
        cells=[f'<img src="./{base}/{label}.svg" width="6%" alt="{label}">']
        for col in range(weeks):
            day=first+dt.timedelta(days=7*col+row)
            if day not in days:
                if day<min(days):
                    cells.append(f'<img src="./{base}/0-0.svg" width="{cell_width:.3f}%" alt="">')
                continue
            n=days[day]
            mask=(int(bool(days.get(day-one)))+2*int(bool(days.get(day+one)))) if n else 0
            tip=f"{day} · {n} contribution"+("" if n==1 else "s")
            level = star_level(n)
            icon = f"{level}-{mask}"
            if n:
                color, parts = icon_bodies[level, mask]
                icon = f"count-{n}-{mask}"
                save_icon(icon, parts[0] + count_glow(8, 8, n, color) + "".join(parts[1:]))
            cells.append(f'<img src="./{base}/{icon}.svg" width="{cell_width:.3f}%" title="{tip}" alt="{tip}">')
        rows.append(''.join(cells)+('<br>' if row<6 else ''))
    rows.extend(['</p>', '', ' · '.join(f'<img src="./{base}/{i}-0.svg" width="16" alt=""> {label}' for i,label in enumerate(("0","1–4","5–9","10–14","15–19","20+")))])
    start,end="<!-- constellation:start -->","<!-- constellation:end -->"
    before,tail=readme.read_text(encoding="utf-8").split(start)
    _,after=tail.split(end)
    readme.write_text(before+start+'\n'+'\n'.join(rows)+'\n'+end+after,encoding="utf-8")

def local_days(now):
    from render_activity import OWNER, LOCAL_ZONE, public_search, fetch
    import json
    today = now.astimezone(LOCAL_ZONE).date()
    # Preserve GitHub's recorded history before the local-time calendar began.
    first = max(today - dt.timedelta(days=364), dt.date(2026, 12, 3))
    days = {first + dt.timedelta(days=i): 0 for i in range((today-first).days + 1)}
    start = dt.datetime.combine(first, dt.time.min, LOCAL_ZONE)
    def utc(value):
        return value.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    def record(timestamp):
        instant = dt.datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        day = instant.astimezone(LOCAL_ZONE).date()
        if day in days and instant <= now:
            days[day] += 1

    # Short windows avoid GitHub's 1,000-result limit for active years.
    lo = start
    seen = set()
    while lo <= now:
        hi = min(lo + dt.timedelta(days=90, seconds=-1), now)
        span = utc(lo) + ".." + utc(hi)
        for c in public_search("commits", f"is:public author:{OWNER} author-date:{span}", 100):
            if c["sha"] not in seen:
                record(c["commit"]["author"]["date"])
                seen.add(c["sha"])
        lo = hi + dt.timedelta(seconds=1)
    span = utc(start) + ".." + utc(now)
    for item in public_search("issues", f"author:{OWNER} created:{span}", 100):
        record(item["created_at"])
    for repo in public_search("repositories", f"user:{OWNER} fork:true created:{span}", 100):
        record(repo["created_at"])
    for pr in public_search("issues", f"is:pr reviewed-by:{OWNER} updated:>={utc(start)}", 100):
        page = 1
        while True:
            reviews = json.loads(fetch(pr["pull_request"]["url"] + f"/reviews?per_page=100&page={page}"))
            for review in reviews:
                if (review.get("user") or {}).get("login", "").lower() == OWNER and review.get("submitted_at"):
                    record(review["submitted_at"])
            if len(reviews) < 100:
                break
            page += 1
    if first > today - dt.timedelta(days=364):
        calendar = Calendar()
        calendar.feed(fetch(f"https://github.com/users/{OWNER}/contributions"))
        history = {date: calendar.counts[key] for key, date in calendar.dates.items()}
        if len(history) < 365 or (max(history)-min(history)).days + 1 != len(history):
            raise ValueError("Incomplete historical calendar")
        days.update({date: count for date, count in history.items()
                     if today - dt.timedelta(days=364) <= date < first})
    return days

if __name__ == "__main__":
    days = local_days(dt.datetime.now(dt.timezone.utc))
    Path(sys.argv[1]).write_text(render(days),encoding="utf-8")
    if len(sys.argv) > 2:
        update_readme(days, Path(sys.argv[2]), Path(sys.argv[1]))
