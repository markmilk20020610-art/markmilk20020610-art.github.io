#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zero-dependency static site generator for Budget Home Coffee.
Usage:
  python scripts/build.py            # production build -> dist/  (uses config base_url/base_path)
  python scripts/build.py --local    # local preview build -> dist_local/ (base_path="")
"""
import json, os, re, sys, html, shutil, datetime, argparse, hashlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, "content", "posts")
SITE = os.path.join(ROOT, "site")
PUBLIC = os.path.join(ROOT, "public")

# ---------------------------------------------------------------- helpers
def load_cfg():
    with open(os.path.join(ROOT, "config.json"), encoding="utf-8") as f:
        return json.load(f)

def slugify(s):
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return re.sub(r"-+", "-", s).strip("-")

def esc(s):
    return html.escape(str(s or ""), quote=True)

def fmt_date(d):
    try:
        dt = datetime.date.fromisoformat(str(d)[:10])
        return f"{dt.strftime('%B')} {dt.day}, {dt.year}"
    except Exception:
        return str(d)

def read_posts():
    posts = []
    if not os.path.isdir(CONTENT):
        return posts
    for fn in os.listdir(CONTENT):
        if not fn.endswith(".json"):
            continue
        try:
            with open(os.path.join(CONTENT, fn), encoding="utf-8") as f:
                p = json.load(f)
            p.setdefault("slug", fn[:-5])
            p.setdefault("date", "2026-01-01")
            p.setdefault("updated", p["date"])
            p.setdefault("tags", [])
            p.setdefault("faq", [])
            p.setdefault("takeaways", [])
            posts.append(p)
        except Exception as e:
            print("WARN bad post", fn, e)
    posts.sort(key=lambda p: (p.get("date", ""), p.get("slug", "")), reverse=True)
    return posts

# ---------------------------------------------------------------- markdown
def inline_md(text):
    text = esc(text)
    codes = []
    def keep_code(m):
        codes.append(m.group(1))
        return f"\x00{len(codes)-1}\x00"
    text = re.sub(r"`([^`]+)`", keep_code, text)
    text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", r'<img src="\2" alt="\1" loading="lazy">', text)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
    for i, c in enumerate(codes):
        text = text.replace(f"\x00{i}\x00", f"<code>{c}</code>")
    return text

def md_to_html(md):
    lines = (md or "").replace("\r\n", "\n").split("\n")
    out, i, n = [], 0, len(lines)
    while i < n:
        line = lines[i]
        s = line.strip()
        if not s:
            i += 1; continue
        # code fence
        if s.startswith("```"):
            buf = []; i += 1
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(esc(lines[i])); i += 1
            i += 1
            out.append("<pre><code>" + "\n".join(buf) + "</code></pre>")
            continue
        # table
        if s.startswith("|") and i + 1 < n and re.match(r"^\s*\|?[\s:\-|]+\|[\s:\-|]*$", lines[i+1]) and "-" in lines[i+1]:
            rows = []
            header = [c.strip() for c in s.strip("|").split("|")]
            i += 2
            while i < n and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            th = "".join(f"<th>{inline_md(c)}</th>" for c in header)
            body = "".join("<tr>" + "".join(f"<td>{inline_md(c)}</td>" for c in r) + "</tr>" for r in rows)
            out.append(f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>')
            continue
        # headings
        m = re.match(r"^(#{2,4})\s+(.*)$", s)
        if m:
            lvl = len(m.group(1))
            txt = inline_md(m.group(2))
            anchor = slugify(re.sub(r"[*`\[\]()]", "", m.group(2)))
            out.append(f'<h{lvl} id="{anchor}">{txt}</h{lvl}>')
            i += 1; continue
        if re.match(r"^---+$", s) or re.match(r"^\*\*\*+$", s):
            out.append("<hr>"); i += 1; continue
        # blockquote
        if s.startswith(">"):
            buf = []
            while i < n and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip()[1:].strip()); i += 1
            out.append("<blockquote><p>" + inline_md(" ".join(buf)) + "</p></blockquote>")
            continue
        # lists
        if re.match(r"^[-*+]\s+", s):
            items = []
            while i < n and re.match(r"^[-*+]\s+", lines[i].strip()):
                items.append(f"<li>{inline_md(re.sub(r'^[-*+]\\s+', '', lines[i].strip()))}</li>"); i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
            continue
        if re.match(r"^\d+[.)]\s+", s):
            items = []
            while i < n and re.match(r"^\d+[.)]\s+", lines[i].strip()):
                items.append(f"<li>{inline_md(re.sub(r'^\\d+[.)]\\s+', '', lines[i].strip()))}</li>"); i += 1
            out.append("<ol>" + "".join(items) + "</ol>")
            continue
        # paragraph
        buf = [s]; i += 1
        while i < n and lines[i].strip() and not re.match(r"^(#{2,4}\s|[-*+]\s|\d+[.)]\s|>|\||```|---+$|\*\*\*+$)", lines[i].strip()):
            buf.append(lines[i].strip()); i += 1
        out.append("<p>" + inline_md(" ".join(buf)) + "</p>")
    return "\n".join(out)

# ---------------------------------------------------------------- icons / logo
LOGO_SVG = '''<svg class="logo-mark" viewBox="0 0 40 40" aria-hidden="true"><rect width="40" height="40" rx="10" fill="#3b2314"/><path d="M9 15h17v9a6 6 0 0 1-6 6h-5a6 6 0 0 1-6-6v-9z" fill="#faf6f0"/><path d="M26 17h2.5a4 4 0 0 1 0 8H26" fill="none" stroke="#faf6f0" stroke-width="2.2"/><path d="M13 11c0-2 2-2 2-4M18 11c0-2 2-2 2-4M23 11c0-2 2-2 2-4" stroke="#c07a3e" stroke-width="2" fill="none" stroke-linecap="round"/></svg>'''

def layout(cfg, base, *, title, description, canonical_path, content, extra_head="", jsonld=None,
           og_type="website", active="", robots="index,follow,max-image-preview:large"):
    full_title = title if title == cfg["brand"] else f"{title} | {cfg['brand']}"
    canonical = cfg["base_url"].rstrip("/") + canonical_path
    og_image = cfg["base_url"].rstrip("/") + "/static/covers/" + (slugify(title) if False else "") + "og-default.svg"
    if extra_head.startswith("<!--og:"):
        og_image = extra_head.split("-->")[0][7:]
        extra_head = extra_head.split("-->", 1)[1]
    ld = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in (jsonld or []))
    ads = ""
    if cfg.get("adsense_client"):
        ads = (f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={esc(cfg["adsense_client"])}" crossorigin="anonymous"></script>')
    verify = ""
    if cfg.get("google_site_verification"):
        verify += f'<meta name="google-site-verification" content="{esc(cfg["google_site_verification"])}">'
    if cfg.get("bing_site_verification"):
        verify += f'<meta name="msvalidate.01" content="{esc(cfg["bing_site_verification"])}">'
    verify = ""
    if cfg.get("google_site_verification"):
        verify += f'<meta name="google-site-verification" content="{esc(cfg["google_site_verification"])}">'
    if cfg.get("bing_site_verification"):
        verify += f'<meta name="msvalidate.01" content="{esc(cfg["bing_site_verification"])}">'
    monetag = ""
    if cfg.get("monetag_zone"):
        monetag = f'<script src="//libtl.com/sdk.js" data-zone="{esc(cfg["monetag_zone"])}" data-sdk="show_{esc(cfg["monetag_zone"])}"></script>'
    nav = [("Home", f"{base}/", "home"), ("Guides", f"{base}/posts/", "posts"), ("About", f"{base}/about/", "about"), ("Contact", f"{base}/contact/", "contact")]
    nav_html = "".join(
        '<a href="%s"%s>%s</a>' % (u, ' class="active"' if k == active else "", t) for t, u, k in nav)
    year = datetime.date.today().year
    return f'''<!DOCTYPE html>
<html lang="{esc(cfg.get("language", "en"))}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="robots" content="{esc(robots)}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:site_name" content="{esc(cfg["brand"])}">
<meta property="og:type" content="{og_type}">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{esc(og_image)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{esc(og_image)}">
<meta name="theme-color" content="#3b2314">
{verify}
<link rel="icon" href="{base}/static/favicon.svg" type="image/svg+xml">
<link rel="alternate" type="application/rss+xml" title="{esc(cfg["brand"])}" href="{base}/rss.xml">
<link rel="stylesheet" href="{base}/static/style.css">
{ads}{monetag}{extra_head}{ld}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="{base}/"><img class="logo-mark" src="{base}/static/logo.svg" alt="" width="38" height="38"><span>{esc(cfg["brand"])}</span></a>
    <nav class="nav" aria-label="Main">{nav_html}</nav>
  </div>
</header>
<main id="main">{content}</main>
<footer class="site-footer">
  <div class="wrap footer-grid">
    <div>
      <a class="brand brand-footer" href="{base}/"><img class="logo-mark" src="{base}/static/logo.svg" alt="" width="38" height="38"><span>{esc(cfg["brand"])}</span></a>
      <p class="footer-desc">{esc(cfg.get("description", ""))}</p>
      <p class="footer-small">{esc(cfg.get("affiliate_disclosure", ""))}</p>
    </div>
    <div>
      <h4>Explore</h4>
      <a href="{base}/posts/">All guides</a>
      <a href="{base}/about/">About us</a>
      <a href="{base}/contact/">Contact</a>
      <a href="{base}/rss.xml">RSS feed</a>
      <a href="{base}/sitemap.xml">Sitemap</a>
      <a href="{base}/sitemap.xml">Sitemap</a>
    </div>
    <div>
      <h4>Legal</h4>
      <a href="{base}/privacy-policy/">Privacy Policy</a>
      <a href="{base}/disclaimer/">Disclaimer</a>
      <a href="{base}/terms/">Terms of Use</a>
      <a href="{base}/affiliate-disclosure/">Affiliate Disclosure</a>
    </div>
  </div>
  <div class="wrap footer-bottom">&copy; {year} {esc(cfg["brand"])}. All rights reserved.</div>
</footer>
</body>
</html>'''

# ---------------------------------------------------------------- page builders
def post_card(base, p):
    cover = p.get("cover") or f"covers/{p['slug']}.svg"
    return f'''<article class="card">
  <a class="card-cover" href="{base}/posts/{p['slug']}/"><img src="{base}/static/{esc(cover)}" alt="{esc(p.get('cover_alt') or p['title'])}" loading="lazy" width="1200" height="630"></a>
  <div class="card-body">
    <span class="badge">{esc(p.get('cluster', 'Guide'))}</span>
    <h3><a href="{base}/posts/{p['slug']}/">{esc(p['title'])}</a></h3>
    <p>{esc(p.get('excerpt', ''))}</p>
    <div class="card-meta">{esc(fmt_date(p['date']))} &middot; {esc(str(p.get('reading_minutes', 6)))} min read</div>
  </div>
</article>'''

def build_post(cfg, base, p, all_posts):
    url = f"{base}/posts/{p['slug']}/"
    canonical_path = f"/posts/{p['slug']}/"
    cover = p.get("cover") or f"covers/{p['slug']}.svg"
    body = md_to_html(p.get("body_md", ""))
    toc_items = []
    for line in (p.get("body_md") or "").splitlines():
        m2 = re.match(r"^##\s+(.*)$", line.strip())
        if m2:
            raw = m2.group(1)
            toc_items.append((slugify(re.sub(r"[*`\[\]()]", "", raw)), raw))
    toc_html = ""
    if len(toc_items) >= 3:
        lis = "".join(f'<li><a href="#{a}">{inline_md(t)}</a></li>' for a, t in toc_items)
        toc_html = f'<nav class="toc" aria-label="Table of contents"><strong>In this guide</strong><ol>{lis}</ol></nav>'
    takeaways = ""
    if p.get("takeaways"):
        items = "".join(f"<li>{inline_md(x)}</li>" for x in p["takeaways"])
        takeaways = f'<aside class="takeaways"><h2>Key takeaways</h2><ul>{items}</ul></aside>'
    faq_html = ""
    if p.get("faq"):
        qa = "".join(f'<details><summary>{inline_md(x["q"])}</summary><p>{inline_md(x["a"])}</p></details>' for x in p["faq"])
        faq_html = f'<section class="faq"><h2>Frequently asked questions</h2>{qa}</section>'
    related = [q for q in all_posts if q["slug"] != p["slug"] and q.get("cluster") == p.get("cluster")][:3]
    if len(related) < 3:
        related += [q for q in all_posts if q["slug"] != p["slug"] and q not in related][:3 - len(related)]
    related_html = ""
    if related:
        related_html = '<section class="related"><h2>Keep reading</h2><div class="grid grid-3">' + "".join(post_card(base, q) for q in related) + "</div></section>"
    cluster_slug = next((c["slug"] for c in cfg.get("clusters", []) if c["name"] == p.get("cluster")), None)
    cluster_link = f'<a href="{base}/category/{cluster_slug}/">{esc(p.get("cluster"))}</a>' if cluster_slug else esc(p.get("cluster", "Guide"))
    affiliate_note = ""
    if p.get("affiliate"):
        affiliate_note = f'<p class="affiliate-note">Disclosure: this article contains affiliate links. If you buy through them, we may earn a commission at no extra cost to you. <a href="{base}/affiliate-disclosure/">Learn more</a>.</p>'
    content = f'''<article class="post">
  <div class="wrap narrow">
    <nav class="breadcrumb" aria-label="Breadcrumb"><a href="{base}/">Home</a> <span>/</span> <a href="{base}/posts/">Guides</a> <span>/</span> {cluster_link}</nav>
    <h1>{esc(p['title'])}</h1>
    <p class="post-meta">By {esc(cfg["author"]["name"])} &middot; Published {esc(fmt_date(p['date']))} &middot; Updated {esc(fmt_date(p.get('updated', p['date'])))} &middot; {esc(str(p.get('reading_minutes', 6)))} min read</p>
    {affiliate_note}
    <figure class="post-cover"><img src="{base}/static/{esc(cover)}" alt="{esc(p.get('cover_alt') or p['title'])}" width="1200" height="630" fetchpriority="high"></figure>
    {toc_html}
    <div class="prose">{body}</div>
    {takeaways}
    {faq_html}
    <div class="author-box">
      <div class="avatar" aria-hidden="true">BC</div>
      <div><strong>{esc(cfg["author"]["name"])}</strong><p>{esc(cfg["author"]["bio"])}</p></div>
    </div>
  </div>
  <div class="wrap">{related_html}</div>
</article>'''
    faq_ld = None
    if p.get("faq"):
        faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": x["q"], "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"[*`\[\]]", "", x["a"])}} for x in p["faq"]]}
    root_url = cfg["base_url"].rstrip("/")
    kw = ", ".join([x for x in ([p.get("target_keyword", "")] + (p.get("tags") or [])) if x])
    article_ld = {"@context": "https://schema.org", "@type": "Article", "headline": p["title"], "description": p.get("meta_description", ""),
                  "image": [root_url + f"/static/{cover}"], "datePublished": p["date"], "dateModified": p.get("updated", p["date"]),
                  "articleSection": p.get("cluster", ""), "keywords": kw, "wordCount": p.get("word_count", 0),
                  "inLanguage": cfg.get("language", "en"), "isAccessibleForFree": True,
                  "author": {"@type": "Organization", "name": cfg["author"]["name"], "url": root_url + "/about/"},
                  "publisher": {"@type": "Organization", "name": cfg["brand"], "url": root_url + "/",
                                "logo": {"@type": "ImageObject", "url": root_url + "/static/logo.svg"}},
                  "isPartOf": {"@type": "Blog", "name": cfg["brand"], "url": root_url + "/"},
                  "mainEntityOfPage": {"@type": "WebPage", "@id": root_url + canonical_path}}
    bc_ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": cfg["base_url"].rstrip("/") + "/"},
        {"@type": "ListItem", "position": 2, "name": "Guides", "item": cfg["base_url"].rstrip("/") + "/posts/"},
        {"@type": "ListItem", "position": 3, "name": p["title"], "item": cfg["base_url"].rstrip("/") + canonical_path}]}
    og_img = cfg["base_url"].rstrip("/") + f"/static/{cover}"
    return layout(cfg, base, title=p["title"], description=p.get("meta_description", p.get("excerpt", "")), canonical_path=canonical_path,
                  content=content, og_type="article", active="posts", jsonld=[article_ld, bc_ld] + ([faq_ld] if faq_ld else []),
                  extra_head=(f"<!--og:{og_img}-->"
                              f'<meta property="article:published_time" content="{esc(p["date"])}">'
                              f'<meta property="article:modified_time" content="{esc(p.get("updated", p["date"]))}">'
                              f'<meta property="article:section" content="{esc(p.get("cluster", ""))}">'))

def simple_page(cfg, base, *, slug, title, description, body_md, active=""):
    content = f'''<div class="wrap narrow page-simple"><nav class="breadcrumb"><a href="{base}/">Home</a> <span>/</span> {esc(title)}</nav><h1>{esc(title)}</h1><div class="prose">{md_to_html(body_md)}</div></div>'''
    return layout(cfg, base, title=title, description=description, canonical_path=f"/{slug}/", content=content, active=active)

def legal_pages(cfg, base=""):
    email = cfg.get("contact_email", "")
    brand = cfg["brand"]
    return {
        "about": dict(title="About Budget Home Coffee", description=f"Who we are and why we publish beginner-friendly coffee guides at {brand}.",
            body=f"""## Why {brand} exists

