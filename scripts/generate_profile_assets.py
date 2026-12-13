#!/usr/bin/env python3
import datetime as dt
import html
import json
import os
import subprocess
import urllib.request
from pathlib import Path

USER = "wiyw"
ORG = "InversionStudios"
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
MONO = "JetBrains Mono, SF Mono, Menlo, Consolas, monospace"

BG = "#0d0e14"
SURFACE = "#13141d"
SURFACE_2 = "#191b27"
HAIRLINE = "#232534"
INK = "#c0caf5"
BODY = "#a9b1d6"
MUTE = "#8b93b3"
DIM = "#565f89"
BLUE = "#7aa2f7"
GREEN = "#9ece6a"
YELLOW = "#e0af68"
RED = "#f7768e"

SHADES = [BLUE, "#7f8cad", "#5d6885", "#454e66", "#2f3547", HAIRLINE]

STYLE = """  <style>
    .still { display: none; }
    @media (prefers-reduced-motion: reduce) {
      .motion { display: none; }
      .still { display: block; }
    }
  </style>
"""


def github_token():
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        return token
    try:
        return subprocess.check_output(["gh", "auth", "token"], text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def api(path):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "wiyw-profile-generator"}
    token = github_token()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request("https://api.github.com/" + path, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def esc(value):
    return html.escape(str(value), quote=True)


def parse_time(value):
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))


def relative_time(value):
    when = parse_time(value)
    seconds = max(0, int((dt.datetime.now(dt.timezone.utc) - when).total_seconds()))
    if seconds < 3600:
        return f"{max(1, seconds // 60)}m ago"
    if seconds < 86400:
        return f"{seconds // 3600}h ago"
    if seconds < 2592000:
        return f"{seconds // 86400}d ago"
    return f"{seconds // 2592000}mo ago"


def collect():
    user = api(f"users/{USER}")
    repos = api(f"users/{USER}/repos?per_page=100&type=owner&sort=pushed")
    language_shares = {}
    for repo in repos:
        languages = api(f"repos/{USER}/{repo['name']}/languages")
        repo_total = sum(languages.values())
        if not repo_total:
            continue
        for language, size in languages.items():
            language_shares[language] = language_shares.get(language, 0) + size * 100 / repo_total
    total = sum(language_shares.values()) or 1
    languages = sorted(language_shares.items(), key=lambda item: -item[1])[:6]
    languages = [(name, round(size * 100 / total)) for name, size in languages]
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=30)).isoformat().replace("+00:00", "Z")
    recent = []
    for repo in repos:
        commits = api(f"repos/{USER}/{repo['name']}/commits?author={USER}&since={since}&per_page=100")
        recent.extend((commit, repo["name"]) for commit in commits)
    message = "no recent commit"
    repository = USER
    when = dt.datetime.now(dt.timezone.utc).isoformat()
    if recent:
        commit, name = max(recent, key=lambda item: parse_time(item[0]["commit"]["author"]["date"]))
        repository = f"{USER}/{name}"
        when = commit["commit"]["author"]["date"]
        message = commit["commit"]["message"].splitlines()[0]
    return {
        "followers": user["followers"],
        "stars": sum(repo["stargazers_count"] for repo in repos),
        "repos": user["public_repos"],
        "repo_stars": {repo["name"]: repo["stargazers_count"] for repo in repos},
        "languages": languages,
        "commits": len(recent),
        "repository": repository,
        "message": message,
        "when": when,
        "updated": dt.datetime.now().strftime("%Y-%m-%d"),
    }


def chrome(title, height):
    return f'''  <rect x="4" y="4" width="1192" height="{height - 8}" rx="12" fill="{BG}" stroke="{HAIRLINE}"/>
  <rect x="4" y="4" width="1192" height="40" rx="12" fill="{SURFACE}"/>
  <rect x="4" y="28" width="1192" height="16" fill="{SURFACE}"/>
  <line x1="4" y1="44" x2="1196" y2="44" stroke="{HAIRLINE}"/>
  <circle cx="30" cy="24" r="6" fill="{RED}"/>
  <circle cx="52" cy="24" r="6" fill="{YELLOW}"/>
  <circle cx="74" cy="24" r="6" fill="{GREEN}"/>
  <text x="600" y="29" text-anchor="middle" font-family="{MONO}" font-size="13" fill="{MUTE}">{esc(title)}</text>'''


