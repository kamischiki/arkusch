#!/usr/bin/env python3
"""
Bakes all text from i18n/*.js into the HTML so crawlers see real content without running JS.
Run it (from any folder; it works in the folder it sits in) (re-run after every change to an HTML file or i18n/*.js):

    python3 prerender.py https://arkusch.kamischiki.de             # your final public URL, no trailing slash

What it does
- localized text and App Store links are baked into HTML; privacy/legal contact links are static
- de/ and uk/: full static copies in German / Ukrainian, with hreflang + canonical tags
- --controls-only: migrate language/theme controls, link Privacy to the app policy, and sync browser theme colors without rebuilding page bodies
- The top navigation order and destinations are defined centrally in SITE_NAV_ITEMS
- --seo-only: refresh SEO metadata and remove runtime scripts from static FAQ/privacy/legal pages
- --features-only: rebuild only the localized Features pages
- --data-ownership-only: rebuild only the localized data ownership pages
- --pricing-only: rebuild only the localized Pricing pages
- --privacy-only: rebuild only the localized app and website privacy pages
- --why-only: rebuild only the localized Why Arkusch page
- --about-only: rebuild the localized About and Why pages and add the About footer link
- --i18n-scripts-only: keep only the English fallback and current-page language bundles
- --brand-logos-only: use one theme-aware brand image per generated page
- Features, data ownership, pricing, privacy, Why Arkusch, and FAQ pages have clean localized routes; their .html URLs remain compatible
- App Store button gets its real href; Free/PRO lists are written out
- FAQ uses native details/summary; FAQ, privacy and imprint pages need no runtime JavaScript
- imprint.html: noindex; contact e-mail is written into the static markup
- sitemap.xml and robots.txt
- make_clips.py: converts videos/*.mov to small web .mp4 + poster (needs ffmpeg), skipping finished ones
- js/reels-manifest.js: list of all clips in videos/ (poster = images/reels/<same name>.jpg if present);
  the site shows one random clip from it. Files starting with "_" are skipped.
It is idempotent: running it twice gives the same result.
"""
import html as H, json, os, re, sys
from html.parser import HTMLParser
from urllib.parse import urlsplit, urlunsplit

if len(sys.argv) < 2:
    sys.exit(__doc__)
BASE = sys.argv[1].rstrip("/")
FAQ_ONLY = "--faq-only" in sys.argv[2:]
FEATURES_ONLY = "--features-only" in sys.argv[2:]
DATA_OWNERSHIP_ONLY = "--data-ownership-only" in sys.argv[2:]
PRICING_ONLY = "--pricing-only" in sys.argv[2:]
PRIVACY_ONLY = "--privacy-only" in sys.argv[2:]
PRIVACY_APP_ONLY = "--privacy-app-only" in sys.argv[2:]
WHY_ONLY = "--why-only" in sys.argv[2:]
ABOUT_ONLY = "--about-only" in sys.argv[2:]
I18N_SCRIPTS_ONLY = "--i18n-scripts-only" in sys.argv[2:]
BRAND_LOGOS_ONLY = "--brand-logos-only" in sys.argv[2:]
SEO_ONLY = "--seo-only" in sys.argv[2:]
HOME_ONLY = "--home-only" in sys.argv[2:]
CONTROLS_ONLY = "--controls-only" in sys.argv[2:]
os.chdir(os.path.dirname(os.path.abspath(__file__)))  # work in the site folder, wherever the command is run from
LANGS = ["en", "de", "uk"]
DIRS = {"en": "", "de": "de/", "uk": "uk/"}
PAGES = ["index.html", "why-arkusch.html", "about.html", "features.html", "data-ownership.html", "pricing.html", "privacy-app.html", "privacy-site.html", "imprint.html", "faq.html"]
CLEAN_ROUTES = {
    "why-arkusch.html": "why-arkusch/",
    "about.html": "about/",
    "features.html": "features/",
    "data-ownership.html": "data-ownership/",
    "pricing.html": "pricing/",
    "privacy-app.html": "privacy-app/",
    "privacy-site.html": "privacy-site/",
    "faq.html": "faq/",
}
NOINDEX = {"imprint.html"}
NO_RUNTIME_JS_PAGES = {"faq.html", "privacy-app.html", "privacy-site.html", "imprint.html"}
SITE_NAV_ITEMS = (
    ("nav.why", "why-arkusch.html"),
    ("nav.features", "features.html"),
    ("nav.plans", "pricing.html"),
    ("nav.data", "data-ownership.html"),
    ("nav.privacy", "privacy-app.html"),
    ("nav.faq", "faq.html"),
)


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def theme_color(scheme):
    match = re.search(
        rf'(?m)^\s*--theme-color-{scheme}:\s*(#[0-9a-fA-F]{{6}});',
        read("css/tokens.css"),
    )
    if not match:
        raise ValueError(f"Missing --theme-color-{scheme} in css/tokens.css")
    return match.group(1)


THEME_COLORS = {scheme: theme_color(scheme) for scheme in ("light", "dark")}


def load_strings(lang):
    out = {}
    for f in (f"i18n/{lang}.js", f"i18n/legal-{lang}.js"):
        for line in read(f).splitlines():
            m = re.match(r'\s*"([^"]+)"\s*:\s*(".*")\s*,?\s*$', line)
            if m:
                out[m.group(1)] = json.loads(m.group(2))
    return out


STR = {l: load_strings(l) for l in LANGS}


def t(key, lang):
    v = STR[lang].get(key)
    return v if v is not None else STR["en"].get(key)


