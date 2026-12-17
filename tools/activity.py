"""Read the same daily totals GitHub shows to a signed-out profile visitor."""
from datetime import date, timedelta
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from pathlib import Path
from time import time_ns
import json
from math import log1p
import subprocess

USER = "DARK-DEVELOPMENTT"
ASSETS = Path(__file__).resolve().parents[1] / "assets"


def get(url):
    request = Request("https://" + url, headers={"User-Agent": USER + "-profile", "Cache-Control": "no-cache"})
    with urlopen(request, timeout=30) as response:
        return response.read().decode()


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells, self.counts, self.target = {}, {}, None

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == "td" and "data-date" in attr and "data-level" in attr:
            self.cells[attr["id"]] = (date.fromisoformat(attr["data-date"]), int(attr["data-level"]))
        if tag == "tool-tip":
            self.target = attr.get("for")

    def handle_data(self, text):
        if self.target in self.cells and " contribution" in text:
            n = text.strip().split()[0].replace(",", "")
            self.counts[self.target] = 0 if n == "No" else int(n)

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.target = None


def read_calendar():
    parsed = Calendar()
    parsed.feed(get(f"github.com/users/{USER}/contributions?refresh={time_ns()}"))
    if not 365 <= len(parsed.cells) <= 371 or parsed.cells.keys() != parsed.counts.keys():
        raise ValueError("Incomplete GitHub contribution calendar")
    days = sorted((d, level, parsed.counts[k]) for k, (d, level) in parsed.cells.items())
    if (days[-1][0] - days[0][0]).days + 1 != len(days):
        raise ValueError("Gap in GitHub contribution calendar")
    if any(not 0 <= level <= 4 or n < 0 or bool(level) != bool(n) for _, level, n in days):
        raise ValueError("Calendar intensity does not match contribution counts")
    return days


def fetch():
    # A stale response after a visibility change may omit all anonymous activity.
    # Require agreement before replacing both published calendars.
    days = read_calendar()
    check = read_calendar()
    if days != check:
        days = read_calendar()
        if days != check:
            raise ValueError("Inconsistent GitHub calendars, leaving published panels unchanged")
    account = json.loads(subprocess.check_output(["gh", "api", "users/" + USER]))
    return days, account


