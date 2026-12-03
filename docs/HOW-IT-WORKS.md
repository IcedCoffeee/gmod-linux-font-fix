# How it works

## The font path

`surface.CreateFont` becomes an `ISurface::SetFontGlyphSet` call into
`vguimatsurface_client.so`. `CFontManager` keeps one `CLinuxFont` per unique
(name, height, weight, blur, scanlines, flags) tuple:

1. `GetFontFileName()` builds a Fontconfig pattern from the family, weight and
   slant, calls `FcFontMatch()`, and keeps only the `FC_FILE` property.
2. The file is loaded with `FT_New_Memory_Face`.
3. `SetFontGlyphSet()` builds a `CFontAmalgam`: the requested face covers
   U+0000–U+00FF, a fallback face covers U+0100–U+FFFF. Glyph lookup picks the
   face by codepoint range.

Before step 1, `CreateOrFindWin32Font()` asks the surface for the font file
data. That loader keeps a global cache; if it answers, step 1 is skipped
entirely.

The Windows build of this code asks for Tahoma as the fallback and gives GDI
the real `lfWeight` and `lfItalic`. Five details differ on Linux.

## What is wrong

### 1. The fallback family is a Windows font name

`GetForeignFallbackFontName()` reads a language table:

| language | returned |
|---|---|
| english, chinese, korean, others | `Helvetica` |
| russian, thai | `system` |
| japanese | `win98japanese` |

On Windows those are real font names. On Linux they go straight to
Fontconfig. `Helvetica` resolves to Nimbus Sans; `system` and `win98japanese`
match nothing and are substituted by Fontconfig's own rules. Nimbus Sans has
no U+0361, U+035C or U+0296 — the combining marks the "Lenny" face is built
from — so every codepoint above U+00FF that the requested font lacks is looked
up in a face that also lacks it.

### 2. Fontconfig returns the closest face, not a matching one

`FcFontMatch` scores candidates; the requested slant is an input to that
score, not a filter. When a family is missing, its alias decides what
"closest" means. On a stock Linux set `Comic Sans MS` aliases to `Z003`,
which ships only `Medium Italic`; a query with `FC_SLANT_ROMAN` still returns
it, because that family has no roman face to score better. The module keeps
only `FC_FILE` and never looks at the returned slant, so the whole font
renders italic.

The same applies to the fallback face, which is resolved through the same
function.

### 3. The font-file cache ignores weight and slant

`CreateOrFindWin32Font()` first calls the surface font-data loader with a NULL
filename. The loader looks in a global hash that is keyed by the **family
name** and returns the file data for the first face loaded under that name.
Only a cache miss reaches `GetFontFileName()`. Weight and slant are not part
of the key, so after the scheme has loaded its first `Tahoma`, `Verdana` or
`Trebuchet MS` face, every later font of that family — every weight, every
italic variant, and every `surface.CreateFont` call — reuses that one face.
Which face wins depends on the scheme's font order: a bold or italic scheme
variant gives the whole family that style.

This is why the weight and slant fixes below appear not to work: their code
never runs for a cached family.

### 4. Weight is discarded before Fontconfig is called

`GetFontFileName()` reduces the requested weight to two values: `200` if the
family name contains "bold" or is "Arial Black", otherwise `80`. The numeric
weight (GDI `lfWeight`, 0–1000) is still stored on the font object and
compared in the font cache, but it never reaches `FC_WEIGHT`. Every request
between 100 and 900 resolves to regular unless the name happens to say
"bold".

### 5. The default UI font is excluded from fallback

`IsFontForeignLanguageCapable()` whitelists `Helvetica`; the Windows
equivalent whitelists only `Marlett`, a symbol font. A whitelisted font is
added to the amalgam as a single face covering U+0000–U+FFFF, so
`SetFontGlyphSet()` skips the fallback split entirely. GMod's scheme is built
on Helvetica, so its most-used font never gets a fallback at all.

## What that looks like

On a stock Linux font set (Liberation, DejaVu, Noto, urw-base35):

