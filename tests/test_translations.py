"""Tests of the translations: every text of the interface is translated in every language, with its variables and its
keyboard shortcut; the voices have a description in every language; the documentation has the same pages, sections and
links in English, Arabic and French (python3 tests/test_translations.py)."""
import ast, gettext, glob, json, os, re, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = 0


def check(name, bad):
    global fails
    fails += bool(bad)
    print(("ok   " if not bad else "FAIL ") + name + ("" if not bad else ": %r" % (list(bad)[:3],)))


texts = {}
for f in glob.glob(os.path.join(REPO, "addon_src", "**", "*.py"), recursive=True):
    for n in ast.walk(ast.parse(open(f, encoding="utf-8").read())):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "_" and n.args \
                and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str) and n.args[0].value:
            texts.setdefault(n.args[0].value, os.path.basename(f))
check("the interface's texts were found", len(texts) < 600)
holes = lambda s: set(re.findall(r"\{[^}]*\}|%[sd]", s))
for d in sorted(glob.glob(os.path.join(REPO, "addon_src", "locale", "*"))):
    lang = os.path.basename(d)
    with open(os.path.join(d, "LC_MESSAGES", "nvda.mo"), "rb") as f:
        t = gettext.GNUTranslations(f)._catalog
    check(lang + ": every text is translated (nvda.mo)", [s for s in texts if not t.get(s)])
    check(lang + ": the variables are all there", [s for s in texts if t.get(s) and holes(s) != holes(t[s])])
    check(lang + ": keyboard shortcuts are kept", [s for s in texts if t.get(s) and "&" in s and "&" not in t[s]])
    m = open(os.path.join(d, "manifest.ini"), encoding="utf-8").read()
    check(lang + ": the manifest has its summary and description", not re.search(r'^summary = ".+"\ndescription = """.+"""', m, re.S))
    help_page = os.path.join(REPO, "addon_src", "doc", lang, "readme.md")
    check(lang + ": a help page, built into the add-on", not os.path.isfile(help_page)
          or "doc/%s/readme.md" % lang not in open(os.path.join(REPO, "addon_src", "build_release.sh"), encoding="utf-8").read())

voices = json.load(open(os.path.join(REPO, "tools", "voices_catalogue.json"), encoding="utf-8"))["voices"]
check("every voice has a French description", [v["name"] for v in voices if not v.get("description_fr")])
check("every voice has an Arabic description", [v["name"] for v in voices if not v.get("description_ar") and v.get("kind") != "language"])

docs = os.path.join(REPO, "docs")
pages = {l: sorted(os.listdir(os.path.join(docs, l))) for l in ("en", "ar", "fr")}
check("the documentation has the same pages in the three languages", not pages["en"] == pages["ar"] == pages["fr"])
for p in pages["en"]:
    shape = {}
    for l in pages:
        s = open(os.path.join(docs, l, p), encoding="utf-8").read()
        shape[l] = [len(re.findall(x, s)) for x in (r"(?m)^#", r"(?m)^- ", r"(?m)^\|", r"`[^`\n]+`", r"\]\(")]
        links = [u.split("#")[0] for u in re.findall(r"\]\(([^)]+)\)", s) if "://" not in u]
        check("%s/%s: its links lead somewhere" % (l, p), [u for u in links if u and not os.path.exists(os.path.join(docs, l, u))])
    check("%s: the same sections, lists, tables and code in the three languages" % p, not shape["en"] == shape["ar"] == shape["fr"] and [shape])
sys.exit(1 if fails else 0)
