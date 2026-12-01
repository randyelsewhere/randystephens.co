#!/usr/bin/env python3
"""Builds the static randystephens.co site from content/ into dist/.

Run:  python3 build.py
Output is plain HTML/CSS/JS in dist/, ready for Cloudflare Pages.
"""
import hashlib, html, re, shutil
from pathlib import Path
import markdown
from PIL import Image

ROOT = Path(__file__).parent
CONTENT = ROOT / "content"
SRC = ROOT / "src"
IMG_SRC = ROOT / "images"
DIST = ROOT / "dist"
SITE = "https://randystephens.co"

# Contact form: paste your Web3Forms access key here (see README).
FORM_ACCESS_KEY = "e0322c97-7bfa-4b1e-a988-d57bbcbb06d2"

MD = lambda s: markdown.markdown(s, extensions=["smarty"])


def md_inline(s):
    out = MD(s.strip())
    return re.sub(r"^<p>(.*)</p>$", r"\1", out, flags=re.S)


def esc(s):
    return html.escape(s, quote=True)


def front_matter(text):
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    meta = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip()
    return meta, m.group(2)


# ---------- images ----------
IMG_INFO = {}


def img_dims(name):
    if name not in IMG_INFO:
        with Image.open(IMG_SRC / name) as im:
            IMG_INFO[name] = im.size
    return IMG_INFO[name]


def img_tag(name, alt, folder="rainier", cls=""):
    w, h = img_dims(name)
    src = f"/assets/img/{folder}/{name}"
    c = f' class="{cls}"' if cls else ""
    return (f'<img src="{src}" alt="{esc(alt)}" width="{w}" height="{h}" '
            f'loading="lazy" decoding="async"{c}>')


# ---------- custom blocks ----------
def render_block(kind, body, ctx):
    lines = [l for l in body.strip().splitlines() if l.strip()]
    if kind == "stats":
        items = []
        for l in lines:
            t, _, d = l.partition("|")
            items.append(f'<div class="stat"><h3>{md_inline(t)}</h3><p>{md_inline(d)}</p></div>')
        return '<div class="stats">' + "".join(items) + "</div>"
    if kind == "work":
        items = []
        for l in lines:
            label, title, desc = [p.strip() for p in l.split("|", 2)]
            items.append(f'<article class="work"><p class="eyebrow">{esc(label)}</p>'
                         f'<h3>{md_inline(title)}</h3><p>{md_inline(desc)}</p></article>')
        return '<div class="works">' + "".join(items) + "</div>"
    if kind == "duo":
        items = []
        for l in lines:
            label, title, desc = [p.strip() for p in l.split("|", 2)]
            body_html = MD(desc.replace("\\n", "\n"))
            items.append(f'<div class="duo-item"><p class="eyebrow">{esc(label)}</p>'
                         f'<h3>{md_inline(title)}</h3>{body_html}</div>')
        return '<div class="duo">' + "".join(items) + "</div>"
    if kind == "mantra":
        return '<p class="mantra">' + "<br>".join(md_inline(l) for l in lines) + "</p>"
    if kind in ("testimonial", "quote"):
        cite = ""
        if lines and lines[-1].startswith("—"):
            cite = f'<figcaption>{md_inline(lines[-1])}</figcaption>'
            lines = lines[:-1]
        paras = "".join(f"<p>{md_inline(l)}</p>" for l in lines)
        cls = "testimonial" if kind == "testimonial" else "quote"
        return f'<figure class="{cls}"><blockquote>{paras}</blockquote>{cite}</figure>'
    if kind == "portrait":
        return ('<img class="portrait" src="/assets/img/rstephens-profile.webp" '
                'alt="Randy Stephens" width="800" height="800" loading="lazy">')
    if kind == "cta":
        text, _, href = body.partition("|")
        return (f'<p class="cta"><a href="{esc(href.strip())}">{md_inline(text)}'
                f'<span aria-hidden="true"> →</span></a></p>')
    if kind == "gallery":
        files, _, caption = body.partition("|")
        names = [f.strip() for f in files.split(",") if f.strip()]
        alt_base = caption.strip() or "Mt. Rainier climb, August 2012"
        figs = []
        for i, n in enumerate(names):
            ctx.setdefault("gallery_count", 0)
            ctx["gallery_count"] += 1
            w, h = img_dims(n)
            orient = "tall" if h > w else "wide"
            alt = alt_base if len(names) == 1 else f"{alt_base} ({i + 1} of {len(names)})"
            figs.append(f'<a class="shot {orient}" href="/assets/img/rainier/{n}" data-lightbox>'
                        f'{img_tag(n, alt)}</a>')
        cap = f"<figcaption>{esc(caption.strip())}</figcaption>" if caption.strip() else ""
        single = " single" if len(names) == 1 else ""
        return f'<figure class="gallery{single} n{len(names)}">{"".join(figs)}{cap}</figure>'
    raise ValueError(kind)


