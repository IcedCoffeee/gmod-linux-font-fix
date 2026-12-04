# How it works

## The font path

`surface.CreateFont` reaches the module as `ISurface::SetFontGlyphSet`.
`CFontManager` keeps one `CLinuxFont` per unique
`(name, height, weight, blur, flags)` tuple. Creating one:

1. `CreateOrFindWin32Font` asks the surface's font-data loader for the file
   data.
2. On a cache miss, `GetFontFileName` builds a Fontconfig pattern from the
   family, weight and slant, calls `FcFontMatch`, and keeps only `FC_FILE`.
3. The file is loaded with `FT_New_Memory_Face`.
4. `SetFontGlyphSet` builds a `CFontAmalgam`: the requested face covers
   U+0000–U+00FF and a fallback face covers U+0100–U+FFFF. Glyph lookup picks
   the face by codepoint range.

The Windows build calls GDI instead: `CreateFontIndirect` with
`lfHeight = -tall` (character height), the real `lfWeight` and `lfItalic`.
GDI selects the closest face in the family and substitutes missing families;
font linking supplies CJK.

## What is wrong

### 1. The font-file cache is keyed by family name

```cpp
void *CreateOrFindWin32Font(const char *name, int tall, int weight,
                            int blur, int scanlines, int flags)
{
    int size;
    void *data = m_pFontDataHelper(name, size, nullptr);   // cache lookup
    if (!data) {
        char file[256];
        GetFontFileName(name, weight, flags, file);
        data = m_pFontDataHelper(name, size, file);        // load + insert
    }
    ...
}

void *GetFontData(const char *name, int &size, const char *filename)
{
    if (!filename)
        return m_FileCache.Get(name);                      // key: family only
    ...
    m_FileCache.Insert(name, data, fileSize);
    return data;
}
```

The key is the family (`"Verdana"`), not the face; the loader strips spaces
and hyphens from it. The scheme creates its fonts first; whichever Tahoma,
Verdana or Trebuchet MS variant is loaded first populates the cache. Every
later request for that family returns before `GetFontFileName`, so every
weight and style reuses that one face. Lua-created fonts for an already
loaded family never reach Fontconfig at all. This is why the scheme's first
italic or bold face leaks into the whole family.

The patch installs `gmod_fontdata` at the loader slot. It first looks up the
plain family name, because the engine registers shipped fonts
(`AddCustomFontFile`) under that name and they must keep winning. Only when
that misses does it read the weight and flags from the caller's frame and
build a key such as `Verdana#400#0`. Fontconfig-resolved faces are therefore
cached per face, while registered fonts keep their plain-name entry and a
different size of the same Fontconfig face still hits the cache.

### 2. Weight is collapsed before Fontconfig sees it

```cpp
int fcWeight = FC_WEIGHT_NORMAL;
if (V_stristr(fontName, "bold") || !V_stricmp(fontName, "Arial Black"))
    fcWeight = FC_WEIGHT_BOLD;
FcPatternAddInteger(pat, FC_WEIGHT, fcWeight);
```

The GDI weight (0–1000) is stored on the `CLinuxFont` and compared in the font
cache, but it never reaches the pattern. Every request between 100 and 900
resolves to normal unless the family name happens to contain "bold".

The patch routes the `GetFontFileName` call through `gmod_call_getfile`, which
pushes the saved weight as an extra argument, and replaces the collapse with
`gmod_weight`:

| GDI | 0 | 100 | 200 | 300 | 400 | 500 | 600 | 700 | 800 | 900 |
|---|---|---|---|---|---|---|---|---|---|---|
| Fontconfig query | 80 | 0 | 40 | 50 | 80 | 100 | 180 | 200 | 205 | 210 |

GDI weight 0 is `FW_DONTCARE` and maps to normal.

### 3. `FcFontMatch` scores slant instead of filtering it

```cpp
FcPattern *pat = FcPatternCreate();
FcPatternAddString(pat, FC_FAMILY, family);
FcPatternAddInteger(pat, FC_WEIGHT, fcWeight);
FcPatternAddInteger(pat, FC_SLANT, (flags & FONTFLAG_ITALIC)
                                  ? FC_SLANT_ITALIC : FC_SLANT_ROMAN);
FcConfigSubstitute(nullptr, pat, FcMatchPattern);
FcDefaultSubstitute(pat);
FcPattern *match = FcFontMatch(nullptr, pat, &result);
FcPatternGetString(match, FC_FILE, 0, &file);
```

Slant is an input to Fontconfig's score, not a constraint. If a family has no
roman face, or its alias points at an italic-only face (`Comic Sans MS` →
`Z003 Medium Italic`), a roman request still returns italic. The code keeps
only `FC_FILE` and never checks the returned `FC_SLANT`.

The patch replaces the call with `gmod_fontmatch`: it runs the real match,
reads `FC_SLANT` from the query and the result, and when they disagree (an
italic/oblique pair is accepted as agreeing) retries with `sans-serif` at the
requested weight and slant.

### 4. The fallback map points at names Fontconfig cannot resolve

