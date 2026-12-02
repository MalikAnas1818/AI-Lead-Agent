"""
Website scraper
===============
Taken verbatim from the user's Colab notebook ("Ai Lead Researcher").
The scraping functions below (HEADERS ... to_row) are UNCHANGED.

Only additions at the bottom of the file:
  * build_business_profile()  -> same dict the notebook built from the DataFrame row
  * scrape_business()         -> small convenience wrapper used by the agent runner
(pandas was only used in the notebook to hold one row, so it is not needed here.)
"""
import re
import json
import time
from collections import OrderedDict
from urllib.parse import urljoin, urlparse
import html
import base64
from urllib.parse import unquote


import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

# Har industry ke liye general keywords
PAGE_KEYWORDS = [
    "contact", "about", "team", "service", "treatment", "menu", "product",
    "shop", "price", "pricing", "faq", "location", "reserv", "book", "order",
    "gallery", "review", "testimonial", "portfolio",
]

# URL mein yeh words hon toh link ko "offering" (service/product/menu) samjho
OFFERING_PATH_HINTS = (
    "treatment", "service", "procedure", "menu", "product", "shop",
    "collection", "category", "package", "offer", "class", "course", "dish",
)

# JSON-LD mein in words wali type ko business maano
BUSINESS_TYPE_HINTS = (
    "business", "organization", "restaurant", "store", "shop", "clinic",
    "salon", "hotel", "cafe", "bakery", "pub", "gym", "dentist", "physician",
    "spa", "school", "food", "lodging", "medical", "repair", "agency",
)

SOCIAL_DOMAINS = {
    "facebook": "facebook.com",
    "instagram": "instagram.com",
    "linkedin": "linkedin.com",
    "twitter_x": ("twitter.com", "x.com"),
    "youtube": "youtube.com",
    "tiktok": "tiktok.com",
    "pinterest": "pinterest.com",
    "tripadvisor": "tripadvisor.com",
    "yelp": "yelp.com",
}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
UK_POSTCODE_RE = re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b", re.I)
US_ADDRESS_RE = re.compile(r"[A-Z][A-Za-z .]+,\s*[A-Z]{2}\s*\d{5}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s\-.]?)?(?:\(?\d{2,5}\)?[\s\-.]?)\d{3,4}[\s\-.]?\d{3,4}")
BAD_EMAIL_ENDINGS = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".css", ".js")

TECH_SIGNATURES = {
    "WordPress": ["wp-content", "wp-includes"],
    "WooCommerce": ["woocommerce"],
    "Wix": ["wixstatic.com", "wix.com"],
    "Squarespace": ["squarespace.com", "static1.squarespace"],
    "Shopify": ["cdn.shopify.com", "myshopify.com"],
    "Webflow": ["webflow.com", "w-nav"],
    "Elementor": ["elementor"],
    "Google Analytics": ["googletagmanager.com", "google-analytics.com", "gtag("],
    "Facebook Pixel": ["fbq(", "connect.facebook.net"],
    "Booking: Fresha": ["fresha.com"],
    "Booking: Treatwell": ["treatwell"],
    "Booking: Phorest": ["phorest"],
    "Booking: Calendly": ["calendly.com"],
    "Booking: Acuity": ["acuityscheduling.com"],
    "Booking: OpenTable": ["opentable."],
    "Booking: Resy": ["resy.com"],
    "Payments: Square": ["squareup.com", "square.site"],
    "Delivery: UberEats": ["ubereats.com"],
    "Delivery: Deliveroo": ["deliveroo."],
    "Delivery: DoorDash": ["doordash.com"],
    "Delivery: JustEat": ["just-eat."],
    "Live chat": ["tawk.to", "intercom", "livechat", "crisp.chat", "tidio"],
}

def decode_cfemail(enc):
    try:
        key = int(enc[:2], 16)
        return "".join(chr(int(enc[i:i + 2], 16) ^ key) for i in range(2, len(enc), 2))
    except Exception:
        return None

import base64
import html as _html
import re
from urllib.parse import unquote, urlparse

EMAIL_STRICT_RE = re.compile(
    r"(?<![A-Za-z0-9._%+\-])"
    r"[A-Za-z0-9][A-Za-z0-9._%+\-]{0,63}"
    r"@(?:[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,24}"
)

JUNK_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".css", ".js",
            ".ico", ".woff", ".woff2", ".ttf", ".avif", ".map", ".mp4", ".pdf")