Good coffee at home should not require a $1,000 espresso machine or a barista course. {brand} publishes plain-English guides for beginners who want cafe-quality coffee on a realistic budget.

## What you will find here

- **Brewing ratios and recipes** for pour-over, French press, cold brew, AeroPress and espresso
- **Budget gear picks** that focus on value rather than hype
- **Troubleshooting guides** for sour, bitter, weak or watery coffee
- **Cleaning and descaling** routines that keep budget gear working for years

## How we write

Every guide starts with the method, the ratio and the gear we used. We avoid vague advice like "brew until it tastes right" and give you numbers you can adjust. When something depends on your grinder or beans, we say so.

## How we research and test

- We brew each recipe at home on budget gear (drip machines, French press, AeroPress, moka pot and entry-level espresso machines) and record the ratio, grind, brew time and water temperature that worked.
- Gear picks come from published specifications, hands-on use where we say we used it, and patterns in verified buyer reviews. We do not claim to have tested products we have never handled.
- Where a number depends on your equipment (burr size, pump pressure, basket size), we say so and give you a range to adjust.

## Corrections policy

If you find an error, email us with the page URL. When we change facts we update the "Updated" date shown on the article. Substantive corrections are noted in the article itself.

## How we make money

{brand} is free to read. We earn from display advertising (Google AdSense) and affiliate links. Advertising and commissions never decide what we recommend: if a cheap tool works, we say so, and we tell you when the upgrade is not worth it.

