#!/usr/bin/env python3
"""Roses and Candles - static website builder.

Reads site.json (text, contacts, services) and scans the images/ folders
(photos), then writes a complete, fast, SEO-friendly website into ./dist.

    python3 build.py            build the site into ./dist
    python3 build.py --serve    build, preview at http://127.0.0.1:8123 and
                                rebuild automatically when you change a file

Standard library only (Python 3.8+). Nothing to install.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import http.server
import json
import re
import shutil
import sys
import threading
import time
from collections import namedtuple
from datetime import date
from functools import partial
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
CONFIG_FILE = ROOT / "site.json"
IMAGES_DIR = ROOT / "images"
STATIC_DIR = ROOT / "static"
DIST_DIR = ROOT / "dist"

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".avif", ".gif", ".svg"}
HEAVY_KB = 600
CAMERA_NAME = re.compile(
    r"^(img|dsc|dscn|pxl|image|photo|pic|whatsapp|screenshot|mvimg|copy)\b", re.I
)

Img = namedtuple("Img", "src alt")

CFG = {}
BASE = ""
ASSET_VER = ""
WARNINGS = []
HEAVY = []
IMGS = {}

# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------


def esc(value):
    return html.escape(str(value), quote=True)


def digits(value):
    return re.sub(r"\D", "", str(value or ""))


def intl_digits(phone):
    d = digits(phone)
    if len(d) == 11 and d.startswith("0"):
        d = d[1:]
    if len(d) == 10:
        d = "91" + d
    return d


def phone_is_placeholder(phone):
    d = digits(phone)
    return len(d) < 10 or d[-10:].strip("0") == ""


def cfg(*keys, default=""):
    node = CFG
    for key in keys:
        if not isinstance(node, dict) or key not in node:
            return default
        node = node[key]
    return default if node is None else node


def brand():
    return cfg("brand", "name", default="Roses and Candles")


def people():
    return [p for p in cfg("contact", "people", default=[]) if p.get("phone")]


def wa_number():
    first = people()[0]["phone"] if people() else ""
    return intl_digits(cfg("contact", "whatsapp") or first)


def wa_link(text=""):
    link = "https://wa.me/" + wa_number()
    if text:
        link += "?text=" + quote(text)
    return link


def city():
    return str(cfg("contact", "address", "city")).strip()


def city_is_placeholder():
    return not city() or city().lower().startswith("your")


def location_suffix():
    return "" if city_is_placeholder() else " in " + city()


def address_text():
    addr = cfg("contact", "address", default={})
    parts = [str(addr.get(k, "")).strip() for k in ("line1", "area", "city", "state", "pincode")]
    return ", ".join(p for p in parts if p)


def site_url():
    return str(cfg("siteUrl")).rstrip("/")


def url(path):
    return BASE + path


def attr(name, value):
    return ' %s="%s"' % (name, esc(value)) if value else ""


def paragraphs(items):
    return "".join("<p>%s</p>" % esc(t) for t in items)


def write(rel, content):
    target = DIST_DIR / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


# --------------------------------------------------------------------------
# Images - everything is discovered from the images/ folders
# --------------------------------------------------------------------------


def natural_key(text):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", text)]


def image_files(rel):
    folder = IMAGES_DIR / rel
    if not folder.is_dir():
        return []
    files = [
        f
        for f in folder.iterdir()
        if f.is_file()
        and f.suffix.lower() in IMAGE_EXT
        and not f.name.startswith((".", "_"))
    ]
    return sorted(files, key=lambda f: natural_key(f.name))


def alt_from_name(stem, fallback):
    name = re.sub(r"^\d+[\s._-]*", "", stem)
    name = re.sub(r"[\s._-]+", " ", name).strip()
    if not name or name.lower() == "cover" or CAMERA_NAME.match(name) or re.fullmatch(r"[\d ]+", name):
        return fallback
    return name[0].upper() + name[1:]


def make_img(rel, f, fallback_alt):
    kb = f.stat().st_size // 1024
    if kb > HEAVY_KB and f.suffix.lower() != ".svg":
        HEAVY.append((rel + "/" + f.name, kb))
    src = BASE + "/images/" + quote(rel) + "/" + quote(f.name)
    return Img(src, alt_from_name(f.stem, fallback_alt))


def scan(rel, fallback_alt):
    return [make_img(rel, f, fallback_alt) for f in image_files(rel)]


def load_images():
    IMGS.clear()
    IMGS["hero"] = scan("hero", brand() + " gift packing")
    IMGS["about"] = scan("about", brand() + " - our work")
    IMGS["services"] = {}
    for svc in cfg("services", default=[]):
        rel = "services/" + svc["slug"]
        fallback = "%s by %s" % (svc["title"], brand())
        gallery, cover = [], None
        for f in image_files(rel):
            img = make_img(rel, f, fallback)
            if f.stem.lower() == "cover":
                cover = cover or img
            else:
                gallery.append(img)
        IMGS["services"][svc["slug"]] = (cover or (gallery[0] if gallery else None), gallery)


def find_brand_file(stem):
    for f in image_files("brand"):
        if f.stem.lower() == stem:
            return BASE + "/images/brand/" + quote(f.name)
    return ""


# --------------------------------------------------------------------------
# Icons and placeholders
# --------------------------------------------------------------------------

SVG_OPEN = (
    '<svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
)
ICON_ROSE = (
    SVG_OPEN
    + '<path d="M32 10c-8 0-14 6-14 13 0 8 6 13 14 13s14-5 14-13c0-7-6-13-14-13z"/>'
    '<path d="M32 16c-4 0-7 3-7 6s3 6 7 6 7-2 7-6"/><path d="M28 22c0-2 2-3 4-3"/>'
    '<path d="M32 36v22"/><path d="M32 50c-7 0-11-4-12-9 7 0 11 4 12 9z"/>'
    '<path d="M32 54c5 0 9-3 11-7-5-1-9 2-11 7z"/></svg>'
)
ICON_CANDLE = (
    SVG_OPEN
    + '<path d="M32 6c5 6 7 10 7 13a7 7 0 0 1-14 0c0-3 2-7 7-13z"/>'
    '<path d="M32 28v4"/><rect x="21" y="32" width="22" height="24" rx="3"/>'
    '<path d="M21 40c4 3 7 3 11 0s7-3 11 0"/><path d="M16 58h32"/></svg>'
)
ICON_GIFT = (
    SVG_OPEN
    + '<rect x="10" y="24" width="44" height="12" rx="2"/><path d="M14 36v20h36V36"/>'
    '<path d="M32 24v32"/><path d="M32 24c-3-8-12-10-12-5s7 5 12 5z"/>'
    '<path d="M32 24c3-8 12-10 12-5s-7 5-12 5z"/></svg>'
)
ICON_CHAT = (
    '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false">'
    '<path d="M12 2C6.5 2 2 6.1 2 11c0 2.1.8 4.1 2.2 5.6L3 22l5.5-1.8c1.1.4 2.3.6 3.5.6 5.5 0 10-4.1 10-9S17.5 2 12 2z"/>'
    '<circle cx="8" cy="11" r="1.3" fill="#fff"/><circle cx="12" cy="11" r="1.3" fill="#fff"/>'
    '<circle cx="16" cy="11" r="1.3" fill="#fff"/></svg>'
)
PLACEHOLDER_ICONS = [ICON_ROSE, ICON_CANDLE, ICON_GIFT]


def placeholder(n=0):
    return '<div class="ph ph-%d" aria-hidden="true">%s<span>Your photo here</span></div>' % (
        n % 4,
        PLACEHOLDER_ICONS[n % 3],
    )


def media(img, n=0, eager=False):
    if not img:
        return placeholder(n)
    return '<img src="%s" alt="%s" loading="%s" decoding="async">' % (
        esc(img.src),
        esc(img.alt),
        "eager" if eager else "lazy",
    )


def gallery(imgs, group, placeholders=0):
    if not imgs:
        tiles = "".join('<div class="g-item">%s</div>' % placeholder(i) for i in range(placeholders))
        return '<div class="gallery">%s</div>' % tiles
    items = "".join(
        '<a class="g-item" href="%s" data-lightbox="%s" data-caption="%s">%s</a>'
        % (esc(i.src), esc(group), esc(i.alt), media(i))
        for i in imgs
    )
    return '<div class="gallery">%s</div>' % items


# --------------------------------------------------------------------------
# Page chrome
# --------------------------------------------------------------------------


def social_links(css=""):
    names = (("instagram", "Instagram"), ("facebook", "Facebook"), ("youtube", "YouTube"))
    links = []
    for key, label in names:
        link = cfg("social", key)
        if link:
            links.append(
                '<a href="%s" target="_blank" rel="noopener noreferrer">%s</a>' % (esc(link), label)
            )
    return '<div class="social %s">%s</div>' % (css, "".join(links)) if links else ""


def logo_html():
    logo = find_brand_file("logo")
    if logo:
        inner = '<img class="logo-img" src="%s" alt="%s">' % (esc(logo), esc(brand()))
    else:
        inner = '<span class="logo-mark">%s</span><span class="logo-text">%s</span>' % (
            ICON_ROSE,
            esc(brand()),
        )
    return '<a class="logo" href="%s">%s</a>' % (esc(url("/")), inner)


def nav_html(active):
    def link(path, label):
        cur = ' aria-current="page"' if path == active else ""
        return '<li><a href="%s"%s>%s</a></li>' % (esc(url(path)), cur, esc(label))

    subs = "".join(
        link("/services/%s/" % s["slug"], s["title"]) for s in cfg("services", default=[])
    )
    services_cur = ' aria-current="page"' if active.startswith("/services/") else ""
    services = '<li class="has-sub"><a href="%s"%s>Services</a><ul class="sub">%s</ul></li>' % (
        esc(url("/#services")),
        services_cur,
        subs,
    )
    return (
        '<nav id="primary-nav" class="nav" aria-label="Main"><ul class="nav-list">%s%s%s%s</ul>'
        '<a class="btn btn-sm" href="%s" target="_blank" rel="noopener">WhatsApp us</a></nav>'
    ) % (
        link("/", "Home"),
        link("/about/", "About"),
        services,
        link("/contact/", "Contact"),
        esc(wa_link("Hello %s! I would like to know more about your services." % brand())),
    )


def topbar_html():
    phones = "".join(
        '<a href="tel:+%s">%s: %s</a>' % (intl_digits(p["phone"]), esc(p.get("name", "Call")), esc(p["phone"]))
        for p in people()
    )
    return '<div class="topbar"><div class="wrap"><div class="topbar-phones">%s</div>%s</div></div>' % (
        phones,
        social_links("topbar-social"),
    )


def footer_html():
    services = "".join(
        '<li><a href="%s">%s</a></li>' % (esc(url("/services/%s/" % s["slug"])), esc(s["title"]))
        for s in cfg("services", default=[])
    )
    phones = "".join(
        '<li>%s<br><a href="tel:+%s">%s</a></li>' % (esc(p.get("name", "")), intl_digits(p["phone"]), esc(p["phone"]))
        for p in people()
    )
    email = cfg("contact", "email")
    email_li = '<li><a href="mailto:%s">%s</a></li>' % (esc(email), esc(email)) if email else ""
    hours = cfg("contact", "hours")
    hours_li = "<li>%s</li>" % esc(hours) if hours else ""
    return """