JUNK_DOMAINS = ("example.com", "example.org", "example.net", "test.com",
                "yourdomain.com", "domain.com", "email.com", "sentry.io",
                "wixpress.com", "sentry-next.wixpress.com", "godaddy.com",
                "schema.org", "w3.org")
JUNK_LOCALS = {"your", "youremail", "yourname", "name", "email", "user",
               "username", "test", "example", "someone", "john.doe"}
GENERIC_LOCALS = ("noreply", "no-reply", "donotreply", "do-not-reply", "mailer-daemon")


def _normalize(text):
    """Common obfuscations ko normal text bana do."""
    text = _html.unescape(text or "")
    text = text.replace("＠", "@")
    for a, b in (("\\u0040", "@"), ("\\x40", "@"), ("\\u002e", "."),
                 ("\\u002E", "."), ("\\x2e", "."), ("\\/", "/")):
        text = text.replace(a, b)
    text = re.sub(r"%40", "@", text)
    text = re.sub(r"%2[eE]", ".", text)
    # JS concat: "info" + "@" + "site.com"
    text = re.sub(r"['\"]\s*\+\s*['\"]", "", text)
    # [at] (at) {at} aur [dot] (dot) {dot}
    text = re.sub(r"\s*[\[\(\{]\s*at\s*[\]\)\}]\s*", "@", text, flags=re.I)
    text = re.sub(r"\s*[\[\(\{]\s*dot\s*[\]\)\}]\s*", ".", text, flags=re.I)
    # info at site dot com
    text = re.sub(
        r"([A-Za-z0-9._%+\-]+)\s+at\s+([A-Za-z0-9\-]+(?:\s+dot\s+[A-Za-z0-9\-]+)+)",
        lambda m: m.group(1) + "@" + re.sub(r"\s+dot\s+", ".", m.group(2), flags=re.I),
        text, flags=re.I)
    # "info@site.comPhone" jaisa glued text todo
    text = re.sub(r"(\.(?:com|net|org|pk|uk|io|co))(?=[A-Z][a-z])", r"\1 ", text)
    return text


def _decode_cf(enc):
    try:
        key = int(enc[:2], 16)
        return "".join(chr(int(enc[i:i + 2], 16) ^ key) for i in range(2, len(enc), 2))
    except Exception:
        return None


def _clean_email(e):
    e = e.strip().strip(".,;:()[]{}<>\"'").lower()
    if e.count("@") != 1 or ".." in e:
        return None
    local, domain = e.split("@")
    if not local or not domain or "." not in domain:
        return None
    if e.endswith(JUNK_EXT) or domain.endswith(JUNK_EXT):
        return None
    if any(domain == d or domain.endswith("." + d) for d in JUNK_DOMAINS):
        return None
    if local in JUNK_LOCALS:
        return None
    if re.fullmatch(r"[0-9a-f]{24,}", local):      # tracking hashes
        return None
    return e


def _root(host):
    host = host.lower().replace("www.", "")
    parts = host.split(".")
    if len(parts) >= 3 and parts[-2] in ("co", "com", "org", "net", "gov", "edu"):
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def extract_emails(soup, raw_html, base_url=None):
    strong, weak = set(), set()

    def collect(text, bucket):
        if not text:
            return
        for m in EMAIL_STRICT_RE.findall(_normalize(text)):
            e = _clean_email(m)
            if e:
                bucket.add(e)

    # --- STRONG sources (sab se reliable) ---
    for a in soup.select("a[href]"):
        href = a["href"].strip()
        low = href.lower()
        if low.startswith("mailto:"):
            for part in unquote(href[7:].split("?", 1)[0]).split(","):
                collect(part, strong)
        if "email-protection#" in low:                       # Cloudflare link
            d = _decode_cf(href.split("#", 1)[1])
            if d:
                collect(d, strong)

    for el in soup.select("[data-cfemail]"):                 # Cloudflare span
        d = _decode_cf(el.get("data-cfemail", ""))
        if d:
            collect(d, strong)

    for s in soup.find_all("script"):
        stype = (s.get("type") or "").lower()
        content = s.string or s.get_text() or ""
        if "ld+json" in stype:                               # structured data
            collect(content, strong)
        for b64 in re.findall(r"atob\(\s*['\"]([A-Za-z0-9+/=]{8,})['\"]\s*\)", content):
            try:
                collect(base64.b64decode(b64 + "=" * (-len(b64) % 4)).decode("utf-8", "ignore"), strong)
            except Exception:
                pass

    for meta in soup.find_all("meta"):
        collect(meta.get("content", ""), strong)

    # --- WEAK sources (backup) ---
    for el in soup.find_all(True):                           # sab attributes
        for v in el.attrs.values():
            if isinstance(v, list):
                v = " ".join(map(str, v))
            if isinstance(v, str) and ("@" in v or "at" in v.lower() or "%40" in v):
                collect(v, weak)

    collect(soup.get_text(" ", strip=True), weak)                    # visible text
    collect(re.sub(r"<[^>]+>", "", raw_html or ""), weak)            # tags hata kar (split spans)
    collect(raw_html, weak)                                          # raw html/JS

    weak -= strong
    site = _root(urlparse(base_url).netloc) if base_url else None

    def rank(e):
        local, domain = e.split("@")
        same = 0 if (site and _root(domain) == site) else 1
        generic = 1 if local.startswith(GENERIC_LOCALS) else 0
        return (generic, same, e)

    # Strong pehle, phir weak. Dono ke andar same-domain wali upar.
    return sorted(strong, key=rank) + sorted(weak, key=rank)

