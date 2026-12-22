# Builds the website and puts it in docs/, the folder GitHub Pages serves.
#
#   python site/build.py            build, check, and update docs/
#   python site/build.py --check    build and check only; docs/ is left alone
#
# It reads the facts from content/content.yaml and the settings from site/site.yaml, fills the page
# templates in site/templates/, and writes the result to site/out/: the pages, the redirects for
# old addresses, the not-found page, the sitemap, the stylesheet, the fonts, the CV file and only
# those images the pages use. If every check passes, docs/ is brought into line with site/out/.
# Files in docs/ that this build does not make, listed under `keep` in site.yaml, are left as
# they are. Nothing is online until docs/ is committed and pushed.
#
# To change what a page says, edit content.yaml and run this again. To change how a page looks,
# edit static/site.css or a template.
#
# Needs PyYAML, Jinja2 and Pillow (see requirements.txt). Before it writes anything, the build
# checks the content file and says in plain words what is missing. Afterwards it checks the pages:
# none may be hidden from search engines, each needs a title, a description and one main heading,
# every link, redirect and image must lead somewhere, and every address the site has published
# must still work. If a check fails, docs/ is not touched.
import datetime, filecmp, hashlib, html, io, json, os, re, shutil, sys

import jinja2
import yaml
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.normpath(os.path.join(HERE, os.pardir, "content"))
IMAGES = os.path.join(CONTENT, "images")
OUT = os.path.join(HERE, "out")

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if [a for a in sys.argv[1:] if a != "--check"]:
    sys.exit("usage: python site/build.py [--check]")
CHECK_ONLY = "--check" in sys.argv[1:]
site = yaml.safe_load(io.open(os.path.join(HERE, "site.yaml"), encoding="utf-8"))
PUBLISH = os.path.normpath(os.path.join(HERE, site["publish_to"]))     # the folder GitHub Pages serves
D = yaml.safe_load(io.open(os.path.join(CONTENT, "content.yaml"), encoding="utf-8"))
CREDIT = {i["file"]: i["credit"] for i in D["images"]}
TODAY = datetime.date.today()
# The date the CV last changed, which ../cv/build_cv.py records when it builds the PDF.
CV_STATE = os.path.normpath(os.path.join(HERE, os.pardir, "cv", "state.json"))
CV_DATE = datetime.date.fromisoformat(json.load(io.open(CV_STATE, encoding="utf-8"))["date"]) if os.path.isfile(CV_STATE) else TODAY


# ---------- text ----------
def t(text, ranges=True):
    """Plain text from the content file, made safe for HTML and given proper quotes and dashes."""
    if text is None or isinstance(text, jinja2.Undefined):
        return ""
    s = html.escape(str(text).strip(), quote=False)
    if ranges:
        # "156-191" and "2026-27" are ranges and take an en dash. A date such as 2026-06-23 or a
        # number such as 978-0-19 has more than one hyphen and is left alone.
        s = re.sub(r"(?<![\d-])(\d{1,4})\s?-\s?(\d{1,4})(?![\d-])", r"\1&ndash;\2", s)
    s = re.sub(r'(^|[\s(\[])"', r"\1&ldquo;", s).replace('"', "&rdquo;")
    s = re.sub(r"(^|[\s(\[])'", r"\1&lsquo;", s).replace("'", "&rsquo;")
    for a, b in (("’", "&rsquo;"), ("‘", "&lsquo;"), ("“", "&ldquo;"), ("”", "&rdquo;"), ("—", "&mdash;"), ("–", "&ndash;"),
                 ("é", "&eacute;"), ("œ", "&oelig;"), ("à", "&agrave;"), ("ô", "&ocirc;"), ("ç", "&ccedil;")):
        s = s.replace(a, b)
    return s


def md(text, ranges=True):
    """As t(). In addition [words](address) makes a link and asterisks mark italics."""
    s = t(text, ranges)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', s)
    return re.sub(r"\*(.+?)\*", r"<i>\1</i>", s)