<footer class="site-footer">
  <div class="wrap footer-grid">
    <div>
      <p class="footer-brand">%(brand)s</p>
      <p>%(desc)s</p>
      %(social)s
    </div>
    <div><h2>Services</h2><ul>%(services)s</ul></div>
    <div><h2>Contact</h2><ul>%(phones)s%(email)s%(hours)s</ul></div>
    <div><h2>Visit us</h2><p>%(address)s</p></div>
  </div>
  <div class="wrap footer-bottom"><p>&copy; %(year)s %(brand)s. All rights reserved.</p></div>
</footer>""" % {
        "brand": esc(brand()),
        "desc": esc(cfg("brand", "shortDescription")),
        "social": social_links("footer-social"),
        "services": services,
        "phones": phones,
        "email": email_li,
        "hours": hours_li,
        "address": esc(address_text()),
        "year": date.today().year,
    }


def schema_json(og_image):
    addr = cfg("contact", "address", default={})
    data = {
        "@context": "https://schema.org",
        "@type": "LocalBusiness",
        "name": brand(),
        "description": cfg("brand", "shortDescription"),
        "telephone": "+" + intl_digits(people()[0]["phone"]) if people() and not phone_is_placeholder(people()[0]["phone"]) else "",
        "email": cfg("contact", "email"),
        "image": og_image,
        "url": site_url() + BASE + "/" if site_url() else "",
        "address": {
            "@type": "PostalAddress",
            "streetAddress": ", ".join(x for x in (addr.get("line1"), addr.get("area")) if x),
            "addressLocality": addr.get("city", ""),
            "addressRegion": addr.get("state", ""),
            "postalCode": addr.get("pincode", ""),
            "addressCountry": "IN",
        } if not city_is_placeholder() else "",
        "sameAs": [v for v in cfg("social", default={}).values() if v],
    }
    data = {k: v for k, v in data.items() if v}
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def layout(title, description, path, body, og_image="", noindex=False, schema=False):
    primary = cfg("theme", "primary", default="#b3486e")
    accent = cfg("theme", "accent", default="#c59a46")
    canonical = site_url() + BASE + path if site_url() else ""
    og_abs = ""
    if og_image:
        og_abs = og_image if og_image.startswith("http") else (site_url() + og_image if site_url() else "")
    head = [
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>%s</title>" % esc(title),
        '<meta name="description" content="%s">' % esc(description),
        '<meta name="theme-color" content="%s">' % esc(primary),
        '<meta name="robots" content="noindex">' if noindex else "",
        '<link rel="canonical" href="%s">' % esc(canonical) if canonical else "",
        '<meta property="og:type" content="website">',
        '<meta property="og:site_name" content="%s">' % esc(brand()),
        '<meta property="og:title" content="%s">' % esc(title),
        '<meta property="og:description" content="%s">' % esc(description),
        '<meta property="og:url" content="%s">' % esc(canonical) if canonical else "",
        '<meta property="og:image" content="%s">' % esc(og_abs) if og_abs else "",
        '<meta name="twitter:card" content="%s">' % ("summary_large_image" if og_abs else "summary"),
        '<link rel="icon" href="%s" type="image/svg+xml">' % esc(url("/static/favicon.svg")),
        '<link rel="preconnect" href="https://fonts.googleapis.com">',
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>',
        '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@500'
        '&family=Playfair+Display:wght@500;600;700&family=Poppins:wght@400;500;600&display=swap">',
        '<link rel="stylesheet" href="%s?v=%s">' % (esc(url("/static/style.css")), ASSET_VER),
        "<style>:root{--primary:%s;--accent:%s}</style>" % (esc(primary), esc(accent)),
        '<script type="application/ld+json">%s</script>' % schema_json(og_abs) if schema else "",
    ]
    return """<!doctype html>
