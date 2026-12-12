"""Fasih 2.2: the text of a book or document for Tools > Fasih > Convert text to audio. Plain text (UTF-8, UTF-16 or
Windows Arabic), Word (.docx), OpenDocument (.odt), EPUB, FictionBook (.fb2), web pages (.html), Markdown and RTF are
read here; old Word files (.doc), PDF and other formats are opened through Microsoft Word when it is installed."""
import html
import html.parser
import os
import posixpath
import re
import zipfile

READABLE = ("txt", "text", "md", "markdown", "csv", "docx", "odt", "epub", "fb2", "html", "htm", "xhtml", "rtf")
THROUGH_WORD = ("doc", "docm", "dot", "dotx", "wps", "wpd", "pdf", "odt", "rtf", "mht", "xml")


def _decode(raw):
    if raw[:3] == b"\xef\xbb\xbf":
        return raw[3:].decode("utf-8", "replace")
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", "replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1256", "replace")


class _HTML(html.parser.HTMLParser):
    BLOCK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "blockquote", "section", "article",
             "title", "dt", "dd", "pre", "table", "ul", "ol", "hr", "figcaption"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head", "noscript"):
            self.skip += 1
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head", "noscript"):
            self.skip = max(0, self.skip - 1)
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def html_text(s):
    p = _HTML()
    p.feed(s)
    p.close()
    return "".join(p.out)


def _xml_paragraphs(xml, para_end):
    xml = re.sub(para_end, "\n", xml)
    xml = re.sub(r"<(?:w:tab|text:tab)\s*/>", "\t", xml)
    xml = re.sub(r"<(?:w:br|text:line-break)\s*/>", "\n", xml)
    xml = re.sub(r"<[^>]+>", "", xml)
    return html.unescape(xml)


def docx_text(path):
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8", "replace")
    xml = re.sub(r"<w:delText[^>]*>.*?</w:delText>", "", xml, flags=re.S)       # deleted text of tracked changes
    return _xml_paragraphs(xml, r"</w:p>")


def odt_text(path):
    with zipfile.ZipFile(path) as z:
        xml = z.read("content.xml").decode("utf-8", "replace")
    return _xml_paragraphs(xml, r"</text:(?:p|h)>")


def epub_text(path):
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        cont = z.read("META-INF/container.xml").decode("utf-8", "replace")
        opf_path = re.search(r'full-path="([^"]+)"', cont).group(1)
        opf = z.read(opf_path).decode("utf-8", "replace")
        base = posixpath.dirname(opf_path)
        items = {m.group(1): html.unescape(m.group(2)) for m in re.finditer(r'<item\b[^>]*?\bid="([^"]+)"[^>]*?\bhref="([^"]+)"', opf)}
        items.update({m.group(2): html.unescape(m.group(1)) for m in re.finditer(r'<item\b[^>]*?\bhref="([^"]+)"[^>]*?\bid="([^"]+)"', opf)})
        order = re.findall(r'<itemref\b[^>]*?\bidref="([^"]+)"', opf)
        parts = []
        for ref in order:
            href = items.get(ref)
            if not href:
                continue
            p = posixpath.normpath(posixpath.join(base, href.split("#")[0]))
            if p in names:
                parts.append(html_text(_decode(z.read(p))))
        return "\n\n".join(parts)


def fb2_text(path):
    raw = open(path, "rb").read()
    m = re.search(rb'encoding="([^"]+)"', raw[:200])
    try:
        s = raw.decode(m.group(1).decode() if m else "utf-8")
    except Exception:
        s = _decode(raw)
    s = re.sub(r"<binary\b.*?</binary>", "", s, flags=re.S)
    return _xml_paragraphs(s, r"</(?:p|title|subtitle|v)>")


