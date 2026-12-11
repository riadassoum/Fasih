"""make_lang_packs.py OUTDIR [de nb tr]

2.2: builds Fasih's German, Norwegian and Turkish languages (lang_more/build_lang.sh) and packs each as a download for
Tools > Fasih > Download voices: Fasih-language-<Name>.zip with data/ (the language as the engine reads it) and
NOTICE.md (where its pronunciations come from and their licences). The catalogue entry is kept in
tools/voice_versions.json, so tools/make_packs.py lists the languages in voices.json with the voices; if OUTDIR already
has a voices.json, the entries are written into it too. Upload the zips to the "voices" release.

A language keeps its version until its files change, like a voice."""
import hashlib, json, os, shutil, subprocess, sys, zipfile, base64

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = sys.argv[1]
CODES = sys.argv[2:] or ["de", "nb", "tr"]
BASE = "https://github.com/riadassoum/Fasih/releases/download/voices/"
REG_PATH = os.path.join(REPO, "tools", "voice_versions.json")
LANGS = {
    "de": ("German", "Deutsch", "الألمانية",
           "Reading rules for German voices: a pronunciation lexicon of about 660,000 words, compound splitting, "
           "letter-to-sound rules for other words, and numbers, dates and times in words.",
           "German pronunciations from ipa-dict (MIT) and WikiPron (CC BY-SA 4.0, from Wiktionary)."),
    "nb": ("Norwegian", "Norsk", "النرويجية",
           "Reading rules for Norwegian (Bokmål) voices: the National Library's pronunciation lexicon with its tonal "
           "accents, compound splitting, letter-to-sound rules, and numbers, dates and times in words.",
           "Norwegian pronunciations from NB Uttale, the National Library of Norway's pronunciation lexicon (CC0)."),
    "tr": ("Turkish", "Türkçe", "التركية",
           "Reading rules for Turkish voices: Turkish spelling read by rule (soft g and long vowels included), "
           "word stress with its exceptions, and numbers, dates and suffixes after numbers in words.",
           "Turkish rules written for Fasih from the standard descriptions of Turkish phonology."),
}

os.makedirs(OUT, exist_ok=True)
REG = json.load(open(REG_PATH, encoding="utf-8"))
entries = []
for code in CODES:
    name, native, ar, desc, source = LANGS[code]
    src = os.path.join(REPO, "build", "lang_pack_" + code)
    shutil.rmtree(src, ignore_errors=True)
    subprocess.run(["bash", os.path.join(REPO, "lang_more", "build_lang.sh"), code, src], check=True)
    zpath = os.path.join(OUT, "Fasih-language-%s.zip" % name)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(src)):
            if os.path.isfile(os.path.join(src, f)):
                z.write(os.path.join(src, f), "data/" + f)
        z.writestr("NOTICE.md", "# Fasih %s language\n\n%s\n\nMade by Riad Assoum (رياض أَسُّوم) for Fasih, with PlanetBlindTech.\n" % (name, source))
    data = open(zpath, "rb").read()
    h = hashlib.sha256()
    for f in sorted(os.listdir(src)):
        h.update(f.encode()); h.update(open(os.path.join(src, f), "rb").read())
    key = "%s language" % name
    rec = REG.get(key)
    if rec is None or rec["sha256"] != h.hexdigest():
        old = rec["version"] if rec else None
        ver = "1.0" if old is None else "%s.%d" % (old.split(".")[0], int(old.split(".")[1]) + 1)
        rec = REG[key] = {"version": ver, "sha256": h.hexdigest()}
    rec["entry"] = {"id": name.lower(), "kind": "language", "name": name, "name_native": native, "name_ar": ar, "language": name,
                    "quality": "compact", "gender": "", "description": desc + " " + source, "author": "Riad Assoum",
                    "version": rec["version"], "dataUrl": BASE + os.path.basename(zpath),
                    "dataMd5": base64.b64encode(hashlib.md5(data).digest()).decode(),
                    "dataSha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
    entries.append(rec["entry"])
    print("%-10s %6.1f MB  version %s" % (name, len(data) / 1e6, rec["version"]))
json.dump(REG, open(REG_PATH, "w", encoding="utf-8"), indent=1, sort_keys=True)
vj = os.path.join(OUT, "voices.json")
if os.path.exists(vj):
    cat = json.load(open(vj, encoding="utf-8"))
    names = {e["name"] for e in entries}
    cat["voices"] = [v for v in cat["voices"] if not (v.get("kind") == "language" and v["name"] in names)] + entries
    json.dump(cat, open(vj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("voices.json updated")