cfg = read("js/config.js")
URLS = {s: (re.search(s + r'\s*:\s*\{\s*url:\s*"([^"]*)"', cfg) or [None, ""])[1] for s in ("ios", "mac")}


EMAIL = (re.search(r'contactEmail:\s*"([^"]*)"', cfg) or [None, ""])[1]
IMPRINT_URL = (re.search(r'imprintUrl:\s*"([^"]*)"', cfg) or [None, ""])[1]


def output_path(file, lang, clean=False):
    if clean and file in CLEAN_ROUTES:
        return DIRS[lang] + CLEAN_ROUTES[file] + "index.html"
    return DIRS[lang] + file


def url(file, lang):
    route = "" if file == "index.html" else CLEAN_ROUTES.get(file, file)
    return f"{BASE}/{DIRS[lang]}{route}"


# ---- tag helpers -----------------------------------------------------------
def get_attr(tag, n):
    m = re.search(rf'\s{n}="([^"]*)"', tag)
    return m.group(1) if m else None


def set_attr(tag, n, v):
    if get_attr(tag, n) is not None:
        return re.sub(rf'(\s{n}=")[^"]*(")', lambda m: m.group(1) + v + m.group(2), tag, count=1)
    return tag[:-1] + f' {n}="{v}">'


def del_attr(tag, n):
    return re.sub(rf'\s{n}="[^"]*"', "", tag, count=1)


def page_path(target_file, target):
    if target_file == "index.html":
        return DIRS[target].rstrip("/") or "."
    return DIRS[target] + CLEAN_ROUTES.get(target_file, target_file).rstrip("/")


def relative_page_url(target_file, target, current_path):
    current_dir = os.path.dirname(current_path) or "."
    is_route = target_file == "index.html" or target_file in CLEAN_ROUTES
    target_path = page_path(target_file, target)
    href = os.path.relpath(target_path, current_dir)
    if is_route:
        href = "./" if href == "." else href.rstrip("/") + "/"
    return href


def relative_url(file, current, target, current_path=None):
    return relative_page_url(file, target, current_path or output_path(file, current))


def site_navigation(h, file, lang, current_path=None):
    current_path = current_path or output_path(file, lang)

    def replace(m):
        links = []
        for key, target_file in SITE_NAV_ITEMS:
            href = relative_page_url(target_file, lang, current_path)
            current = ' aria-current="page"' if file == target_file else ""
            label = H.escape(t(key, lang) or key, quote=False)
            links.append(
                f'        <a href="{H.escape(href, quote=True)}" data-i18n="{key}"{current}>{label}</a>'
            )
        return m.group(1) + "\n" + "\n".join(links) + "\n      " + m.group(2)

    return re.sub(r'(<nav class="site-nav">).*?(</nav>)', replace, h, count=1, flags=re.S)


def site_footer_about_link(h, file, lang, current_path):
    footer_nav = re.search(
        r'(<footer\b[^>]*>.*?<nav\b[^>]*>)(.*?)(</nav>.*?</footer>)',
        h,
        flags=re.S,
    )
    if not footer_nav:
        footer_nav = re.search(
            r'(<nav\b(?=[^>]*\bclass="[^"]*\blegal__nav\b)[^>]*>)(.*?)(</nav>)',
            h,
            flags=re.S,
        )
    if not footer_nav:
        raise ValueError(f"Missing footer or legal navigation in {current_path}")
    inner = footer_nav.group(2)
    if re.search(r'\bdata-i18n="footer\.about"', inner):
        return h

    href = relative_page_url("about.html", lang, current_path)
    current = ' aria-current="page"' if file == "about.html" else ""
    label = H.escape(t("footer.about", lang) or "footer.about", quote=False)
    link = f'<a href="{H.escape(href, quote=True)}" data-i18n="footer.about"{current}>{label}</a>'
    faq_link = re.search(
        r'<a\b[^>]*\bdata-i18n="footer\.faq"[^>]*>.*?</a>',
        inner,
        flags=re.S,
    )
    if faq_link:
        inner = inner[:faq_link.end()] + "\n        " + link + inner[faq_link.end():]
    else:
        inner = inner.rstrip() + "\n        " + link + "\n      "
    return h[:footer_nav.start(2)] + inner + h[footer_nav.end(2):]


def controls(h, file, lang, current_path=None):
    def language_link(m):
        attrs, choice, content = m.group(1), m.group(2), m.group(3)
        attrs = re.sub(r'\s+type="button"', "", attrs)
        attrs = re.sub(r'\s+aria-current="[^"]*"', "", attrs)
        tag = set_attr(f"<a{attrs}>", "href", relative_url(file, lang, choice, current_path))
        if choice == lang:
            tag = set_attr(tag, "aria-current", "page")
        return tag + content + "</a>"

    h = re.sub(
        r'<(?:button|a)\b([^>]*\bdata-lang-choice="(en|de|uk)"[^>]*)>(.*?)</(?:button|a)>',
        language_link,
        h,
        flags=re.S,
    )
    privacy_path = relative_page_url(
        "privacy-app.html",
        lang,
        current_path or output_path(file, lang),
    )
    h = re.sub(
        r'<a\b[^>]*\bdata-i18n="nav\.privacy"[^>]*>',
        lambda m: set_attr(m.group(0), "href", privacy_path),
        h,
    )
    h = re.sub(
        r'\s*<div\b[^>]*data-i18n-aria="theme\.label"[^>]*>.*?</div>',
        "",
        h,
        flags=re.S,
    )
    h = re.sub(r'\s*<script src="(?:\.\./)?js/theme\.js"></script>', "", h)
    h = re.sub(r'\s*<meta name="theme-color"[^>]*>', "", h)
    theme_tags = [
        f'<meta name="theme-color" content="{THEME_COLORS["light"]}" media="(prefers-color-scheme: light)">',
        f'<meta name="theme-color" content="{THEME_COLORS["dark"]}" media="(prefers-color-scheme: dark)">',
    ]
    if "</head>" not in h:
        raise ValueError(f"Cannot add theme-color metadata to {DIRS[lang]}{file}: missing </head>")
    if file == "imprint.html":
        insertion_marker = re.search(r'(?m)^([ \t]*)<meta name="description"', h)
    else:
        insertion_marker = re.search(r'(?m)^([ \t]*)<!-- seo:start -->', h)
    if insertion_marker:
        indent = insertion_marker.group(1)
        tags = "\n".join(indent + tag for tag in theme_tags) + "\n"
        return h[:insertion_marker.start()] + tags + h[insertion_marker.start():]
    return h.replace("</head>", "  " + "\n  ".join(theme_tags) + "\n</head>", 1)


