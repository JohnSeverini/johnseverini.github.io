# Builds the PDF CV.
#
#   python cv/build_cv.py            build the PDF if the CV has changed
#   python cv/build_cv.py --force    build it in any case
#
# It fills cv.tex.j2 from content/content.yaml, compiles the result with pdflatex, and puts the
# PDF at content/files/cv.pdf, where the site build (site/build.py) picks it up. To change what the
# CV says, edit content.yaml and run this, then the site build. To change how it looks, edit
# cv.tex.j2, or res.cls, the LaTeX class it uses.
#
# Needs PyYAML and Jinja2 (see requirements.txt) and a LaTeX installation with pdflatex, such as
# MiKTeX or TeX Live. pypdf, if installed, lets the build report the number of pages.
# The date the CV last changed is kept in state.json, shown on the site's CV page, and written into
# the PDF's title. When nothing in the CV has changed the PDF is left alone, because every compile
# gives a file that differs in its hidden time stamp, and the repository should not gain a new copy
# for that.
import datetime, hashlib, io, json, os, re, shutil, subprocess, sys

import jinja2
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.normpath(os.path.join(HERE, os.pardir, "content"))
SITE = os.path.normpath(os.path.join(HERE, os.pardir, "site"))
BUILD = os.path.join(HERE, "build")

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if [a for a in sys.argv[1:] if a != "--force"]:
    sys.exit("usage: python cv/build_cv.py [--force]")
D = yaml.safe_load(io.open(os.path.join(CONTENT, "content.yaml"), encoding="utf-8"))
site = yaml.safe_load(io.open(os.path.join(SITE, "site.yaml"), encoding="utf-8"))


# ---------- text for LaTeX ----------
def x(text):
    """Plain text made safe for LaTeX, with LaTeX's own quotes and dashes."""
    if text is None or isinstance(text, jinja2.Undefined):
        return ""
    s = str(text).strip().replace("\\", "\\textbackslash ")
    for a, b in (("&", "\\&"), ("%", "\\%"), ("$", "\\$"), ("#", "\\#"), ("_", "\\_"), ("{", "\\{"), ("}", "\\}"),
                 ("~", "\\textasciitilde{}"), ("^", "\\textasciicircum{}")):
        s = s.replace(a, b)
    s = re.sub(r'(^|[\s(\[])"', r"\1``", s).replace('"', "''")
    for a, b in (("“", "``"), ("”", "''"), ("‘", "`"), ("’", "'"), ("—", "---"), ("–", "--")):
        s = s.replace(a, b)
    return s


def u(url):
    """A web address inside \\href. The marked characters would otherwise be read as LaTeX."""
    s = "" if url is None or isinstance(url, jinja2.Undefined) else str(url)
    for a, b in (("%", "\\%"), ("#", "\\#"), ("&", "\\&"), ("_", "\\_")):
        s = s.replace(a, b)
    return s


def listed(names):
    names = [x(n) for n in (names or [])]
    if len(names) <= 1:
        return "".join(names)
    if len(names) == 2:
        return "%s and %s" % tuple(names)
    return ", ".join(names[:-1]) + ", and " + names[-1]


def with_paren(names):
    return " (with %s)" % listed(names) if names else ""


def fdate(d):
    return "%s %d, %d" % (d.strftime("%B"), d.day, d.year)


def preprints(a):
    labels = (("arxiv", "arXiv"), ("ssrn", "SSRN"))
    return [(label, a["preprints"][k]) for k, label in labels if (a.get("preprints") or {}).get(k)]


def note(a):
    """ "Interviewed on MTS, June 30, 2026": the first word links to the piece, the outlet is in italics."""
    first, _, rest = str(a["note"]).partition(" ")
    out = "\\href{%s}{%s}" % (u(a["note_url"]), x(first)) if a.get("note_url") else x(first)
    rest = x(rest)
    outlet = a.get("note_outlet")
    if outlet and x(outlet) in rest:
        shown = "\\href{%s}{%s}" % (u(a["note_outlet_url"]), x(outlet)) if a.get("note_outlet_url") else x(outlet)
        rest = rest.replace(x(outlet), "\\textit{%s}" % shown, 1)
    return (out + " " + rest).rstrip(".")


def under_institution(role):
    """Under the heading "Georgetown University", a role need not repeat the name at its end."""
    suffix = ", " + D["person"]["institution"]
    return role[:-len(suffix)] if str(role).endswith(suffix) else role


