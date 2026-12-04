#!/usr/bin/env python3
"""Writes the schema.org JSON-LD into every public page.

Re-run after editing a page's title, meta description or FAQ:

    python3 schema.py

Each page gets one block between <!-- schema:start --> and <!-- schema:end -->
in its <head>, rebuilt from scratch on every run, so the output never drifts
from what the page shows. FAQ answers in particular are read from the page's
own <details> elements, because Google requires FAQ schema to match the
visible text exactly. Standard library only.
"""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = "https://navrenagency.com"
ORG_ID = SITE + "/#org"

# Facts already published on the site (homepage and contact page).
ORG = {
    "@type": "ProfessionalService",
    "@id": ORG_ID,
    "name": "Navren Agency, LLC",
    "alternateName": "Navren",
    "url": SITE + "/",
    "logo": SITE + "/images/navren-logo.png",
    "image": SITE + "/images/og-navren.jpg",
    "email": "hello@navrenagency.com",
    "telephone": "(206) 861-3560",
    # The brand sentence. Keep it identical to the footer and llms.txt.
    "description": "Navren Agency is an SEO + GEO agency for startups. We help you get found on Google and recommended by AI tools like ChatGPT, Perplexity and Google AI Overviews.",
    "address": {
        "@type": "PostalAddress",
        "streetAddress": "11900 NE 1st St",
        "addressLocality": "Bellevue",
        "addressRegion": "WA",
        "postalCode": "98005",
        "addressCountry": "US",
    },
    # Bellevue, Seattle and the Eastside in person, the rest of the US
    # remotely. Keep in step with the Bellevue SEO page's "areas" section.
    "areaServed": [
        {"@type": "City", "name": "Bellevue, WA"},
        {"@type": "City", "name": "Seattle, WA"},
        {"@type": "City", "name": "Redmond, WA"},
        {"@type": "City", "name": "Kirkland, WA"},
        {"@type": "City", "name": "Issaquah, WA"},
        {"@type": "Place", "name": "Eastside, King County, WA"},
        {"@type": "State", "name": "Washington"},
        {"@type": "Country", "name": "United States"},
    ],
    # Only what the service pages actually describe. Add to this when a
    # page for a new service goes live, not before.
    "knowsAbout": [
        "Search engine optimization",
        "Generative engine optimization (GEO)",
        "Local SEO",
        "Google Ads",
        "Marketing strategy",
        "Positioning and messaging",
        "Go-to-market strategy",
        "Content marketing",
        "Website development",
        "Email marketing",
        "Investor communications",
        "LinkedIn marketing",
    ],
    "sameAs": [
        "https://www.linkedin.com/company/navren-agency/",
        "https://www.instagram.com/navrenagency/",
        "https://www.facebook.com/navrenagency",
        "https://www.reddit.com/user/NavrenAgency/",
        # Google Business Profile (Maps place URL the GBP share link resolves to)
        "https://www.google.com/maps/place/Navren+Agency/@47.6114663,-122.1827829,17z/data=!3m1!4b1!4m6!3m5!1s0x279f48d863a7bc43:0x1d6a46224c9060a7!8m2!3d47.6114663!4d-122.1827829!16s%2Fg%2F11zdw2t5z9",
    ],
}

# page -> (breadcrumb label, parent page or None)
PAGES = {
    "about": ("About", None),
    "approach": ("Approach", None),
    "blog": ("Blog", None),
    "blog-you-dont-need-to-go-viral": ("You Don't Need to Go Viral", "blog"),
    "blog-dont-be-camera-shy": ("Don't Be Camera Shy", "blog"),
    "contact": ("Contact", None),
    "questionnaire": ("Questionnaire", None),
    "services": ("Services", None),
    "strategy": ("Strategy", "services"),
    "communications": ("Communications", "services"),
    "seo-for-startups": ("SEO", "services"),
    "geo": ("GEO", "services"),
    "bellevue-seo": ("Bellevue SEO", "seo-for-startups"),
    "content": ("Website & Content", "services"),
    "email": ("Email & Retention", "services"),
    "who-we-help": ("Who we help", None),
    "startups": ("Technology & Startups", "who-we-help"),
    "commerce": ("Commerce & Consumer", "who-we-help"),
    "professional-services": ("Professional Services", "who-we-help"),
    "local-business": ("Local & Service", "who-we-help"),
    "small-business-initiative": ("Small Business Initiative", None),
    "small-business-initiative-join": ("Join", "small-business-initiative"),
}
SERVICES = {"strategy", "communications", "seo-for-startups", "geo", "bellevue-seo", "content", "email"}
# Service name where the breadcrumb label is too short to stand alone.
SERVICE_NAMES = {
    "seo-for-startups": "SEO for startups",
    "geo": "Generative engine optimization (GEO)",
    "bellevue-seo": "Bellevue SEO",
}
# Audience pages: the SEO + GEO service as offered to that audience.
# page -> (service name, who it's for)
AUDIENCE_SERVICES = {
    "startups": ("SaaS marketing: SEO + GEO for B2B software", "SaaS and B2B software companies"),
    "commerce": ("DTC marketing: Shopify SEO + GEO for ecommerce brands", "Ecommerce, DTC and Shopify brands"),
    "professional-services": ("SEO for professional services: SEO + GEO for firms", "Law, accounting, consulting and real estate firms"),
    "local-business": ("Local SEO services: SEO + GEO for local businesses", "Local and service businesses: hospitality, trades, clinics, salons, gyms and studios"),
}
# Service pages about a place carry the areas they serve.
LOCAL_SERVICES = {"bellevue-seo"}
POSTS = {
    "blog-dont-be-camera-shy": {
        "published": "2026-11-13",
        "modified": "2026-11-13",
        "image": SITE + "/images/blog-dont-be-camera-shy-cover.jpg",
    },
    "blog-you-dont-need-to-go-viral": {
        "published": "2026-09-11",
        "modified": "2026-11-10",
        "image": SITE + "/images/blog-you-dont-need-to-go-viral-cover.jpg",
    },
}


