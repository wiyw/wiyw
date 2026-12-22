#!/usr/bin/env python3
import base64
import datetime as dt
import html
import json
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
    cell = 14
    name = [
        "██     ██ ██ ██   ██ ██     ██",
        "██     ██ ██ ██   ██ ██     ██",
        "██  █  ██ ██  ██ ██  ██  █  ██",
        "██ ███ ██ ██   ███   ██ ███ ██",
        " ██   ██  ██    █     ██   ██ ",
    ]
    width = 1200
    height = 220
    name_w = len(name[0]) * cell
    x0 = (width - name_w) / 2
    y0 = 62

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
    for _ in range(46):
        x = RNG.randrange(16, width - 16)
        y = RNG.randrange(14, height - 14)
        size = RNG.choice([2, 2, 3, 4])
        color = RNG.choice(star_colors)
        opacity = RNG.choice([0.25, 0.35, 0.5])
        static_stars.append(
            f'  <rect x="{x}" y="{y}" width="{size}" height="{size}" fill="{color}" opacity="{opacity}"/>'
        )
    for _ in range(14):
        x = RNG.randrange(16, width - 16)
        y = RNG.randrange(14, height - 14)
        size = RNG.choice([3, 4, 5])
        color = RNG.choice([INK, BLUE])
        dur = RNG.choice([2.4, 3.2, 4.0, 4.8])
        begin = round(RNG.uniform(0, 4), 1)
        glints.append(
            f'  <g class="motion">\n'
            f'    <rect x="{x}" y="{y}" width="{size}" height="{size}" fill="{color}" opacity="0.2">\n'
            f'      <animate attributeName="opacity" values="0.15;0.95;0.15" dur="{dur}s" begin="{begin}s" repeatCount="indefinite"/>\n'
            f'    </rect>\n'
            f'  </g>'
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-labelledby="ascii-title ascii-desc">
  <title id="ascii-title">wiyw</title>
  <desc id="ascii-desc">The name wiyw in pixel block letters, surrounded by a twinkling star field with a passing shooting star.</desc>
{MOTION_STYLE}
{chr(10).join(static_stars)}
{chr(10).join(glints)}
  <g class="motion">
    <g>
      <animateTransform attributeName="transform" type="translate" values="0 0; -760 120; -760 120" keyTimes="0; 0.28; 1" dur="9s" repeatCount="indefinite"/>
      <rect x="1070" y="34" width="6" height="6" fill="{INK}"/>
      <rect x="1056" y="30" width="4" height="4" fill="{BLUE}" opacity="0.8"/>
      <rect x="1046" y="27" width="3" height="3" fill="{BLUE}" opacity="0.6"/>
      <rect x="1038" y="25" width="2" height="2" fill="{BLUE}" opacity="0.4"/>
    </g>
  </g>
{chr(10).join(letters)}
</svg>
'''


def main():
    data = collect()
    (ASSETS / "ascii.svg").write_text(ascii_hero())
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