def render_body(src, ctx):
    blocks = {}

    def stash(h):
        key = f"BLOCK{len(blocks)}X"
        blocks[key] = h
        return f"\n\n{key}\n\n"

    # [[kind args]] or multi-line [[kind\n...\n]]
    def repl(m):
        kind, rest = m.group(1), m.group(2) or ""
        return stash(render_block(kind, rest, ctx))

    src = re.sub(r"\[\[(\w+)[ \n]?(.*?)\]\]", repl, src, flags=re.S)
    src = re.sub(r"^\^\^ (.+)$", lambda m: stash(f'<p class="eyebrow">{esc(m.group(1))}</p>'), src, flags=re.M)
    src = re.sub(r"^>> (.+)$", lambda m: stash(f'<blockquote class="pull"><p>{md_inline(m.group(1))}</p></blockquote>'), src, flags=re.M)
    out = MD(src)
    for k, v in blocks.items():
        out = out.replace(f"<p>{k}</p>", v).replace(k, v)
    return out


# ---------- layout ----------
NAV = [("/before-the-boardroom", "Before the Boardroom"), ("/about", "About"), ("/perspectives", "Perspectives")]


ASSET_V = {}


def asset(path):
    """Versioned URL so long browser caching never serves a stale file."""
    if path not in ASSET_V:
        ASSET_V[path] = hashlib.sha256((SRC / path.lstrip("/")).read_bytes()).hexdigest()[:10]
    return f"{path}?v={ASSET_V[path]}"


def page(meta, inner, path, body_class="", og_image="/assets/img/rstephens-profile.webp"):
    title = meta.get("seo_title") or meta["title"]
    desc = meta.get("description", "")
    nav = "".join(
        f'<a href="{h}"{" aria-current=\"page\"" if path == h or path.startswith(h + "/") else ""}>{t}</a>'
        for h, t in NAV)
    canonical = SITE + (path if path != "/" else "/")
    key = FORM_ACCESS_KEY
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{canonical}">
<meta property="og:type" content="{"article" if body_class == "post" else "website"}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{SITE}{og_image}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.ico" sizes="32x32">
<link rel="icon" href="/favicon.png" type="image/png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preload" href="/assets/fonts/newsreader.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/inter.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{asset('/assets/site.css')}">
</head>
<body class="{body_class}">
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="/">Randy Stephens</a>
    <nav class="nav" aria-label="Main">{nav}</nav>
    <a class="btn btn-small" href="#contact">Let's Connect</a>
  </div>
