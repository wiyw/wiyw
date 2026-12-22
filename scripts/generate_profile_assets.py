#!/usr/bin/env python3
import base64
import datetime as dt
import html
import json
import math
import os
import random
import subprocess
import urllib.request
from pathlib import Path

USER = "wiyw"
ORG = "InversionStudios"
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONT = "Silkscreen, SF Mono, Menlo, Consolas, monospace"

BG = "#07070d"
SURFACE = "#0f1019"
SURFACE_2 = "#161726"
HAIRLINE = "#22243a"
INK = "#e6e9f5"
BODY = "#a9b1d6"
MUTE = "#828bb0"
DIM = "#565f89"
BLUE = "#7aa2f7"
GREEN = "#9ece6a"
YELLOW = "#e0af68"
RED = "#f7768e"

SHADES = [BLUE, "#7f8cad", "#5d6885", "#454e66", "#2f3547", HAIRLINE]
RNG = random.Random(7)

SPECS = [
    ("os", "macOS · Arch Linux · NixOS"),
    ("wm", "Aqua · Hyprland"),
    ("shell", "zsh + powerlevel10k"),
    ("term", "rex · kitty"),
    ("editor", "nvim · zed"),
    ("langs", "go · python · rust · qml · nix"),
    ("focus", "iOS RE · patch diffing · CVEs"),
    ("now", "jb-research · geohunt · unoq-llm"),
    ("rice", "Tokyo Night, mostly"),
    ("loc", "California, US"),
]

FONT_B64 = base64.b64encode((ASSETS / "fonts" / "silkscreen-400.woff2").read_bytes()).decode()

STYLE = (
    "<style>\n"
    "    @font-face { font-family: 'Silkscreen'; src: url(data:font/woff2;base64,"
    + FONT_B64
    + ") format('woff2'); font-weight: 400; }\n"
    "    .still { display: none; }\n"
    "    @media (prefers-reduced-motion: reduce) {\n"
    "      .motion { display: none; }\n"
    "      .still { display: block; }\n"
    "    }\n"
    "  </style>"
)



MOTION_STYLE = """  <style>
    .still { display: none; }
    @media (prefers-reduced-motion: reduce) {
      .motion { display: none; }
      .still { display: block; }
    }
  </style>"""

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


def clip(value, limit):
    text = str(value)
    if len(text) <= limit:
        return text
    return text[: max(1, limit - 1)] + "…"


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


def graphql(query, variables):
    token = github_token()
    if not token:
        raise RuntimeError("No GitHub token for GraphQL")
    body = json.dumps({"query": query, "variables": variables}).encode()
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "wiyw-profile-generator",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def contributions():
    query = """query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks { contributionDays { date contributionCount } }
          }
        }
      }
    }"""
    payload = graphql(query, {"login": USER})
    calendar = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days = [day for week in calendar["weeks"] for day in week["contributionDays"]]
    return {"total": calendar["totalContributions"], "days": days}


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


def pixel_star(x, y, color=BLUE, size=4):
    cells = [(x, y), (x - size, y), (x + size, y), (x, y - size), (x, y + size)]
    return "\n".join(f'  <rect x="{cx}" y="{cy}" width="{size}" height="{size}" fill="{color}"/>' for cx, cy in cells)


def chrome(title, height):
    return f'''  <rect x="4" y="4" width="1192" height="{height - 8}" rx="6" fill="{BG}" stroke="{HAIRLINE}"/>
  <rect x="4" y="4" width="1192" height="40" rx="6" fill="{SURFACE}"/>
  <rect x="4" y="28" width="1192" height="16" fill="{SURFACE}"/>
  <line x1="4" y1="44" x2="1196" y2="44" stroke="{HAIRLINE}"/>
  <rect x="26" y="20" width="8" height="8" fill="{RED}"/>
  <rect x="48" y="20" width="8" height="8" fill="{YELLOW}"/>
  <rect x="70" y="20" width="8" height="8" fill="{GREEN}"/>
  <text x="600" y="29" text-anchor="middle" font-family="{FONT}" font-size="14" fill="{MUTE}">{esc(title)}</text>'''


def prompt(command, y=84):
    return (
        f'  <text x="30" y="{y}" font-family="{FONT}" font-size="19">'
        f'<tspan fill="{INK}">greyson@mac</tspan><tspan fill="{MUTE}"> ~ </tspan>'
        f'<tspan fill="{GREEN}">%</tspan><tspan fill="{BODY}"> {esc(command)}</tspan></text>'
    )