## How we research and test

- We brew each recipe at home on budget gear (drip machines, French press, AeroPress, moka pot and entry-level espresso machines) and record the ratio, grind, brew time and water temperature that worked.
- Gear picks come from published specifications, hands-on use where we say we used it, and patterns in verified buyer reviews. We do not claim to have tested products we have never handled.
- Where a number depends on your equipment (burr size, pump pressure, basket size), we say so and give you a range to adjust.

## Corrections policy

If you find an error, email us with the page URL. When we change facts we update the "Updated" date shown on the article. Substantive corrections are noted in the article itself.

## How we make money

{brand} is free to read. We earn from display advertising (Google AdSense) and affiliate links. Advertising and commissions never decide what we recommend: if a cheap tool works, we say so, and we tell you when the upgrade is not worth it.

## Editorial team

{brand} is written by the {cfg['author']['name']}. We are coffee enthusiasts, not certified baristas or medical professionals. Nothing on this site is medical advice.

Questions or corrections? [Contact us]({base}/contact/)."""),
        "contact": dict(title="Contact", description=f"Get in touch with the {brand} editorial team.",
            body=f"""## Get in touch

We read every message. The fastest way to reach us is email:

**Email:** [{email}](mailto:{email})

## What we can help with

- Corrections or updates to a guide
- Product review requests (we only review gear we can test or verify)
- Advertising, sponsorship and partnership questions
- Press and content licensing