</header>
<main id="main">
{inner}
</main>
<footer class="site-footer" id="contact">
  <div class="wrap footer-grid">
    <div class="footer-intro">
      <p class="eyebrow">Let's Connect</p>
      <h2>Let's talk</h2>
      <p>If you're working through something that needs clearer direction before it scales, I'm open to a conversation. Whether it's a role worth exploring, a challenge worth framing, or a question worth asking: I'm listening.</p>
    </div>
    <form class="contact" action="https://api.web3forms.com/submit" method="POST" data-contact>
      <input type="hidden" name="access_key" value="{key}">
      <input type="hidden" name="subject" value="New message from randystephens.co">
      <input type="checkbox" name="botcheck" class="hp" tabindex="-1" autocomplete="off" aria-hidden="true">
      <div class="row2">
        <label><span>First name</span><input name="first_name" autocomplete="given-name"></label>
        <label><span>Last name</span><input name="last_name" autocomplete="family-name"></label>
      </div>
      <label><span>Email <span class="req">(required)</span></span><input type="email" name="email" required autocomplete="email"></label>
      <label><span>Your organization</span><input name="organization" autocomplete="organization"></label>
      <label><span>What's on your mind <span class="req">(required)</span></span><textarea name="message" rows="5" required placeholder="A role, a challenge, a question. Start here."></textarea></label>
      <button class="btn" type="submit">Send</button>
      <p class="form-status" role="status" aria-live="polite"></p>
    </form>
  </div>
  <div class="wrap colophon">
    <p>© 2026 Randy Stephens</p>
    <p><a href="#main">Back to top<span aria-hidden="true"> ↑</span></a></p>
  </div>
</footer>
<dialog class="lightbox" aria-label="Photo viewer"><button class="lb-close" aria-label="Close">×</button><img alt=""></dialog>
<script src="{asset('/assets/site.js')}" defer></script>
</body>
</html>
"""


def sections_layout(body_src, ctx):
    parts = re.split(r"^===(\w*)\s*$", body_src, flags=re.M)
    # parts: [first, tag1, sec1, tag2, sec2, ...]
    chunks = [("", parts[0])] + [(parts[i], parts[i + 1]) for i in range(1, len(parts), 2)]
    out = []
    for n, (tag, chunk) in enumerate(chunks):
        h = render_body(chunk, ctx)
        if n == 0:
            out.append(f'<section class="hero"><div class="wrap">{h}</div></section>')
        elif tag == "closing":
            out.append(f'<section class="closing"><div class="wrap closing-inner">{h}</div></section>')
        else:
            m = re.match(r'\s*(<p class="eyebrow">.*?</p>)?\s*(<h2>.*?</h2>)(.*)$', h, re.S)
            if m:
                head = (m.group(1) or "") + m.group(2)
                rest = m.group(3)
                out.append(f'<section class="band"><div class="wrap band-grid"><div class="band-head">{head}</div>'
                           f'<div class="band-body">{rest}</div></div></section>')
            else:
                out.append(f'<section class="band"><div class="wrap">{h}</div></section>')
    return "\n".join(out)


def write(path, text):
    p = DIST / path.lstrip("/")
    if not p.suffix:
        p = p / "index.html"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def build():
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    shutil.copytree(SRC / "assets", DIST / "assets")
    for f in (SRC / "root").iterdir():
        shutil.copy(f, DIST / f.name)
    # images
    (DIST / "assets/img/rainier").mkdir(parents=True)
    for f in IMG_SRC.glob("44*.webp"):
        shutil.copy(f, DIST / "assets/img/rainier" / f.name)
    shutil.copy(IMG_SRC / "rstephens-profile.webp", DIST / "assets/img/rstephens-profile.webp")
    fav = Image.open(IMG_SRC / "favicon.webp").convert("RGBA")
    fav.resize((32, 32), Image.LANCZOS).save(DIST / "favicon.png")
    fav.save(DIST / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    bg = Image.new("RGBA", (180, 180), (246, 244, 239, 255))
    bg.alpha_composite(fav.resize((180, 180), Image.LANCZOS))
    bg.convert("RGB").save(DIST / "apple-touch-icon.png")

    urls = []
    ctx = {}
    # main pages
    for name in ["index", "before-the-boardroom", "about"]:
        meta, body = front_matter((CONTENT / f"{name}.md").read_text())
        path = meta["path"]
        if meta["layout"] == "sections":
            inner = sections_layout(body, ctx)
            cls = "home" if name == "index" else "story"
        else:
            h = render_body(body, ctx)
            inner = (f'<section class="about-page"><div class="wrap about-grid">'
                     f'{render_block("portrait", "", ctx)}<div class="about-body">{h}</div></div></section>')
            cls = "about"
        write(path, page(meta, inner, path, cls))
        urls.append(path)

    # posts
    posts = []
    for f in (CONTENT / "perspectives").glob("*.md"):
        meta, body = front_matter(f.read_text())
        meta["slug"] = f.stem
        meta["body"] = body
        posts.append(meta)
    posts.sort(key=lambda m: int(m["order"]))
    for i, m in enumerate(posts):
        path = f"/perspectives/{m['slug']}"
        h = render_body(m["body"], ctx)
        prev_p = posts[i - 1] if i > 0 else None
        next_p = posts[i + 1] if i + 1 < len(posts) else None
        pager = '<nav class="pager" aria-label="More perspectives">'
        pager += (f'<a class="prev" href="/perspectives/{prev_p["slug"]}"><span>Previous</span>{esc(prev_p["title"])}</a>'
                  if prev_p else "<span></span>")
        pager += (f'<a class="next" href="/perspectives/{next_p["slug"]}"><span>Next</span>{esc(next_p["title"])}</a>'
                  if next_p else "<span></span>")
        pager += "</nav>"
        inner = f"""<article class="post wrap-narrow">