<html lang="en">
<head>
%(head)s
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
%(topbar)s
<header class="site-header">
  <div class="wrap nav-row">
    %(logo)s
    <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="primary-nav">
      <span class="sr">Menu</span><span class="bars" aria-hidden="true"></span>
    </button>
    %(nav)s
  </div>
</header>
<main id="main">
%(body)s
</main>
%(footer)s
<a class="wa-float" href="%(wa)s" target="_blank" rel="noopener" aria-label="Chat with us on WhatsApp">%(chat)s<span>WhatsApp</span></a>
<script src="%(js)s?v=%(ver)s" defer></script>
</body>
</html>
""" % {
        "head": "\n".join(h for h in head if h),
        "topbar": topbar_html(),
        "logo": logo_html(),
        "nav": nav_html(path),
        "body": body,
        "footer": footer_html(),
        "wa": esc(wa_link("Hello %s! I would like to know more about your services." % brand())),
        "chat": ICON_CHAT,
        "js": esc(url("/static/site.js")),
        "ver": ASSET_VER,
    }


# --------------------------------------------------------------------------
# Reusable sections
# --------------------------------------------------------------------------


def section_head(eyebrow, title, intro=""):
    intro_html = "<p>%s</p>" % esc(intro) if intro else ""
    return '<div class="section-head"><span class="eyebrow">%s</span><h2>%s</h2>%s</div>' % (
        esc(eyebrow),
        esc(title),
        intro_html,
    )


def banner(title, subtitle="", crumbs=""):
    sub = "<p>%s</p>" % esc(subtitle) if subtitle else ""
    return '<section class="banner"><div class="wrap">%s<h1>%s</h1>%s</div></section>' % (crumbs, esc(title), sub)


def service_cards(services):
    cards = []
    for i, svc in enumerate(services):
        cover, _ = IMGS["services"].get(svc["slug"], (None, []))
        cards.append(
            """<a class="card" href="%s">
  <div class="card-media">%s<span class="card-num">%02d</span></div>
  <div class="card-body"><h3>%s</h3><p class="card-tag">%s</p><p>%s</p><span class="card-link">View designs &rarr;</span></div>
