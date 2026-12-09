"""Refresh the streak comet and four recent public project links."""
import json
import os
import sys
from time import sleep
from html import escape
from urllib.error import HTTPError
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


OWNER = "duurenbuyn12"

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
    # Restart pagination with smaller pages if GitHub times out. Never count
    # a partial page, or yield duplicates from a discarded attempt.
    for attempt in range(4):
        size = max(1, limit // (2 ** attempt))
        items = []
        page = 1
        while True:
            params = urlencode({"q": query, "per_page": size, "page": page})
            result = json.loads(fetch(f"https://api.github.com/search/{kind}?{params}"))
            if result.get("incomplete_results"):
                break
            items.extend(result["items"])
            if page * size >= result["total_count"]:
                yield from items
                return
            if page * size >= 1000:
                raise ValueError("GitHub search limit exceeded")
            page += 1
        if attempt < 3:
            sleep(2 ** (attempt + 1))
    raise ValueError(f"Incomplete GitHub {kind} search after four attempts")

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

def recent_projects():
    url = f"https://api.github.com/users/{OWNER}/repos?type=owner&sort=created&direction=desc&per_page=4"
    return [repo["name"] for repo in json.loads(fetch(url))]


def latest_project_commit(projects):
    latest = None
    for name in projects:
        url = f"https://api.github.com/repos/{OWNER}/{name}/commits?author={OWNER}&per_page=1"
        try:
            commits = json.loads(fetch(url))
        except HTTPError as error:
            if error.code == 409 and "Git Repository is empty" in error.read().decode():
                continue
            raise
        if commits:
            entry = commits[0]
            timestamp = datetime.fromisoformat(entry["commit"]["committer"]["date"].replace("Z", "+00:00"))
            if latest is None or timestamp > latest[0]:
                latest = (timestamp, name, entry)
    return latest


def render_comet(streak, output):
    from shutil import which
    from subprocess import run

    stages = (3, 7, 14, 30, 60)
    day = max(stages[0], min(streak, stages[-1]))
    artwork = output.parent / "comet-stages"
    lower = max(stage for stage in stages if stage <= day)
    upper = min(stage for stage in stages if stage >= day)
    first = artwork / f"{lower}.webp"
    command = [which("magick") or "convert", str(first)]
    if lower != upper:
        weight = 100 * (day - lower) / (upper - lower)
        command.extend([str(artwork / f"{upper}.webp"), "-define",
                        f"compose:args={weight}", "-compose", "blend", "-composite", "-compose", "Over"])
    command.extend(["-background", "#090c14", "-gravity", "North", "-extent", "1200x162",
                    "-font", "DejaVu-Sans-Mono", "-pointsize", "22", "-fill", "#edf2fa",
                    "-gravity", "SouthWest", "-annotate", "+24+12", "STREAK COMET",
                    "-gravity", "SouthEast", "-annotate", "+24+12", f"{streak}-day streak",
                    "-quality", "94", str(output)])
    run(command, check=True)


def gallery(streak, projects):

    lines = [f'<p align="center"><img src="./assets/planet-gallery/comet.webp?v=glow-{streak}" width="100%" alt="Streak Comet · {streak}-day streak"></p>']
    if projects:
        links = []
        latest = latest_project_commit(projects)
        for index, name in enumerate(projects):
            url = f"https://github.com/{OWNER}/{name}"
            image = f"planet-{index}.webp?v=strip"
            title = escape(name, quote=True)
            if latest and name == latest[1]:
                commit = latest[2]
                image = f"planet-{index}-satellite.svg"
                title = escape(f"{name} · {commit['sha'][:7]} · {commit['commit']['message'].strip()}", quote=True)
            links.append(f'<a href="{url}" title="{title}"><img src="./assets/planet-gallery/{image}" width="25%" alt="{escape(name)}" title="{title}"></a>')
        lines.append('<p align="center">' + ''.join(links) + '</p>')
    return "\n".join(lines)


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
    render_comet(streak, Path(sys.argv[1]))
    readme = Path(sys.argv[2])
    start, end = "<!-- project-orbits:start -->", "<!-- project-orbits:end -->"
    before, block = readme.read_text(encoding="utf-8").split(start)
    _, after = block.split(end)
    readme.write_text(f"{before}{start}\n{gallery(streak, recent_projects())}\n{end}{after}", encoding="utf-8")