<p class="eyebrow"><a href="/perspectives">Perspectives</a></p>
<h1>{md_inline(m['title'])}</h1>
<p class="dek">{md_inline(m['dek'])}</p>
<div class="post-body">{h}</div>
{pager}
</article>"""
        meta = {"title": m["title"], "seo_title": m["seo_title"], "description": m["excerpt"]}
        og = f"/assets/img/rainier/{m['image']}" if m.get("image") else "/assets/img/rstephens-profile.webp"
        write(path, page(meta, inner, path, "post", og))
        urls.append(path)

    # index
    items = "".join(
        f'<li><a href="/perspectives/{m["slug"]}"><h2>{md_inline(m["title"])}</h2>'
        f'<p>{md_inline(m["excerpt"])}</p><span class="more">Read<span aria-hidden="true"> →</span></span></a></li>'
        for m in posts)
    inner = f"""<section class="hero hero-index"><div class="wrap">
<p class="eyebrow">Perspectives</p>
<h1>Curious about most things. Certain about far fewer.</h1>
<p class="lede">On work, place, people, and the kind of experiences that change how you see all three.</p>
</div></section>
<section class="index"><div class="wrap"><ol class="post-list">{items}</ol></div></section>"""
    meta = {"title": "Perspectives", "seo_title": "Perspectives on Work, Culture & Experience | Randy Stephens",
            "description": "On work, place, people, and the kind of experiences that change how you see all three."}
    write("/perspectives", page(meta, inner, "/perspectives", "index-page"))
    urls.append("/perspectives")

    # 404
    inner = """<section class="hero"><div class="wrap"><p class="eyebrow">404</p>
<h1>This page took a different route.</h1><p class="lede">It may have moved, or it never existed.</p>
<p class="cta"><a href="/">Back to the start<span aria-hidden="true"> →</span></a></p></div></section>"""
    (DIST / "404.html").write_text(page({"title": "Page not found — Randy Stephens", "description": "This page may have moved, or it never existed."}, inner, "/404"))

    # sitemap
    sm = "".join(f"<url><loc>{SITE}{u if u != '/' else '/'}</loc></url>" for u in urls)
    (DIST / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>')
    print(f"Built {len(urls)} pages into {DIST}")


if __name__ == "__main__":
    build()
