#!/usr/bin/env python3
"""
Font patch for Garry's Mod's vguimatsurface_client.so.

Locates every patch site by structure, so it keeps working when a game update
moves the code around:

  * the single call to FcFontMatch inside the font-match helper
  * the unique bold/regular weight-collapse instruction pair
  * the single caller of GetFontFileName, and its `weight` frame slot
  * the unique reference to the "Helvetica" capability whitelist
  * the per-language fallback table, found through its "russian"/"japanese"/
    "thai" strings and their R_X86_64_RELATIVE relocations
  * the font-data loader cache, found through the installer that stores its
    loader at font-manager+0x48; its calls are routed through a thunk that
    keys the cache by weight and flags

and relocates the injected payload against the new build's PLT and
GetFontFileName address.  If any anchor is missing or ambiguous it refuses to
write anything.

Assumption: an update may move code and data, but the functions being patched
keep the same machine code. This held between 92cdca73 and 93297017.

Usage:
    python3 patch_gmod_fonts.py STOCK.so -o PATCHED.so [--map]
"""
import argparse
import base64
import bisect
import struct
import sys

BLOB = base64.b64decode(
    "hcAPhIwAAABEi1UQRYXSfnxFMclBgfqWAAAAfG9BuSgAAABBgfr6AAAAfGBBuTIAAABBgfpeAQAA"
    "fFFBuVAAAABBgfrCAQAAfEJBuWQAAABBgfomAgAAfDNBubQAAABBgfqKAgAAfCRBucgAAABBgfru"
    "AgAAfBVBuc0AAABBgfpSAwAAfAZBudIAAADDQblQAAAAw0G5yAAAAMOLRbhQ6My9+v9Ig8QIw4nQ"
    "UOi/vfr/SIPECMOLTbhEi0UQ6Y4CAABmZi4PH4QAAAAAAA8fAEFXQVZBVUFUSYn0VVNIg+w46MqB"
    "6v9IicNIhcAPhPABAABIjS3kAwAAvgUBAABIie/oWoHq/0iJx0iFwA+E5gEAAEiNNdcDAADoIoPq"
    "/0iJxUiFwA+EuAEAAEyNLdMDAAAx0kyJ58dEJCAAAAAAx0QkJAAAAABIjUwkIEyJ7v/QhcAPhYoB"
    "AAAx0kiNTCQkTInuSInf/9WJwotEJCCF0g+EowEAAMdEJCQAAAAAhcAPhF0BAABMjT1+AwAATInn"
    "SI1MJCgx0kyJ/sdEJChQAAAA/9WLRCQoRIt0JCCJRCQM6Bt86v9JicRIhcAPhCEBAABBugMAAABF"
    "McBIicdMjR09AwAATInSTIlUJBBIjTU5AwAATInZTIlcJBjoQH/q/0yLVCQQRTHATInuSbkAAAAA"
    "/////0yLXCQYTInnTInQTCHISIPIAUmJwkSJ8E2J3k0hzkyJ0kyJVCQQSQnGTInxTIl0JBjo9X7q"
    "/0iLRCQYRTHATIn+i1QkDEyLVCQQTInnTI18JCxJuQAAAAD/////TCHISAnQTInSSInB6L5+6v8x"
    "0kyJ5jH/6OJ96v9MiefoWnnq/zH/TIn6TInmx0QkLAAAAADoFYDq/0yJ50mJxugKf+r/TYX2dDcx"
    "0sdEJCwAAAAATIn5TInuTIn3/9WFwHUWi0QkLItUJCA50HRog/hudQWD+mR0XkyJ9+jOfur/SIPE"
    "OEiJ2FtdQVxBXUFeQV/DDx9AAEiJ774BAQAA6Ft/6v9IicdIhcAPhQH+///rzw8fRAAAi1QkJDnC"
    "dMKD+GQPhVz+//+D+m4PhVP+///rrg8fQABIid9MifPobX7q/+udZmYuDx+EAAAAAABBVkmJ0kmJ"
    "8UFVQVRVU0iB7BABAAAPthdMjVwkEEyJ2ITSdCJIjbQk2AAAAOsHZpBIOfBzEUiDxwGIEEiDwAEP"
    "theE0nXqxgAjSI1oAUG9AQAAAEiNfCQGSI1cJAVBvs3MzMxmZi4PH4QAAAAAAGaQicqJzkkPr9ZI"
    "weojRI0kkkUB5EQp5kGJzInRg8YwQog0K0yJ7k2NbQFBg/wJd9GNVgFIY85IAdBIAflIiepmkEQP"
    "tmH/SIPCAUiD6QFEiGL/SDnCdeqD7gG6AQAAAEhj9kyNbDUAxkQ1ASO9zczMzE2NZQJmZi4PH4QA"
    "AAAAAJBEicBEicFID6/FSMHoI400gAH2KfGDwTCIDBNEicFBicBIidBIg8IBg/kJd9NIY9CD6AFI"
    "icZNjUQFA0gB10yJ4GZmLg8fhAAAAAAAZmYuDx+EAAAAAABmDx+EAAAAAAAPtk//SInCSIPAAUiD"
    "7wGICkw5wHXqSGPGTInSTInOTInfQcZEBAEA6IPy6/9IgcQQAQAAW11BXEFdQV7DbGliZm9udGNv"
    "bmZpZy5zby4xAEZjUGF0dGVybkdldEludGVnZXIAc2xhbnQAd2VpZ2h0AHNhbnMtc2VyaWYAZmFt"
    "aWx5AGYuDx+EAAAAAAAPHwBEZWphVnUgU2FucwAAAAAAZ21vZC1mb250Zml4LXYzAA=="
)
BLOB_SYM = {'gmod_call_getfile': 155, 'gmod_fontdata': 182, 'gmod_fontdata_key': 848, 'gmod_getfile_test': 169, 'gmod_weight': 0, 'gmod_fontmatch': 208, 'gmod_fallback_name': 1328, 'gmod_marker': 1344}
CALLS = [(159, 'gmod_getfontfile'), (172, 'gmod_getfontfile'), (225, 'FcFontMatch'), (257, 'dlopen'), (281, 'dlsym'), (432, 'FcPatternCreate'), (491, 'FcPatternAdd'), (566, 'FcPatternAdd'), (621, 'FcPatternAdd'), (633, 'FcConfigSubstitute'), (641, 'FcDefaultSubstitute'), (662, 'FcFontMatch'), (673, 'FcPatternDestroy'), (733, 'FcPatternDestroy'), (768, 'dlopen'), (830, 'FcPatternDestroy'), (1224, 'gmod_real_fontdata')]
DISP_OFF = 157