def extract_phones(soup, text):
    phones = OrderedDict()
    # tel: links sab se reliable hain (kisi bhi country ke)
    for a in soup.select('a[href^="tel:"]'):
        num = a["href"].replace("tel:", "").strip()
        digits = re.sub(r"\D", "", num)
        if 8 <= len(digits) <= 15:
            phones[digits] = num
    # Text mein se: sirf woh numbers jo "+" ya "0" se shuru hon (dates/IDs se bachne ke liye)
    for m in PHONE_RE.findall(text):
        m = m.strip()
        digits = re.sub(r"\D", "", m)
        if 10 <= len(digits) <= 14 and (m.startswith("+") or digits.startswith("0")):
            phones.setdefault(digits, m)
    return list(phones.values())


def extract_whatsapp(soup):
    for a in soup.find_all("a", href=True):
        h = a["href"]
        if "wa.me" in h or "api.whatsapp.com" in h or "whatsapp.com/send" in h:
            return h
    return None


def extract_socials(soup):
    found = {}
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        host = urlparse(href).netloc.lower().replace("www.", "")
        for name, dom in SOCIAL_DOMAINS.items():
            doms = dom if isinstance(dom, tuple) else (dom,)
            if any(host == d or host.endswith("." + d) for d in doms):
                path = urlparse(href).path.strip("/")
                if path and "share" not in href and "sharer" not in href:
                    found.setdefault(name, href)
    return found


def extract_address(soup, text):
    tag = soup.find("address")
    if tag:
        return tag.get_text(" ", strip=True)
    for rx in (UK_POSTCODE_RE, US_ADDRESS_RE):
        m = rx.search(text)
        if m:
            start = max(0, m.start() - 90) if rx is UK_POSTCODE_RE else m.start()
            return re.sub(r"\s+", " ", text[start:m.end()]).strip()
    return None


def extract_hours(text):
    m = re.search(
        r"((?:mon|tue|wed|thu|fri|sat|sun)[a-z]*\s*[-–:to ]{1,5}[^.]{0,80}?\d{1,2}[:.]?\d{0,2}\s*(?:am|pm)?)",
        text, re.I)
    return m.group(1).strip() if m else None

def fetch(url, session, retries=3, timeout=20):
    for attempt in range(1, retries + 1):
        try:
            r = session.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
            if r.status_code == 200 and "text/html" in r.headers.get("Content-Type", ""):
                return r
            if r.status_code in (403, 429, 503):
                time.sleep(2 * attempt)
                continue
            return None
        except requests.RequestException:
            time.sleep(1.5 * attempt)
    return None


def normalize(url):
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url


def same_domain(a, b):
    strip = lambda u: urlparse(u).netloc.lower().replace("www.", "")
    return strip(a) == strip(b)

def extract_meta(soup):
    meta = {"title": soup.title.get_text(strip=True) if soup.title else None}
    for tag in soup.find_all("meta"):
        key = tag.get("name") or tag.get("property")
        if key and tag.get("content"):
            key = key.lower()
            if key in ("description", "keywords", "og:title", "og:description",
                       "og:site_name", "og:image", "og:locale"):
                meta[key] = tag["content"].strip()
    return meta


def extract_jsonld(soup):
    blocks = []
    for s in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(s.string or "")
        except Exception:
            continue
        items = data.get("@graph", [data]) if isinstance(data, dict) else data
        for it in items:
            if isinstance(it, dict):
                blocks.append(it)
    return blocks