def row(x, y, label, value, label_width=104, limit=1160, size=17):
    max_chars = max(4, int((limit - x - label_width) / (size * 0.62)))
    return (
        f'  <text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" fill="{MUTE}">{esc(label)}</text>\n'
        f'  <text x="{x + label_width}" y="{y}" font-family="{FONT}" font-size="{size}" fill="{BODY}">{esc(clip(value, max_chars))}</text>'
    )


def scattered_stars(count, top, bottom):
    marks = []
    for _ in range(count):
        x = RNG.randrange(20, 1180)
        y = RNG.randrange(top, bottom)
        size = RNG.choice([1, 1, 1, 2])
        color = RNG.choice([INK, MUTE, BLUE])
        opacity = RNG.choice([0.25, 0.35, 0.5, 0.7])
        marks.append(f'  <rect x="{x}" y="{y}" width="{size}" height="{size}" fill="{color}" opacity="{opacity}"/>')
    return "\n".join(marks)


def hero(data):
    rows = []
    for index, (key, value) in enumerate(SPECS):
        left = index < 5
        rows.append(row(30 if left else 620, 132 + (index % 5) * 38, key, value, limit=600 if left else 1160))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 420" width="1200" height="420" role="img" aria-labelledby="hero-title hero-desc">
  <title id="hero-title">Greyson (wiyw)</title>
  <desc id="hero-desc">Terminal card with machine specs for reverse engineering work on iOS firmware.</desc>
{STYLE}
{chrome("greyson@mac — whoami --verbose", 420)}
{scattered_stars(34, 54, 400)}
{pixel_star(1152, 22)}
{prompt("whoami --verbose")}
{chr(10).join(rows)}
  <line x1="30" y1="330" x2="1170" y2="330" stroke="{HAIRLINE}"/>
  <text x="30" y="368" font-family="{FONT}" font-size="15" fill="{MUTE}"># wiyw.github.io</text>
  <text x="1170" y="368" text-anchor="end" font-family="{FONT}" font-size="15" fill="{DIM}">updated {esc(data["updated"])}</text>
</svg>
'''


def status_panel(data):
    segments = []
    legend = []
    used = 0
    for index, (name, percent) in enumerate(data["languages"]):
        width = min(100 - used, percent)
        if width <= 0:
            break
        segments.append(
            f'  <rect x="{30 + 1140 * used / 100:.1f}" y="252" width="{1140 * width / 100:.1f}" height="12" fill="{SHADES[index % len(SHADES)]}"/>'
        )
        legend.append(f'{esc(name)} {percent}%')
        used += width
    if used < 100:
        segments.append(
            f'  <rect x="{30 + 1140 * used / 100:.1f}" y="252" width="{1140 * (100 - used) / 100:.1f}" height="12" fill="{HAIRLINE}"/>'
        )
    rows = [
        row(30, 136, "followers", data["followers"], label_width=120),
        row(30, 170, "stars", data["stars"], label_width=120),
        row(30, 204, "repos", data["repos"], label_width=120),
        row(30, 238, "commits", f'{data["commits"]} in 30d', label_width=120),
        row(620, 136, "os", "macOS / Arch Linux / NixOS", label_width=90),
        row(620, 170, "based", "California, US", label_width=90),
        row(620, 204, "last commit", data["repository"], label_width=120),
        row(620, 238, "updated", data["updated"], label_width=90),
    ]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 340" width="1200" height="340" role="img" aria-labelledby="status-title status-desc">
  <title id="status-title">GitHub status</title>
  <desc id="status-desc">Terminal panel with followers, stars, repositories, commits, and language mix.</desc>
{STYLE}
{chrome("greyson@mac — status — zsh", 340)}
{prompt("status --all")}
{chr(10).join(rows)}
  <rect x="30" y="252" width="1140" height="12" fill="{SURFACE_2}"/>
{chr(10).join(segments)}
  <text x="30" y="292" font-family="{FONT}" font-size="14" fill="{MUTE}">languages  {" · ".join(legend)}</text>
  <text x="30" y="320" font-family="{FONT}" font-size="13" fill="{DIM}"># auto-generated · refreshes daily</text>
  <rect class="motion" x="1150" y="306" width="10" height="16" fill="{BLUE}">
    <animate attributeName="opacity" values="1;0;1" dur="1.1s" repeatCount="indefinite"/>
  </rect>
  <rect class="still" x="1150" y="306" width="10" height="16" fill="{BLUE}"/>
</svg>
'''