def attr(text):
    return "" if text is None or isinstance(text, jinja2.Undefined) else html.escape(str(text), quote=True)


def listed(names):
    names = [t(n) for n in (names or [])]
    if len(names) <= 1:
        return "".join(names)
    if len(names) == 2:
        return "%s and %s" % tuple(names)
    return ", ".join(names[:-1]) + ", and " + names[-1]


def with_(names):
    return "With " + listed(names) if names else ""


def with_paren(names):
    return " (with %s)" % listed(names) if names else ""


def fdate(d):
    return "%s %d, %d" % (d.strftime("%B"), d.day, d.year)


def fday(d):
    return "%s %d" % (d.strftime("%B"), d.day)


def sentence(text):
    text = str(text).strip()
    return text[:1].upper() + text[1:].lower()


def first_sentence(text):
    m = re.match(r"(.+?[.?!])(\s|$)", str(text or "").strip(), re.S)
    return m.group(1) if m else str(text or "")


def lower_note(text):
    """"(Invited)" reads better as "(invited)" in a list."""
    return re.sub(r"\(([A-Z][a-z]+)\)$", lambda m: "(" + m.group(1).lower() + ")", str(text))


def preprint_links(a):
    labels = (("arxiv", "arXiv"), ("ssrn", "SSRN"))
    return [(label, a["preprints"][k]) for k, label in labels if (a.get("preprints") or {}).get(k)]


def paper_links(a):
    return ([("Article", a["url"])] if a.get("url") else []) + preprint_links(a)


def commentary_links(a):
    links = [("Read", a["url"])] if a.get("url") else []
    if a.get("note") and a.get("note_url"):
        links.append((a["note"].replace("Interviewed", "Interview"), a["note_url"]))
    return links


# ---------- the content file is checked before anything is built ----------
def check_content():
    errors = []

    def need(section, item, *fields):
        name = item.get("title") or item.get("name") or item.get("role") or item.get("course") or "an entry"
        for f in fields:
            if item.get(f) in (None, ""):
                errors.append('%s: "%s" has no %s' % (section, name, f))

    for a in D.get("articles", []):
        need("articles", a, "title", "venue", "year")
    for key in ("working_papers", "works_in_progress"):
        for a in D.get(key, []):
            need(key, a, "title")
    for key in ("commentary", "policy_reports"):
        for a in D.get(key, []):
            need(key, a, "title", "venue", "date")
            if a.get("date") is not None and not isinstance(a["date"], datetime.date):
                errors.append('%s: the date of "%s" must look like 2026-06-23, not %r' % (key, a.get("title"), a["date"]))
            if a.get("note_url") and not a.get("note"):
                errors.append('%s: "%s" has a note_url but no note' % (key, a.get("title")))
    for p in D.get("positions", []):
        need("positions", p, "institution", "unit", "title", "years")
    for g in D.get("grants", []):
        need("grants", g, "funder", "project", "amount", "years")
    for f in D.get("fellowships", []):
        need("fellowships", f, "name", "years")
    for a in D.get("awards", []):
        need("awards", a, "name", "year")
    for c in (D.get("teaching") or {}).get("courses", []):
        need("teaching", c, "year", "course")
    for ds in D.get("datasets", []):
        need("datasets", ds, "name", "id", "url")
    for key, fields in (("articles", ("image", "cover")), ("commentary", ("image", "logo")), ("policy_reports", ("image", "logo"))):
        for a in D.get(key, []):
            for f in fields:
                if a.get(f) and f != "cover" and not os.path.isfile(os.path.join(IMAGES, a[f])):
                    errors.append('%s: "%s" names the image %s, which is not in content/images' % (key, a.get("title"), a[f]))
    for key, page in site["pages"].items():
        for part in ("hero", "banner"):
            spec = page.get(part) or {}
            for name in [spec.get("image")] + [s[0] for s in spec.get("srcset", [])]:
                if name and not os.path.isfile(os.path.join(IMAGES, name)):
                    errors.append("site.yaml: the %s page names the image %s, which is not in content/images" % (key, name))
    if not os.path.isfile(os.path.join(IMAGES, site.get("portrait") or "")):
        errors.append("site.yaml: portrait names %s, which is not in content/images" % site.get("portrait"))
    preview = os.path.join(IMAGES, site.get("preview_image") or "")
    if not os.path.isfile(preview):
        errors.append("site.yaml: preview_image names %s, which is not in content/images" % site.get("preview_image"))
    else:
        with Image.open(preview) as im:
            w, h = im.size
        if w < 1200 or not 1.7 <= w / h <= 2.1:     # sharing cards are about 1.91 wide to 1 high
            errors.append("site.yaml: preview_image is %d by %d. A shared link shows a wide card, so use an image about 1200 by 630" % (w, h))
        if not site.get("preview_alt"):
            errors.append("site.yaml: preview_alt is missing. It describes the preview image for people who cannot see it")
    if errors:
        print("The content needs fixing before the site can be built:")
        for e in errors:
            print("  " + e)
        sys.exit(1)