def local_page_links(h, lang, current_path):
    route_files = {
        route.rstrip("/").split("/")[-1]: file
        for file, route in CLEAN_ROUTES.items()
    }

    def home_link(m):
        tag = m.group(0)
        if re.search(r'\bdata-home-link(?:\s|=|>)', tag):
            return set_attr(
                tag,
                "href",
                relative_page_url("index.html", lang, current_path),
            )
        return tag

    h = re.sub(r'<a\b[^>]*>', home_link, h)

    def rewrite(m):
        href = m.group(2)
        parts = urlsplit(href)
        target_file = os.path.basename(parts.path.rstrip("/"))
        if target_file not in PAGES:
            target_file = route_files.get(target_file)
        if parts.scheme or parts.netloc or parts.path.startswith("/") or target_file not in PAGES:
            return m.group(0)
        resolved_path = os.path.normpath(
            os.path.join(os.path.dirname(current_path) or ".", parts.path)
        )
        canonical_paths = {
            os.path.normpath(page_path(target_file, target_lang))
            for target_lang in LANGS
        }
        if resolved_path in canonical_paths:
            return m.group(0)
        target = relative_page_url(target_file, lang, current_path)
        return m.group(1) + urlunsplit(("", "", target, parts.query, parts.fragment)) + m.group(3)

    return re.sub(r'(<a\b[^>]*\bhref=")([^"]+)(")', rewrite, h)


def local_assets(h, current_path):
    depth = len(os.path.dirname(current_path).split(os.sep)) if os.path.dirname(current_path) else 0
    prefix = "../" * depth
    return re.sub(
        r'\b(src|srcset|href)="(images|css|js|i18n|fonts|videos)/',
        lambda m: f'{m.group(1)}="{prefix}{m.group(2)}/',
        h,
    )


def select_locale_dictionaries(h, lang):
    keep = {"en", lang}
    pattern = r'(?m)^[ \t]*<script src="(?:\.\./)*i18n/(en|de|uk)\.js(?:\?[^"]*)?"[^>]*></script>[ \t]*(?:\n|$)'
    scripts = list(re.finditer(pattern, h))
    included = {match.group(1) for match in scripts}
    # A translated render can start from an English-only source page.
    if lang not in included:
        english = next((match for match in scripts if match.group(1) == "en"), None)
        if english:
            localized = english.group(0).replace("i18n/en.js", f"i18n/{lang}.js", 1)
            h = h[:english.end()] + localized + h[english.end():]
    return re.sub(
        pattern,
        lambda m: m.group(0) if m.group(1) in keep else "",
        h,
    )


def responsive_brand_logos(h):
    pair = re.compile(
        r'(?m)^(?P<indent>[ \t]*)<img class="on-light" src="(?P<base>(?:\.\./)*images/brand/)leaf-dark\.png" alt="" width="(?P<width>\d+)" height="(?P<height>\d+)">\n'
        r'(?P=indent)<img class="on-dark" src="(?P=base)leaf-light\.png" alt="" width="(?P=width)" height="(?P=height)">'
    )

    def replace(match):
        indent = match.group("indent")
        inner = indent + "  "
        base = match.group("base")
        width = match.group("width")
        height = match.group("height")
        return "\n".join((
            f"{indent}<picture>",
            f'{inner}<source media="(prefers-color-scheme: dark)" type="image/webp" srcset="{base}leaf-light.webp">',
            f'{inner}<source media="(prefers-color-scheme: dark)" srcset="{base}leaf-light.png">',
            f'{inner}<source type="image/webp" srcset="{base}leaf-dark.webp">',
            f'{inner}<img src="{base}leaf-dark.png" alt="" width="{width}" height="{height}">',
            f"{indent}</picture>",
        ))

    return pair.sub(replace, h)


# ---- steps -----------------------------------------------------------------
def fix_to_top(h):
    m = re.search(r'(<ul class="plan__list" id="plan-free">.*?</ul>)\s*(<div class="container to-top-row">.*?</div>)\s*(</section>)', h, flags=re.S)
    if not m:
        return h
    row = m.group(2)
    h = h[:m.start()] + m.group(1) + "\n          " + m.group(3) + h[m.end():]
    return re.sub(r'(<p class="plans__note"[^>]*>.*?</p>\s*</div>\s*</section>)', lambda k: k.group(1) + "\n      " + row, h, count=1, flags=re.S)