def business_from_jsonld(blocks):
    for b in blocks:
        t = b.get("@type")
        types = [x for x in (t if isinstance(t, list) else [t]) if isinstance(x, str)]
        if not any(h in x.lower() for x in types for h in BUSINESS_TYPE_HINTS):
            continue
        addr = b.get("address", {})
        if isinstance(addr, dict):
            addr = ", ".join(str(addr.get(k, "")) for k in
                             ("streetAddress", "addressLocality", "addressRegion", "postalCode")
                             if addr.get(k))
        rating = b.get("aggregateRating") or {}
        cuisine = b.get("servesCuisine")
        if isinstance(cuisine, list):
            cuisine = ", ".join(map(str, cuisine))
        return {
            "name": b.get("name"),
            "business_type": ", ".join(types),
            "cuisine": cuisine,
            "telephone": b.get("telephone"),
            "email": b.get("email"),
            "address": addr or None,
            "opening_hours": b.get("openingHours") or b.get("openingHoursSpecification"),
            "price_range": b.get("priceRange"),
            "rating_value": rating.get("ratingValue"),
            "rating_count": rating.get("reviewCount") or rating.get("ratingCount"),
            "same_as": b.get("sameAs"),
        }
    return {}


def extract_headings(soup):
    out = []
    for h in soup.find_all(["h1", "h2", "h3"]):
        t = h.get_text(" ", strip=True)
        if t and 2 < len(t) < 120:
            out.append(t)
    return list(OrderedDict.fromkeys(out))


def detect_tech(html):
    low = html.lower()
    return [name for name, sigs in TECH_SIGNATURES.items() if any(s.lower() in low for s in sigs)]


def find_key_links(base_url, soup, limit=8):
    scored = {}
    for a in soup.find_all("a", href=True):
        href = a["href"].split("#")[0].strip()
        if not href or href.startswith(("mailto:", "tel:", "javascript:")):
            continue
        full = urljoin(base_url, href)
        if not same_domain(base_url, full):
            continue
        if re.search(r"\.(pdf|jpg|jpeg|png|gif|zip|webp)$", full, re.I):
            continue
        label = (a.get_text(" ", strip=True) + " " + urlparse(full).path).lower()
        score = sum(1 for k in PAGE_KEYWORDS if k in label)
        if score and full.rstrip("/") != base_url.rstrip("/"):
            scored[full.rstrip("/")] = max(scored.get(full.rstrip("/"), 0), score)
    ranked = sorted(scored.items(), key=lambda x: -x[1])
    return [u for u, _ in ranked[:limit]]


def extract_offering_links(soup):
    """Services / products / menu items ke naam (link text se)"""
    items = []
    for a in soup.find_all("a", href=True):
        path = urlparse(a["href"]).path.lower()
        if any(k in path for k in OFFERING_PATH_HINTS):
            t = a.get_text(" ", strip=True)
            if t and 2 < len(t) < 70:
                items.append(t)
    return list(OrderedDict.fromkeys(items))


def clean_text(soup):
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header", "svg", "form"]):
        tag.decompose()
    text = soup.get_text(separator=" ", strip=True)
    return re.sub(r"\s+", " ", text)

def scrape_page(url, session):
    r = fetch(url, session)
    if not r:
        return None
    html = r.text
    soup = BeautifulSoup(html, "html.parser")

    full_text_for_regex = soup.get_text(" ", strip=True)
    page = {
        "url": r.url,
        "meta": extract_meta(soup),
        "jsonld": extract_jsonld(soup),
        "emails": extract_emails(soup, html, r.url),
        "phones": extract_phones(soup, full_text_for_regex),
        "whatsapp": extract_whatsapp(soup),
        "socials": extract_socials(soup),
        "address": extract_address(soup, full_text_for_regex),
        "hours": extract_hours(full_text_for_regex),
        "headings": extract_headings(soup),
        "offerings": extract_offering_links(soup),
        "tech": detect_tech(html),
        "key_links": find_key_links(r.url, soup),
    }
    page["text"] = clean_text(soup)
    return page