# ---------- images ----------
class State:
    images = set()      # every image file the pages use, copied as it is
    sources = set()     # every file in content/images the build reads, copied or not
    credits = []        # (credit, kind) for the page being built; kind is "main" or "margin"


def exists(name):
    return bool(name) and not isinstance(name, jinja2.Undefined) and os.path.isfile(os.path.join(IMAGES, name))


def dims(name):
    with Image.open(os.path.join(IMAGES, name)) as im:
        return im.size


def small_copy(name):
    stem, ext = os.path.splitext(name)
    for suffix in ("-900", "-1000"):
        if exists(stem + suffix + ext):
            return stem + suffix + ext
    return None


def add_credit(name, kind):
    c = CREDIT.get(name)
    if c:
        c = md(c, ranges=False)
        if c not in [x for x, _k in State.credits]:
            State.credits.append((c, kind))


def picture(spec, sizes, eager=False, lazy=True, credit=False):
    name = spec["image"]
    w, h = dims(name)
    sources = spec.get("srcset")
    if not sources and small_copy(name):
        sources = [[small_copy(name), dims(small_copy(name))[0]], [name, w]]
    State.images.update([name] + [s[0] for s in sources or []])
    State.sources.update([name] + [s[0] for s in sources or []])
    if credit:
        add_credit(name, "main")
    out = '<img src="images/%s"' % name
    if sources:
        out += '\n         srcset="%s"\n         sizes="%s"' % (", ".join("images/%s %dw" % (f, fw) for f, fw in sources), sizes)
    out += ' width="%d" height="%d"' % (w, h)
    out += ' fetchpriority="high"' if eager else (' loading="lazy"' if lazy else "")
    return out + ' alt="%s">' % attr(spec.get("alt", ""))


def thumb(name, cls, credit=True):
    """A small image in the margin of an entry. It is decoration, so it has no description.
    A copy no wider than it needs to be is made for the site."""
    limit = 340 if cls == "cover" else 480
    src = os.path.join(IMAGES, name)
    State.sources.add(name)
    with Image.open(src) as im:
        w, h = im.size
        if w > limit + 40 and im.mode in ("RGB", "L"):
            shown = "thumbs/" + os.path.splitext(name.replace("/", "-"))[0] + ".jpg"
            dst = os.path.join(OUT, "images", shown)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            small = im.convert("RGB").resize((limit, round(h * limit / w)), Image.LANCZOS)
            small.save(dst, "JPEG", quality=84, optimize=True, progressive=True)
            w, h = small.size
        else:
            shown = name
            State.images.add(name)
    if credit:
        add_credit(name, "margin")
    return '<img%s src="images/%s" width="%d" height="%d" alt="" loading="lazy">' % ((' class="%s"' % cls) if cls else "", shown, w, h)