def stores(h):
    def f(m):
        tag, s = m.group(0), m.group(1)
        cls = [c for c in (get_attr(tag, "class") or "").split() if c != "btn--soon"]
        if URLS.get(s):
            tag = set_attr(tag, "href", URLS[s])
            tag = del_attr(tag, "aria-disabled")
            tag = set_attr(tag, "data-i18n", f"cta.{s}")
        else:
            tag = del_attr(tag, "href")
            tag = set_attr(tag, "aria-disabled", "true")
            tag = set_attr(tag, "data-i18n", f"cta.{s}.soon")
            cls.append("btn--soon")
        return set_attr(tag, "class", " ".join(cls))

    h = re.sub(r'<a\b[^>]*\bdata-store="(\w+)"[^>]*>', f, h)
    if URLS["mac"]:
        h = re.sub(r'<(\w+)([^>]*data-show-if-mac-soon)(?![^>]*\bhidden)([^>]*)>', r"<\1\2\3 hidden>", h)
    if IMPRINT_URL:
        def imprint_link(m):
            tag = set_attr(m.group(0), "href", H.escape(IMPRINT_URL, quote=True))
            tag = set_attr(tag, "target", "_blank")
            return set_attr(tag, "rel", "noopener")

        h = re.sub(r'<a\b[^>]*\bdata-imprint-link\b[^>]*>', imprint_link, h)
    return h


def static_contact_email(h, file):
    if file not in NO_RUNTIME_JS_PAGES:
        return h

    def replace_email(_):
        if not EMAIL:
            return "<a hidden></a>"
        address = H.escape(EMAIL, quote=False)
        href = H.escape(EMAIL, quote=True)
        return f'<a href="mailto:{href}">{address}</a>'

    h = re.sub(
        r'<a\b(?=[^>]*\bdata-email-link\b)[^>]*>.*?</a>',
        replace_email,
        h,
        flags=re.S,
    )
    if file == "imprint.html" and EMAIL:
        h = re.sub(
            r'<a href="mailto:[^"]+">[^<]*</a>',
            replace_email,
            h,
            count=1,
        )
    return h


def remove_runtime_scripts(h, file):
    if file not in NO_RUNTIME_JS_PAGES:
        return h
    runtime_script = r'<script\b(?![^>]*\btype="application/ld\+json")[^>]*>.*?</script>'
    h = re.sub(r'\s*' + runtime_script, "", h, flags=re.S)
    if re.search(runtime_script, h, flags=re.S):
        raise ValueError(f"Unexpected runtime script on static page {file}")
    return h


def finalize_page(h, file, lang):
    h = static_contact_email(h, file)
    h = head(h, file, lang)
    return remove_runtime_scripts(h, file)


def plans(h):
    items = re.findall(r'key:\s*"(\w+)",\s*tier:\s*"(\w+)"', read("js/plans.js"))
    for tier in ("free", "pro"):
        lis = "".join(
            f'<li><strong data-i18n="pl.{k}.t"></strong><span data-i18n="pl.{k}.d"></span></li>'
            for k, tr in items if tr == tier)
        h = re.sub(rf'(<ul class="plan__list" id="plan-{tier}">).*?(</ul>)',
                   lambda m: m.group(1) + lis + m.group(2), h, flags=re.S)
    return h


def faq_inline(text):
    tokens = re.split(r'(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)', text)
    out = []
    for token in tokens:
        if token.startswith("**") and token.endswith("**"):
            out.append(f"<strong>{H.escape(token[2:-2])}</strong>")
        elif token.startswith("`") and token.endswith("`"):
            out.append(f"<code>{H.escape(token[1:-1])}</code>")
        elif token.startswith("*") and token.endswith("*"):
            out.append(f"<em>{H.escape(token[1:-1])}</em>")
        else:
            out.append(H.escape(token))
    return "".join(out)


def faq_answer(text):
    blocks, paragraph, bullets = [], [], []

    def flush_paragraph():
        if paragraph:
            blocks.append(f"<p>{faq_inline(' '.join(paragraph))}</p>")
            paragraph.clear()

    def flush_bullets():
        if bullets:
            items = "".join(f"<li>{faq_inline(item)}</li>" for item in bullets)
            blocks.append(f"<ul>{items}</ul>")
            bullets.clear()

    for line in text.splitlines():
        bullet = re.match(r'^\s*-\s+(.+)$', line)
        if bullet:
            flush_paragraph()
            bullets.append(bullet.group(1))
        elif not line.strip():
            flush_paragraph()
            flush_bullets()
        else:
            flush_bullets()
            paragraph.append(line.strip())
    flush_paragraph()
    flush_bullets()
    return '<div class="faq-item__answer">' + "".join(blocks) + "</div>"


def faq_data(lang):
    code = "ua" if lang == "uk" else lang
    data = json.loads(read(f"FAQ_{code}.json"))
    has_items = any(
        str(item.get("question", "")).strip() and str(item.get("answer", "")).strip()
        for section in data.get("sections", [])
        for item in section.get("items", [])
    )
    if lang != "en" and not has_items:
        return json.loads(read("FAQ_en.json")), "en"
    return data, lang


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def faq_answer_text(answer):
    parser = PlainText()
    parser.feed(faq_answer(answer))
    return " ".join(" ".join(parser.parts).split())