def now_line(data):
    message = clip(data["message"], 54)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 64" width="1200" height="64" role="img" aria-labelledby="now-title now-desc">
  <title id="now-title">Latest activity</title>
  <desc id="now-desc">The most recent public push and how long ago it happened.</desc>
{STYLE}
  <rect x="4" y="4" width="1192" height="56" rx="4" fill="{BG}" stroke="{HAIRLINE}"/>
  <text x="30" y="40" font-family="{FONT}" font-size="16"><tspan fill="{GREEN}">$</tspan><tspan fill="{MUTE}"> now · committed to </tspan><tspan fill="{BODY}">{esc(data["repository"])}</tspan><tspan fill="{MUTE}"> · </tspan><tspan fill="{MUTE}">"{esc(message)}"</tspan><tspan fill="{DIM}"> · {esc(relative_time(data["when"]))}</tspan></text>
</svg>
'''


def project_card(name, about, stack, data):
    rows = [
        row(30, 146, "name", name, limit=650),
        row(30, 188, "about", about, limit=650),
        row(30, 230, "stack", stack, limit=650),
        row(30, 272, "stars", data["repo_stars"].get(name, 0), limit=650),
        row(30, 314, "repo", f"{USER}/{name}", limit=650),
    ]
    widths = [420, 340, 390, 270, 320, 210]
    bars = "\n".join(
        f'  <rect x="700" y="{140 + index * 44}" width="{width}" height="10" fill="{SHADES[index]}"/>'
        for index, width in enumerate(widths)
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 600" width="1200" height="600" role="img" aria-labelledby="card-title card-desc">
  <title id="card-title">{esc(name)}</title>
  <desc id="card-desc">{esc(about)}</desc>
{STYLE}
{chrome(f"greyson@mac — {name} — zsh", 600)}
{scattered_stars(26, 54, 580)}
{pixel_star(1152, 22)}
{prompt(f"cat {name}.md")}
{chr(10).join(rows)}
  <line x1="660" y1="110" x2="660" y2="500" stroke="{HAIRLINE}"/>
{bars}
  <text x="30" y="556" font-family="{FONT}" font-size="13" fill="{DIM}"># auto-generated · refreshes daily</text>
</svg>
'''