</a>"""
            % (
                esc(url("/services/%s/" % svc["slug"])),
                media(cover, i),
                i + 1,
                esc(svc["title"]),
                esc(svc.get("tagline", "")),
                esc(svc.get("summary", "")),
            )
        )
    return '<div class="cards">%s</div>' % "".join(cards)


def highlights_html():
    items = "".join(
        '<div class="highlight"><span class="spark" aria-hidden="true">&#10022;</span><h3>%s</h3><p>%s</p></div>'
        % (esc(h["title"]), esc(h.get("text", "")))
        for h in cfg("highlights", default=[])
    )
    return '<div class="highlights">%s</div>' % items if items else ""


def process_html():
    steps = cfg("process", default=[])
    if not steps:
        return ""
    items = "".join(
        '<li class="step"><span class="step-num">%d</span><h3>%s</h3><p>%s</p></li>'
        % (i + 1, esc(s["title"]), esc(s.get("text", "")))
        for i, s in enumerate(steps)
    )
    return '<section class="section section-alt"><div class="wrap">%s<ol class="process">%s</ol></div></section>' % (
        section_head("How it works", "Simple from start to finish"),
        items,
    )


def testimonials_html():
    items = cfg("testimonials", default=[])
    review_url = cfg("googleReviewsUrl")
    if not items and not review_url:
        return ""
    quotes = "".join(
        '<figure class="quote"><div class="stars" aria-label="5 out of 5 stars">&#9733;&#9733;&#9733;&#9733;&#9733;</div>'
        "<blockquote>%s</blockquote><figcaption>%s</figcaption></figure>" % (esc(t["text"]), esc(t["name"]))
        for t in items
    )
    grid = '<div class="quotes">%s</div>' % quotes if quotes else ""
    button = ""
    if review_url:
        button = '<p class="center"><a class="btn btn-ghost" href="%s" target="_blank" rel="noopener">See our Google reviews</a></p>' % esc(review_url)
    return '<section class="section"><div class="wrap">%s%s%s</div></section>' % (
        section_head("Happy clients", "What our customers say"),
        grid,
        button,
    )


def enquiry_form(preselect=""):
    options = ['<option value="">Select a service</option>']
    titles = [s["title"] for s in cfg("services", default=[])] + ["Something else"]
    for t in titles:
        selected = " selected" if t == preselect else ""
        options.append('<option value="%s"%s>%s</option>' % (esc(t), selected, esc(t)))
    key = cfg("form", "web3formsAccessKey")
    if key:
        buttons = (
            '<button class="btn" type="submit">Send enquiry</button>'
            '<button class="btn btn-ghost" type="button" data-wa-send>Chat on WhatsApp instead</button>'
        )
    else:
        buttons = '<button class="btn btn-wa" type="submit">Send on WhatsApp</button>'
    return """