# ---------------------------------------------------------------------------
# ELF helpers
# ---------------------------------------------------------------------------
def u16(d, o):
    return struct.unpack_from("<H", d, o)[0]


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def u64(d, o):
    return struct.unpack_from("<Q", d, o)[0]


def i32(d, o):
    return struct.unpack_from("<i", d, o)[0]


def i64(d, o):
    return struct.unpack_from("<q", d, o)[0]


def align(x, a):
    return (x + a - 1) & ~(a - 1)


def die(msg):
    sys.stderr.write("error: %s\n" % msg)
    sys.exit(1)


class Image:
    def __init__(self, path):
        self.path = path
        self.d = bytearray(open(path, "rb").read())
        self._parse()

    # -- layout ------------------------------------------------------------
    def _parse(self):
        d = self.d
        self.e_phoff = u64(d, 0x20)
        self.e_shoff = u64(d, 0x28)
        self.e_phentsize = u16(d, 0x36)
        self.e_phnum = u16(d, 0x38)
        self.e_shentsize = u16(d, 0x3A)
        self.e_shnum = u16(d, 0x3C)
        self.e_shstrndx = u16(d, 0x3E)

        self.phdrs = []
        for i in range(self.e_phnum):
            o = self.e_phoff + i * self.e_phentsize
            self.phdrs.append({
                "type": u32(d, o), "flags": u32(d, o + 4),
                "off": u64(d, o + 8), "vaddr": u64(d, o + 16),
                "filesz": u64(d, o + 32), "memsz": u64(d, o + 40),
                "hdr": o,
            })

        raw = []
        for i in range(self.e_shnum):
            o = self.e_shoff + i * self.e_shentsize
            raw.append({"name_off": u32(d, o), "type": u32(d, o + 4),
                        "addr": u64(d, o + 16), "off": u64(d, o + 24),
                        "size": u64(d, o + 32), "link": u32(d, o + 40),
                        "entsize": u64(d, o + 56), "hdr": o})
        strtab = raw[self.e_shstrndx]
        self.sections = []
        for s in raw:
            s["name"] = self.cstr(s["name_off"] + strtab["off"])
            self.sections.append(s)

    def cstr(self, off):
        end = self.d.find(b"\x00", off)
        return self.d[off:end].decode("latin1")

    def section(self, name):
        for s in self.sections:
            if s["name"] == name:
                return s
        return None

    def v2o(self, v):
        for p in self.phdrs:
            if p["type"] == 1 and p["vaddr"] <= v < p["vaddr"] + p["filesz"]:
                return p["off"] + (v - p["vaddr"])
        return None

    def o2v(self, o):
        for p in self.phdrs:
            if p["type"] == 1 and p["off"] <= o < p["off"] + p["filesz"]:
                return p["vaddr"] + (o - p["off"])
        return None

    def read_v(self, v, n):
        o = self.v2o(v)
        return self.d[o:o + n] if o is not None else b""

    def qword(self, v):
        b = self.read_v(v, 8)
        return u64(b, 0) if len(b) == 8 else None

    # -- symbol tables -----------------------------------------------------
    def dynsym_name(self, idx):
        dyn = self.section(".dynsym")
        if not dyn:
            return None
        strtab = self.sections[dyn["link"]]
        o = dyn["off"] + idx * 24
        return self.cstr(u32(self.d, o) + strtab["off"])

    def relocs(self, name):
        sec = self.section(name)
        if not sec:
            return []
        out = []
        for i in range(sec["size"] // 24):
            o = sec["off"] + i * 24
            out.append({"off": o, "addr": u64(self.d, o),
                        "type": u64(self.d, o + 8) & 0xFFFFFFFF,
                        "sym": u64(self.d, o + 8) >> 32,
                        "addend": i64(self.d, o + 16)})
        return out

    def plt_for(self, name):
        got2name = {}
        for r in self.relocs(".rela.plt"):
            got2name[r["addr"]] = self.dynsym_name(r["sym"])
        plt = self.section(".plt")
        if not plt:
            return None
        out = {}
        p, o = plt["addr"], plt["off"]
        end = p + plt["size"]
        while p + 16 <= end:
            k = 1 if self.d[o] == 0xF2 else 0
            if self.d[o + k] == 0xFF and self.d[o + k + 1] == 0x25:
                target = p + k + 6 + i32(self.d, o + k + 2)
                if target in got2name:
                    out.setdefault(got2name[target], p)
            p += 16
            o += 16
        return out.get(name)

    # -- text helpers ------------------------------------------------------
    def text(self):
        s = self.section(".text")
        return s["addr"], s["addr"] + s["size"], s["off"]

    def iter_calls(self):
        base, end, off = self.text()
        b = self.d[off:off + (end - base)]
        for i in range(len(b) - 5):
            if b[i] == 0xE8:
                yield base + i, base + i + 5 + i32(b, i + 1)

    def call_targets(self):
        lo, hi, _ = self.text()
        return sorted({t for _, t in self.iter_calls() if lo <= t < hi})

    def find_string(self, s):
        needle = s + b"\x00"
        for sec in self.sections:
            if not sec["addr"] or sec["type"] not in (1, 3):
                continue
            i = self.d.find(needle, sec["off"], sec["off"] + sec["size"])
            if i >= 0:
                return sec["addr"] + (i - sec["off"])
        return None

    def refs_to(self, vaddr, ops=(0x8D, 0x8B)):
        base, end, off = self.text()
        b = self.d[off:off + (end - base)]
        out = []
        for i in range(len(b) - 7):
            if b[i] == 0x48 and b[i + 1] in ops and (b[i + 2] & 0xC7) == 0x05:
                target = base + i + 7 + i32(b, i + 3)
                if target == vaddr:
                    out.append(base + i)
        return out

    def refs_to_range(self, start, size, lo, hi):
        base, end, off = self.text()
        b = self.d[off + (start - base):off + (start - base) + size]
        out = []
        for i in range(len(b) - 7):
            if b[i] == 0x48 and b[i + 1] in (0x8D, 0x8B) and (b[i + 2] & 0xC7) == 0x05:
                target = start + i + 7 + i32(b, i + 3)
                if lo <= target <= hi:
                    out.append(start + i)
        return out

    def eh_starts(self):
        h = self.section(".eh_frame_hdr")
        if not h:
            return []
        b = self.d[h["off"]:h["off"] + h["size"]]
        if len(b) < 12 or b[3] != 0x3B:
            return []
        n = u32(b, 8)
        starts = []
        for i in range(n):
            o = 12 + i * 8
            if o + 8 > len(b):
                break
            starts.append(h["addr"] + i32(b, o))
        return sorted(starts)

    def func_start(self, v):
        starts = self.eh_starts()
        i = bisect.bisect_right(starts, v) - 1
        if i >= 0 and v - starts[i] < 0x2000:
            return starts[i]
        tg = [t for t in self.call_targets() if t <= v]
        return max(tg) if tg else None

    def nearest_target(self, v):
        tg = [t for t in self.call_targets() if t <= v]
        return max(tg) if tg else None


# ---------------------------------------------------------------------------
# Locators
# ---------------------------------------------------------------------------
def locate_fontmatch_call(img):
    stub = img.plt_for("FcFontMatch")
    if not stub:
        die("FcFontMatch PLT stub not found")
    hits = [a for a, t in img.iter_calls() if t == stub]
    if len(hits) != 1:
        die("expected exactly one FcFontMatch call, found %d" % len(hits))
    return hits[0]


def locate_weight_site(img):
    base, end, off = img.text()
    b = img.d[off:off + (end - base)]
    pats = [bytes.fromhex("83e088448d88c8000000"),      # and eax,imm8; lea
            bytes.fromhex("2588ffffff448d88c8000000")]  # and eax,imm32; lea
    hits = []
    for p in pats:
        i = b.find(p)
        while i >= 0:
            hits.append((base + i, len(p)))
            i = b.find(p, i + 1)
    if len(hits) != 1:
        die("expected exactly one weight-collapse sequence, found %d" % len(hits))
    return hits[0]


def locate_getfontfile(img, weight_site, fontmatch_fn):
    """GetFontFileName is the function containing the weight sequence."""
    targets = img.call_targets()
    cands = [t for t in targets if t <= weight_site]
    for fn in reversed(cands[-8:] if len(cands) >= 8 else cands):
        if fn == fontmatch_fn:
            continue
        base, end, off = img.text()
        if fn < base or fn + 0x800 > end:
            continue
        body = img.d[off + (fn - base):off + (fn - base) + 0x800]
        calls_helper = any(base + (fn - base) + i + 5 + i32(body, i + 1) == fontmatch_fn
                           for i in range(len(body) - 5) if body[i] == 0xE8)
        if not calls_helper:
            continue
        # GetFontFileName also knows the Tahoma remap and the slant string
        tahoma = img.find_string(b"Tahoma")
        slant = img.find_string(b"slant")
        weight = img.find_string(b"weight")
        if not (tahoma and slant and weight):
            continue
        refs = []
        for sname in (tahoma, slant, weight):
            refs += img.refs_to_range(fn, 0x800, sname, sname)
        if len(refs) >= 3:
            return fn
    die("GetFontFileName not found (no candidate calls the font-match helper)")


def locate_caller(img, getfontfile):
    hits = [a for a, t in img.iter_calls() if t == getfontfile]
    if not hits:
        die("no caller of GetFontFileName")
    good = []
    for call in hits:
        fn = img.nearest_target(call)
        if fn is None:
            continue
        o = img.v2o(fn)
        win = img.d[o:o + 0x60]
        disp = weight_slot(win)
        if disp is not None:
            good.append((call, fn, disp))
    if len(good) != 1:
        die("expected one GetFontFileName caller with a weight slot, found %d"
            % len(good))
    return good[0]


def weight_slot(win):
    """Find `mov %ecx, disp8(%rbp)` in a function prologue; return disp (int8)."""
    hits = []
    for i in range(len(win) - 3):
        if win[i] == 0x89 and win[i + 1] == 0x4D:
            if i > 0 and 0x40 <= win[i - 1] <= 0x4F:
                continue  # part of a REX-prefixed store
            disp = struct.unpack_from("<b", win, i + 2)[0]
            if -0x80 <= disp <= -0x08:
                hits.append(disp)
    return hits[0] if len(hits) == 1 else None


def locate_capable(img):
    hel = img.find_string(b"Helvetica")
    if not hel:
        die('"Helvetica" string not found')
    addrs = {r["addr"] for r in img.relocs(".rela.dyn")
             if r["type"] == 8 and r["addend"] == hel}  # R_X86_64_RELATIVE
    if not addrs:
        die("no RELATIVE relocations point at Helvetica")
    base, end, off = img.text()
    b = img.d[off:off + (end - base)]
    refs = []
    for i in range(len(b) - 7):
        if b[i] == 0x48 and b[i + 1] == 0x8B and b[i + 2] == 0x3D:
            if base + i + 7 + i32(b, i + 3) in addrs:
                refs.append(base + i)
    if len(refs) != 1:
        die("expected one reference to the Helvetica whitelist, found %d"
            % len(refs))
    fn = img.func_start(refs[0])
    if fn is None or refs[0] - fn > 0x20:
        fn = img.nearest_target(refs[0])
    if fn is None or refs[0] - fn > 0x20:
        die("whitelist function start not found or implausible")
    return fn, refs[0], addrs


def locate_fontdata_helper(img):
    """Find the installer that stores the font-data loader at manager+0x48.

    The module's loader caches font *files* by family name.  The first face
    loaded for a family is then reused for every later weight/style, so the
    cache lookup has to be bypassed.
    """
    base, end, off = img.text()
    b = img.d[off:off + (end - base)]
    hits = []
    for i in range(len(b) - 11):
        if b[i:i + 3] != b"\x48\x8d\x0d":
            continue
        if b[i + 7:i + 11] != b"\x48\x89\x48\x48":
            continue
        hits.append((base + i, base + i + 7 + i32(b, i + 3)))
    if len(hits) != 1:
        die("expected one font-data helper installer, found %d" % len(hits))
    site, helper = hits[0]
    if not (base <= helper < end):
        die("font-data helper 0x%x is outside .text" % helper)
    o = img.v2o(helper)
    if o is None or img.d[o:o + 3] != b"\x55\x48\x89":
        die("font-data helper 0x%x does not look like a function" % helper)
    return site, helper


def locate_fallback(img):
    hel = img.find_string(b"Helvetica")
    relocs = img.relocs(".rela.dyn")
    by_addr = {r["addr"]: r for r in relocs if r["type"] == 8}
    langs = {}
    for name in (b"russian", b"japanese", b"thai"):
        s = img.find_string(name)
        if not s:
            die("language string %r not found" % name)
        hits = [r for r in relocs if r["type"] == 8 and r["addend"] == s]
        if len(hits) != 1:
            die("expected one relocation for %r, found %d" % (name, len(hits)))
        langs[name] = hits[0]["addr"]
    slots = []
    for name, L in langs.items():
        if L + 8 not in by_addr:
            die("no font relocation after the %r entry" % name)
        slots.append(L + 8)
    # sentinel language entry followed by the default font entry
    L = langs[b"thai"]
    if img.qword(L + 0x10) != 0 or (L + 0x10) in by_addr:
        die("sentinel entry after 'thai' is not NULL")
    if L + 0x18 not in by_addr:
        die("no default fallback relocation")
    if by_addr[L + 0x18]["addend"] != hel:
        die("default fallback is not Helvetica")
    slots.append(L + 0x18)
    return slots


# ---------------------------------------------------------------------------
# Payload + patching
# ---------------------------------------------------------------------------
def resolve_symbols(img, fontmatch_call, getfontfile, fontdata_helper):
    names = {}
    for call_off, sym in CALLS:
        if sym in names:
            continue
        if sym == "gmod_getfontfile":
            names[sym] = getfontfile
        elif sym == "gmod_real_fontdata":
            names[sym] = fontdata_helper
        else:
            stub = img.plt_for(sym)
            if not stub:
                die("import %s not found" % sym)
            names[sym] = stub
    return names


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("module")
    ap.add_argument("-o", "--output")
    ap.add_argument("--map", action="store_true", help="print anchors and exit")
    args = ap.parse_args()

    img = Image(args.module)

    fm_call = locate_fontmatch_call(img)
    fontmatch_fn = img.nearest_target(fm_call)
    weight_site, pat_len = locate_weight_site(img)
    getfile = locate_getfontfile(img, weight_site, fontmatch_fn)
    call, caller, disp = locate_caller(img, getfile)
    capable, hel_ref, hel_addrs = locate_capable(img)
    fd_site, fd_helper = locate_fontdata_helper(img)
    slots = locate_fallback(img)

    if args.map:
        print("FcFontMatch call      0x%x" % fm_call)
        print("FontMatch helper      0x%x" % fontmatch_fn)
        print("weight sequence       0x%x (%d bytes)" % (weight_site, pat_len))
        print("GetFontFileName       0x%x" % getfile)
        print("  called from         0x%x in 0x%x" % (call, caller))
        print("  weight slot         %d(%%rbp)" % disp)
        print("capability fn         0x%x (ref 0x%x)" % (capable, hel_ref))
        print("font-data helper      0x%x (installed at 0x%x)" % (fd_helper, fd_site))
        print("fallback slots        %s" % ", ".join("0x%x" % s for s in slots))
        return

    # executable segment and free space after it
    ex = None
    for p in img.phdrs:
        if p["type"] == 1 and (p["flags"] & 1):
            ex = p
            break
    if not ex:
        die("no executable PT_LOAD")
    seg_end = ex["off"] + ex["filesz"]
    nxt = min([p["off"] for p in img.phdrs if p["type"] == 1 and p["off"] >= seg_end],
              default=len(img.d))
    blob_off = align(seg_end, 16)
    blob_vaddr = ex["vaddr"] + (blob_off - ex["off"])
    if blob_off + len(BLOB) > nxt:
        die("not enough room after the executable segment (%d bytes, need %d)"
            % (nxt - blob_off, len(BLOB)))
    for s in img.sections:
        if s["off"] < blob_off + len(BLOB) and blob_off < s["off"] + s["size"]:
            if s["type"] != 8:  # SHT_NOBITS cannot overlap file bytes
                die("payload would overlap section %s" % s["name"])

    symbols = resolve_symbols(img, fm_call, getfile, fd_helper)
    fallback_str = blob_vaddr + BLOB_SYM["gmod_fallback_name"]

    blob = bytearray(BLOB)
    for off, sym in CALLS:
        rel = symbols[sym] - (blob_vaddr + off + 5)
        struct.pack_into("<i", blob, off + 1, rel)
    blob[DISP_OFF] = disp & 0xFF

    d = img.d
    d[blob_off:blob_off + len(blob)] = blob
    end = blob_off + len(blob)
    struct.pack_into("<Q", d, ex["hdr"] + 32, end - ex["off"])          # p_filesz
    struct.pack_into("<Q", d, ex["hdr"] + 40,
                     max(ex["memsz"], end - ex["off"]))                 # p_memsz

    def rel32(site, target):
        return struct.pack("<i", target - (site + 5))

    # 1. FcFontMatch -> wrapper
    d[fm_call:fm_call + 5] = b"\xe8" + rel32(fm_call, blob_vaddr + BLOB_SYM["gmod_fontmatch"])
    # 2. weight collapse -> mapper
    target = blob_vaddr + BLOB_SYM["gmod_weight"]
    d[weight_site:weight_site + pat_len] = (b"\xe8" + rel32(weight_site, target)
                                            + b"\x90" * (pat_len - 5))
    # 3. GetFontFileName call -> thunk supplying the real weight
    d[call:call + 5] = b"\xe8" + rel32(call, blob_vaddr + BLOB_SYM["gmod_call_getfile"])
    # 4. capability whitelist -> always false
    orig = bytes(d[capable:capable + 8])
    if d[capable:capable + 4] == b"\xf3\x0f\x1e\xfa":   # keep endbr64
        d[capable:capable + 8] = b"\xf3\x0f\x1e\xfa\x31\xc0\xc3\x90"
    else:
        d[capable:capable + 8] = b"\x31\xc0\xc3" + b"\x90" * 5
    # 5. font-data cache lookup -> always miss, forcing face selection
    target = blob_vaddr + BLOB_SYM["gmod_fontdata"]
    d[fd_site:fd_site + 7] = b"\x48\x8d\x0d" + struct.pack("<i", target - (fd_site + 7))
    # 6. fallback table -> our string
    for slot in slots:
        r = next(r for r in img.relocs(".rela.dyn")
                 if r["addr"] == slot and r["type"] == 8)
        struct.pack_into("<Q", d, r["off"] + 16, fallback_str)

    out = args.output or args.module
    open(out, "wb").write(d)
    print("patched %s" % out)
    print("  FontMatch call      0x%x -> 0x%x" % (fm_call, blob_vaddr + BLOB_SYM["gmod_fontmatch"]))
    print("  weight sequence     0x%x (slot %d)" % (weight_site, disp))
    print("  GetFontFileName     0x%x (call 0x%x)" % (getfile, call))
    print("  capability fn       0x%x" % capable)
    print("  font-data helper    0x%x -> 0x%x (site 0x%x)" % (fd_helper, blob_vaddr + BLOB_SYM["gmod_fontdata"], fd_site))
    print("  fallback string     0x%x" % fallback_str)
    print("  payload             %d bytes at 0x%x..0x%x" % (len(blob), blob_vaddr, blob_vaddr + len(blob)))


if __name__ == "__main__":
    main()