# ---------- prepared lists ----------
def teaching():
    """Courses grouped by year, and by role: instructor or teaching assistant."""
    inst = t(D["teaching"]["institution"])
    groups, ta_names, ta_years, own = {}, [], [], []
    for c in D["teaching"]["courses"]:
        parts = re.split(r"\s+[–—-]\s+", str(c["course"]), maxsplit=1)
        code, name = (parts[0].strip(), parts[1].strip()) if len(parts) == 2 else ("", parts[0].strip())
        is_ta = c.get("role") == "TA"
        groups.setdefault((c["year"], is_ta), []).append((code, name))
        if is_ta:
            ta_years.append(c["year"])
            if name not in ta_names:
                ta_names.append(name)
        else:
            own.append((code, name, c["year"]))
    years = [(year, courses, ("Teaching assistant &middot; " + inst) if is_ta else inst)
             for (year, is_ta), courses in sorted(groups.items(), key=lambda kv: (-kv[0][0], kv[0][1]))]
    about = [((code + ": " if code else "") + t(name), "%s &middot; %d" % (inst, yr)) for code, name, yr in own]
    if ta_names:
        span = "%d" % ta_years[0] if min(ta_years) == max(ta_years) else "%d &ndash; %d" % (min(ta_years), max(ta_years))
        about.append(("Teaching assistant for " + listed(ta_names), "%s &middot; %s" % (inst, span)))
    return years, about


def positions():
    out = []
    for p in D["positions"]:
        p = dict(p)
        for g in D.get("grants", []):
            if g["project"] == p.get("unit"):
                partners = (", with " + listed(g["with"])) if g.get("with") else ""
                p["grant_note"] = "Funded by a %s grant from the %s, %s%s." % (t(g["amount"]), t(g["funder"].split(", ")[0]), t(g["years"]), partners)
        out.append(p)
    return out


def jsonld():
    p = D["person"]
    return json.dumps({
        "@context": "https://schema.org", "@type": "Person", "name": p["name"], "url": site["base_url"],
        "jobTitle": p["role"], "affiliation": {"@type": "Organization", "name": p["institution"]},
        "image": "%s/images/%s" % (site["base_url"], site["portrait"]),
        "sameAs": [D["profiles"][k] for k in site["profiles"]["footer"]],
    }, indent=2, ensure_ascii=False)


def describe(text):
    """Descriptions in site.yaml may use {name}, {role}, {institution} and {fields} from the content file."""
    p = D["person"]
    return text.format(name=p["name"], role=p["role"], institution=p["institution"], fields=listed(p.get("fields")).replace("&amp;", "&"))


# ---------- build ----------
check_content()
env = jinja2.Environment(loader=jinja2.FileSystemLoader(os.path.join(HERE, "templates")), autoescape=False)   # a field missing from an entry is simply left out
env.filters.update(t=t, md=md, attr=attr, with_=with_, with_paren=with_paren, fdate=fdate, fday=fday, sentence=sentence, years=t, first_sentence=first_sentence,
                   lower_note=lower_note, paper_links=paper_links, preprint_links=preprint_links, commentary_links=commentary_links)
env.globals.update(picture=picture, thumb=thumb, exists=exists)

teaching_years, teaching_about = teaching()
common = dict(D, site=site, person=D["person"], profiles=D["profiles"], positions=positions(), phd=D["education"][0],
              teaching_years=teaching_years, teaching_about=teaching_about, jsonld=jsonld())
with Image.open(os.path.join(IMAGES, site["preview_image"])) as im:
    common["preview_size"] = im.size        # the link-preview tags state the image's width and height