def data_ownership_sections(lang):
    code = "ua" if lang == "uk" else lang
    data = json.loads(read(f"FAQ_{code}.json"))
    required = {"data-ownership", "finances"}
    sections = [section for section in data.get("sections", []) if section.get("id") in required]
    if {section.get("id") for section in sections} != required:
        raise ValueError(f"Missing data ownership FAQ sections in FAQ_{code}.json")

    topics = []
    for section in sections:
        title = str(section.get("title", "")).strip()
        section_id = section["id"]
        items = []
        for item in section.get("items", []):
            question = str(item.get("question", "")).strip()
            answer = str(item.get("answer", "")).strip()
            if not question or not answer:
                raise ValueError(f"Empty question or answer in FAQ_{code}.json section {section_id}")
            items.append(
                f'<article class="faq-item"><h3>{H.escape(question)}</h3>{faq_answer(answer)}</article>'
            )
        if not title or not items:
            raise ValueError(f"Empty data ownership section {section_id} in FAQ_{code}.json")
        topics.append(
            f'<section class="faq-topic" aria-labelledby="{section_id}-title">'
            f'<h2 id="{section_id}-title">{H.escape(title)}</h2>'
            f'<div class="faq-topic__items">{"".join(items)}</div></section>'
        )
    return "\n".join(topics)


def fill(h, lang):
    def text(m):
        v = t(m.group(3), lang)
        if v is None:
            return m.group(0)
        return f"<{m.group(1)}{m.group(2)}>{H.escape(v, quote=False)}</{m.group(1)}>"

    h = re.sub(r'<(\w+)(\s[^>]*?\bdata-i18n="([^"]+)"[^>]*)>(.*?)</\1>', text, h, flags=re.S)

    def attrs(m):
        tag = m.group(0)
        for a, real in (("data-i18n-alt", "alt"), ("data-i18n-aria", "aria-label")):
            k = get_attr(tag, a)
            if k and t(k, lang) is not None:
                tag = set_attr(tag, real, H.escape(t(k, lang), quote=True))
        return tag

    return re.sub(r'<[a-z0-9]+\b[^>]*\bdata-i18n-(?:alt|aria)="[^"]*"[^>]*>', attrs, h)


def set_meta_description(h, description):
    tag = f'<meta name="description" content="{H.escape(description, quote=True)}">'
    pattern = r'<meta\b(?=[^>]*\bname="description")[^>]*>'
    matches = list(re.finditer(pattern, h))
    if len(matches) > 1:
        raise ValueError("Multiple meta description tags found")
    if matches:
        return re.sub(pattern, tag, h, count=1)
    marker = "<!-- seo:start -->"
    if marker in h:
        return h.replace(marker, tag + "\n  " + marker, 1)
    if "</head>" in h:
        return h.replace("</head>", "  " + tag + "\n</head>", 1)
    raise ValueError("Missing </head> while inserting meta description")


def structured_data(file, lang):
    result = []
    if file == "index.html":
        organization_id = f"{BASE}/#organization"
        person_id = f"{BASE}/#person"
        feature_keys = (
            "pl.unlimited.t",
            "pl.photos.t",
            "pl.videosFree.t",
            "pl.fields.t",
            "pl.events.t",
            "pl.reminders.t",
            "pl.links.t",
            "pl.csv.t",
            "pl.places.t",
            "pl.gps.t",
            "pl.neighbours.t",
            "pl.tags.t",
            "pl.videosPro.t",
        )
        application = {
            "@type": "SoftwareApplication",
            "@id": f"{BASE}/#software",
            "name": "Arkusch",
            "applicationCategory": "LifestyleApplication",
            "operatingSystem": "iOS, iPadOS, macOS",
            "description": t("meta.description", lang),
            "featureList": [t(key, lang) for key in feature_keys],
            "url": url(file, lang),
            "inLanguage": lang,
            "image": f"{BASE}/images/brand/og-image.jpg",
            "offers": {
                "@type": "Offer",
                "name": t("plans.free.title", lang),
                "price": "0",
                "priceCurrency": "EUR",
                "description": t("plans.free.sub", lang),
            },
            "author": {"@id": person_id},
            "provider": {"@id": organization_id},
        }
        if URLS["ios"]:
            application["downloadUrl"] = URLS["ios"]
        result.append({
            "@context": "https://schema.org",
            "@graph": [
                application,
                {
                    "@type": "WebSite",
                    "@id": f"{BASE}/#website",
                    "name": "Arkusch",
                    "url": BASE,
                    "inLanguage": lang,
                    "publisher": {"@id": organization_id},
                },
                {
                    "@type": "Organization",
                    "@id": organization_id,
                    "name": "Arkusch",
                    "url": BASE,
                    "founder": {"@id": person_id},
                },
                {
                    "@type": "Person",
                    "@id": person_id,
                    "name": "Hanna Kamyshanska",
                    "url": "https://kamischiki.de/",
                    "sameAs": ["https://kamischiki.de/"],
                    "worksFor": {"@id": organization_id},
                },
            ],
        })

    if file != "index.html":
        breadcrumb_names = {
            "why-arkusch.html": "nav.why",
            "about.html": "footer.about",
            "features.html": "nav.features",
            "data-ownership.html": "nav.data",
            "pricing.html": "nav.plans",
            "privacy-app.html": "footer.privacyApp",
            "privacy-site.html": "footer.privacySite",
            "faq.html": "nav.faq",
            "imprint.html": "im.title",
        }
        page_name = t(breadcrumb_names[file], lang)
        result.append({
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": 1,
                    "name": "Arkusch",
                    "item": url("index.html", lang),
                },
                {
                    "@type": "ListItem",
                    "position": 2,
                    "name": page_name,
                    "item": url(file, lang),
                },
            ],
        })

    if file == "faq.html":
        data, content_lang = faq_data(lang)
        entities = []
        for section in data.get("sections", []):
            for item in section.get("items", []):
                question = str(item.get("question", "")).strip()
                answer = str(item.get("answer", "")).strip()
                if question and answer:
                    entities.append({
                        "@type": "Question",
                        "name": question,
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": faq_answer_text(answer),
                        },
                    })
        if entities:
            result.append({
                "@context": "https://schema.org",
                "@type": "FAQPage",
                "inLanguage": content_lang,
                "mainEntity": entities,
            })

    return result