def teaching_by_year():
    years = {}
    for c in D["teaching"]["courses"]:
        parts = re.split(r"\s+[–—-]\s+", str(c["course"]), maxsplit=1)
        code, name = (parts[0].strip(), parts[1].strip()) if len(parts) == 2 else ("", parts[0].strip())
        years.setdefault(c["year"], []).append((code, name, c.get("role") == "TA"))
    return sorted(years.items(), reverse=True)


# ---------- fill the template ----------
env = jinja2.Environment(loader=jinja2.FileSystemLoader(HERE), autoescape=False, trim_blocks=True, lstrip_blocks=True,
                         block_start_string="<%", block_end_string="%>", variable_start_string="<<", variable_end_string=">>",
                         comment_start_string="<#", comment_end_string="#>")
env.filters.update(x=x, u=u, with_paren=with_paren, fdate=fdate, preprints=preprints, note=note, under_institution=under_institution)


def fill(cv_date):
    return env.get_template("cv.tex.j2").render(D, person=D["person"], profiles=D["profiles"], teaching_by_year=teaching_by_year(), cv_date=cv_date,
                                                site_url=site["base_url"] + "/", site_label=site["base_url"].split("//")[1])


# The CV is the filled template together with the class file. If neither has changed, stop here.
# The date is left out of the comparison, or the CV would seem to change every day.
TARGET = os.path.join(CONTENT, "files", "cv.pdf")
STATE = os.path.join(HERE, "state.json")
state = json.load(io.open(STATE, encoding="utf-8")) if os.path.isfile(STATE) else {}
fingerprint = fill("").replace("\r\n", "\n").encode("utf-8") + io.open(os.path.join(HERE, "res.cls"), "rb").read().replace(b"\r\n", b"\n")
digest = hashlib.sha1(fingerprint).hexdigest()       # the same on every machine, whatever its line endings
if state.get("hash") == digest and os.path.isfile(TARGET) and "--force" not in sys.argv[1:]:
    print("The CV has not changed since %s. %s was left as it is." % (state["date"], os.path.relpath(TARGET, os.getcwd())))
    sys.exit(0)

changed = state.get("hash") != digest
cv_date = datetime.date.today() if changed else datetime.date.fromisoformat(state["date"])
tex = fill(fdate(cv_date))

if os.path.isdir(BUILD):
    shutil.rmtree(BUILD)
os.makedirs(BUILD)
io.open(os.path.join(BUILD, "cv.tex"), "w", encoding="utf-8", newline="\n").write(tex)
shutil.copy(os.path.join(HERE, "res.cls"), BUILD)

# ---------- compile ----------
if not shutil.which("pdflatex"):
    sys.exit("pdflatex was not found. Install MiKTeX or TeX Live, then run this again.")
for run in (1, 2):      # the second pass settles page numbers and links
    try:
        r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "-no-shell-escape", "cv.tex"],
                           cwd=BUILD, capture_output=True, timeout=240)
    except subprocess.TimeoutExpired:
        sys.exit("pdflatex did not finish within four minutes. Look at %s" % os.path.join(BUILD, "cv.log"))
    if r.returncode != 0:
        log = io.open(os.path.join(BUILD, "cv.log"), encoding="latin-1", errors="replace").read()
        m = re.search(r"^!.*?(?=^\S|\Z)", log, re.M | re.S)
        print("LaTeX stopped with an error:\n" + (m.group(0).strip()[:700] if m else log[-700:]))
        sys.exit(1)
log = io.open(os.path.join(BUILD, "cv.log"), encoding="latin-1", errors="replace").read()
overfull = len(re.findall(r"^Overfull \\hbox", log, re.M))

pdf = os.path.join(BUILD, "cv.pdf")
os.makedirs(os.path.dirname(TARGET), exist_ok=True)
shutil.copy(pdf, TARGET)

# The date changes only when the CV's content does.
if changed:
    state = {"hash": digest, "date": cv_date.isoformat()}
    io.open(STATE, "w", encoding="utf-8", newline="\n").write(json.dumps(state, indent=1) + "\n")

try:
    import pypdf
    pages = len(pypdf.PdfReader(pdf).pages)
except Exception:
    pages = "?"
print("CV built: %s pages, %d KB, dated %s -> %s" % (pages, os.path.getsize(pdf) // 1024, state["date"], os.path.relpath(TARGET, os.getcwd())))
print("Now run the site build (python site/build.py), which puts the PDF and the date on the site.")
if overfull:
    print("NOTE  %d line(s) run slightly into the margin. Search cv.log in %s for \"Overfull\"." % (overfull, os.path.relpath(BUILD, os.getcwd())))