<form class="enquiry" data-enquiry data-brand="%(brand)s" data-wa="%(wa)s"%(endpoint)s%(key)s>
  <div class="field-row">
    <div class="field"><label for="f-name">Your name *</label><input id="f-name" name="name" type="text" autocomplete="name" required></div>
    <div class="field"><label for="f-phone">Phone number *</label><input id="f-phone" name="phone" type="tel" inputmode="tel" autocomplete="tel" pattern="[0-9+ \\-]{8,18}" title="Enter a valid phone number" required></div>
  </div>
  <div class="field-row">
    <div class="field"><label for="f-service">Service</label><select id="f-service" name="service">%(options)s</select></div>
    <div class="field"><label for="f-date">Event date (if known)</label><input id="f-date" name="event_date" type="date"></div>
  </div>
  <div class="field"><label for="f-email">Email (optional)</label><input id="f-email" name="email" type="email" autocomplete="email"></div>
  <div class="field"><label for="f-message">Tell us your requirement</label><textarea id="f-message" name="message" rows="4"></textarea></div>
  <input class="hp" type="checkbox" name="botcheck" tabindex="-1" autocomplete="off" aria-hidden="true">
  <div class="form-actions">%(buttons)s</div>
  <p class="form-status" role="status" aria-live="polite"></p>
</form>""" % {
        "brand": esc(brand()),
        "wa": wa_number(),
        "endpoint": ' data-endpoint="https://api.web3forms.com/submit"' if key else "",
        "key": attr("data-key", key),
        "options": "".join(options),
        "buttons": buttons,
    }


def enquire_section(preselect=""):
    return """
<section class="section enquire" id="enquire">
  <div class="wrap enquire-grid">
    <div class="enquire-copy">
      <span class="eyebrow">Get in touch</span>
      <h2>Book your packaging service</h2>
      <p>Tell us about your occasion and we will get back to you with ideas and a quote. The quickest way to reach us is WhatsApp.</p>
      <p class="enquire-buttons"><a class="btn btn-wa" href="%(wa)s" target="_blank" rel="noopener">Chat on WhatsApp</a>%(call)s</p>
    </div>
    <div class="form-card">%(form)s</div>
  </div>
</section>""" % {
        "wa": esc(wa_link("Hello %s! I would like to make an enquiry." % brand())),
        "call": '<a class="btn btn-ghost" href="tel:+%s">Call us</a>' % intl_digits(people()[0]["phone"]) if people() else "",
        "form": enquiry_form(preselect),
    }


def cta_band(text, button_label, link):
    return """
<section class="cta-band"><div class="wrap">
  <h2>%s</h2>
  <a class="btn btn-light" href="%s" target="_blank" rel="noopener">%s</a>
</div></section>""" % (esc(text), esc(link), esc(button_label))


# --------------------------------------------------------------------------
# Pages
# --------------------------------------------------------------------------


def hero_section():
    slides = IMGS["hero"]
    if slides:
        tags = []
        for i, img in enumerate(slides):
            cls = "hero-slide is-active" if i == 0 else "hero-slide"
            extra = ' fetchpriority="high"' if i == 0 else ""
            tags.append(
                '<img class="%s" src="%s" alt="" loading="%s" decoding="async"%s>'
                % (cls, esc(img.src), "eager" if i == 0 else "lazy", extra)
            )
        media_html = '<div class="hero-media">%s</div>' % "".join(tags)
    else:
        media_html = (
            '<div class="hero-media hero-fallback"><span class="hero-deco d1">%s</span>'
            '<span class="hero-deco d2">%s</span></div>' % (ICON_ROSE, ICON_CANDLE)
        )
    hindi = cfg("brand", "taglineHi")
    hindi_html = '<p class="hero-hi" lang="hi">%s</p>' % esc(hindi) if hindi else ""
    return """
