"""What a Fasih voice pack may contain: the one list the packer (tools/make_packs.py), the trainer (job.py) and the
add-on's installer (globalPlugins/fasihVoices.py) all read, so a file one of them adds is never dropped by another."""
import posixpath

# premium voices: the voice folder itself is data/ (avoid.txt: the author's excluded stretches, read by the engine)
PREMIUM_FILES = ("voice.info", "voice.params", "units.bin", "audio.opa", "mel.bin", "marks.bin", "models.bin", "phonesim.txt",
                 "layout.txt", "phones.txt", "context.txt", "weights.txt", "eq.txt", "avoid.txt")
# files beside data/ in any pack
TOP_FILES = ("NOTICE.md", "README.md", "LICENSE", "LICENSE.txt", "fasih-voice.json")
# compact (RHVoice) voices keep their own layout under these folders
TREES = ("data/", "variants/")
MAX_MEMBERS = 5000


def unsafe_member(name):
    """None when a pack member may be extracted, else the reason it may not."""
    if not name or "\\" in name or name.startswith("/") or (len(name) > 1 and name[1] == ":"):
        return "not a relative path"
    norm = posixpath.normpath(name)
    if norm.startswith("../") or norm == ".." or "/../" in "/" + name + "/":
        return "leaves the voice folder"
    if name.endswith("/"):
        return None                      # a folder entry
    if name in TOP_FILES or name.startswith(TREES):
        return None
    return "not a voice file"


def check_members(names):
    """Raise ValueError naming the first member that may not be extracted."""
    if len(names) > MAX_MEMBERS:
        raise ValueError("too many files (%d)" % len(names))
    for n in names:
        why = unsafe_member(n)
        if why:
            raise ValueError("%s: %s" % (n, why))
