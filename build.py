#!/usr/bin/env python3
"""
ENERiD Insights — static site builder.

Reads Markdown files from posts/ and writes the whole site:
    index.html, category/*.html, posts/*.html, about.html, contact.html,
    privacy-policy.html, terms.html, book.html, 404.html, sitemap.xml,
    feed.xml, robots.txt, ads.txt

Run from this directory:  python3 build.py
"""

import hashlib
import html
import json
import os
import re
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.abspath(__file__))
POSTS_DIR = os.path.join(ROOT, "posts")

SITE_URL = "https://enerid.net"
SITE_NAME = "ENERiD Insights"

# Google AdSense (account fkrwn812@gmail.com, publisher pub-7472949243807688)
ADSENSE_PUB = "pub-7472949243807688"
ADSENSE_CLIENT = "ca-" + ADSENSE_PUB
ADSENSE_ADS_TXT = "google.com, %s, DIRECT, f08c47fec0942fa0\n" % ADSENSE_PUB
ADSENSE_HEAD = (
    '<meta name="google-adsense-account" content="%s">\n'
    '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=%s" crossorigin="anonymous"></script>\n'
    % (ADSENSE_CLIENT, ADSENSE_CLIENT)
)
TAGLINE = "Global Solar, Clean Energy &amp; Policy Intelligence"

CATEGORIES = [
    ("solar", "Solar &amp; Tech",
     "Modules, inverters, storage and the economics of building solar."),
    ("policy", "Policy &amp; Grid",
     "Regulation, markets, transmission and the rules that decide project returns."),
    ("ppa", "PPA &amp; RE100",
     "Corporate procurement, contracts and the route to clean power."),
    ("global", "Global Brief",
     "Project and market briefings from Korea and beyond."),
]
CAT_MAP = {slug: name for slug, name, _ in CATEGORIES}
CAT_DESC = {slug: desc for slug, _, desc in CATEGORIES}

# Solar After the Boom — Kindle eBook (live on Amazon since 20 December 2026)
BOOK_TITLE = "Solar After the Boom"
BOOK_SUBTITLE = ("What 2027 Means for Solar Prices, Policy, Batteries and Power Contracts "
                 "&mdash; A Global Market Brief for Developers, Owners and Investors")
BOOK_SUBTITLE_PLAIN = ("What 2027 Means for Solar Prices, Policy, Batteries and Power Contracts")
BOOK_AUTHOR = "ENERiD Insights"
BOOK_ASIN = "B0HX1MCNFP"
BOOK_AMAZON_URL = "https://www.amazon.com/dp/B0HX1MCNFP"
BOOK_PRICE = "$6.99"
BOOK_COVER = "assets/images/solar-after-the-boom-cover.jpg"


def _asset_version(name):
    """Short content hash, so a changed stylesheet is never served from cache."""
    with open(os.path.join(ROOT, "assets", name), "rb") as fh:
        return hashlib.sha1(fh.read()).hexdigest()[:8]


CSS_VERSION = _asset_version("style.css")


# --------------------------------------------------------------------------
# Front matter and Markdown
# --------------------------------------------------------------------------

def parse_front_matter(text):
    meta, body = {}, text
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            block = text[3:end].strip("\n")
            body = text[end + 4:].lstrip("\n")
            key = None
            for line in block.splitlines():
                if not line.strip():
                    continue
                if line.startswith("  ") and line.strip().startswith("- ") and key:
                    if not isinstance(meta.get(key), list):
                        meta[key] = []
                    meta[key].append(line.strip()[2:].strip().strip('"'))
                elif ":" in line:
                    key, value = line.split(":", 1)
                    key = key.strip()
                    value = value.strip().strip('"')
                    meta[key] = value
    return meta, body


def inline(text):
    t = html.escape(text, quote=False)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)",
               lambda m: '<a href="%s">%s</a>' % (m.group(2), m.group(1)), t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    return t