<section class="hero">
  %(media)s
  <div class="wrap hero-inner">
    <span class="hero-eyebrow">%(eyebrow)s</span>
    <h1>%(headline)s</h1>
    %(hindi)s
    <p class="hero-sub">%(sub)s</p>
    <div class="hero-actions">
      <a class="btn btn-wa" href="%(wa)s" target="_blank" rel="noopener">Book on WhatsApp</a>
      <a class="btn btn-light-outline" href="#services">Explore services</a>
    </div>
  </div>
</section>""" % {
        "media": media_html,
        "eyebrow": esc(cfg("hero", "eyebrow")),
        "headline": esc(cfg("hero", "headline", default=brand())),
        "hindi": hindi_html,
        "sub": esc(cfg("hero", "subheading")),
        "wa": esc(wa_link("Hello %s! I would like to book a packaging service." % brand())),
    }


def about_images(count):
    imgs = IMGS["about"][:count]
    cells = []
    for i in range(count):
        cells.append('<div class="split-item">%s</div>' % media(imgs[i] if i < len(imgs) else None, i + 1))
    return '<div class="split-media">%s</div>' % "".join(cells)


def home_page():
    services = cfg("services", default=[])
    sample = []
    depth = 0
    while len(sample) < 8:
        added = False
        for svc in services:
            gal = IMGS["services"][svc["slug"]][1]
            if depth < len(gal) and len(sample) < 8:
                sample.append(gal[depth])
                added = True
        if not added:
            break
        depth += 1
    body = """
%(hero)s
<section class="section">
  <div class="wrap split">
    <div class="split-copy">
      <span class="eyebrow">Who we are</span>
      <h2>%(about_h)s</h2>
      %(about_p)s
      <p><a class="btn btn-ghost" href="%(about_url)s">More about us</a></p>
    </div>
    %(about_img)s
  </div>
  <div class="wrap">%(highlights)s</div>
</section>
<section class="section section-alt" id="services">
  <div class="wrap">
    %(svc_head)s
    %(cards)s
  </div>
</section>
<section class="section" id="gallery">
  <div class="wrap">
    %(gal_head)s
    %(gallery)s
  </div>
</section>
%(process)s
%(testimonials)s
%(enquire)s
""" % {
        "hero": hero_section(),
        "about_h": esc(cfg("about", "heading")),
        "about_p": paragraphs(cfg("about", "paragraphs", default=[])[:1]),
        "about_url": esc(url("/about/")),
        "about_img": about_images(2),
        "highlights": highlights_html(),
        "svc_head": section_head("Our services", "What we offer"),
        "cards": service_cards(services),
        "gal_head": section_head("Our creations", "A glimpse of our work"),
        "gallery": gallery(sample, "home", placeholders=8),
        "process": process_html(),
        "testimonials": testimonials_html(),
        "enquire": enquire_section(),
    }
    og = IMGS["hero"][0].src if IMGS["hero"] else (find_brand_file("og") or "")
    title = "%s | Trousseau Packing, Wedding Gift Packing & Gift Hampers%s" % (brand(), location_suffix())
    return layout(title, cfg("brand", "shortDescription"), "/", body, og_image=find_brand_file("og") or og, schema=True)


def about_page():
    body = """
%(banner)s
<section class="section">
  <div class="wrap split">
    <div class="split-copy">
      <span class="eyebrow">About us</span>
      <h2>%(h)s</h2>
      %(p)s
    </div>
    %(img)s
  </div>
  <div class="wrap">%(highlights)s</div>
</section>
%(process)s
%(cta)s
""" % {
        "banner": banner("About " + brand(), cfg("brand", "tagline")),
        "h": esc(cfg("about", "heading")),
        "p": paragraphs(cfg("about", "paragraphs", default=[])),
        "img": about_images(2),
        "highlights": highlights_html(),
        "process": process_html(),
        "cta": cta_band(
            "Planning a wedding or celebration?",
            "Chat with us on WhatsApp",
            wa_link("Hello %s! I would like to know more about your services." % brand()),
        ),
    }
    return layout(
        "About Us | %s%s" % (brand(), location_suffix()),
        "Learn about %s - handcrafted trousseau packing, wedding gift packing and gift hampers%s." % (brand(), location_suffix()),
        "/about/",
        body,
        og_image=find_brand_file("og"),
    )


def service_page(svc, index):
    slug = svc["slug"]
    cover, gal = IMGS["services"][slug]
    others = [s for s in cfg("services", default=[]) if s["slug"] != slug]
    crumbs = '<p class="crumbs"><a href="%s">Home</a> / <a href="%s">Services</a> / %s</p>' % (
        esc(url("/")),
        esc(url("/#services")),
        esc(svc["title"]),
    )
    body = """