def prompt(command):
    return (
        f'  <text x="30" y="88" font-family="{MONO}" font-size="21">'
        f'<tspan fill="{INK}">greyson@mac</tspan><tspan fill="{MUTE}"> ~ </tspan>'
        f'<tspan fill="{GREEN}">%</tspan><tspan fill="{BODY}"> {esc(command)}</tspan></text>'
    )


def terminal_row(x, y, label, value):
    return f'''  <text x="{x}" y="{y}" font-family="{MONO}" font-size="17"><tspan fill="{MUTE}">{esc(label)}</tspan></text>
  <text x="{x + 168}" y="{y}" font-family="{MONO}" font-size="17" fill="{BODY}">{esc(value)}</text>'''


def bars():
    widths = [420, 340, 390, 270, 320, 210]
    return "\n".join(
        f'  <rect x="700" y="{132 + index * 40}" width="{width}" height="8" rx="4" fill="{SHADES[index]}"/>'
        for index, width in enumerate(widths)
    )


def cursor(x, y):
    return f'''  <rect class="motion" x="{x}" y="{y}" width="11" height="18" fill="{BLUE}">
    <animate attributeName="opacity" values="1;0;1" dur="1.1s" repeatCount="indefinite"/>
  </rect>
  <rect class="still" x="{x}" y="{y}" width="11" height="18" fill="{BLUE}"/>'''


def status_panel(data):
    segments = []
    legend = []
    used = 0
    for index, (name, percent) in enumerate(data["languages"]):
        width = min(100 - used, percent)
        if width <= 0:
            break
        segments.append(
            f'  <rect x="{30 + 1140 * used / 100:.1f}" y="244" width="{1140 * width / 100:.1f}" height="12" fill="{SHADES[index % len(SHADES)]}"/>'
        )
        legend.append(f'{esc(name)} {percent}%')
        used += width
    if used < 100:
        segments.append(
            f'  <rect x="{30 + 1140 * used / 100:.1f}" y="244" width="{1140 * (100 - used) / 100:.1f}" height="12" fill="{HAIRLINE}"/>'
        )
    rows = [
        (30, 128, "followers", data["followers"]),
        (30, 156, "stars", data["stars"]),
        (30, 184, "repos", data["repos"]),
        (30, 212, "commits", f'{data["commits"]} in 30d'),
        (620, 128, "os", "macOS / Arch Linux"),
        (620, 156, "based", "California, US"),
        (620, 184, "last commit", data["repository"]),
        (620, 212, "updated", data["updated"]),
    ]
    body = "\n".join(terminal_row(x, y, label, value) for x, y, label, value in rows)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 340" width="1200" height="340" role="img" aria-labelledby="status-title status-desc">
  <title id="status-title">Live GitHub status</title>
  <desc id="status-desc">Terminal panel with live followers, stars, repositories, commits, and language mix.</desc>
{STYLE}
{chrome("greyson@mac — status — zsh", 340)}
{prompt("status --all")}
{body}
  <rect x="30" y="244" width="1140" height="12" rx="3" fill="{SURFACE_2}"/>
{chr(10).join(segments)}
  <text x="30" y="286" font-family="{MONO}" font-size="15" fill="{MUTE}">languages  {" · ".join(legend)}</text>
  <text x="30" y="318" font-family="{MONO}" font-size="13" fill="{DIM}"># auto-generated · refreshes daily</text>
{cursor(1150, 304)}
</svg>
'''


def now_line(data):
    message = data["message"]
    if len(message) > 54:
        message = message[:51] + "..."
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 64" width="1200" height="64" role="img" aria-labelledby="now-title now-desc">
  <title id="now-title">Latest activity</title>
  <desc id="now-desc">The most recent public push and how long ago it happened.</desc>
{STYLE}
  <rect x="4" y="4" width="1192" height="56" rx="10" fill="{BG}" stroke="{HAIRLINE}"/>
  <text x="30" y="40" font-family="{MONO}" font-size="16"><tspan fill="{GREEN}">$</tspan><tspan fill="{MUTE}"> now · committed to </tspan><tspan fill="{BODY}">{esc(data["repository"])}</tspan><tspan fill="{MUTE}"> · </tspan><tspan fill="{MUTE}">"{esc(message)}"</tspan><tspan fill="{DIM}"> · {esc(relative_time(data["when"]))}</tspan></text>
  <rect class="motion" x="1160" y="27" width="10" height="16" fill="{BLUE}">
    <animate attributeName="opacity" values="1;0;1" dur="1s" repeatCount="indefinite"/>
  </rect>
  <rect class="still" x="1160" y="27" width="10" height="16" fill="{BLUE}"/>
</svg>
'''