The module's fallback function is a lookup table keyed by the Steam language
string:

| language | returned |
|---|---|
| russian, thai | `system` |
| japanese | `win98japanese` |
| anything else | `Helvetica` |

Those values go straight to Fontconfig as family names. None is a font GMod
ships: `system` and `win98japanese` match no installed family and fall back to
the desktop's default sans, while `Helvetica` resolves to a system substitute
such as Nimbus Sans or TeX Gyre Heros. Those faces have no U+0361, U+035C or
U+0296 — the combining marks the "Lenny" face is built from — so the fallback
face of the amalgam lacks the glyphs it is meant to supply.

Upstream Source's Windows path does not use this table: it returns `Tahoma`
and lets GDI font linking supply CJK. The table here is the module's own
placeholder list.

The patch repoints all four language slots at `DejaVu Sans`, the Linux
stand-in for Tahoma. It covers Latin Extended, Greek, Cyrillic, Hebrew,
Arabic, Thai and those combining marks.

### 5. The default UI font is whitelisted out of the fallback

```cpp
bool IsFontForeignLanguageCapable(const char *name)
{
    static const char *whitelist[] = { "Helvetica", nullptr };
    ...
}
```

A whitelisted font is added to the amalgam as a single face covering
U+0000–U+FFFF, so `SetFontGlyphSet` skips the primary/fallback split. GMod's
scheme is built on Helvetica, so its most-used font never gets a fallback
face. The Windows equivalent whitelists only `Marlett`, a symbol font.

The patch makes the function return false.

## What the patch changes

Five code sites and four data relocations. Sites are located by structure, not
by build hash. Addresses below are the stock build `93297017`.

| Address | Original | Patched |
|---|---|---|
| `0x1FA000` | `call FcFontMatch@plt` | `call gmod_fontmatch` |
| `0x1FA0E2` | `and $0xffffff88,%eax` / `lea 0xc8(%rax),%r9d` | `call gmod_weight` + nops |
| `0x1F8CE6` | `call GetFontFileName` | `call gmod_call_getfile` |
| `0x1F80D0` | `mov whitelist(%rip),%rdi` | `xor eax,eax; ret` |
| `0x1055A6` | `lea font-data-loader(%rip),%rcx` | `lea gmod_fontdata(%rip),%rcx` |
| four `R_X86_64_RELATIVE` addends | language fallback fonts | payload `"DejaVu Sans"` |

### The payload

`payload/inj.c` is compiled and linked by `payload/build.sh` into
`payload/payload.bin`; `payload/gen_meta.py` writes `payload/meta.json` with
symbol offsets and the rel32 call sites. Rebuilding needs `pyelftools`; patching
only reads the two generated files.

The patcher puts the blob in a new read-execute `PT_LOAD` at the end of the
module's address space. The program-header table has no spare slot, so it
reuses the `PT_NOTE` entry; the build-id note is only used for debugging, not
at runtime. One placement works on every build and does not depend on padding
after the executable segment. The patcher then rewrites each call to the
target build's PLT or font function and writes the fallback-string
relocations. The payload is position independent, uses no writable data and
adds no imports; `FcPatternGetInteger` is resolved with `dlsym` because it is
not in the module's import table.

### Finding the sites

| Anchor | Identifies |
|---|---|
| the only `call FcFontMatch@plt` | `FontMatch` |
| the only `and $0xffffff88,%eax; lea 0xc8(%rax),%r9d` | the weight collapse |
| the function containing it that calls the match helper and references `Tahoma`, `slant`, `weight` | `GetFontFileName` |
| its single caller and the `mov %ecx,disp8(%rbp)` in its prologue | `CreateOrFindWin32Font` and the weight slot |
| the only RIP-relative load from a relocation whose addend is `Helvetica` | `IsFontForeignLanguageCapable` |
| `russian` / `japanese` / `thai` and their relocations | the fallback language table |
| the only `lea helper(%rip),%rcx; mov %rcx,0x48(%rax)` | the font-data loader installer |

Every anchor must be unique and every original byte is checked before
anything is written. If an update recompiles a site into a different shape,
stops spilling the weight to the frame, adds or removes an `FcFontMatch` call,
restructures the fallback table, or leaves no padding after the executable
segment, the patcher refuses and changes nothing.

`--map` prints where the anchors landed without writing:

```sh
python3 patch_gmod_fonts.py --map bin/linux64/vguimatsurface_client.so
```

## Behavior

| Request | Stock | Patched | Windows/GDI |
|---|---|---|---|
| Tahoma 400, roman | scheme's first Tahoma face (often oblique) | DejaVu Sans Book | Tahoma Regular |
| Verdana 700 | Verdana Regular (cached) | Verdana Bold | Verdana Bold |
| Verdana 400, italic | cached roman face | Verdana Italic | Verdana Italic |
| Trebuchet MS 400 | scheme's 900/Bold face (cached) | Trebuchet MS Regular | Trebuchet MS Regular |
| Helvetica U+0361 | missing glyph | DejaVu Sans glyph | Tahoma/font-linked glyph |
| DermaDefaultBold | regular | bold | bold |