def render(days, account, small):
    w = 560 if small else 960
    h = 700 if small else 535
    red, muted, white = "#ff3549", "#a3a5af", "#f4f3f6"
    nodes = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="ui-monospace, Consolas, Liberation Mono, monospace">',
             '<title>GitHub activity and contribution streaks</title>',
             """<style>
    .meter{animation:grow 3.9s var(--delay) ease-in-out infinite;transform-box:fill-box;transform-origin:bottom}
    @keyframes grow{0%,100%{transform:scaleY(.06)}23%,79%{transform:scaleY(1)}}
    .stat text{animation:count 3.9s var(--delay) ease-in-out infinite}
    @keyframes count{0%,100%{opacity:.55}19%{fill:#ff6775;opacity:1}40%,82%{opacity:1}}
    .week{animation:week 5.6s var(--delay) ease-out infinite;transform-box:fill-box;transform-origin:center}
    @keyframes week{0%,100%{opacity:.76;transform:scaleY(.92)}8%,80%{opacity:1;transform:scaleY(1)}}
    .week rect{animation:scan 5.6s var(--delay) ease-in-out infinite;stroke:transparent}
    @keyframes scan{0%,17%,100%{stroke:transparent}6%,10%{stroke:#ff4e64;stroke-width:1.5}}
    @media(prefers-reduced-motion:reduce){.week{transform:none!important}.meter{animation-name:fadeMeter}}
    @keyframes fadeMeter{0%,100%{opacity:.22}24%,78%{opacity:1}}
    </style>"""]

    def rect(x, y, width, height, fill, r=0):
        nodes.append(f'<rect x="{x:g}" y="{y:g}" width="{width:g}" height="{height:g}" rx="{r}" fill="{fill}"/>')

    def text(x, y, value, size=18, color=white, bold=400, anchor="start"):
        nodes.append(f'<text x="{x:g}" y="{y:g}" font-size="{size}" font-weight="{bold}" text-anchor="{anchor}" fill="{color}">{value}</text>')

    def heading(y, label, extra, index):
        rect(30, y-15, 12, 12, red)
        text(56, y, label, 24, white, 700)
        text(75+14*len(label), y, extra, 17, muted)
        text(w-32, y, "/ 0"+str(index), 16, "#85818c", 400, "end")

    rect(0, 0, w, h, "#08090c")
    heading(47, "stats", "GitHub activity · log scale", 3)
    count = sum(n for d, level, n in days)
    best = current = active = 0
    for d, level, n in days:
        active += bool(n)
        current = current + 1 if n else 0
        best = max(best, current)
    stats = [(count, "contribs"), (active, "active days"), (max(n for d, level, n in days), "peak/day"), (account["public_repos"], "public repos"), (account["followers"], "followers")]
    col = (w-48)/5
    max_n = max(1, *(n for n, label in stats))
    for i, (n, label) in enumerate(stats):
        nodes.append(f'<g class="stat" style="--delay:{i*.17:.2f}s">')
        x = 24 + col*(i+.5)
        bars = max(1, round(10*log1p(n)/log1p(max_n))) if n else 0
        bw = min(col*.66, 95)
        for j in range(10):
            rect(x-bw/2, 187-j*9, bw, 6, "#1e141b", 1)
        nodes.append('<g class="meter">')
        for j in range(bars):
            rect(x-bw/2, 187-j*9, bw, 6, ["#9f1328","#b1132a","#ca1e32","#db223a",red,"#ff495c"][min(5,j)], 1)
        nodes.append('</g>')
        text(x, 93, f"{n:,}", 25, white, 700, "middle")
        text(x, 224, label, 13 if small else 19, muted, 600, "middle")
        nodes.append('</g>')
    rect(30, 253, w-60, 1, "#28262d")
    last = days[-1][0]
    first = days[0][0]-timedelta(days=(days[0][0].weekday()+1)%7)
    heading(300, "streak", "last 12 months", 4)
    levels = ["#23171e","#b81e34","#e43147","#ff5667","#ff96a2"]
    step = 17 if small else 16
    per_row = 27 if small else 54
    x0 = 69 if small else 74
    prev_label = -4
    for d, level, n in days:
        week, row = divmod((d-first).days, 7)
        group, column = divmod(week, per_row)
        x, y = x0+column*step, 355+group*160
        if column == 0 and row == 0:
            for j, label in [(1,"Mon"),(3,"Wed"),(5,"Fri")]:
                text(27, y+step*j+12, label, 15, muted)
        if row == 0 and (d.day <= 7 or (week == 0 and d.day <= 14)) and week-prev_label >= 3:
            text(min(x, w-40), y-11, d.strftime("%b"), 15, muted)
            prev_label = week
        if row == 0 or d == days[0][0]:
            nodes.append(f'<g class="week" style="--delay:{week*.066:.3f}s">')
        nodes.append(f'<rect x="{x}" y="{y+row*step}" width="{step-3}" height="{step-3}" rx="2" fill="{levels[level]}" data-day="{d}" data-count="{n}"/>')
        if row == 6 or d == last:
            nodes.append('</g>')
    foot = h-26
    text(30, foot, last.strftime("%d %b %Y"), 16, muted)
    text(w/2, foot, f"{active} active days", 17, white, 600, "middle")
    text(w-30, foot, f"Best streak  {best} " + ("day" if best == 1 else "days"), 16 if small else 17, white, 600, "end")
    nodes.append("</svg>")
    return "\n".join(nodes)+"\n"


if __name__ == "__main__":
    days, account = fetch()
    for small in (False, True):
        dest = ASSETS / ("activity-small.svg" if small else "activity.svg")
        dest.write_text(render(days, account, small), encoding="utf-8", newline="\n")
    print(days[-1][0], sum(day[2] for day in days), "profile contributions")
