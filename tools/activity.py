"""Regenerate the two profile activity panels using only public GitHub data."""
from datetime import date, timedelta
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from pathlib import Path
import json
import subprocess

USER = "DARK-DEVELOPMENTT"
ASSETS = Path(__file__).resolve().parents[1] / "assets"


def get(url):
    request = Request("https://" + url, headers={"User-Agent": USER + "-profile"})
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


def fetch():
    parsed = Calendar()
    parsed.feed(get("github.com/users/" + USER + "/contributions"))
    assert len(parsed.cells) >= 360 and parsed.cells.keys() == parsed.counts.keys(), "Incomplete calendar"
    days = sorted((d, level, parsed.counts[k]) for k, (d, level) in parsed.cells.items())
    assert (days[-1][0] - days[0][0]).days + 1 == len(days)
    account = json.loads(subprocess.check_output(["gh", "api", "users/" + USER]))
    return days, account


def render(days, account, small):
    w = 560 if small else 960
    h = 700 if small else 535
    red, muted, white = "#ff3549", "#a3a5af", "#f4f3f6"
    nodes = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="ui-monospace, Consolas, Liberation Mono, monospace">',
             '<title>GitHub activity and contribution streaks</title>',
             '<style>.meter{animation:grow .8s ease-out both;transform-box:fill-box;transform-origin:bottom}@keyframes grow{from{transform:scaleY(0)}to{transform:scaleY(1)}}@media(prefers-reduced-motion:reduce){.meter{animation:none}}</style>']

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
    heading(47, "stats", "public activity", 3)
    count = sum(n for d, level, n in days)
    best = current = active = 0
    for d, level, n in days:
        active += bool(n)
        current = current + 1 if n else 0
        best = max(best, current)
    stats = [(count, "contribs"), (active, "active days"), (max(n for d, level, n in days), "peak/day"), (account["public_repos"], "repos"), (account["followers"], "followers")]
    col = (w-48)/5
    max_n = max(1, *(n for n, label in stats))
    for i, (n, label) in enumerate(stats):
        x = 24 + col*(i+.5)
        bars = max(1, round(10*n/max_n)) if n else 0
        bw = min(col*.66, 95)
        for j in range(10):
            rect(x-bw/2, 187-j*9, bw, 6, "#1e141b", 1)
        nodes.append('<g class="meter">')
        for j in range(bars):
            rect(x-bw/2, 187-j*9, bw, 6, ["#9f1328","#b1132a","#ca1e32","#db223a",red,"#ff495c"][min(5,j)], 1)
        nodes.append('</g>')
        text(x, 93, str(n), 25, white, 700, "middle")
        text(x, 224, label, 15 if small else 19, muted, 600, "middle")
    rect(30, 253, w-60, 1, "#28262d")
    last = days[-1][0]
    first = days[0][0]-timedelta(days=(days[0][0].weekday()+1)%7)
    heading(300, "streak", "last 12 months", 4)
    levels = ["#23171e","#9c2035","#c72439","#ed253e","#ff4d5c"]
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
        rect(x, y+row*step, step-3, step-3, levels[level], 2)
    foot = h-26
    text(30, foot, last.strftime("Through %d %b %Y"), 16, muted)
    text(w-30, foot, f"Best streak  {best} " + ("day" if best == 1 else "days"), 17, white, 600, "end")
    nodes.append("</svg>")
    return "\n".join(nodes)+"\n"


if __name__ == "__main__":
    days, account = fetch()
    for small in (False, True):
        dest = ASSETS / ("activity-small.svg" if small else "activity.svg")
        dest.write_text(render(days, account, small), encoding="utf-8", newline="\n")
    print(days[-1][0], sum(day[2] for day in days), "public contributions")