%(banner)s
<section class="section">
  <div class="wrap">
    <div class="prose">%(details)s</div>
    %(gallery)s
  </div>
</section>
%(cta)s
<section class="section section-alt">
  <div class="wrap">%(more_head)s%(more)s</div>
</section>
%(enquire)s
""" % {
        "banner": banner(svc["title"], svc.get("tagline", ""), crumbs),
        "details": paragraphs(svc.get("details", [svc.get("summary", "")])),
        "gallery": gallery(gal, "svc-" + slug, placeholders=6),
        "cta": cta_band(
            "Like what you see? Tell us about your %s." % svc["title"].lower(),
            "Enquire on WhatsApp",
            wa_link("Hello %s! I would like to know more about %s." % (brand(), svc["title"])),
        ),
        "more_head": section_head("Explore more", "Our other services"),
        "more": service_cards(others),
        "enquire": enquire_section(svc["title"]),
    }
    title = "%s%s | %s" % (svc["title"], location_suffix(), brand())
    return layout(title, svc.get("summary", ""), "/services/%s/" % slug, body, og_image=cover.src if cover else find_brand_file("og"))


def contact_page():
    people_html = "".join(
        '<li><span>%s</span><a href="tel:+%s">%s</a></li>' % (esc(p.get("name", "Call")), intl_digits(p["phone"]), esc(p["phone"]))
        for p in people()
    )
    email = cfg("contact", "email")
    email_html = '<li><span>Email</span><a href="mailto:%s">%s</a></li>' % (esc(email), esc(email)) if email else ""
    hours = cfg("contact", "hours")
    hours_html = "<li><span>Hours</span>%s</li>" % esc(hours) if hours else ""
    map_html = ""
    if not city_is_placeholder():
        map_html = (
            '<section class="map"><iframe title="%s location on Google Maps" '
            'src="https://www.google.com/maps?q=%s&amp;output=embed" loading="lazy" '
            'referrerpolicy="no-referrer-when-downgrade" allowfullscreen></iframe></section>'
        ) % (esc(brand()), quote(address_text()))
    body = """
%(banner)s
<section class="section">
  <div class="wrap contact-grid">
    <div class="form-card"><h2>Book your packaging service</h2>%(form)s</div>
    <div class="contact-info">
      <span class="eyebrow">Contact us</span>
      <h2>%(brand)s</h2>
      <p>%(desc)s</p>
      <ul class="contact-list">
        %(people)s
        <li><span>WhatsApp</span><a href="%(wa)s" target="_blank" rel="noopener">Chat with us</a></li>
        %(email)s
        <li><span>Address</span>%(address)s</li>
        %(hours)s
      </ul>
      %(social)s
    </div>
  </div>
</section>
%(map)s
""" % {
        "banner": banner("Contact us", "We would love to hear about your occasion."),
        "form": enquiry_form(),
        "brand": esc(brand()),
        "desc": esc(cfg("brand", "shortDescription")),
        "people": people_html,
        "wa": esc(wa_link("Hello %s!" % brand())),
        "email": email_html,
        "address": esc(address_text()),
        "hours": hours_html,
        "social": social_links("contact-social"),
        "map": map_html,
    }
    return layout(
        "Contact %s%s" % (brand(), location_suffix()),
        "Contact %s to book trousseau packing, wedding gift packing, saree packaging or gift hampers%s." % (brand(), location_suffix()),
        "/contact/",
        body,
    )


def not_found_page():
    body = """
<section class="section"><div class="wrap center">
  <h1>Page not found</h1>
  <p>Sorry, we could not find that page.</p>
  <p><a class="btn" href="%s">Back to home</a></p>
