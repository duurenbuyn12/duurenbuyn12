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
    def star(x, y, level, pulse=False):
        rad = radii[level]
        c = colors[level]
        result = []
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
        pieces.append(f'<g><title>{day}: {count} contributions</title>{star(x,y,star_level(count),count >= 20)}</g>')
    for index, label in enumerate(("0", "1–4", "5–9", "10–14", "15–19", "20+")):
        x = width-414 + index*65
        pieces.append(star(x,209,index)+f'<text x="{x+11}" y="213" font-family="system-ui,sans-serif" font-size="11" fill="#b0bed2">{label}</text>')
    pieces.append('</svg>')
    return '\n'.join(pieces) + '\n'

if __name__ == "__main__":
    url = "https://github.com/users/duurenbuyn12/contributions"
    request = Request(url, headers={"User-Agent": "contribution-constellation", "Accept-Language": "en"})
    with urlopen(request, timeout=30) as response:
        calendar = Calendar()
        calendar.feed(response.read().decode())
    days = {date: calendar.counts[key] for key, date in calendar.dates.items()}
    if not 365 <= len(days) <= 372 or (max(days)-min(days)).days + 1 != len(days):
        raise ValueError("Incomplete calendar from GitHub")
    Path(sys.argv[1]).write_text(render(days),encoding="utf-8")