def scrape_website(url, max_pages=6, delay=1.0):
    url = normalize(url)
    session = requests.Session()

    home = scrape_page(url, session)
    if not home:
        return {"website": url, "status": "failed",
                "error": "Could not fetch (blocked / JS-only / down)"}

    pages = [home]

    # Agar home page par email nahi mili to common contact pages try karo
    if not home["emails"]:
        base = home["url"].rstrip("/")
        for path in ("/contact", "/contact-us", "/contactus", "/about", "/about-us"):
            cand = base + path
            if cand in [p["url"].rstrip("/") for p in pages]:
                continue
            time.sleep(delay)
            p = scrape_page(cand, session)
            if p:
                pages.append(p)
                if p["emails"]:
                    break

    # Home page ke key links (duplicate pages skip honge)
    for link in home["key_links"][: max_pages - 1]:
        if link.rstrip("/") in [p["url"].rstrip("/") for p in pages]:
            continue
        time.sleep(delay)
        p = scrape_page(link, session)
        if p:
            pages.append(p)

    def merged(key):
        out = []
        for p in pages:
            out.extend(p.get(key) or [])
        return list(OrderedDict.fromkeys(out))

    jsonld_all = [b for p in pages for b in p["jsonld"]]
    biz = business_from_jsonld(jsonld_all)

    socials = {}
    for p in pages:
        for k, v in p["socials"].items():
            socials.setdefault(k, v)

    headings = merged("headings")
    first_h1 = next((h for h in home["headings"]), None)

    return {
        "website": url,
        "status": "success",
        "pages_scraped": [p["url"] for p in pages],
        "business_name": biz.get("name") or home["meta"].get("og:site_name") or first_h1 or home["meta"].get("title"),
        "business_type": biz.get("business_type"),
        "cuisine": biz.get("cuisine"),
        "meta_title": home["meta"].get("title"),
        "meta_description": home["meta"].get("description") or home["meta"].get("og:description"),
        "emails": merged("emails"),
        "phones": merged("phones"),
        "whatsapp": next((p["whatsapp"] for p in pages if p["whatsapp"]), None),
        "address": biz.get("address") or next((p["address"] for p in pages if p["address"]), None),
        "opening_hours": biz.get("opening_hours") or next((p["hours"] for p in pages if p["hours"]), None),
        "rating_value": biz.get("rating_value"),
        "rating_count": biz.get("rating_count"),
        "price_range": biz.get("price_range"),
        "socials": socials,
        "offerings": merged("offerings")[:40],
        "headings": headings[:40],
        "tech_stack": merged("tech"),
        "structured_data_found": bool(jsonld_all),
        "full_text": " ".join(p["text"] for p in pages)[:20000],
    }

def to_row(d):
    s = d.get("socials", {})
    return {
        "Website": d["website"],
        "Status": d["status"],
        "Business Name": d.get("business_name"),
        "Business Type": d.get("business_type"),
        "Cuisine": d.get("cuisine"),
        "Description": d.get("meta_description"),
        "Emails": ", ".join(d.get("emails", [])),
        "Phones": ", ".join(d.get("phones", [])),
        "WhatsApp": d.get("whatsapp"),
        "Address": d.get("address"),
        "Opening Hours": str(d.get("opening_hours") or ""),
        "Rating": d.get("rating_value"),
        "Review Count": d.get("rating_count"),
        "Facebook": s.get("facebook"),
        "Instagram": s.get("instagram"),
        "LinkedIn": s.get("linkedin"),
        "Twitter/X": s.get("twitter_x"),
        "YouTube": s.get("youtube"),
        "TikTok": s.get("tiktok"),
        "TripAdvisor": s.get("tripadvisor"),
        "Yelp": s.get("yelp"),
        "Services / Products / Menu": ", ".join(d.get("offerings", [])),
        "Tech Stack": ", ".join(d.get("tech_stack", [])),
        "Pages Scraped": len(d.get("pages_scraped", [])),
        "Full Text": d.get("full_text", ""),
    }



# ---------------------------------------------------------------------------
# Integration helpers (new) - replace the notebook's pandas "df.iloc[0]" step
# ---------------------------------------------------------------------------
def build_business_profile(row):
    """Same keys/values the notebook built from `row = df.iloc[0]`."""
    return {
        "business_name": row["Business Name"],
        "business_type": row["Business Type"],
        "description": row["Description"],
        "services": row["Services / Products / Menu"],
        "website": row["Website"],
        "email": row["Emails"],
        "phone": row["Phones"],
        "whatsapp": row["WhatsApp"],
        "address": row["Address"],
        "instagram": row["Instagram"],
        "linkedin": row["LinkedIn"],
        "tech_stack": row["Tech Stack"],
        "pages_scraped": row["Pages Scraped"],
    }


def scrape_business(url):
    """
    Run the notebook's scraper on one URL.
    Returns (business_profile, raw_scrape_dict).
    business_profile is None when the site could not be fetched.
    """
    raw = scrape_website(url)
    if raw.get("status") != "success":
        return None, raw
    return build_business_profile(to_row(raw)), raw
