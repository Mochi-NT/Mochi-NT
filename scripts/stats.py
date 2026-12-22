"""Draws assets/stats.svg from all repositories of the owner (private ones too). Shows totals only, never repo names.

Needs the `gh` CLI with a read-only token (GH_TOKEN). REPOS="a b" replaces the automatic repo list.
"""
import datetime as dt
import html
import json
import os
import re
import subprocess
import sys

OWNER = "Mochi-NT"
OUT = "assets/stats.svg"
TOP = 8
COLORS = {
    "C#": "#178600", "Rust": "#dea584", "C++": "#f34b7d", "C": "#555555", "Python": "#3572A5", "Lua": "#5b5bd6",
    "JavaScript": "#f1e05a", "TypeScript": "#3178c6", "CSS": "#663399", "HTML": "#e34c26", "Shell": "#89e051",
    "PowerShell": "#5391fe",
}


def api(path, headers=False):
    args = ["gh", "api", path] + (["-i"] if headers else [])
    run = subprocess.run(args, capture_output=True, text=True)
    if run.returncode != 0:
        raise RuntimeError((run.stderr or run.stdout).strip()[:200])
    return run.stdout if headers else json.loads(run.stdout)


def repo_names():
    if os.environ.get("REPOS"):
        return os.environ["REPOS"].split()
    names, page = [], 1
    while batch := api(f"user/repos?affiliation=owner&per_page=100&page={page}"):
        names += [r["name"] for r in batch if not r["fork"]]
        page += 1
    return names


def commits(repo, since=None):
    path = f"repos/{OWNER}/{repo}/commits?author={OWNER}&per_page=1" + (f"&since={since}" if since else "")
    raw = api(path, headers=True)
    last = re.search(r'[?&]page=(\d+)>; rel="last"', raw)
    if last:
        return int(last.group(1))
    return len(json.loads(raw.replace("\r\n", "\n").split("\n\n", 1)[1]))


def draw(repos, total, month, langs, day):
    size = sum(langs.values()) or 1
    top = sorted(langs.items(), key=lambda x: -x[1])[:TOP]
    font = 'font-family="Segoe UI, Ubuntu, Helvetica, Arial, sans-serif"'
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="720" height="232" viewBox="0 0 720 232" role="img" '
         f'aria-label="GitHub stats of {OWNER}: {total} commits in {repos} repositories">',
         '<rect width="720" height="232" rx="8" fill="#0d1117"/>']
    for x, value, label in ((28, total, "commits"), (200, month, "commits in the last 30 days"),
                            (460, repos, "repositories, private included")):
        o.append(f'<text x="{x}" y="54" fill="#58a6ff" font-size="30" font-weight="600" {font}>{value:,}</text>'
                 f'<text x="{x}" y="77" fill="#c9d1d9" font-size="14" {font}>{label}</text>')
    o.append('<clipPath id="bar"><rect x="28" y="102" width="664" height="12" rx="6"/></clipPath><g clip-path="url(#bar)">')
    x, shown = 28.0, sum(v for _, v in top)
    for name, value in top:
        w = 664 * value / shown
        o.append(f'<rect x="{x:.2f}" y="102" width="{w + 0.5:.2f}" height="12" fill="{COLORS.get(name, "#8b949e")}"/>')
        x += w
    o.append('</g>')
    for i, (name, value) in enumerate(top):
        cx, cy = 34 + (i % 4) * 168, 146 + (i // 4) * 28
        o.append(f'<circle cx="{cx}" cy="{cy - 5}" r="5" fill="{COLORS.get(name, "#8b949e")}"/>'
                 f'<text x="{cx + 12}" y="{cy}" fill="#c9d1d9" font-size="14" {font}>{html.escape(name)} '
                 f'<tspan fill="#8b949e">{100 * value / size:.1f}%</tspan></text>')
    o.append(f'<text x="28" y="214" fill="#8b949e" font-size="12" {font}>Updated {day:%d %b %Y}</text></svg>')
    return "\n".join(o) + "\n"


def main():
    day = dt.datetime.now(dt.timezone.utc)
    since = (day - dt.timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    total = month = 0
    langs = {}
    names = repo_names()
    for repo in names:
        try:
            total += commits(repo)
            month += commits(repo, since)
        except RuntimeError as err:
            if "409" not in str(err):  # 409: the repository is empty
                raise
        for lang, size in api(f"repos/{OWNER}/{repo}/languages").items():
            langs[lang] = langs.get(lang, 0) + size
    if not total:
        sys.exit("no commits found, card not changed")
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(draw(len(names), total, month, langs, day))
    print(f"{len(names)} repositories, {total} commits, {month} in the last 30 days")


main()
