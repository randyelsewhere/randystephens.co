#!/usr/bin/env python3
"""site-check: run after build.py. Fails (exit 1) if anything below is off.

- every internal link and image points at a real file; every redirect lands on a real page
- no image over 500 KB; no image in images/ that no page uses
- every page has a title and a meta description; no page loads anything from another site
- _headers still carries the security headers
- no junk committed (built site, .DS_Store, editor folders)
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
MAX_IMAGE = 500 * 1024
ALLOWED_EXTERNAL = ("https://api.web3forms.com/",)
REQUIRED_HEADERS = ("Content-Security-Policy", "Strict-Transport-Security", "X-Content-Type-Options",
                    "Referrer-Policy", "Permissions-Policy")

problems = []


def fail(msg):
    problems.append(msg)


def exists(url_path):
    p = DIST / url_path.lstrip("/")
    return p.is_file() or (p / "index.html").is_file()


if not DIST.is_dir():
    sys.exit("dist/ is missing: run build.py first")

pages = sorted(DIST.rglob("*.html"))
used_images = set()
for f in pages:
    rel = f.relative_to(DIST)
    html = f.read_text(encoding="utf-8")
    if not re.search(r"<title>[^<]+</title>", html):
        fail(f"{rel}: missing <title>")
    if not re.search(r'<meta name="description" content="[^"]+"', html):
        fail(f"{rel}: missing meta description")
    for attr, url in re.findall(r'(href|src|action)="([^"]+)"', html):
        url = url.split("#")[0].split("?")[0]
        if not url or url.startswith(("mailto:", "tel:")):
            continue
        if url.startswith(("http://", "https://", "//")):
            # links out to other sites are fine; loading or sending to them is not, unless allowed
            if attr in ("src", "action") and not url.startswith(ALLOWED_EXTERNAL):
                fail(f"{rel}: loads from another site: {url}")
            continue
        if not exists(url):
            fail(f"{rel}: broken link {url}")
        if "/assets/img/" in url:
            used_images.add(Path(url).name)

for img in (ROOT / "images").glob("*"):
    if img.name.startswith("."):
        continue
    if img.stat().st_size > MAX_IMAGE:
        fail(f"images/{img.name}: {img.stat().st_size // 1024} KB, over the 500 KB limit")
    if img.name not in used_images and img.name != "favicon.webp":
        fail(f"images/{img.name}: not used on any page")

redirects = ROOT / "src/root/_redirects"
for line in redirects.read_text().splitlines():
    parts = line.split()
    if len(parts) >= 2 and not line.startswith("#") and not exists(parts[1]):
        fail(f"_redirects: {parts[0]} points at missing page {parts[1]}")

headers = (ROOT / "src/root/_headers").read_text()
for h in REQUIRED_HEADERS:
    if h + ":" not in headers:
        fail(f"_headers: missing {h}")

try:
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    for t in tracked:
        if t.startswith(("dist/", "node_modules/", "preview/", ".vscode/", ".idea/")) or t.endswith(".DS_Store"):
            fail(f"junk committed: {t}")
except (FileNotFoundError, subprocess.CalledProcessError):
    pass

if problems:
    print("site-check found problems:")
    for p in problems:
        print("  -", p)
    sys.exit(1)
print(f"site-check passed: {len(pages)} pages, {len(used_images)} images, all links good")