def rtf_text(raw):
    """RTF to plain text: paragraphs, \\uN and \\'hh characters (in the document's code page), destinations skipped."""
    s = raw.decode("latin-1")
    m = re.search(r"\\ansicpg(\d+)", s)
    cp = "cp%s" % m.group(1) if m else "cp1252"
    out = []
    stack = []
    skip = False
    uc = 1
    i, n = 0, len(s)
    pending_bytes = bytearray()

    def flush_bytes():
        if pending_bytes:
            try:
                out.append(pending_bytes.decode(cp, "replace"))
            except LookupError:
                out.append(pending_bytes.decode("cp1252", "replace"))
            pending_bytes.clear()
    skip_chars = 0
    while i < n:
        c = s[i]
        if c == "{":
            stack.append((skip, uc))
            i += 1
            if s.startswith("\\*", i):
                skip = True
            continue
        if c == "}":
            flush_bytes()
            skip, uc = stack.pop() if stack else (False, 1)
            i += 1
            continue
        if c == "\\":
            m = re.match(r"\\([a-z]+)(-?\d+)? ?|\\'([0-9a-fA-F]{2})|\\(.)", s[i:i + 40], re.S)
            if not m:
                i += 1
                continue
            i += m.end()
            word, arg, hexd, sym = m.groups()
            if hexd:
                if skip_chars:
                    skip_chars -= 1
                elif not skip:
                    pending_bytes.append(int(hexd, 16))
                continue
            flush_bytes()
            if sym is not None:
                if not skip and sym in "\\{}":
                    out.append(sym)
                elif not skip and sym == "~":
                    out.append("\u00a0")
                elif not skip and sym in "\n\r":
                    out.append("\n")
                continue
            if word in ("fonttbl", "colortbl", "stylesheet", "info", "pict", "header", "footer", "headerl", "headerr",
                        "footerl", "footerr", "object", "listtable", "listoverridetable", "rsidtbl", "themedata",
                        "colorschememapping", "latentstyles", "datastore", "xmlnstbl", "generator", "fldinst"):
                skip = True
            elif word == "uc":
                uc = int(arg or 1)
            elif word == "u" and not skip:
                v = int(arg or 0)
                out.append(chr(v + 65536 if v < 0 else v))
                skip_chars = uc
            elif word in ("par", "line", "sect", "page") and not skip:
                out.append("\n")
            elif word == "tab" and not skip:
                out.append("\t")
            continue
        flush_bytes()
        if c in "\r\n":
            i += 1
            continue
        if skip_chars:
            skip_chars -= 1
        elif not skip:
            out.append(c)
        i += 1
    flush_bytes()
    return "".join(out)


def word_text(path):
    """Any format Word opens (old .doc, PDF, WordPerfect...), through Word itself, read only."""
    import comtypes.client
    word = comtypes.client.CreateObject("Word.Application")
    try:
        word.Visible = False
        word.DisplayAlerts = 0
        doc = word.Documents.Open(os.path.abspath(path), False, True, False)     # ConfirmConversions, ReadOnly, AddToRecentFiles
        try:
            return doc.Content.Text.replace("\r", "\n").replace("\x07", "\n").replace("\x0b", "\n").replace("\x0c", "\n")
        finally:
            doc.Close(0)
    finally:
        word.Quit(0)


def read(path):
    """The text of a file, or OSError/ValueError with a reason a person can read."""
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    try:
        if ext == "docx":
            t = docx_text(path)
        elif ext == "odt":
            t = odt_text(path)
        elif ext == "epub":
            t = epub_text(path)
        elif ext == "fb2":
            t = fb2_text(path)
        elif ext in ("html", "htm", "xhtml"):
            t = html_text(_decode(open(path, "rb").read()))
        elif ext == "rtf":
            t = rtf_text(open(path, "rb").read())
        elif ext in ("md", "markdown"):
            t = _decode(open(path, "rb").read())
            t = re.sub(r"^\s{0,3}#{1,6}\s*", "", t, flags=re.M)
            t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)
            t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
            t = re.sub(r"[*_`]{1,3}", "", t)
        elif ext in THROUGH_WORD:
            t = word_text(path)
        else:
            t = _decode(open(path, "rb").read())
    except (zipfile.BadZipFile, KeyError, AttributeError) as e:
        raise ValueError("the file is damaged or not what its name says (%s)" % e)
    except OSError:
        raise
    except Exception as e:
        if ext in THROUGH_WORD:
            raise ValueError("this kind of file is opened through Microsoft Word, which is not installed or could not open it")
        raise ValueError(str(e))
    t = t.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def pieces(text, longest=600):
    """Paragraphs, each cut at sentence ends into pieces of at most about `longest` characters: (piece, ends_paragraph)."""
    out = []
    for para in re.split(r"\n\s*\n|\n", text):
        para = para.strip()
        if not para:
            continue
        sents = re.split(r"(?<=[.!?؟。])\s+", para)
        cur = ""
        for s in sents:
            while len(s) > longest:          # a sentence with no end in sight: cut at a comma, else a space
                cut = max(s.rfind("،", 0, longest), s.rfind(",", 0, longest), s.rfind("؛", 0, longest))
                if cut < longest // 3:
                    cut = s.rfind(" ", 0, longest)
                if cut <= 0:
                    cut = longest
                if cur:
                    out.append((cur, False))
                    cur = ""
                out.append((s[:cut + 1].strip(), False))
                s = s[cut + 1:].strip()
            if cur and len(cur) + 1 + len(s) > longest:
                out.append((cur, False))
                cur = s
            else:
                cur = (cur + " " + s).strip()
        if cur:
            out.append((cur, True))
        elif out:
            out[-1] = (out[-1][0], True)
    return out