def head(h, file, lang):
    key = (re.search(r'data-title-key="([^"]+)"', h) or [None, "meta.title"])[1]
    title_key = {
        "faq.html": "faq.meta.title",
        "about.html": "about.meta.title",
        "privacy-app.html": "pa.meta.title",
        "privacy-site.html": "ps.meta.title",
        "imprint.html": "im.meta.title",
    }.get(file, key)
    title = t(title_key, lang)
    if not title or not 40 <= len(title) <= 60:
        raise ValueError(f"SEO title must be 40-60 characters: {file} ({lang})")
    h, title_count = re.subn(
        r"<title>.*?</title>",
        lambda m: f"<title>{H.escape(title, quote=False)}</title>",
        h,
        count=1,
        flags=re.S,
    )
    if title_count != 1:
        raise ValueError(f"Missing <title> in {file} ({lang})")
    description_key = {
        "faq.html": "faq.meta.description",
        "about.html": "about.meta.description",
        "why-arkusch.html": "why.meta.description",
        "features.html": "features.meta.description",
        "data-ownership.html": "data-ownership.meta.description",
        "pricing.html": "pricing.meta.description",
        "privacy-app.html": "pa.meta.description",
        "privacy-site.html": "ps.meta.description",
        "imprint.html": "im.meta.description",
    }.get(file, "meta.description")
    description = t(description_key, lang)
    if not description or not 140 <= len(description) <= 155:
        raise ValueError(f"SEO description must be 140-155 characters: {file} ({lang})")
    h = set_meta_description(h, description)
    if lang == "uk" and not re.search(
        r'<link rel="preload"[^>]*href="(?:\.\./)*fonts/montserrat-cyrillic-wght-normal\.woff2"',
        h,
    ):
        font_stylesheet = re.search(
            r'(?m)^([ \t]*)<link rel="stylesheet" href="((?:\.\./)*)fonts/fonts\.css">',
            h,
        )
        if not font_stylesheet:
            raise ValueError(f"Missing font stylesheet in {file} ({lang})")
        indent, prefix = font_stylesheet.groups()
        preload = (
            f'{indent}<link rel="preload" href="{prefix}fonts/montserrat-cyrillic-wght-normal.woff2" '
            'as="font" type="font/woff2" crossorigin>'
        )
        h = h[:font_stylesheet.start()] + preload + "\n" + h[font_stylesheet.start():]
    if file == "index.html":
        og_desc = description
        h = re.sub(r'(property="og:title" content=")[^"]*(")', lambda m: m.group(1) + H.escape(t("meta.title", lang)) + m.group(2), h)
        h = re.sub(r'(property="og:description" content=")[^"]*(")', lambda m: m.group(1) + H.escape(og_desc) + m.group(2), h)
        h = re.sub(r'(property="og:image" content=")[^"]*(")', lambda m: m.group(1) + f"{BASE}/images/brand/og-image.jpg" + m.group(2), h)
    elif file == "features.html":
        for attribute, key in (
            ('property="og:title" content="', "features.meta.title"),
            ('property="og:description" content="', "features.meta.description"),
            ('name="twitter:title" content="', "features.meta.title"),
            ('name="twitter:description" content="', "features.meta.description"),
        ):
            h = re.sub(
                rf'({re.escape(attribute)})[^"]*(")',
                lambda m: m.group(1) + H.escape(t(key, lang) or "") + m.group(2),
                h,
            )
    elif file == "data-ownership.html":
        for attribute, key in (
            ('property="og:title" content="', "data-ownership.meta.title"),
            ('property="og:description" content="', "data-ownership.meta.description"),
            ('name="twitter:title" content="', "data-ownership.meta.title"),
            ('name="twitter:description" content="', "data-ownership.meta.description"),
        ):
            h = re.sub(
                rf'({re.escape(attribute)})[^"]*(")',
                lambda m: m.group(1) + H.escape(t(key, lang) or "") + m.group(2),
                h,
            )
    elif file == "pricing.html":
        for attribute, key in (
            ('property="og:title" content="', "pricing.meta.title"),
            ('property="og:description" content="', "pricing.meta.description"),
            ('name="twitter:title" content="', "pricing.meta.title"),
            ('name="twitter:description" content="', "pricing.meta.description"),
        ):
            h = re.sub(
                rf'({re.escape(attribute)})[^"]*(")',
                lambda m: m.group(1) + H.escape(t(key, lang) or "") + m.group(2),
                h,
            )
    elif file in {"why-arkusch.html", "about.html"}:
        page_key = "why" if file == "why-arkusch.html" else "about"
        for attribute, key in (
            ('property="og:title" content="', f"{page_key}.meta.title"),
            ('property="og:description" content="', f"{page_key}.meta.description"),
            ('name="twitter:title" content="', f"{page_key}.meta.title"),
            ('name="twitter:description" content="', f"{page_key}.meta.description"),
        ):
            h = re.sub(
                rf'({re.escape(attribute)})[^"]*(")',
                lambda m: m.group(1) + H.escape(t(key, lang) or "") + m.group(2),
                h,
            )

    h = re.sub(r"\s*<!-- seo:start -->.*?<!-- seo:end -->", "", h, flags=re.S)
    b = ["<!-- seo:start -->", f'<link rel="canonical" href="{url(file, lang)}">']
    if file in NOINDEX:
        b.append('<meta name="robots" content="noindex,follow">')
    else:
        for l in LANGS:
            b.append(f'<link rel="alternate" hreflang="{l}" href="{url(file, l)}">')
        b.append(f'<link rel="alternate" hreflang="x-default" href="{url(file, "en")}">')
    b.append(f'<meta property="og:url" content="{url(file, lang)}">')
    if file == "index.html":
        b += [
            f'<meta property="og:locale" content="{ {"en": "en_US", "de": "de_DE", "uk": "uk_UA"}[lang] }">',
            f'<meta name="twitter:title" content="{H.escape(t("meta.title", lang), quote=True)}">',
            f'<meta name="twitter:description" content="{H.escape(description, quote=True)}">',
            f'<meta name="twitter:image" content="{BASE}/images/brand/og-image.jpg">',
        ]
    elif file in {"faq.html", "privacy-app.html", "privacy-site.html", "imprint.html"}:
        locale = {"en": "en_US", "de": "de_DE", "uk": "uk_UA"}[lang]
        social_title = t(title_key, lang) or ""
        image = f"{BASE}/images/brand/og-image.jpg"
        b += [
            '<meta property="og:type" content="website">',
            f'<meta property="og:locale" content="{locale}">',
            f'<meta property="og:title" content="{H.escape(social_title, quote=True)}">',
            f'<meta property="og:description" content="{H.escape(description, quote=True)}">',
            f'<meta property="og:image" content="{image}">',
            '<meta name="twitter:card" content="summary_large_image">',
            f'<meta name="twitter:title" content="{H.escape(social_title, quote=True)}">',
            f'<meta name="twitter:description" content="{H.escape(description, quote=True)}">',
            f'<meta name="twitter:image" content="{image}">',
        ]
    for data in structured_data(file, lang):
        serialized = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
        b.append(f'<script type="application/ld+json">{serialized}</script>')
    b.append("<!-- seo:end -->")
    return h.replace("</head>", "  " + "\n  ".join(b) + "\n</head>", 1)