## Response time

We usually reply within 2–3 business days. For corrections, please include the article URL and the specific sentence you believe is inaccurate.""",
            active="contact"),
        "privacy-policy": dict(title="Privacy Policy", description=f"How {brand} handles your data.",
            body=f"""_Last updated: {datetime.date.today().isoformat()}_

## Overview

{brand} is a static website. We do not run a membership system and we do not ask you to create an account.

## Information we collect

- **Server logs**: our hosting provider (GitHub Pages) may record standard request logs such as IP address, browser type and pages visited.
- **Analytics**: we may use privacy-friendly analytics to understand which pages are useful. These tools do not identify you personally.
- **Advertising**: third-party vendors, including Google, use cookies to serve ads based on your prior visits to this and other websites. Google's use of advertising cookies enables it and its partners to serve ads to you based on your visit to this site and/or other sites on the Internet.
- **Email**: if you email us, we receive your email address and anything you include in the message.

## How we use information

We use aggregated data to improve our guides and to measure site performance. We do not sell your personal information.

## Your choices

You can opt out of personalized advertising by visiting [Google Ads Settings](https://adssettings.google.com) or [aboutads.info](https://www.aboutads.info). You can also disable cookies in your browser.

## Third-party links

Our articles contain links to retailers and other sites. Their privacy practices are governed by their own policies, not ours.

## Contact

Questions about this policy: [{email}](mailto:{email})."""),
        "disclaimer": dict(title="Disclaimer", description=f"Disclaimer for {brand} content and product recommendations.",
            body=f"""_Last updated: {datetime.date.today().isoformat()}_

## General information only

All content on {brand} is published for general information and education. It is not professional advice of any kind, including medical, nutritional, financial or legal advice.

## Product recommendations

We recommend gear based on published specifications, hands-on use where stated, and reputable third-party reviews. Prices and availability change frequently; always confirm the current price and specifications with the retailer before buying.

## Affiliate links

Some links on this site are affiliate links. See our [Affiliate Disclosure]({base}/affiliate-disclosure/).

## Accuracy

We aim to keep every guide accurate and updated, but brewing results depend on your beans, grinder, water and technique. If you spot an error, please [contact us]({base}/contact/) and we will correct it.

## External links

We are not responsible for the content or practices of third-party websites linked from this site.""", ),
        "terms": dict(title="Terms of Use", description=f"Terms of use for {brand}.",
            body=f"""_Last updated: {datetime.date.today().isoformat()}_

## Acceptance

By accessing {brand}, you agree to these Terms of Use. If you do not agree, please do not use the site.

## Use of content

Content is provided for personal, non-commercial use. You may quote short excerpts with clear attribution and a link to the original article. Republishing full articles without written permission is not allowed.

## Intellectual property

All original text, graphics and site design are owned by {brand} unless otherwise stated. Product names and trademarks belong to their respective owners.

## Limitation of liability

The site is provided "as is" without warranties of any kind. We are not liable for any loss or damage arising from reliance on the content.

## Changes

We may update these terms at any time. Continued use of the site after changes means you accept the revised terms.

## Contact

[{email}](mailto:{email})"""),
        "affiliate-disclosure": dict(title="Affiliate Disclosure", description=f"How affiliate links work on {brand}.",
            body=f"""## In plain English

Some links on {brand} are affiliate links. If you click one and buy something, we may earn a small commission. The price you pay is the same.

## Who we work with

{brand} is a participant in the Amazon Services LLC Associates Program, an affiliate advertising program designed to provide a means for sites to earn advertising fees by advertising and linking to Amazon.com. We may also join other affiliate programs that fit our content.

## How we choose products

Affiliate commission never decides whether a product is recommended. We pick products by price-to-performance, build quality, repairability and how easy they are to learn on. If a cheaper option does the same job, we say so.

## Thank you

Affiliate commissions help keep {brand} free to read. Thank you for supporting the site.""", ),
    }

# ---------------------------------------------------------------- build
def build(local=False):
    cfg = load_cfg()
    base = "" if local else cfg.get("base_path", "")
    out = os.path.join(ROOT, "dist_local" if local else "dist")
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    os.makedirs(os.path.join(out, "static"), exist_ok=True)
    # static assets
    src_static = os.path.join(SITE, "static")
    if os.path.isdir(src_static):
        for name in os.listdir(src_static):
            s = os.path.join(src_static, name); d = os.path.join(out, "static", name)
            if os.path.isdir(s):
                shutil.copytree(s, d)
            else:
                shutil.copy2(s, d)
    # public files (indexnow key, ads.txt)
    if os.path.isdir(PUBLIC):
        for name in os.listdir(PUBLIC):
            s = os.path.join(PUBLIC, name)
            if os.path.isfile(s):
                shutil.copy2(s, os.path.join(out, name))
    # indexnow key file
    key = cfg.get("indexnow_key", "")
    if key:
        with open(os.path.join(out, f"{key}.txt"), "w", encoding="utf-8") as f:
            f.write(key)
    with open(os.path.join(out, ".nojekyll"), "w") as f:
        f.write("")
    # ads.txt
    if cfg.get("adsense_client"):
        with open(os.path.join(out, "ads.txt"), "w", encoding="utf-8") as f:
            f.write(f"google.com, {cfg['adsense_client']}, DIRECT, f08c47fec0942fa0\n")

    posts = read_posts()
    urls = []  # (path, lastmod, priority)

    def write(rel, content):
        path = os.path.join(out, rel.strip("/"))
        if rel.endswith("/") or rel == "":
            os.makedirs(path, exist_ok=True)
            path = os.path.join(path, "index.html")
        else:
            os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

    # ---- home
    featured = posts[0] if posts else None
    clusters = cfg.get("clusters", [])
    cards = "".join(post_card(base, p) for p in posts[:6])
    cluster_tiles = "".join(
        f'<a class="cluster-tile" href="{base}/category/{c["slug"]}/"><strong>{esc(c["name"])}</strong><span>{esc(c.get("desc", ""))}</span></a>'
        for c in clusters)
    hero = f'''<section class="hero"><div class="wrap hero-inner">
  <p class="eyebrow">Beginner coffee guides &middot; Budget gear &middot; No hype</p>
  <h1>{esc(cfg["tagline"])}</h1>
  <p class="hero-sub">{esc(cfg["description"])}</p>
  <div class="hero-cta"><a class="btn" href="{base}/posts/">Browse all guides</a><a class="btn btn-ghost" href="{base}/about/">About us</a></div>
</div></section>'''
    home_content = hero + f'''<section class="wrap section"><div class="section-head"><h2>Latest guides</h2><a href="{base}/posts/">View all &rarr;</a></div><div class="grid grid-3">{cards or '<p>No posts yet.</p>'}</div></section>
<section class="wrap section"><div class="section-head"><h2>Browse by topic</h2></div><div class="cluster-grid">{cluster_tiles}</div></section>'''
    root_url = cfg["base_url"].rstrip("/")
    org_ld = {"@context": "https://schema.org", "@type": "Organization", "name": cfg["brand"], "url": root_url + "/",
              "logo": {"@type": "ImageObject", "url": root_url + "/static/logo.svg"},
              "email": cfg.get("contact_email", "")}
    home_ld = {"@context": "https://schema.org", "@type": "WebSite", "name": cfg["brand"], "url": root_url + "/",
               "description": cfg["description"], "inLanguage": cfg.get("language", "en"),
               "publisher": {"@type": "Organization", "name": cfg["brand"], "url": root_url + "/"}}
    write("", layout(cfg, base, title=cfg["brand"], description=cfg["description"], canonical_path="/", content=home_content,
                     active="home", jsonld=[home_ld, org_ld]))
    urls.append(("/", datetime.date.today().isoformat(), "1.0"))

    # ---- posts archive
    archive_cards = "".join(post_card(base, p) for p in posts)
    archive = f'''<section class="wrap section"><nav class="breadcrumb"><a href="{base}/">Home</a> <span>/</span> Guides</nav><h1>All guides</h1><p class="lead">Every brewing guide, gear review and troubleshooting article on {esc(cfg["brand"])}.</p><div class="grid grid-3">{archive_cards or '<p>No posts yet.</p>'}</div></section>'''
    def itemlist(items, name):
        return {"@context": "https://schema.org", "@type": "ItemList", "name": name, "numberOfItems": len(items),
                "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": cfg["base_url"].rstrip("/") + f"/posts/{x['slug']}/", "name": x["title"]} for i, x in enumerate(items)]}
    write("posts/", layout(cfg, base, title="All Guides", description=f"All coffee guides, reviews and troubleshooting articles on {cfg['brand']}.", canonical_path="/posts/", content=archive, active="posts", jsonld=[itemlist(posts, "All Guides")]))
    urls.append(("/posts/", datetime.date.today().isoformat(), "0.8"))

    # ---- category pages
    for c in clusters:
        cp = [p for p in posts if p.get("cluster") == c["name"]]
        body = "".join(post_card(base, p) for p in cp)
        html_ = f'''<section class="wrap section"><nav class="breadcrumb"><a href="{base}/">Home</a> <span>/</span> <a href="{base}/posts/">Guides</a> <span>/</span> {esc(c["name"])}</nav><h1>{esc(c["name"])}</h1><p class="lead">{esc(c.get("desc", ""))}</p><div class="grid grid-3">{body or '<p>New guides coming soon.</p>'}</div></section>'''
        write(f"category/{c['slug']}/", layout(cfg, base, title=c["name"], description=c.get("desc", ""), canonical_path=f"/category/{c['slug']}/", content=html_, active="posts", jsonld=[itemlist(cp, c["name"])]))
        urls.append((f"/category/{c['slug']}/", datetime.date.today().isoformat(), "0.6"))

    # ---- posts
    for p in posts:
        write(f"posts/{p['slug']}/", build_post(cfg, base, p, posts))
        urls.append((f"/posts/{p['slug']}/", p.get("updated", p["date"]), "0.9"))

    # ---- static pages
    for slug, d in legal_pages(cfg, base).items():
        write(f"{slug}/", simple_page(cfg, base, slug=slug, title=d["title"], description=d["description"], body_md=d["body"], active=d.get("active", "")))
        urls.append((f"/{slug}/", datetime.date.today().isoformat(), "0.3"))

    # ---- 404
    with open(os.path.join(out, "404.html"), "w", encoding="utf-8") as f:
        f.write(layout(cfg, base, title="Page not found", description="Page not found", canonical_path="/404.html", robots="noindex,follow",
                       content=f'<div class="wrap narrow page-simple"><h1>404 &mdash; Page not found</h1><p>The page you are looking for does not exist. <a href="{base}/">Go back home</a> or <a href="{base}/posts/">browse all guides</a>.</p></div>'))

    # ---- sitemap / robots / rss
    base_url = cfg["base_url"].rstrip("/")
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for path, lastmod, prio in urls:
        sm.append(f"<url><loc>{esc(base_url + path)}</loc><lastmod>{esc(lastmod)}</lastmod><priority>{prio}</priority></url>")
    sm.append("</urlset>")
    with open(os.path.join(out, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write("\n".join(sm))
    with open(os.path.join(out, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\n\nSitemap: {base_url}/sitemap.xml\n")
    rss_items = ""
    for p in posts[:20]:
        link = base_url + f"/posts/{p['slug']}/"
        pub = datetime.datetime.fromisoformat(p["date"] + "T08:00:00+00:00").strftime("%a, %d %b %Y %H:%M:%S +0000")
        rss_items += f"<item><title>{esc(p['title'])}</title><link>{esc(link)}</link><guid isPermaLink=\"true\">{esc(link)}</guid><pubDate>{pub}</pubDate><description>{esc(p.get('excerpt', ''))}</description></item>\n"
    rss = f'''<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>{esc(cfg["brand"])}</title><link>{esc(base_url)}/</link><description>{esc(cfg["description"])}</description><language>en</language>
{rss_items}</channel></rss>'''
    with open(os.path.join(out, "rss.xml"), "w", encoding="utf-8") as f:
        f.write(rss)

    print(f"Built {len(posts)} posts -> {out}  (base='{base}', {len(urls)} urls)")
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", action="store_true", help="build for local preview with base_path=''")
    a = ap.parse_args()
    build(local=a.local)
