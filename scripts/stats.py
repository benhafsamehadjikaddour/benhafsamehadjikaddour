"""Draws assets/stats.svg from the GitHub GraphQL API (standard library only)."""
import json, os, sys, urllib.request
from datetime import date
from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "assets" / "stats.svg"
MARKUP = {"HTML", "CSS", "SCSS", "Less"}
QUERY = """query($login:String!){user(login:$login){
 contributionsCollection{contributionCalendar{totalContributions
   weeks{contributionDays{date contributionCount}}}}
 repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){
   nodes{languages(first:20){edges{size node{name color}}}}}}}"""


def fetch(login, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        body = json.load(res)
    if body.get("errors"):
        sys.exit(f"GitHub API error: {body['errors']}")  # keeps the previous image
    return body["data"]["user"]


def streaks(counts):
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    # an empty "today" does not break the streak yet
    days = counts[:-1] if counts and not counts[-1] else counts
    current = 0
    for c in reversed(days):
        if not c:
            break
        current += 1
    return current, longest


def text(x, y, value, size=16, fill="#8b949e", extra=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" {extra}>{escape(str(value))}</text>'


def frame(height, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="860" height="{height}" viewBox="0 0 860 {height}" '
            'role="img" aria-label="GitHub activity" font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif">'
            f'<rect x="0.5" y="0.5" width="859" height="{height-1}" rx="12" fill="#0d1117" stroke="#30363d"/>'
            + body + "</svg>")


def render(user):
    cal = user["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    counts = [d["contributionCount"] for d in days]
    current, longest = streaks(counts)
    s = []
    for x, value, label in [(150, cal["totalContributions"], "contributions, past 12 months"),
                            (430, current, "current streak (days)"),
                            (710, longest, "longest streak, past 12 months")]:
        s.append(text(x, 58, value, 36, "#f0f6fc", 'text-anchor="middle" font-weight="700"'))
        s.append(text(x, 84, label, 15, extra='text-anchor="middle"'))

    recent = days[-31:]
    peak = max([d["contributionCount"] for d in recent] + [1])
    s.append(text(32, 130, "Daily activity, last 31 days", 16, "#2dd4bf"))
    for i, d in enumerate(recent):
        h = max(2, round(70 * d["contributionCount"] / peak))
        s.append(f'<rect x="{32 + i*25.8:.1f}" y="{220-h}" width="18" height="{h}" rx="3" fill="#2dd4bf">'
                 f'<title>{d["date"]}: {d["contributionCount"]}</title></rect>')

    totals, colors = {}, {}
    for repo in user["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            name = e["node"]["name"]
            if name not in MARKUP:
                totals[name] = totals.get(name, 0) + e["size"]
                colors[name] = e["node"]["color"] or "#8b949e"
    top = sorted(totals.items(), key=lambda kv: -kv[1])[:6]
    whole = sum(v for _, v in top) or 1
    s.append(text(32, 260, "Top languages in public repositories (by code size, markup and styles excluded)", 16, "#2dd4bf"))
    x = 32.0
    for i, (name, size) in enumerate(top):
        w = 796 * size / whole
        s.append(f'<rect x="{x:.1f}" y="276" width="{w:.1f}" height="12" fill="{colors[name]}"/>')
        x += w
        lx, ly = 32 + (i % 3) * 270, 318 + (i // 3) * 28
        s.append(f'<circle cx="{lx+6}" cy="{ly-5}" r="6" fill="{colors[name]}"/>')
        s.append(text(lx + 20, ly, f"{name}  {100*size/whole:.1f}%", 15, "#c9d1d9"))
    s.append(text(828, 372, f"Updated {date.today().isoformat()}", 12, extra='text-anchor="end"'))
    return frame(388, "".join(s))


if __name__ == "__main__":
    if "--placeholder" in sys.argv:
        svg = frame(120, text(430, 66, "Activity data appears after the first workflow run", 18,
                              extra='text-anchor="middle"'))
    else:
        svg = render(fetch(os.environ["GH_LOGIN"], os.environ["GH_TOKEN"]))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(svg, encoding="utf-8")