def render(src, file, lang, clean=False):
    current_path = output_path(file, lang, clean)
    h = controls(src, file, lang, current_path)
    if file == "index.html":
        h = fix_to_top(h)
    if file in ("index.html", "pricing.html"):
        h = plans(h)
    if file == "faq.html":
        data, _ = faq_data(lang)
        topics = []
        for section in data.get("sections", []):
            title = str(section.get("title", "")).strip()
            items = []
            for item in section.get("items", []):
                question = str(item.get("question", "")).strip()
                answer = str(item.get("answer", "")).strip()
                if question and answer:
                    items.append(f'<details class="faq-item"><summary>{H.escape(question)}</summary>{faq_answer(answer)}</details>')
            if title and items:
                topics.append(f'<section class="faq-topic"><h2>{H.escape(title)}</h2><div class="faq-topic__items">{"".join(items)}</div></section>')
        if topics:
            h = re.sub(r'(<!-- faq-content:start -->).*?(<!-- faq-content:end -->)',
                       lambda m: m.group(1) + "\n          " + "\n          ".join(topics) + "\n          " + m.group(2), h, count=1, flags=re.S)
    if file == "data-ownership.html":
        if not re.search(r'<!-- data-ownership-content:start -->.*?<!-- data-ownership-content:end -->', h, flags=re.S):
            raise ValueError(f"Missing data ownership content markers in {current_path}")
        h = re.sub(
            r'<!-- data-ownership-content:start -->.*?<!-- data-ownership-content:end -->',
            lambda m: data_ownership_sections(lang),
            h,
            count=1,
            flags=re.S,
        )
    h = stores(h)
    h = fill(h, lang)
    h = site_navigation(h, file, lang, current_path)
    h = finalize_page(h, file, lang)
    h = re.sub(
        r'(<script src=")([^"]*(?:i18n/[^"]+\.js|js/i18n\.js))(")',
        lambda m: m.group(1) + m.group(2) + "?v=20261129" + m.group(3),
        h,
    )
    extra = "" if lang == "en" else f' data-page-lang="{lang}"'
    h = re.sub(r"<html[^>]*>", f'<html lang="{lang}"{extra}>', h, count=1)
    h = local_page_links(h, lang, current_path)
    h = local_assets(h, current_path)
    h = select_locale_dictionaries(h, lang)
    h = responsive_brand_logos(h)
    return site_footer_about_link(h, file, lang, current_path)


if CONTROLS_ONLY:
    for file in PAGES:
        for lang in LANGS:
            paths = [output_path(file, lang)]
            if file in CLEAN_ROUTES:
                clean_path = output_path(file, lang, clean=True)
                if os.path.exists(clean_path):
                    paths.append(clean_path)
            for path in paths:
                h = controls(read(path), file, lang, path)
                write(path, site_navigation(h, file, lang, path))
    print("done: language/theme controls, top navigation order and browser theme colors")
elif I18N_SCRIPTS_ONLY:
    for file in PAGES:
        for lang in LANGS:
            paths = [output_path(file, lang)]
            if file in CLEAN_ROUTES:
                clean_path = output_path(file, lang, clean=True)
                if os.path.exists(clean_path):
                    paths.append(clean_path)
            for path in paths:
                write(path, select_locale_dictionaries(read(path), lang))
    print("done: current-language dictionaries with English fallback")