| Request | Stock build | Patched |
|---|---|---|
| `Tahoma`, `weight = 400`, roman | DejaVu Sans Oblique (scheme's Tahoma italic cached) | DejaVu Sans Book |
| `Verdana`, `weight = 700` | Verdana Regular (scheme's regular cached) | Verdana Bold |
| `Trebuchet MS`, `weight = 400` | Trebuchet MS Bold (scheme's 900 cached) | Trebuchet MS Regular |
| `Comic Sans MS`, `italic = false` | Z003 Medium Italic | Noto Sans Regular |
| `Arial`, U+0361 | no glyph | DejaVu Sans glyph |
| `Helvetica`, U+0361 | no glyph | DejaVu Sans glyph |

The first three rows are the cache; the italic row is the alias; the weight
row is the collapse; the last two are the fallback face.

## What the patch changes

- The font-data loader is called through a thunk that appends the weight and
  flags to the name it is given, so the loader's cache is keyed per face
  instead of per family. The same face at a different size still hits the
  cache; a different weight or slant misses and is resolved by Fontconfig.
  Files are loaded once per face, as they were per family before.
- The language table points at `DejaVu Sans`, the Linux stand-in for Tahoma.
  It covers Latin Extended, Greek, Cyrillic, Hebrew, Arabic, Thai and the
  combining marks.
- `FcFontMatch` is wrapped: if the returned face's `FC_SLANT` disagrees with
  the requested one (italic/oblique counts as agreeing), it retries with
  `sans-serif` at the requested slant and weight.
- The real GDI weight is passed into `GetFontFileName()` and mapped:

  | GDI | 0 | 100 | 200 | 300 | 400 | 500 | 600 | 700 | 800 | 900 |
  |---|---|---|---|---|---|---|---|---|---|---|
  | Fontconfig | 80 | 0 | 40 | 50 | 80 | 100 | 180 | 200 | 205 | 210 |

  GDI weight 0 is `FW_DONTCARE` and maps to normal.
- The whitelist function returns false, giving every font the normal range
  split.

The code is a ~1.4 KB position-independent payload appended to the
executable `PT_LOAD`, whose size is extended to cover it. It uses no writable
memory and adds no dynamic imports; `FcPatternGetInteger` is not in the
module's import table, so it is resolved with `dlsym` at runtime.

Sites for build `93297017`:

| Address | Original | Patched |
|---|---|---|
| `0x1FA000` | `call FcFontMatch@plt` | `call gmod_fontmatch` |
| `0x1FA0E2` | `and $0xffffff88,%eax` / `lea 0xc8(%rax),%r9d` | `call gmod_weight` + nops |
| `0x1F8CE6` | `call GetFontFileName` | `call gmod_call_getfile` |
| `0x1F80D0` | `mov whitelist(%rip),%rdi` | `xor eax,eax; ret` |
| `0x1055A6` | `lea font-data-loader(%rip),%rcx` | `lea gmod_fontdata(%rip),%rcx` |
| four `R_X86_64_RELATIVE` addends | language fonts | payload string |

## Across game updates

A game update moves code and data but normally leaves the patched functions
unchanged. `patch_gmod_fonts.py` locates each site by structure:

| Anchor | Identifies |
|---|---|
| the only `call FcFontMatch@plt` | the font-match helper |
| the only `and $0xffffff88,%eax; lea 0xc8(%rax),%r9d` | the weight collapse |
| the function containing it that also calls the match helper and references `Tahoma`, `slant`, `weight` | `GetFontFileName` |
| its single caller and the `mov %ecx,disp8(%rbp)` in its prologue | `CreateOrFindWin32Font` and the weight frame slot |
| the only RIP-relative load from a relocation whose addend is `Helvetica` | `IsFontForeignLanguageCapable` |
| `russian` / `japanese` / `thai` and their relocations | the fallback language table |
| the only `lea helper(%rip),%rcx; mov %rcx,0x48(%rax)` | the font-data cache installer |

It relocates the payload against the new build's PLT stubs and
`GetFontFileName` address, and recomputes the weight displacement from the
caller's prologue. Every anchor must be unique and every original byte is
checked before anything is written.

If an update recompiles the weight computation into a different shape, stops
spilling the weight to the frame, adds or removes an `FcFontMatch` call,
restructures the fallback table, or leaves no padding after the executable
segment, the patcher refuses and changes nothing.

`--map` prints where the anchors landed without writing:

```sh
python3 patch_gmod_fonts.py --map bin/linux64/vguimatsurface_client.so
```