def url(page):
    return SITE + "/" if page == "index" else f"{SITE}/{page}"


def text(fragment):
    """Visible text of an HTML fragment, whitespace collapsed."""
    fragment = re.sub(r"<[^>]+>", "", fragment)
    return re.sub(r"\s+", " ", html.unescape(fragment)).strip()


def meta(src, name):
    m = re.search(rf'<meta name="{name}" content="([^"]*)"', src)
    return html.unescape(m.group(1)) if m else None


def breadcrumbs(page):
    chain = []
    p = page
    while p:
        label, parent = PAGES[p]
        chain.insert(0, (label, url(p)))
        p = parent
    chain.insert(0, ("Home", url("index")))
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i, "name": n, "item": u}
            for i, (n, u) in enumerate(chain, 1)
        ],
    }


def faq(src):
    qa = []
    for block in re.findall(r'class="faq[^"]*"[^>]*>(.*?)(?=<div class="faq|</section>)', src, re.S):
        for q, a in re.findall(
            r"<summary>(.*?)</summary>\s*<div class=\"answer\">(.*?)</div>", block, re.S
        ):
            qa.append((text(q), text(a)))
    if not qa:
        return None
    return {
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q,
             "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in qa
        ],
    }


WEBSITE = {
    "@type": "WebSite",
    "@id": SITE + "/#website",
    "url": SITE + "/",
    "name": "Navren",
    "inLanguage": "en-US",
    "publisher": {"@id": ORG_ID},
}


def graph_for(page, src):
    g = []
    if page == "index":
        g.append(WEBSITE)
    if page in ("index", "contact"):
        g.append(ORG)
    if page != "index":
        g.append(breadcrumbs(page))
    if page in SERVICES:
        g.append({
            "@type": "Service",
            "name": SERVICE_NAMES.get(page, PAGES[page][0]),
            "description": meta(src, "description"),
            "url": url(page),
            "provider": {"@type": "Organization", "@id": ORG_ID,
                         "name": ORG["name"], "url": ORG["url"]},
            **({"areaServed": ORG["areaServed"]} if page in LOCAL_SERVICES else {}),
        })
    if page in AUDIENCE_SERVICES:
        name, audience = AUDIENCE_SERVICES[page]
        g.append({
            "@type": "Service",
            "name": name,
            "serviceType": "SEO + GEO",
            "description": meta(src, "description"),
            "url": url(page),
            "audience": {"@type": "BusinessAudience", "audienceType": audience},
            "provider": {"@type": "Organization", "@id": ORG_ID,
                         "name": ORG["name"], "url": ORG["url"]},
        })
    if page in POSTS:
        p = POSTS[page]
        h1 = text(re.search(r"<h1[^>]*>(.*?)</h1>", src, re.S).group(1))
        org = {"@type": "Organization", "@id": ORG_ID, "name": "Navren", "url": ORG["url"],
               "logo": {"@type": "ImageObject", "url": ORG["logo"]}}
        g.append({
            "@type": "BlogPosting",
            "headline": h1,
            "description": meta(src, "description"),
            "image": p["image"],
            "datePublished": p["published"],
            "dateModified": p["modified"],
            "author": org,
            "publisher": org,
            "mainEntityOfPage": url(page),
        })
    f = faq(src)
    if f:
        g.append(f)
    return g


def main():
    start, end = "<!-- schema:start -->", "<!-- schema:end -->"
    for page in ["index", *PAGES]:
        path = ROOT / f"{page}.html"
        src = path.read_text()
        # the hand-written LocalBusiness block this script replaced
        src = re.sub(r'<script type="application/ld\+json">\s*\{\s*"@context": "https://schema.org",\s*"@type": "LocalBusiness".*?</script>\n?',
                     "", src, flags=re.S)
        src = re.sub(rf"{start}.*?{end}\n?", "", src, flags=re.S)
        data = {"@context": "https://schema.org", "@graph": graph_for(page, src)}
        block = (f"{start}\n<script type=\"application/ld+json\">\n"
                 f"{json.dumps(data, indent=2, ensure_ascii=False)}\n</script>\n{end}\n")
        src = src.replace("</head>", block + "</head>", 1)
        path.write_text(src)
        types = ", ".join(n["@type"] for n in data["@graph"])
        print(f"  {page}: {types}")


if __name__ == "__main__":
    main()