elif BRAND_LOGOS_ONLY:
    for file in PAGES:
        for lang in LANGS:
            paths = [output_path(file, lang)]
            if file in CLEAN_ROUTES:
                clean_path = output_path(file, lang, clean=True)
                if os.path.exists(clean_path):
                    paths.append(clean_path)
            for path in paths:
                write(path, responsive_brand_logos(read(path)))
    print("done: theme-aware brand logos")
else:
    if SEO_ONLY:
        FILES = []
    elif HOME_ONLY:
        FILES = ["index.html"]
    elif FAQ_ONLY:
        FILES = ["faq.html"]
    elif FEATURES_ONLY:
        FILES = ["features.html"]
    elif DATA_OWNERSHIP_ONLY:
        FILES = ["data-ownership.html"]
    elif PRICING_ONLY:
        FILES = ["pricing.html"]
    elif WHY_ONLY:
        FILES = ["why-arkusch.html"]
    elif ABOUT_ONLY:
        FILES = ["about.html", "why-arkusch.html"]
    elif PRIVACY_ONLY:
        FILES = ["privacy-app.html", "privacy-site.html"]
    elif PRIVACY_APP_ONLY:
        FILES = ["privacy-app.html"]
    else:
        FILES = PAGES
    for file in FILES:
        source = {
            "features.html": ".features-template.html",
            "data-ownership.html": ".data-ownership-template.html",
            "pricing.html": ".pricing-template.html",
            "why-arkusch.html": ".why-arkusch-template.html",
            "about.html": ".about-template.html",
        }.get(file, file)
        src = read(source)
        for lang in (["de", "uk"] if HOME_ONLY else LANGS):
            write(output_path(file, lang), render(src, file, lang))
            if file in CLEAN_ROUTES:
                clean_path = output_path(file, lang, clean=True)
                write(clean_path, render(src, file, lang, clean=True))

    if ABOUT_ONLY:
        for file in PAGES:
            for lang in LANGS:
                paths = [output_path(file, lang)]
                if file in CLEAN_ROUTES:
                    clean_path = output_path(file, lang, clean=True)
                    if os.path.exists(clean_path):
                        paths.append(clean_path)
                for path in paths:
                    write(path, site_footer_about_link(read(path), file, lang, path))

# Rewrite generated page metadata without touching page bodies or running clip processing.
if SEO_ONLY:
    for file in PAGES:
        for lang in LANGS:
            paths = [output_path(file, lang)]
            if file in CLEAN_ROUTES:
                paths.append(output_path(file, lang, clean=True))
            for path in paths:
                write(path, finalize_page(read(path), file, lang))

# ---- clips: originals (*.mov) -> small web .mp4 + poster, and js/reels-manifest.js (see make_clips.py)
if not (FAQ_ONLY or FEATURES_ONLY or DATA_OWNERSHIP_ONLY or PRICING_ONLY or PRIVACY_ONLY or PRIVACY_APP_ONLY or WHY_ONLY or ABOUT_ONLY or I18N_SCRIPTS_ONLY or BRAND_LOGOS_ONLY or SEO_ONLY or HOME_ONLY or CONTROLS_ONLY):
    try:
        import make_clips
        make_clips.main()
    except ImportError:
        print("make_clips.py not found next to prerender.py - clip list not updated")

if not (CONTROLS_ONLY or I18N_SCRIPTS_ONLY or BRAND_LOGOS_ONLY):
    rows = []
    for file in (p for p in PAGES if p not in NOINDEX):
        for lang in LANGS:
            alts = "".join(f'<xhtml:link rel="alternate" hreflang="{a}" href="{url(file, a)}"/>' for a in LANGS)
            alts += f'<xhtml:link rel="alternate" hreflang="x-default" href="{url(file, "en")}"/>'
            rows.append(f"  <url><loc>{url(file, lang)}</loc>{alts}</url>")
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
          + "\n".join(rows) + "\n</urlset>\n")
    write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {BASE}/sitemap.xml\n")
    llms = f"""# Arkusch

> Arkusch is an offline plant-collection tracker and database for serious plant collectors. One structured record per plant — photos, videos, custom fields, GPS pins, and lineage — with optional iCloud sync. Free to use; a one-time PRO unlock adds the full feature set. No subscription, no account.

Arkusch runs on iPhone, iPad and Mac. Collections can be imported from Excel/CSV and exported at any time. Your data stays on your device, with optional sync through your own private iCloud.

## Key pages

- [Home]({url("index.html", "en")}): what Arkusch is and who it is for
- [Features]({url("features.html", "en")}): how Arkusch works
- [Why Arkusch]({url("why-arkusch.html", "en")}): the design philosophy
- [Pricing]({url("pricing.html", "en")}): free version vs one-time PRO
- [FAQ]({url("faq.html", "en")}): answers to common questions
- [Data & backups]({url("data-ownership.html", "en")}): offline storage, iCloud sync, CSV export

## Languages

- [English]({url("index.html", "en")})
- [Deutsch]({url("index.html", "de")})
- [Українська]({url("index.html", "uk")})

## App

- [Arkusch on the App Store]({URLS["ios"]})
"""
    write("llms.txt", llms)
    print("done:", ", ".join(FILES) if FILES else "SEO metadata", "+ localized pages, sitemap.xml robots.txt llms.txt")
elif I18N_SCRIPTS_ONLY:
    print("done: language dictionary script selection")