</div></section>""" % esc(url("/"))
    return layout("Page not found | " + brand(), "Page not found", "/404.html", body, noindex=True)


# --------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------


def copy_images():
    def ignore(directory, names):
        skip = []
        for n in names:
            p = Path(directory) / n
            if n.startswith((".", "_")) or (p.is_file() and p.suffix.lower() not in IMAGE_EXT):
                skip.append(n)
        return skip

    shutil.copytree(IMAGES_DIR, DIST_DIR / "images", ignore=ignore)


def ensure_image_folders():
    for rel in ("hero", "about", "brand"):
        (IMAGES_DIR / rel).mkdir(parents=True, exist_ok=True)
    for svc in cfg("services", default=[]):
        (IMAGES_DIR / "services" / svc["slug"]).mkdir(parents=True, exist_ok=True)


def collect_warnings():
    if not people() or any(phone_is_placeholder(p["phone"]) for p in people()):
        WARNINGS.append("Phone number in site.json is still a placeholder (contact.people).")
    if phone_is_placeholder(cfg("contact", "whatsapp")):
        WARNINGS.append("WhatsApp number in site.json is still a placeholder (contact.whatsapp).")
    if city_is_placeholder():
        WARNINGS.append("Address in site.json is still a placeholder (contact.address) - the map is hidden until it is filled in.")
    if not site_url():
        WARNINGS.append('"siteUrl" is empty - set it to your final address (e.g. https://www.example.in) for sitemap, canonical and share previews.')
    if not cfg("form", "web3formsAccessKey"):
        WARNINGS.append("No Web3Forms access key - the enquiry form will open WhatsApp instead of sending an email (this is fine).")
    known = {s["slug"] for s in cfg("services", default=[])}
    services_dir = IMAGES_DIR / "services"
    if services_dir.is_dir():
        for folder in sorted(services_dir.iterdir()):
            if folder.is_dir() and folder.name not in known and not folder.name.startswith((".", "_")):
                WARNINGS.append('Folder images/services/%s does not match any service slug in site.json, so it is not used.' % folder.name)
    for name, kb in HEAVY:
        WARNINGS.append("%s is %.1f MB - please compress it (aim for under %d KB) so the site stays fast." % (name, kb / 1024.0, HEAVY_KB))


def build():
    global CFG, BASE, ASSET_VER
    try:
        CFG = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        sys.exit("site.json has a typo near line %d, column %d: %s" % (exc.lineno, exc.colno, exc.msg))
    BASE = str(cfg("basePath")).rstrip("/")
    WARNINGS.clear()
    HEAVY.clear()

    ensure_image_folders()
    load_images()

    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    DIST_DIR.mkdir(parents=True)
    copy_images()
    shutil.copytree(STATIC_DIR, DIST_DIR / "static")

    digest = hashlib.md5()
    for name in ("style.css", "site.js"):
        digest.update((STATIC_DIR / name).read_bytes())
    ASSET_VER = digest.hexdigest()[:8]

    pages = ["/", "/about/", "/contact/"]
    write("index.html", home_page())
    write("about/index.html", about_page())
    write("contact/index.html", contact_page())
    for i, svc in enumerate(cfg("services", default=[])):
        path = "/services/%s/" % svc["slug"]
        pages.append(path)
        write("services/%s/index.html" % svc["slug"], service_page(svc, i))
    write("404.html", not_found_page())

    base_url = site_url()
    if base_url:
        today = date.today().isoformat()
        entries = "".join(
            "  <url><loc>%s</loc><lastmod>%s</lastmod></url>\n" % (esc(base_url + BASE + p), today) for p in pages
        )
        write(
            "sitemap.xml",
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n%s</urlset>\n' % entries,
        )
        write("robots.txt", "User-agent: *\nAllow: /\nSitemap: %s/sitemap.xml\n" % (base_url + BASE))
    else:
        write("robots.txt", "User-agent: *\nAllow: /\n")
    write(
        "_headers",
        "/static/*\n  Cache-Control: public, max-age=31536000, immutable\n"
        "/images/*\n  Cache-Control: public, max-age=86400\n",
    )

    collect_warnings()
    counts = ["hero: %d" % len(IMGS["hero"]), "about: %d" % len(IMGS["about"])]
    for svc in cfg("services", default=[]):
        counts.append("%s: %d" % (svc["slug"], len(IMGS["services"][svc["slug"]][1])))
    print("Built %d pages into %s" % (len(pages) + 1, DIST_DIR))
    print("Photos found -> " + ", ".join(counts))
    if WARNINGS:
        print("\nBefore you launch:")
        for w in WARNINGS:
            print("  - " + w)


# --------------------------------------------------------------------------
# Local preview server
# --------------------------------------------------------------------------


def snapshot():
    files = [f for root in (IMAGES_DIR, STATIC_DIR) for f in root.rglob("*") if f.is_file()]
    files += [CONFIG_FILE, Path(__file__)]
    return len(files), max(f.stat().st_mtime for f in files)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def serve(port):
    handler = partial(QuietHandler, directory=str(DIST_DIR))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print("\nPreview running at http://127.0.0.1:%d  (Ctrl+C to stop)" % port)
    last = snapshot()
    try:
        while True:
            time.sleep(1)
            current = snapshot()
            if current != last:
                last = current
                print("\nChange detected - rebuilding...")
                try:
                    build()
                except SystemExit as exc:
                    print(exc)
    except KeyboardInterrupt:
        server.shutdown()


def main():
    parser = argparse.ArgumentParser(description="Build the Roses and Candles website.")
    parser.add_argument("--serve", action="store_true", help="preview locally and rebuild on changes")
    parser.add_argument("--port", type=int, default=8123)
    args = parser.parse_args()
    build()
    if args.serve:
        serve(args.port)


if __name__ == "__main__":
    main()