def markdown(text):
    out, lines, i = [], text.split("\n"), 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # ::: note Title  ...  :::
        if stripped.startswith("::: note"):
            label = stripped[len("::: note"):].strip()
            block, i = [], i + 1
            while i < len(lines) and lines[i].strip() != ":::":
                block.append(lines[i])
                i += 1
            i += 1
            inner = markdown("\n".join(block))
            out.append('<aside class="note"><p class="note-label">%s</p>%s</aside>'
                       % (inline(label), inner))
            continue

        # table
        if stripped.startswith("|") and i + 1 < len(lines) and re.match(
                r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
            rows, i = [], i
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                rows.append(cells)
                i += 1
            head, body_rows = rows[0], rows[2:]
            t = ['<table><thead><tr>']
            t += ["<th>%s</th>" % inline(c) for c in head]
            t.append("</tr></thead><tbody>")
            for r in body_rows:
                t.append("<tr>" + "".join("<td>%s</td>" % inline(c) for c in r) + "</tr>")
            t.append("</tbody></table>")
            out.append("".join(t))
            continue

        # headings
        m = re.match(r"^(#{2,4})\s+(.*)$", stripped)
        if m:
            level = len(m.group(1))
            out.append("<h%d>%s</h%d>" % (level, inline(m.group(2)), level))
            i += 1
            continue

        # blockquote
        if stripped.startswith("> "):
            block = []
            while i < len(lines) and lines[i].strip().startswith("> "):
                block.append(lines[i].strip()[2:])
                i += 1
            out.append('<blockquote><p>%s</p></blockquote>'
                       % inline(" ".join(block)))
            continue

        # unordered list
        if re.match(r"^[-*]\s+", stripped):
            items = []
            while i < len(lines) and re.match(r"^[-*]\s+", lines[i].strip()):
                items.append(inline(re.sub(r"^[-*]\s+", "", lines[i].strip())))
                i += 1
            out.append("<ul>" + "".join("<li>%s</li>" % x for x in items) + "</ul>")
            continue

        # ordered list
        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < len(lines) and re.match(r"^\d+\.\s+", lines[i].strip()):
                items.append(inline(re.sub(r"^\d+\.\s+", "", lines[i].strip())))
                i += 1
            out.append("<ol>" + "".join("<li>%s</li>" % x for x in items) + "</ol>")
            continue

        # horizontal rule
        if stripped in ("---", "***"):
            out.append('<hr class="rule">')
            i += 1
            continue

        # paragraph
        para = [stripped]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(
                r"^(#{2,4}\s|[-*]\s|\d+\.\s|\||> |::: |---$|\*\*\*$)", lines[i].strip()):
            para.append(lines[i].strip())
            i += 1
        out.append("<p>%s</p>" % inline(" ".join(para)))

    return "\n".join(out)


# --------------------------------------------------------------------------
# Content
# --------------------------------------------------------------------------

def load_posts():
    posts = []
    for name in sorted(os.listdir(POSTS_DIR)):
        if not name.endswith(".md"):
            continue
        with open(os.path.join(POSTS_DIR, name), encoding="utf-8") as f:
            meta, body = parse_front_matter(f.read())
        post = {
            "title": meta.get("title", ""),
            "slug": meta.get("slug", name[:-3]),
            "category": meta.get("category", "global"),
            "date": meta.get("date", "2026-12-11"),
            "dek": meta.get("dek", ""),
            "author": meta.get("author", "ENERiD Editorial Desk"),
            "featured": str(meta.get("featured", "")).lower() == "true",
            "image": meta.get("image", ""),
            "image_caption": meta.get("image_caption", ""),
            "sources": meta.get("sources", []),
            "figures": meta.get("figures", []),
            "body": markdown(body),
            "words": len(body.split()),
        }
        post["reading"] = max(2, round(post["words"] / 200))
        post["category_name"] = CAT_MAP.get(post["category"], "Global Brief")
        posts.append(post)
    posts.sort(key=lambda p: (p["date"], p["featured"]), reverse=True)
    return posts


def pretty_date(iso):
    dt = datetime.strptime(iso, "%Y-%m-%d")
    return "%s %d %s" % (dt.strftime("%A"), dt.day, dt.strftime("%B %Y"))


def short_date(iso):
    dt = datetime.strptime(iso, "%Y-%m-%d")
    return "%d %s %s" % (dt.day, dt.strftime("%B"), dt.year)


# --------------------------------------------------------------------------
# Templates
# --------------------------------------------------------------------------

def nav(active, up):
    items = ['<a href="%sindex.html"%s>Home</a>' %
             (up, ' class="on"' if active == "home" else "")]
    for slug, name, _ in CATEGORIES:
        cls = ' class="on"' if active == slug else ""
        items.append('<a href="%scategory/%s.html"%s>%s</a>' % (up, slug, cls, name))
    items.append('<a href="%sbook.html"%s>Book</a>' %
                 (up, ' class="on"' if active == "book" else ""))
    return "\n".join(items)


def page(title, description, canonical, body, active, up, og_type="website",
         extra_head="", page_class="", robots="index,follow"):
    head = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s</title>
<meta name="description" content="%(desc)s">
<link rel="canonical" href="%(canonical)s">
<link rel="alternate" type="application/rss+xml" title="ENERiD Insights" href="%(up)sfeed.xml">
<meta name="robots" content="%(robots)s">
<meta property="og:site_name" content="ENERiD Insights">
<meta property="og:title" content="%(title)s">
<meta property="og:description" content="%(desc)s">
<meta property="og:type" content="%(og_type)s">
<meta property="og:url" content="%(canonical)s">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="%(up)sassets/favicon.svg" type="image/svg+xml">
<link rel="icon" href="%(up)sassets/favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="%(up)sassets/apple-touch-icon.png">
<link rel="stylesheet" href="%(up)sassets/style.css?v=%(cssv)s">
%(adsense)s%(extra)s
</head>
<body class="%(page_class)s">
<a class="skip" href="#content">Skip to content</a>
<div class="topbar">
  <div class="wrap">
    <p class="dateline">%(dateline)s &nbsp;·&nbsp; Seoul</p>
    <p class="toplinks"><a href="%(up)sabout.html">About</a><a href="%(up)scontact.html">Contact</a><a href="%(up)sfeed.xml">RSS</a><a class="brandlink" href="https://www.enerid.kr" target="_blank" rel="noopener noreferrer" aria-label="ENERiD company website, enerid.kr (opens in a new tab)">ENERiD.KR<span class="arw" aria-hidden="true">&#8599;</span></a></p>
  </div>
</div>
<header class="masthead">
  <div class="wrap">
    <a class="lockup" href="%(up)sindex.html" aria-label="ENERiD Insights">
      <img class="lockup-mark" src="%(up)sassets/enerid-wordmark.png" alt="ENERiD" width="241" height="46">
      <span class="lockup-suffix">Insights</span>
    </a>
    <p class="tagline">Global Solar, Clean Energy &amp; Policy Intelligence</p>
  </div>
</header>
<nav class="nav"><div class="wrap">%(nav)s</div></nav>
""" % {
        "title": html.escape(title, quote=False),
        "desc": html.escape(description, quote=True),
        "canonical": canonical,
        "og_type": og_type,
        "up": up,
        "adsense": ADSENSE_HEAD,
        "extra": extra_head,
        "page_class": page_class,
        "cssv": CSS_VERSION,
        "robots": robots,
        "nav": nav(active, up),
        "dateline": datetime.now().strftime("%A, %-d %B %Y"),
    }

    foot = """
<footer class="site-footer">
  <div class="wrap">
    <div class="foot-grid">
      <div class="foot-brand">
        <a class="foot-mark" href="%(up)sindex.html" aria-label="ENERiD Insights">
          <img src="%(up)sassets/enerid-wordmark.png" alt="ENERiD" width="126" height="24"><span>Insights</span>
        </a>
        <p class="foot-note">%(tagline)s. Published by ENERiD Co., Ltd., a solar and clean-energy company based in the Republic of Korea.</p>
      </div>
      <div class="foot-col">
        <p class="foot-head">Sections</p>
        <a href="%(up)scategory/solar.html">Solar &amp; Tech</a>
        <a href="%(up)scategory/policy.html">Policy &amp; Grid</a>
        <a href="%(up)scategory/ppa.html">PPA &amp; RE100</a>
        <a href="%(up)scategory/global.html">Global Brief</a>
      </div>
      <div class="foot-col">
        <p class="foot-head">The Publication</p>
        <a href="%(up)sabout.html">About ENERiD Insights</a>
        <a href="%(up)sbook.html">Solar After the Boom &mdash; book</a>
        <a href="%(up)scontact.html">Contact &amp; enquiries</a>
        <a href="%(up)sprivacy-policy.html">Privacy policy</a>
        <a href="%(up)sterms.html">Terms of Use</a>
        <a href="%(up)sfeed.xml">RSS feed</a>
      </div>
      <div class="foot-col">
        <p class="foot-head">ENERiD Co., Ltd.</p>
        <a href="https://www.enerid.kr" rel="noopener">enerid.kr</a>
        <p class="foot-plain">Rooftop solar development, permitting and RE100 advisory.</p>
      </div>
    </div>
    <p class="copyright">&copy; 2026 ENERiD Co., Ltd. All rights reserved. Reproduction without permission is prohibited.</p>
  </div>
</footer>
</body>
</html>
""" % {"tagline": TAGLINE, "up": up}

    return head + body + foot


def byline(post):
    return ('<p class="byline">By %s<span class="sep">|</span>%s'
            '<span class="sep">|</span>%d min read</p>'
            % (post["author"], short_date(post["date"]), post["reading"]))


# --------------------------------------------------------------------------
# Builders
# --------------------------------------------------------------------------

def build_index(posts):
    if not posts:
        raise SystemExit("No posts found in posts/.")
    lead = posts[0]
    rest = posts[1:]

    latest = "".join(
        '<li><a href="posts/%s.html"><span class="kicker">%s</span>'
        '<span class="latest-head">%s</span></a></li>'
        % (p["slug"], p["category_name"], p["title"]) for p in rest)

    figs = ""
    if lead["figures"]:
        cells = []
        for f in lead["figures"]:
            parts = [x.strip() for x in f.split("|")]
            cells.append('<div class="figure"><p class="fig-num">%s</p>'
                         '<p class="fig-label">%s</p></div>'
                         % (inline(parts[0]), inline(parts[1]) if len(parts) > 1 else ""))
        figs = ('<div class="figures">%s</div>'
                '<p class="fig-source">Source: SolarPower Europe, '
                'Global Market Outlook 2026&ndash;2030</p>' % "".join(cells))

    lead_img = ('<figure class="lead-hero"><img src="%s" alt="%s" loading="eager"></figure>'
                % (html.escape(lead["image"]), html.escape(lead["title"]))) if lead["image"] else ""

    lead_html = """
<main id="content">
<section class="lead">
  <div class="wrap lead-grid">
    <article class="lead-main">
      <p class="kicker"><a href="category/%(cat)s.html">%(catname)s</a></p>
      <h1 class="lead-head"><a href="posts/%(slug)s.html">%(title)s</a></h1>
      <p class="lead-dek">%(dek)s</p>
      <p class="meta">%(author)s<span class="sep">|</span>%(date)s</p>
      %(lead_img)s
      <p class="lead-link"><a href="posts/%(slug)s.html">Read the full story</a></p>
      %(figures)s
    </article>
    <aside class="lead-side">
      <p class="side-head">Latest</p>
      <ul class="latest">%(latest)s</ul>
      <div class="side-foot">
        <p class="side-head">Follow</p>
        <p class="side-text"><a href="feed.xml">RSS feed</a> &nbsp;·&nbsp; <a href="https://www.enerid.kr" rel="noopener">ENERiD</a></p>
      </div>
    </aside>
  </div>
</section>
""" % {
        "cat": lead["category"], "catname": lead["category_name"],
        "slug": lead["slug"], "title": lead["title"], "dek": lead["dek"],
        "author": lead["author"], "date": short_date(lead["date"]),
        "lead_img": lead_img,
        "latest": latest or "<li>More stories will appear here.</li>",
        "figures": figs,
    }

    # section blocks
    blocks = []
    for slug, name, desc in CATEGORIES:
        items = [p for p in posts if p["category"] == slug and p["slug"] != lead["slug"]]
        if not items:
            continue
        cards = "".join(
            '<article class="card"><p class="kicker">%s</p>'
            '<h3 class="card-head"><a href="posts/%s.html">%s</a></h3>'
            '<p class="card-dek">%s</p>'
            '<p class="meta">%s</p></article>'
            % (short_date(p["date"]), p["slug"], p["title"], p["dek"], p["author"])
            for p in items[:4])
        blocks.append("""
<section class="section">
  <div class="wrap">
    <div class="section-head"><h2>%s</h2><p>%s</p><a class="more" href="category/%s.html">All stories</a></div>
    <div class="cards%s">%s</div>
  </div>
</section>
""" % (name, desc, slug, " single" if len(items) == 1 else "", cards))

    mission = """
<section class="mission">
  <div class="wrap">
    <p>ENERiD Insights reports on the business of solar and clean energy: the markets that set module prices, the policies that set project schedules, and the contracts that decide what a plant earns over its life. Written for developers, owners and investors who have to make the numbers work.</p>
  </div>
</section>
"""

    body = lead_html + book_banner() + "".join(blocks) + mission + "</main>"
    desc = ("ENERiD Insights — independent reporting on global solar, clean energy "
            "markets, grid policy and corporate procurement.")
    return page("ENERiD Insights — Global Solar, Clean Energy & Policy Intelligence",
                desc, SITE_URL + "/", body, "home", "", extra_head=site_jsonld(desc))


def book_banner():
    """Horizontal feature banner for the Kindle book, shown on the front page."""
    return """
<section class="book-banner" aria-label="Book from ENERiD Insights">
  <div class="wrap">
    <a class="book-banner-cover" href="book.html" aria-label="%(title)s — about the book">
      <img src="%(cover)s" alt="Cover of %(title)s by %(author)s" width="1000" height="1600" loading="lazy">
    </a>
    <div class="book-banner-body">
      <p class="book-banner-kicker">New book &nbsp;&middot;&nbsp; ENERiD Insights</p>
      <h2 class="book-banner-title"><a href="book.html">%(title)s</a></h2>
      <p class="book-banner-dek">%(subtitle)s</p>
      <p class="book-banner-price">%(price)s <span class="sep">&middot;</span> Kindle Edition</p>
    </div>
    <div class="book-banner-cta">
      <a class="book-btn" href="%(amazon)s" target="_blank" rel="noopener">Read on Kindle <span aria-hidden="true">&rarr;</span></a>
      <a class="book-banner-link" href="book.html">About the brief</a>
    </div>
  </div>
</section>
""" % {
        "title": BOOK_TITLE, "author": BOOK_AUTHOR, "cover": BOOK_COVER,
        "subtitle": BOOK_SUBTITLE, "price": BOOK_PRICE, "amazon": BOOK_AMAZON_URL,
    }


def site_jsonld(desc):
    """Organization + WebSite structured data for the front page."""
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Organization",
                "@id": SITE_URL + "/#organization",
                "name": "ENERiD Insights",
                "legalName": "ENERiD Co., Ltd.",
                "url": SITE_URL + "/",
                "logo": {
                    "@type": "ImageObject",
                    "url": SITE_URL + "/assets/apple-touch-icon.png",
                    "width": 180,
                    "height": 180,
                },
                "email": "fkrwn812@gmail.com",
                "address": {
                    "@type": "PostalAddress",
                    "addressCountry": "KR",
                },
                "sameAs": ["https://www.enerid.kr"],
            },
            {
                "@type": "WebSite",
                "@id": SITE_URL + "/#website",
                "url": SITE_URL + "/",
                "name": "ENERiD Insights",
                "description": desc,
                "inLanguage": "en",
                "publisher": {"@id": SITE_URL + "/#organization"},
            },
        ],
    }
    return ('<script type="application/ld+json">%s</script>'
            % json.dumps(ld, ensure_ascii=False))


def build_article(post, posts):
    sources = ""
    if post["sources"]:
        items = []
        for s in post["sources"]:
            parts = [x.strip() for x in s.split("|")]
            title = parts[0]
            url = parts[1] if len(parts) > 1 else ""
            label = re.sub(r"^https?://(www\.)?", "", url).split("/")[0] if url else ""
            items.append('<li>%s<a href="%s" rel="noopener nofollow">%s</a></li>'
                         % (inline(title) + (" — " if url else ""), url, label))
        sources = ('<section class="sources"><h2>Sources</h2><ul>%s</ul></section>'
                   % "".join(items))

    related = [p for p in posts if p["category"] == post["category"]
               and p["slug"] != post["slug"]][:3]
    if len(related) < 2:
        related += [p for p in posts if p["slug"] != post["slug"]
                    and p not in related][:2]
    rel = "".join('<li><a href="%s.html">%s</a><span>%s</span></li>'
                  % (p["slug"], p["title"], p["category_name"]) for p in related)

    art_img = ""
    if post["image"]:
        cap = '<figcaption>%s</figcaption>' % inline(post["image_caption"]) if post["image_caption"] else ""
        art_img = '<figure class="art-hero"><img src="../%s" alt="%s">%s</figure>' % (
            html.escape(post["image"]), html.escape(post["title"]), cap)

    body = """
<main id="content" class="article-page">
<article class="wrap narrow">
  <header class="art-head">
    <p class="kicker"><a href="../category/%(cat)s.html">%(catname)s</a></p>
    <h1>%(title)s</h1>
    <p class="art-dek">%(dek)s</p>
    <p class="byline">By %(author)s<span class="sep">|</span>%(date)s<span class="sep">|</span>%(reading)d min read</p>
  </header>
  %(art_img)s
  <div class="art-body">
%(body)s
  </div>
  %(sources)s
  <section class="related"><h2>More from ENERiD Insights</h2><ul>%(related)s</ul></section>
  <aside class="book-callout"><p><span class="book-callout-label">New book</span><a href="../book.html">%(booktitle)s &mdash; %(booksub)s</a><a class="book-callout-buy" href="%(amazon)s" target="_blank" rel="noopener">Read on Kindle &rarr;</a></p></aside>
</article>
</main>
""" % {
        "cat": post["category"], "catname": post["category_name"],
        "title": post["title"], "dek": post["dek"], "author": post["author"],
        "date": short_date(post["date"]), "reading": post["reading"],
        "art_img": art_img,
        "body": post["body"], "sources": sources, "related": rel,
        "booktitle": BOOK_TITLE, "booksub": BOOK_SUBTITLE_PLAIN,
        "amazon": BOOK_AMAZON_URL,
    }

    ld = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": post["title"],
        "description": post["dek"],
        "datePublished": post["date"],
        "author": {"@type": "Organization", "name": post["author"]},
        "publisher": {"@type": "Organization", "name": "ENERiD Co., Ltd."},
        "mainEntityOfPage": "%s/posts/%s.html" % (SITE_URL, post["slug"]),
    }
    extra = ('<script type="application/ld+json">%s</script>'
             % json.dumps(ld, ensure_ascii=False))
    return page("%s — ENERiD Insights" % post["title"], post["dek"],
                "%s/posts/%s.html" % (SITE_URL, post["slug"]),
                body, post["category"], "../", "article", extra)


def build_category(slug, name, desc, posts):
    items = [p for p in posts if p["category"] == slug]
    if items:
        rows = "".join(
            '<li class="row"><p class="row-meta">%s</p>'
            '<h2><a href="../posts/%s.html">%s</a></h2>'
            '<p class="row-dek">%s</p></li>'
            % (short_date(p["date"]), p["slug"], p["title"], p["dek"])
            for p in items)
        listing = '<ul class="rows">%s</ul>' % rows
    else:
        listing = ('<p class="empty">This section opens shortly. '
                   'The first reports are being prepared by the editorial desk.</p>')

    body = """
<main id="content" class="section-page">
<div class="wrap narrow">
  <header class="sec-head">
    <p class="kicker">Section</p>
    <h1>%s</h1>
    <p class="sec-dek">%s</p>
  </header>
  %s
</div>
</main>
""" % (name, desc, listing)
    return page("%s — ENERiD Insights" % re.sub("&amp;", "&", name),
                re.sub("<[^>]+>", "", desc),
                "%s/category/%s.html" % (SITE_URL, slug), body, slug, "../")


def build_simple(slug_title, title, description, inner):
    body = ('\n<main id="content" class="static-page"><div class="wrap narrow">'
            '<header class="sec-head"><p class="kicker">%s</p><h1>%s</h1></header>'
            '%s</div></main>\n' % (slug_title, title, inner))
    return page("%s — ENERiD Insights" % title, description,
                "%s/%s.html" % (SITE_URL, slug_title.lower()), body, "", "")


def build_sitemap(posts):
    urls = [SITE_URL + "/", SITE_URL + "/about.html", SITE_URL + "/contact.html",
            SITE_URL + "/book.html", SITE_URL + "/privacy-policy.html",
            SITE_URL + "/terms.html"]
    urls += ["%s/category/%s.html" % (SITE_URL, s) for s, _, _ in CATEGORIES]
    urls += ["%s/posts/%s.html" % (SITE_URL, p["slug"]) for p in posts]
    items = "".join("  <url><loc>%s</loc></url>\n" % u for u in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + items + "</urlset>\n")


def build_feed(posts):
    entries = []
    for p in posts[:20]:
        link = "%s/posts/%s.html" % (SITE_URL, p["slug"])
        pub = datetime.strptime(p["date"], "%Y-%m-%d").replace(
            hour=9, tzinfo=timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")
        entries.append(
            "  <item>\n"
            "    <title>%s</title>\n"
            "    <link>%s</link>\n"
            "    <guid>%s</guid>\n"
            "    <pubDate>%s</pubDate>\n"
            "    <category>%s</category>\n"
            "    <description>%s</description>\n"
            "  </item>\n"
            % (html.escape(p["title"]), link, link, pub,
               html.escape(re.sub("&amp;", "&", p["category_name"])),
               html.escape(p["dek"])))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
            "<channel>\n"
            "  <title>ENERiD Insights</title>\n"
            "  <link>%s/</link>\n"
            "  <description>Global Solar, Clean Energy &amp; Policy Intelligence</description>\n"
            "  <language>en</language>\n"
            '  <atom:link href="%s/feed.xml" rel="self" type="application/rss+xml"/>\n'
            "%s</channel>\n</rss>\n"
            % (SITE_URL, SITE_URL, "".join(entries)))


# --------------------------------------------------------------------------
# Static pages
# --------------------------------------------------------------------------

ABOUT = """
<p class="standfirst">ENERiD Insights is the editorial publication of ENERiD Co., Ltd., a solar and clean-energy company working with factories, logistics centres and landowners across the Republic of Korea.</p>

<h2>What we publish</h2>
<p>We write about the business of building and financing clean energy: the module and inverter markets that set project costs, the grid and permitting rules that set project schedules, and the contracting arrangements — PPAs, RE100 procurement and certificate markets — that decide what a project earns over its life.</p>
<p>Our readers are developers, asset owners, corporate energy buyers and investors who work in Korea and across Asia. We aim to explain a rule or a market shift precisely enough that a reader can act on it, and briefly enough to be read before a meeting.</p>

<h2>How we work</h2>
<p>Every factual report names its source. Where a figure is an estimate, a projection or a draft rule subject to change, we say so in the text rather than after it. Analysis is labelled as analysis. We do not publish claims we cannot attribute, and we correct errors openly.</p>
<p>ENERiD Insights is editorially separate from the advisory work of ENERiD Co., Ltd. The publication does not accept payment for coverage, and companies we advise are not given favourable treatment in our reporting.</p>

<h2>About ENERiD Co., Ltd.</h2>
<p>ENERiD advises and develops rooftop solar projects for industrial and logistics sites in Korea. Its work covers site assessment and yield modelling, permitting and interconnection, roof leasing, and corporate renewable procurement through PPAs and RE100. The company also supports public-sector solar programmes and policy consultation.</p>
<p>Company website: <a href="https://www.enerid.kr" rel="noopener">www.enerid.kr</a></p>

<h2>The desk</h2>
<p>ENERiD Insights is written and edited by the ENERiD editorial desk in Seoul. It is published in English for an international readership; Korean-language project enquiries are handled through the company website.</p>
"""

CONTACT = """
<p class="standfirst">Questions about a story, a correction, or a project in Korea: we read everything that reaches the desk.</p>

<h2>Project and commercial enquiries</h2>
<p>For rooftop solar development, permitting, roof leasing or corporate PPA and RE100 advisory, please use the consultation form on the ENERiD company website. Enquiries sent there reach the project team directly.</p>
<p><a class="btn-line" href="https://www.enerid.kr" rel="noopener">Open the ENERiD enquiry page</a></p>

<h2>Editorial desk</h2>
<p>For corrections, rights requests, or comments on a published article, write to the editorial desk through the same enquiry page and mark your message <em>for the Insights desk</em>. We aim to reply to editorial correspondence within three working days.</p>

<h2>What we can help with</h2>
<ul>
<li>Clarifying a rule, deadline or figure reported in an article</li>
<li>Requesting a correction or a right of reply</li>
<li>Suggesting a topic or sharing market data for verification</li>
</ul>
<p class="small">ENERiD Insights does not publish sponsored articles, and we cannot offer investment advice on individual projects.</p>
"""

PRIVACY = """
<p class="standfirst">This policy explains what information this website collects, how it is used, and the choices available to readers. It applies to enerid.net and is published by ENERiD Co., Ltd.</p>

<h2>Information we collect</h2>
<p>ENERiD Insights is a static publication. We do not require registration and we do not ask readers to submit personal information to read an article. Two kinds of information may nonetheless be collected:</p>
<ul>
<li><strong>Technical information</strong> recorded automatically by our hosting provider and web server, such as IP address, browser type, referring page and the time of a request. This is used to keep the site available and secure, and to understand aggregate traffic.</li>
<li><strong>Information you choose to send us</strong>, such as the contents of an email or an enquiry submitted through the ENERiD website. We use it only to answer you.</li>
</ul>

<h2>Cookies and similar technologies</h2>
<p>This site itself does not set advertising or tracking cookies. Cookies may be set by third-party services described below when they are loaded on a page. You can block or delete cookies in your browser settings; the articles remain readable if you do.</p>

<h2>Third-party advertising (Google AdSense)</h2>
<p>We may use Google AdSense to display advertising. Third-party vendors, including Google, use cookies to serve ads based on a user's prior visits to this and other websites. Google's use of advertising cookies enables it and its partners to serve ads to users based on their visits to this site and/or other sites on the internet.</p>
<p>Users may opt out of personalised advertising by visiting <a href="https://www.google.com/settings/ads" rel="noopener nofollow">Google Ads Settings</a>. Alternatively, users can opt out of a third-party vendor's use of cookies for personalised advertising at <a href="https://www.aboutads.info/choices/" rel="noopener nofollow">aboutads.info</a>. Where required by law, we ask for consent before advertising cookies are set, and readers in the European Economic Area, the United Kingdom and Switzerland are shown a consent notice that allows them to refuse personalised advertising.</p>
<p>Third-party vendors and ad networks may also collect information about your visits to this and other sites in order to provide advertisements about goods and services of interest to you. We do not control those cookies; their use is governed by the privacy policies of the relevant providers.</p>

<h2>Analytics</h2>
<p>We may use privacy-respecting analytics to measure aggregate readership — pages viewed, referring sources and country. These measurements are reported to us in aggregate and are not used to identify individual readers.</p>

<h2>Legal basis and your rights</h2>
<p>Where data protection law applies, we rely on legitimate interests to keep the site secure and to understand aggregate readership, and on consent where required for advertising cookies. Depending on where you live, you may have the right to request access to, correction of, or deletion of personal information we hold about you, to object to its processing, or to withdraw consent. To exercise any of these rights, contact the editorial desk through the ENERiD website.</p>

<h2>Data retention and sharing</h2>
<p>Server logs are retained only as long as needed for security and diagnostics. Correspondence is kept for as long as needed to handle the matter and any legal obligation that follows. We do not sell personal information. We share it only with service providers that operate the site and its advertising, or where the law requires it.</p>

<h2>Children</h2>
<p>This publication is intended for a professional readership and is not directed at children under 16. We do not knowingly collect personal information from children.</p>

<h2>International readers</h2>
<p>The site is operated from the Republic of Korea and served through a global content delivery network, so technical information may be processed in other countries by our hosting and advertising providers.</p>

<h2>Changes to this policy</h2>
<p>If this policy changes, the revised version will be published on this page with a new effective date.</p>

<p class="small">Effective date: 11 December 2026. Controller: ENERiD Co., Ltd., Republic of Korea.</p>
"""

TERMS = """
<p class="standfirst">These terms set out the conditions on which ENERiD Insights publishes its journalism and readers may use enerid.net. The site is published by ENERiD Co., Ltd. By browsing the site you accept these terms; if you do not agree with them, please do not use the site.</p>

<h2>1. Who we are</h2>
<p>enerid.net is the website of ENERiD Insights, the editorial publication of ENERiD Co., Ltd., a solar and clean-energy company based in the Republic of Korea. In these terms, &ldquo;we&rdquo;, &ldquo;us&rdquo; and &ldquo;our&rdquo; mean ENERiD Co., Ltd. You can reach the editorial desk at <a href="mailto:fkrwn812@gmail.com">fkrwn812@gmail.com</a>.</p>

<h2>2. What the site is &mdash; and is not</h2>
<p>ENERiD Insights is an information publication. Its articles report and comment on solar, clean-energy markets, grid policy and corporate procurement for a professional readership. Nothing on this site is investment, legal, tax or engineering advice, and no article is a recommendation to buy, sell or develop any particular project or asset. Decisions you take in reliance on what you read here are your own responsibility; for advice on a specific project, consult a qualified adviser.</p>

<h2>3. Copyright and permitted use</h2>
<p>All articles, data compilations, graphics, layout and other content on enerid.net are the property of ENERiD Co., Ltd. or its licensors unless otherwise stated, and are protected by copyright. You may read, print and share links to our articles for personal and internal business use. You may not republish, reproduce, redistribute, scrape or create derivative works from our content without our prior written permission, except for short quotations with clear attribution and a link to the original article. Requests for reprint or syndication rights can be sent to <a href="mailto:fkrwn812@gmail.com">fkrwn812@gmail.com</a>.</p>

<h2>4. Attribution and third-party material</h2>
<p>Where an article draws on third-party data, reports or statements, the source is credited in the article or in its source list. Those materials remain the property of their respective owners, and a reference on this site does not imply that they endorse ENERiD Insights.</p>

<h2>5. Accuracy and no warranty</h2>
<p>We work to report accurately and to correct errors openly, but the site is provided &ldquo;as is&rdquo; and &ldquo;as available&rdquo;. Markets, policies and regulations change quickly, and figures, dates and rules reported here may become out of date or be revised by the authority concerned. To the extent permitted by law, we give no warranty that the site will be uninterrupted or error-free, or that its content is complete or current, and we are not liable for any loss arising from reliance on it.</p>

<h2>6. External links</h2>
<p>Our articles link to third-party sources and websites for verification and further reading. We do not control those sites and are not responsible for their content, availability or privacy practices, and a link is not an endorsement. Your use of a linked site is governed by that site&rsquo;s own terms and privacy policy.</p>

<h2>7. Changes to these terms</h2>
<p>We may update, suspend or change parts of the site at any time, and we may amend these terms as the publication develops. When we do, the revised version will be published on this page with a new effective date. Continuing to use the site after a change means you accept the revised terms.</p>

<h2>8. Contact and governing law</h2>
<p>Questions about these terms, corrections or rights requests can be sent to <a href="mailto:fkrwn812@gmail.com">fkrwn812@gmail.com</a>. These terms are governed by the laws of the Republic of Korea, and the courts of the Republic of Korea have jurisdiction over any dispute arising from use of the site.</p>

<p class="small">Effective date: December 20, 2026. Publisher: ENERiD Co., Ltd., Republic of Korea.</p>
"""

BOOK_THEMES = [
    ("Where is solar still growing?",
     "Europe&rsquo;s plateau, China&rsquo;s down year, and the markets still worth building in."),
    ("What will it cost to build?",
     "The $0.38/W floor under US module imports, and battery costs split three ways &mdash; "
     "$75/kWh in China, $109/kWh on average, roughly triple in the United States."),
    ("When do you sign?",
     "Why the real US PPA deadline is 2028, not 2030 &mdash; and why prices jump 32% "
     "without tax credits."),
    ("Who gets connected?",
     "Europe kills the first-come grid queue, Britain clears a 130 GW pipeline, and "
     "America&rsquo;s largest grid operator rewrites the rules."),
]


def build_book():
    themes = "".join(
        '<li><p class="book-theme-num">%02d</p><h3>%s</h3><p>%s</p></li>'
        % (i + 1, q, a) for i, (q, a) in enumerate(BOOK_THEMES))

    body = """
<main id="content" class="book-page">
<section class="book-hero">
  <div class="wrap book-hero-grid">
    <figure class="book-cover">
      <img src="%(cover)s" alt="Cover of %(title)s by %(author)s" width="1000" height="1600">
    </figure>
    <div class="book-hero-body">
      <p class="kicker">Book &nbsp;&middot;&nbsp; ENERiD Insights</p>
      <h1 class="book-title">%(title)s</h1>
      <p class="book-sub">%(subtitle)s</p>
      <p class="book-author">By %(author)s</p>
      <p class="book-standfirst">Solar&rsquo;s boom is over. What comes next is where the money is made &mdash; or lost.</p>
      <div class="book-buy">
        <p class="book-price"><strong>%(price)s</strong> USD<span class="sep">&middot;</span>Kindle Edition</p>
        <a class="book-btn" href="%(amazon)s" target="_blank" rel="noopener">Read on Kindle <span aria-hidden="true">&rarr;</span></a>
      </div>
      <dl class="book-facts">
        <div><dt>Format</dt><dd>Kindle eBook</dd></div>
        <div><dt>Price</dt><dd>%(price)s USD</dd></div>
        <div><dt>Published</dt><dd>20 December 2026</dd></div>
        <div><dt>ASIN</dt><dd>%(asin)s</dd></div>
      </dl>
      <p class="book-buy-note">Sold through Amazon Kindle. The Kindle Store opens in a new tab.</p>
    </div>
  </div>
</section>

<section class="book-section">
  <div class="wrap book-body">
    <p class="kicker">About the brief</p>
    <h2 class="book-h2">Eleven data-led analyses, organised around the decisions that set your returns</h2>
    <div class="book-prose">
      <p>For twenty years, solar was a simple story: more gigawatts, every year. At the end of 2026, that story broke. Europe flatlined at 69.2 GW and turned down. Global installations fell for the first time in two decades. Batteries overtook onshore wind. And the biggest new buyer of clean power &mdash; the data centre &mdash; never switches off.</p>
      <p><em>%(title)s</em> is the brief you read before you price a project, sign a PPA, or commit capital in 2027. Eleven data-led analyses from %(author)s, organised around the decisions that will decide your returns:</p>
    </div>
    <ol class="book-themes-grid">%(themes)s</ol>
  </div>
</section>

<section class="book-section">
  <div class="wrap book-body book-two-col">
    <div>
      <p class="kicker">Sourcing</p>
      <h2>Every number is cited</h2>
      <p>Every number comes from primary sources &mdash; SolarPower Europe, BloombergNEF, LevelTen Energy, grid operators and regulators &mdash; cited in every chapter, with disagreements between forecasters flagged, not hidden.</p>
    </div>
    <div>
      <p class="kicker">Readership</p>
      <h2>Read it in an evening. Use it all year.</h2>
      <p>Written for solar developers, asset owners, corporate energy buyers and investors who have to make the numbers work in 2027.</p>
    </div>
  </div>
</section>

<section class="book-final">
  <div class="wrap">
    <div>
      <p class="book-final-kicker">%(title)s &nbsp;&middot;&nbsp; %(author)s</p>
      <p class="book-final-line">%(shortsub)s</p>
    </div>
    <div class="book-final-cta">
      <p class="book-final-price">%(price)s <span class="sep">&middot;</span> Kindle Edition</p>
      <a class="book-btn" href="%(amazon)s" target="_blank" rel="noopener">Read on Kindle <span aria-hidden="true">&rarr;</span></a>
    </div>
  </div>
</section>
</main>
""" % {
        "title": BOOK_TITLE, "author": BOOK_AUTHOR, "cover": BOOK_COVER,
        "subtitle": BOOK_SUBTITLE, "shortsub": BOOK_SUBTITLE_PLAIN,
        "price": BOOK_PRICE, "asin": BOOK_ASIN, "amazon": BOOK_AMAZON_URL,
        "themes": themes,
    }

    desc = ("Solar After the Boom — a 2027 global market brief on solar prices, "
            "policy, batteries and power contracts, by ENERiD Insights. "
            "Kindle Edition, $6.99.")
    ld = {
        "@context": "https://schema.org",
        "@type": "Book",
        "name": BOOK_TITLE,
        "description": desc,
        "author": {"@type": "Organization", "name": BOOK_AUTHOR},
        "publisher": {"@type": "Organization", "name": "ENERiD Co., Ltd."},
        "datePublished": "2026-12-20",
        "inLanguage": "en",
        "bookFormat": "https://schema.org/EBook",
        "image": "%s/%s" % (SITE_URL, BOOK_COVER),
        "url": "%s/book.html" % SITE_URL,
        "identifier": {"@type": "PropertyValue", "propertyID": "ASIN", "value": BOOK_ASIN},
        "offers": {
            "@type": "Offer",
            "price": "6.99",
            "priceCurrency": "USD",
            "availability": "https://schema.org/InStock",
            "url": BOOK_AMAZON_URL,
        },
    }
    extra = ('<meta property="og:image" content="%s/%s">\n'
             '<script type="application/ld+json">%s</script>'
             % (SITE_URL, BOOK_COVER, json.dumps(ld, ensure_ascii=False)))
    return page("%s — ENERiD Insights" % BOOK_TITLE, desc,
                SITE_URL + "/book.html", body, "book", "", "product", extra)


NOT_FOUND = """
<p class="standfirst">The page you asked for is not here. It may have moved, or the address may be mistyped.</p>
<p><a class="btn-line" href="/index.html">Return to the front page</a></p>
"""


def build_404():
    body = ('\n<main id="content" class="static-page"><div class="wrap narrow">'
            '<header class="sec-head"><p class="kicker">404</p><h1>Page not found</h1></header>'
            '%s</div></main>\n' % NOT_FOUND)
    return page("Page not found — ENERiD Insights",
                "The page you asked for is not on enerid.net.",
                SITE_URL + "/404.html", body, "", "", robots="noindex,follow")


def main():
    posts = load_posts()

    with open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8") as f:
        f.write(build_index(posts))

    os.makedirs(os.path.join(ROOT, "posts"), exist_ok=True)
    for p in posts:
        with open(os.path.join(ROOT, "posts", p["slug"] + ".html"), "w",
                  encoding="utf-8") as f:
            f.write(build_article(p, posts))

    os.makedirs(os.path.join(ROOT, "category"), exist_ok=True)
    for slug, name, desc in CATEGORIES:
        with open(os.path.join(ROOT, "category", slug + ".html"), "w",
                  encoding="utf-8") as f:
            f.write(build_category(slug, name, desc, posts))

    pages = {
        "about": ("About", "About ENERiD Insights",
                  "ENERiD Insights is the editorial publication of ENERiD Co., Ltd.",
                  ABOUT),
        "contact": ("Contact", "Contact &amp; enquiries",
                    "Contact ENERiD Insights and ENERiD Co., Ltd.", CONTACT),
        "privacy-policy": ("Privacy", "Privacy policy",
                           "How enerid.net handles information, cookies and advertising.",
                           PRIVACY),
        "terms": ("Terms", "Terms of Use",
                  "The terms on which ENERiD Insights publishes enerid.net: use of content, copyright, disclaimer and contact.",
                  TERMS),
    }
    for slug, (kicker, title, desc, inner) in pages.items():
        with open(os.path.join(ROOT, slug + ".html"), "w", encoding="utf-8") as f:
            f.write(build_simple(kicker, title, desc, inner))

    with open(os.path.join(ROOT, "book.html"), "w", encoding="utf-8") as f:
        f.write(build_book())

    with open(os.path.join(ROOT, "404.html"), "w", encoding="utf-8") as f:
        f.write(build_404())

    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(build_sitemap(posts))

    with open(os.path.join(ROOT, "feed.xml"), "w", encoding="utf-8") as f:
        f.write(build_feed(posts))

    with open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8") as f:
        f.write("User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % SITE_URL)

    with open(os.path.join(ROOT, "CNAME"), "w", encoding="utf-8") as f:
        f.write("enerid.net\n")

    with open(os.path.join(ROOT, "ads.txt"), "w", encoding="utf-8") as f:
        f.write(ADSENSE_ADS_TXT)

    print("Built %d articles, %d category pages." % (len(posts), len(CATEGORIES)))


if __name__ == "__main__":
    main()