def write(name, text):
    path = os.path.join(OUT, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    io.open(path, "w", encoding="utf-8", newline="\n").write(text)


def render(template, key, page, canonical, **extra):
    State.credits = []
    for part in ("hero", "banner"):
        if (page.get(part) or {}).get("credit"):
            State.credits.append((md(page[part]["credit"], ranges=False), "main"))
    return env.get_template(template).render(common, key=key, page=page, canonical=canonical, credits=State.credits, **extra)


if os.path.isdir(OUT):
    shutil.rmtree(OUT)
os.makedirs(OUT)

# The date a page last changed is kept between builds, so the sitemap reports real changes only.
STAMPS = os.path.join(HERE, "lastmod.json")
stamps = json.load(io.open(STAMPS, encoding="utf-8")) if os.path.isfile(STAMPS) else {}

built = []
for key, page in site["pages"].items():
    page = dict(page, key=key, description=describe(page["description"]))
    if key == "cv":
        page["sub"] = "Updated " + fdate(CV_DATE)
    canonical = site["base_url"] + "/" + ("" if key == "index" else key + ".html")
    text = render(page["template"], key, page, canonical, home_href="./")     # "./" keeps index.html out of the address bar
    write(key + ".html", text)
    digest = hashlib.sha1(text.encode("utf-8")).hexdigest()
    if stamps.get(key, {}).get("hash") != digest:
        stamps[key] = {"hash": digest, "date": TODAY.isoformat()}
    built.append((key + ".html", canonical, stamps[key]["date"]))

# The not-found page. Search engines should not list it, and it is served for any missing address,
# so its links and files start at the root of the site.
missing = dict(title="Page not found – " + site["site_name"], description="There is no page at this address.", key="404")
text = render("404.html", "404", missing, "", noindex=True, home_href="/")
text = re.sub(r'(href|src)="(?!https?:|mailto:|/|#)', r'\1="/', text)
write("404.html", text)

# old addresses
redirects, retired = [], set()       # retired: addresses whose redirect has run its course
for r in site.get("redirects", []):
    if r.get("remove_after") and TODAY > r["remove_after"]:
        print("NOTE  the redirect from %s ended on %s, so that address is now retired. You can delete it from redirects and published_addresses in site.yaml." % (r["from"], r["remove_after"]))
        retired.add(r["from"])
        continue
    write(r["from"], env.get_template("redirect.html").render(site=site, target=r["to"], canonical=site["base_url"] + "/" + r["to"].split("#")[0]))
    redirects.append(r)

# sitemap, robots.txt, and the two files GitHub Pages needs
entries = [(c, d) for _f, c, d in built]
for extra in site.get("sitemap_extra", []):     # pages this build does not make, each with the date it last changed
    entries.append((site["base_url"] + "/" + extra["path"], extra["lastmod"]))
write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
      + "".join("  <url>\n    <loc>%s</loc>\n    <lastmod>%s</lastmod>\n  </url>\n" % e for e in entries) + "</urlset>\n")
write("robots.txt", "User-agent: *\nAllow: /\nSitemap: %s/sitemap.xml\n" % site["base_url"])
write("CNAME", site["base_url"].split("//")[1] + "\n")
write(".nojekyll", "")

# files the pages need
shutil.copy(os.path.join(HERE, "static", "site.css"), os.path.join(OUT, "site.css"))
shutil.copytree(os.path.join(CONTENT, "fonts"), os.path.join(OUT, "fonts"))
State.images.update(["icon/js-red-32.png", "icon/js-red-180.png", "icon/js-red-512.png", site["preview_image"], site["portrait"]])
State.sources.update(State.images)
for name in sorted(State.images):
    dst = os.path.join(OUT, "images", name)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy(os.path.join(IMAGES, name), dst)
if site.get("legacy_icon"):     # an address older pages still ask for; it now serves the new icon
    shutil.copy(os.path.join(IMAGES, "icon", "js-red-512.png"), os.path.join(OUT, site["legacy_icon"]))
os.makedirs(os.path.join(OUT, "files"))
shutil.copy(os.path.join(CONTENT, "files", "cv.pdf"), os.path.join(OUT, "files", site["cv_pdf_name"]))