def project_card(name, about, stack, data):
    rows = [
        (30, 140, "name", name),
        (30, 178, "about", about),
        (30, 216, "stack", stack),
        (30, 254, "stars", data["repo_stars"].get(name, 0)),
        (30, 292, "repo", f"{USER}/{name}"),
    ]
    body = "\n".join(terminal_row(x, y, label, value) for x, y, label, value in rows)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 600" width="1200" height="600" role="img" aria-labelledby="card-title card-desc">
  <title id="card-title">{esc(name)}</title>
  <desc id="card-desc">{esc(about)}</desc>
{STYLE}
{chrome(f"greyson@mac — {name} — zsh", 600)}
{prompt(f"cat {name}.md")}
{body}
  <line x1="660" y1="110" x2="660" y2="470" stroke="{HAIRLINE}"/>
{bars()}
  <text x="30" y="540" font-family="{MONO}" font-size="13" fill="{DIM}"># auto-generated · refreshes daily</text>
</svg>
'''


def org_card(org, about):
    data = api(f"orgs/{org}")
    site = data.get("blog") or ""
    rows = [
        (30, 140, "name", data.get("name") or org),
        (30, 178, "about", about),
        (30, 216, "site", site),
        (30, 254, "repos", data.get("public_repos", 0)),
        (30, 292, "org", data.get("login") or org),
    ]
    body = "\n".join(terminal_row(x, y, label, value) for x, y, label, value in rows)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 600" width="1200" height="600" role="img" aria-labelledby="card-title card-desc">
  <title id="card-title">{esc(org)}</title>
  <desc id="card-desc">{esc(about)}</desc>
{STYLE}
{chrome(f"greyson@mac — {org} — zsh", 600)}
{prompt(f"cat {org}.md")}
{body}
  <line x1="660" y1="110" x2="660" y2="470" stroke="{HAIRLINE}"/>
{bars()}
  <text x="30" y="540" font-family="{MONO}" font-size="13" fill="{DIM}"># {esc(site)}</text>
</svg>
'''


def main():
    data = collect()
    (ASSETS / "status-panel.svg").write_text(status_panel(data))
    (ASSETS / "now.svg").write_text(now_line(data))
    cards = ASSETS / "cards"
    (cards / "jb-research.svg").write_text(project_card("jb-research", "iOS 27.0.1 → 27.2 patch diffing", "Python · ipsw", data))
    (cards / "sekaipop-omdrop.svg").write_text(project_card("sekaipop-omdrop", "Omdrop plugin for SekaiPop", "QML · JavaScript", data))
    (cards / "lfs-build.svg").write_text(project_card("lfs-build", "yes i am building linux arm from scratch you cant stop me", "Shell", data))
    (cards / "unoq-llm.svg").write_text(project_card("unoq-llm", "Yocto layer for the Arduino UNO Q", "Shell · Yocto", data))
    (cards / "inversionstudios.svg").write_text(org_card(ORG, "Real estate photography · 3D modeling"))


if __name__ == "__main__":
    main()
