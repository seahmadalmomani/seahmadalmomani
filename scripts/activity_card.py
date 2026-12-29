"""Draw the profile's activity card from the GitHub API, in dark and light.

Usage: GITHUB_TOKEN=... python3 scripts/activity_card.py <login>
Uses only the standard library. Writes assets/activity-{dark,light}.svg.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

QUERY = """query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}"""

THEMES = {
    "dark": dict(bg="#0d1117", border="#30363d", text="#f0f3f6", muted="#9da7b3", bar="#e3b341", empty="#2b3440"),
    "light": dict(bg="#ffffff", border="#d1d9e0", text="#1f2328", muted="#59636e", bar="#bf8700", empty="#d1d9e0"),
}

WIDTH, HEIGHT = 840, 300
LEFT, STEP, BAR = 36, 65.5, 47.5
BASE, TALLEST = 244, 120


def last_twelve_months(now):
    """Return (year, month) pairs, oldest first, ending with the current month."""
    index = now.year * 12 + now.month - 1
    return [divmod(i, 12) for i in range(index - 11, index + 1)]


def fetch_monthly(login, token, now):
    months = last_twelve_months(now)
    first_year, first_month = months[0]
    start = datetime(first_year, first_month + 1, 1, tzinfo=timezone.utc)
    # Days follow the user's time zone, which can be ahead of UTC, so look one day further.
    end = now + timedelta(days=1)
    variables = {"login": login, "from": start.isoformat(), "to": end.isoformat()}
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get("errors"):
        sys.exit(f"GitHub API error: {result['errors']}")

    totals = {month: 0 for month in months}
    weeks = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    for week in weeks:
        for day in week["contributionDays"]:
            year, month, _ = map(int, day["date"].split("-"))
            if (year, month - 1) in totals:
                totals[(year, month - 1)] += day["contributionCount"]
    return totals


def draw(totals, theme):
    names = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    peak = max(totals.values()) or 1
    total = sum(totals.values())
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" role="img">',
        f"<title>{total:,} contributions in the last 12 months</title>",
        "<style>text{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif}</style>",
        f'<rect x=".5" y=".5" width="{WIDTH - 1}" height="{HEIGHT - 1}" rx="8" fill="{theme["bg"]}" stroke="{theme["border"]}"/>',
        f'<text x="{LEFT}" y="60" font-size="34" font-weight="600" fill="{theme["text"]}">{total:,}'
        f'<tspan dx="12" font-size="22" font-weight="400" fill="{theme["muted"]}">contributions in the last 12 months</tspan></text>',
    ]
    for i, ((_, month), count) in enumerate(totals.items()):
        x = LEFT + i * STEP
        height = max(6, count / peak * TALLEST) if count else 3
        middle = x + BAR / 2
        color = theme["bar"] if count else theme["empty"]
        parts.append(f'<rect x="{x:g}" y="{BASE - height:.1f}" width="{BAR}" height="{height:.1f}" rx="{4 if count else 1.5}" fill="{color}"/>')
        if count:
            parts.append(f'<text x="{middle:g}" y="{BASE - height - 9:.1f}" font-size="19" font-weight="600" text-anchor="middle" fill="{theme["text"]}">{count}</text>')
        parts.append(f'<text x="{middle:g}" y="{BASE + 29}" font-size="19" text-anchor="middle" fill="{theme["muted"]}">{names[month]}</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main():
    if len(sys.argv) != 2 or not os.environ.get("GITHUB_TOKEN"):
        sys.exit(__doc__)
    totals = fetch_monthly(sys.argv[1], os.environ["GITHUB_TOKEN"], datetime.now(timezone.utc))
    assets = Path(__file__).resolve().parent.parent / "assets"
    for name, theme in THEMES.items():
        (assets / f"activity-{name}.svg").write_text(draw(totals, theme), encoding="utf-8")
    print(f"Drew {sum(totals.values())} contributions")


if __name__ == "__main__":
    main()
