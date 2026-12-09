"""Rotate the profile quotation on the Ulaanbaatar calendar."""
import json
from datetime import date, datetime
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo


def refresh(today):
    readme = Path("README.md")
    start, end = "<!-- daily-quote:start -->", "<!-- daily-quote:end -->"
    before, section = readme.read_text().split(start)
    old, after = section.split(end)
    stamp = f"<!-- {today.isoformat()} -->"
    if stamp in old:
        return

    quotes = json.loads(Path(__file__).with_name("quotes.json").read_text())
    quote = quotes[(today - date(2026, 12, 2)).days % len(quotes)]
    lines = [escape(line) for line in quote["lines"]]
    text = " ".join(lines)
    lines[0] = "“" + lines[0]
    lines[-1] += "”"
    height = 117 + 65 * (len(lines) - 1)
    rows = "".join(f'<text x="500" y="{74 + 65*i}">{line}</text>' for i, line in enumerate(lines))
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{height}" '
        f'viewBox="0 0 1000 {height}" role="img" aria-labelledby="quote">'
        f'<title id="quote">“{text}”</title>'
        '<style>text{fill:#233650}@media(prefers-color-scheme:dark){text{fill:#dde9fa}}</style>'
        '<g text-anchor="middle" font-family="Georgia,DejaVu Serif,serif" '
        f'font-style="italic" font-size="51">{rows}</g></svg>'
    )
    block = (
        f'{start}\n{stamp}\n<p align="center"><img src="./assets/profile-quote.svg" '
        f'width="94%" alt="{text}"></p>\n<p align="center">— '
        f'<strong>{escape(quote["author"])}</strong>, <a href="{escape(quote["url"])}">'
        f'<em>{escape(quote["source"])}</em></a></p>\n{end}'
    )
    Path("assets/profile-quote.svg").write_text(svg)
    readme.write_text(before + block + after)


if __name__ == "__main__":
    refresh(datetime.now(ZoneInfo("Asia/Ulaanbaatar")).date())