def org_card(org, about):
    data = api(f"orgs/{org}")
    site = data.get("blog") or ""
    rows = [
        row(30, 146, "name", data.get("name") or org, limit=650),
        row(30, 188, "about", about, limit=650),
        row(30, 230, "site", site, limit=650),
        row(30, 272, "repos", data.get("public_repos", 0), limit=650),
        row(30, 314, "org", data.get("login") or org, limit=650),
    ]
    widths = [420, 340, 390, 270, 320, 210]
    bars = "\n".join(
        f'  <rect x="700" y="{140 + index * 44}" width="{width}" height="10" fill="{SHADES[index]}"/>'
        for index, width in enumerate(widths)
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 600" width="1200" height="600" role="img" aria-labelledby="card-title card-desc">
  <title id="card-title">{esc(org)}</title>
  <desc id="card-desc">{esc(about)}</desc>
{STYLE}
{chrome(f"greyson@mac — {org} — zsh", 600)}
{scattered_stars(26, 54, 580)}
{pixel_star(1152, 22)}
{prompt(f"cat {org}.md")}
{chr(10).join(rows)}
  <line x1="660" y1="110" x2="660" y2="500" stroke="{HAIRLINE}"/>
{bars}
  <text x="30" y="556" font-family="{FONT}" font-size="13" fill="{DIM}"># {esc(site)}</text>
</svg>
'''


def ascii_hero():
    width, height = 1200, 320
    cell = 14
    name = [
        "██     ██ ██ ██   ██ ██     ██",
        "██     ██ ██ ██   ██ ██     ██",
        "██  █  ██ ██  ██ ██  ██  █  ██",
        "██ ███ ██ ██   ███   ██ ███ ██",
        " ██   ██  ██    █     ██   ██ ",
    ]
    name_w = len(name[0]) * cell
    x0 = (width - name_w) / 2
    y0 = 92

    letters = []
    for row, line in enumerate(name):
        for col, ch in enumerate(line):
            if ch == "█":
                letters.append(
                    f'  <rect x="{x0 + col * cell:.0f}" y="{y0 + row * cell}" width="{cell}" height="{cell}" fill="{INK}"/>'
                )

    star_colors = [INK, MUTE, BLUE, BODY]
    static_stars = []
    glints = []
    for _ in range(64):
        x = RNG.randrange(16, width - 16)
        y = RNG.randrange(14, height - 14)
        size = RNG.choice([2, 2, 3, 4])
        color = RNG.choice(star_colors)
        opacity = RNG.choice([0.2, 0.3, 0.45])
        static_stars.append(f'  <rect x="{x}" y="{y}" width="{size}" height="{size}" fill="{color}" opacity="{opacity}"/>')
    for _ in range(18):
        x = RNG.randrange(16, width - 16)
        y = RNG.randrange(14, height - 14)
        size = RNG.choice([3, 4, 5])
        color = RNG.choice([INK, BLUE])
        dur = RNG.choice([2.4, 3.2, 4.0, 4.8])
        begin = round(RNG.uniform(0, 5), 1)
        glints.append(
            f'  <g class="motion">\n'
            f'    <rect x="{x}" y="{y}" width="{size}" height="{size}" fill="{color}" opacity="0.2">\n'
            f'      <animate attributeName="opacity" values="0.15;0.95;0.15" dur="{dur}s" begin="{begin}s" repeatCount="indefinite"/>\n'
            f'    </rect>\n'
            f'  </g>'
        )

    planet = []
    px, py, radius = 1030, 244, 46
    step = 4
    ramp = [SURFACE, "#1a2450", "#2b3a74", "#44589e", "#6b82c4", "#9ab8ff"]
    for dy in range(-radius + step, radius, step):
        sy = dy + step / 2
        half = int((radius * radius - sy * sy) ** 0.5)
        runs = []
        current = None
        start = 0
        for dx in range(-half, half + 1, step):
            sx = dx + step / 2
            nz = max(0.0, 1 - (sx * sx + sy * sy) / (radius * radius)) ** 0.5
            light = max(0.0, (sx / radius) * -0.5 + (sy / radius) * -0.55 + nz * 0.67)
            band = 0.5 + 0.5 * math.sin(sy * 0.22)
            level = round(min(1.0, band * 0.3 + light * 0.75) * (len(ramp) - 1))
            if current is None:
                current, start = level, dx
            elif level != current:
                runs.append((start, dx - step, current))
                current, start = level, dx
        if current is not None:
            runs.append((start, half, current))
        for run_start, run_end, level in runs:
            if run_end <= run_start:
                continue
            planet.append(
                f'  <rect x="{px + run_start}" y="{py + dy}" width="{run_end - run_start}" height="{step}" fill="{ramp[level]}"/>'
            )

    motion = f'''  <g class="motion">
    <g>
      <animateMotion dur="16s" repeatCount="indefinite" path="M {px - 86},{py} a 86 30 0 1 0 172 0 a 86 30 0 1 0 -172 0"/>
      <rect x="-4" y="-4" width="8" height="8" fill="{BODY}"/>
      <rect x="-4" y="-4" width="3" height="3" fill="{INK}"/>
    </g>
  </g>
  <g class="motion">
    <g>
      <animateTransform attributeName="transform" type="translate" values="0 0; -1380 70" dur="28s" repeatCount="indefinite"/>
      <rect x="1158" y="44" width="12" height="6" fill="{MUTE}"/>
      <rect x="1150" y="42" width="5" height="10" fill="{BLUE}"/>
      <rect x="1173" y="42" width="5" height="10" fill="{BLUE}"/>
      <rect x="1170" y="45" width="2" height="2" fill="{RED}">
        <animate attributeName="opacity" values="1;0;1" dur="1.2s" repeatCount="indefinite"/>
      </rect>
    </g>
  </g>
  <g class="motion">
    <g>
      <animateTransform attributeName="transform" type="translate" values="0 0; -900 150; -900 150" keyTimes="0; 0.3; 1" dur="11s" repeatCount="indefinite"/>
      <rect x="1050" y="30" width="6" height="6" fill="{INK}"/>
      <rect x="1038" y="27" width="4" height="4" fill="{BLUE}" opacity="0.8"/>
      <rect x="1029" y="25" width="3" height="3" fill="{BLUE}" opacity="0.6"/>
      <rect x="1022" y="23" width="2" height="2" fill="{BLUE}" opacity="0.4"/>
    </g>
  </g>
  <g class="motion">
    <g>
      <animateTransform attributeName="transform" type="translate" values="0 0; -700 120; -700 120" keyTimes="0; 0.22; 1" dur="17s" begin="6s" repeatCount="indefinite"/>
      <rect x="980" y="200" width="5" height="5" fill="{INK}"/>
      <rect x="969" y="197" width="3" height="3" fill="{BLUE}" opacity="0.7"/>
      <rect x="961" y="195" width="2" height="2" fill="{BLUE}" opacity="0.5"/>
    </g>
  </g>'''

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-labelledby="ascii-title ascii-desc">
  <title id="ascii-title">wiyw</title>
  <desc id="ascii-desc">The name wiyw in pixel block letters in a deep-space scene with a ringed-out planet, an orbiting moon, a passing satellite and shooting stars.</desc>
{MOTION_STYLE}
{chr(10).join(static_stars)}
{chr(10).join(glints)}
{motion}
{chr(10).join(planet)}
{chr(10).join(letters)}
</svg>
'''

def constellation(data):
    cell = 16
    gap = 2
    step = cell + gap
    days = data["days"]
    weeks = (len(days) + 6) // 7
    x0 = (1200 - weeks * step) / 2
    y0 = 96
    ramp = [SURFACE_2, "#2b3a74", "#44589e", "#6b82c4", "#9ab8ff", YELLOW]

    marks = []
    glints = []
    for index, day in enumerate(days):
        count = day["contributionCount"]
        x = x0 + (index // 7) * step
        y = y0 + (index % 7) * step
        if count == 0:
            marks.append(f'  <rect x="{x:.0f}" y="{y:.0f}" width="4" height="4" fill="{SURFACE_2}"/>')
            continue
        level = 1 if count <= 2 else 2 if count <= 5 else 3 if count <= 10 else 4 if count <= 20 else 5
        size = round(8 + min(count, 20) / 20 * 8)
        offset = (cell - size) / 2
        color = ramp[level]
        marks.append(
            f'  <rect x="{x + offset:.0f}" y="{y + offset:.0f}" width="{size}" height="{size}" fill="{color}"/>'
        )
        if count >= 8:
            begin = round(RNG.uniform(0, 6), 1)
            dur = RNG.choice([2.4, 3.2, 4.0])
            glints.append(
                f'  <g class="motion">\n'
                f'    <rect x="{x + offset:.0f}" y="{y + offset:.0f}" width="{size}" height="{size}" fill="{INK}" opacity="0">\n'
                f'      <animate attributeName="opacity" values="0;0.75;0" dur="{dur}s" begin="{begin}s" repeatCount="indefinite"/>\n'
                f'    </rect>\n'
                f'  </g>'
            )

    legend_y = y0 + 7 * step + 34
    legend = [f'  <text x="{x0:.0f}" y="{legend_y}" font-family="{FONT}" font-size="14" fill="{MUTE}">less</text>']
    for index, color in enumerate(ramp):
        legend.append(f'  <rect x="{x0 + 54 + index * 18}" y="{legend_y - 11}" width="10" height="10" fill="{color}"/>')
    legend.append(
        f'  <text x="{x0 + 54 + len(ramp) * 18 + 6}" y="{legend_y}" font-family="{FONT}" font-size="14" fill="{MUTE}">more</text>'
    )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 300" width="1200" height="300" role="img" aria-labelledby="con-title con-desc">
  <title id="con-title">Contribution constellation</title>
  <desc id="con-desc">The last year of GitHub contributions as a pixel star map, {data["total"]} in total.</desc>
{STYLE}
{chrome("greyson@mac — constellation — zsh", 300)}
{prompt("contributions --year")}
{chr(10).join(marks)}
{chr(10).join(glints)}
{chr(10).join(legend)}
  <text x="1170" y="{legend_y}" text-anchor="end" font-family="{FONT}" font-size="14" fill="{BODY}">{data["total"]} contributions</text>
  <text x="30" y="282" font-family="{FONT}" font-size="13" fill="{DIM}"># contribution calendar · auto-generated</text>
</svg>
'''


def main():
    data = collect()
    (ASSETS / "ascii.svg").write_text(ascii_hero())
    try:
        (ASSETS / "constellation.svg").write_text(constellation(contributions()))
    except Exception:
        pass
    (ASSETS / "hero.svg").write_text(hero(data))
    (ASSETS / "status-panel.svg").write_text(status_panel(data))
    (ASSETS / "now.svg").write_text(now_line(data))
    cards = ASSETS / "cards"
    (cards / "jb-research.svg").write_text(project_card("jb-research", "iOS 27.0.1 → 27.2 patch diffing", "Python · ipsw", data))
    (cards / "sekaipop-omdrop.svg").write_text(project_card("sekaipop-omdrop", "Omdrop plugin for SekaiPop", "QML · JavaScript", data))
    (cards / "lfs-build.svg").write_text(project_card("lfs-build", "linux arm from scratch", "Shell", data))
    (cards / "unoq-llm.svg").write_text(project_card("unoq-llm", "Yocto layer for the Arduino UNO Q", "Shell · Yocto", data))
    (cards / "inversionstudios.svg").write_text(org_card(ORG, "Real estate photography · 3D modeling"))


if __name__ == "__main__":
    main()