# ---------- checks ----------
def files_under(root):
    """Every file under a folder, as a path with forward slashes."""
    return sorted(os.path.relpath(os.path.join(dp, fn), root).replace("\\", "/") for dp, _d, fns in os.walk(root) for fn in fns)


KEEP = [k.strip("/") for k in site.get("keep", [])]


def is_kept(path):
    """True for a file in docs/ that this build does not make and must leave alone."""
    return any(path == k or path.startswith(k + "/") for k in KEEP)


problems, notes = [], []
new_files = set(files_under(OUT))
kept_files = {f for f in (files_under(PUBLISH) if os.path.isdir(PUBLISH) else []) if is_kept(f)}
after = new_files | kept_files      # the site as it will stand once published
pages = sorted(f for f in os.listdir(OUT) if f.endswith(".html"))
texts = {f: io.open(os.path.join(OUT, f), encoding="utf-8").read() for f in pages}
ids = {f: set(re.findall(r'\bid="([^"]+)"', s)) for f, s in texts.items()}
redirect_files = {r["from"] for r in redirects}


def address(loc):
    """The file an address on the site leads to."""
    path = loc[len(site["base_url"]):] if loc.startswith(site["base_url"]) else loc
    path = path.split("#")[0].split("?")[0].lstrip("/")
    return path + "index.html" if path == "" or path.endswith("/") else path


def resolves(url, page):
    """True if a link inside the site leads to a file, and to a section of it if one is named."""
    path, _, frag = url.lstrip("/").partition("#")
    if path == "./":        # the homepage, by its folder
        path = "index.html"
    if path == "":
        path = "index.html" if url.startswith("/") else page
    if path.endswith("/"):
        path += "index.html"
    if path not in after:
        return False
    return not frag or path not in ids or frag in ids[path]


for f, s in texts.items():
    if f in redirect_files:
        continue
    if f == "404.html":
        if "noindex" not in s:
            problems.append("404.html would be listed by search engines: it lacks noindex")
    else:
        if "noindex" in s:
            problems.append("%s is hidden from search engines (noindex)" % f)
        if 'rel="canonical"' not in s:
            problems.append("%s lacks a canonical address" % f)
        m = re.search(r'property="og:image" content="%s/([^"]+)"' % re.escape(site["base_url"]), s)
        if not m or not os.path.isfile(os.path.join(OUT, m.group(1))):
            problems.append("%s names a link-preview image that is not in the build" % f)
    if len(re.findall(r"<h1[\s>]", s)) != 1:
        problems.append("%s has %d main headings, not one" % (f, len(re.findall(r"<h1[\s>]", s))))
    if not re.search(r"<title>[^<]+</title>", s) or not re.search(r'<meta name="description" content="[^"]+', s):
        problems.append("%s lacks a title or a description" % f)
    if re.search(r'href=""', s):
        problems.append("%s has a link with no address" % f)
    urls = re.findall(r'(?:href|src)="([^"]+)"', s)
    for group in re.findall(r'srcset="([^"]+)"', s):
        urls += [u.strip().split(" ")[0] for u in group.split(",")]
    for u in urls:
        if not u.startswith(("http://", "https://", "mailto:")) and not resolves(u, f):
            problems.append("%s links to %s, which does not exist" % (f, u))
for r in redirects:
    if not resolves(r["to"], r["from"]):
        problems.append("the redirect from %s leads to %s, which does not exist" % (r["from"], r["to"]))
for loc, _d in entries:
    if address(loc) not in after:
        problems.append("the sitemap lists %s, which is not in the site" % loc)
    if address(loc) in redirect_files:
        problems.append("the sitemap lists %s, which is only a redirect" % loc)

# Addresses the site has published must keep working, as a page or as a redirect.
for a in site.get("published_addresses", []):
    if address(a) not in after and address(a) not in retired:
        problems.append("the address %s has been public, and nothing would be there after this build. Add a redirect for it in site.yaml" % a)

# The kept files: each must be there, none may clash with a new file, and a kept page must find what it loads.
for k in KEEP:
    if not os.path.exists(os.path.join(PUBLISH, k)):
        problems.append("site.yaml: keep names %s, which is not in %s" % (k, os.path.basename(PUBLISH)))
for f in sorted(new_files):
    if is_kept(f):
        problems.append("%s is made by this build and also listed under keep in site.yaml" % f)
for f in sorted(kept_files):
    if not f.endswith(".html"):
        continue
    s = io.open(os.path.join(PUBLISH, f), encoding="utf-8").read()
    for u in sorted(set(re.findall(r'(?:href|src)="([^"]+)"', s))):
        if u.startswith(("http://", "https://", "mailto:", "data:", "javascript:", "#", "//")):
            continue
        if u.startswith("/"):
            target = address(u)
        else:       # an address relative to the page's own folder
            target = os.path.normpath(os.path.join(os.path.dirname(f), address(u))).replace("\\", "/")
        if target.startswith("..") or (target not in after and target not in retired):
            problems.append("%s asks for %s, which would not be in the site" % (f, u))

# Images no page uses do not belong in the repository.
unused = [f for f in files_under(IMAGES) if f not in State.sources]
if unused:
    notes.append("content/images holds %d file(s) no page uses: %s. Move them out of the repository." % (len(unused), ", ".join(unused)))

size = sum(os.path.getsize(os.path.join(OUT, f)) for f in new_files)
print("built %d pages, %d redirects, %.1f MB in %s" % (len(built) + 1, len(redirects), size / 1048576, os.path.relpath(OUT, os.getcwd())))
for n in notes:
    print("NOTE  " + n)
if problems:
    print("PROBLEMS:")
    for p in problems:
        print("  " + p)
    print("Nothing was published.")
    sys.exit(1)
print("checks passed: every page can be indexed, has a title, a description and one main heading; every link, redirect and image resolves; every published address still works")

# ---------- publish ----------
if CHECK_ONLY:
    print("not published (--check). Run without --check to update %s." % os.path.relpath(PUBLISH, os.getcwd()))
    sys.exit(0)

# Two guards before anything in the published folder is changed or removed: the folder must sit
# inside this project, and its CNAME file must name this site.
project = os.path.dirname(HERE)
host = site["base_url"].split("//")[1]
cname = os.path.join(PUBLISH, "CNAME")
if PUBLISH == project or os.path.commonpath([project, PUBLISH]) != project:
    sys.exit("publish_to in site.yaml must name a folder inside the project. Nothing was published.")
if not os.path.isfile(cname) or io.open(cname, encoding="utf-8").read().strip() != host:
    sys.exit("%s does not look like the published site: its CNAME file should read %s. Nothing was published." % (PUBLISH, host))

removed, changed = [], []
for f in files_under(PUBLISH):          # what the build no longer makes goes, unless it is kept
    if f not in new_files and not is_kept(f):
        os.remove(os.path.join(PUBLISH, f))
        removed.append(f)
for f in sorted(new_files):             # only files that differ are written
    src, dst = os.path.join(OUT, f), os.path.join(PUBLISH, f)
    if not os.path.isfile(dst) or not filecmp.cmp(src, dst, shallow=False):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
        changed.append(f)
for dp, _dns, _fns in os.walk(PUBLISH, topdown=False):
    if dp != PUBLISH and not os.listdir(dp):
        os.rmdir(dp)
io.open(STAMPS, "w", encoding="utf-8", newline="\n").write(json.dumps(stamps, indent=1, sort_keys=True) + "\n")

where = os.path.relpath(PUBLISH, os.getcwd())
if not changed and not removed:
    print("%s is already up to date." % where)
else:
    print("published to %s: %d file(s) written, %d removed" % (where, len(changed), len(removed)))
    for f in removed:
        print("  removed  " + f)
    for f in changed[:40]:
        print("  wrote    " + f)
    if len(changed) > 40:
        print("  ... and %d more" % (len(changed) - 40))
    print("To put this online, commit and push.")
