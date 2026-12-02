# How it works

## The font path

`vguimatsurface_client.so` implements VGUI's surface. `CFontManager` keeps a
`CFontAmalgam` per font; an amalgam is one or two FreeType faces selected by
codepoint range:

| range | face |
|---|---|
| U+0000–U+00FF | the font requested by the game |
| U+0100–U+FFFF | a fallback face |

`GetFontFileName()` resolves a family name to a file through Fontconfig,
`SetFontGlyphSet()` builds the amalgam, and `CFontTextureCache` rasterises
glyphs into 256×256 atlas pages.

The Windows build of the same code asks for **Tahoma** as the fallback face
and hands GDI the real `lfWeight` and `lfItalic`. The Linux build does
neither, and Fontconfig's family aliases add a third problem.

## The four defects

### Fallback family

`GetForeignFallbackFontName()` uses a language table: russian → `system`,
japanese → `win98japanese`, thai → `system`, everything else → `Helvetica`.
`Helvetica` resolves to Nimbus Sans, which has none of U+0361, U+035C or
U+0296 – the combining marks used by the "Lenny" face.

The patch points all four entries at `DejaVu Sans`, the Linux stand-in for
Tahoma. It covers Latin Extended, Greek, Cyrillic, Hebrew, Arabic, Thai and
the combining marks. The string lives in the injected payload; the table's
`R_X86_64_RELATIVE` addends are repointed at it.

### Italic

`GetFontFileName()` builds a pattern with `FC_FAMILY`, `FC_WEIGHT` and
`FC_SLANT`, then calls `FcFontMatch()`. That returns the closest match, not a
filtered one: if a family is missing, its Fontconfig alias may map to an
italic-only face (`Comic Sans MS` → `Z003 Medium Italic` on a normal Linux
font set), so `italic = false` renders italic. GDI never returns an italic
face for `lfItalic = 0`.

The payload wraps the match. It reads the requested and returned slant; if
they disagree (italic and oblique count as agreeing), it retries with
`sans-serif` at the requested slant and weight.

### Weight

The query passes only `FC_WEIGHT_NORMAL` (80) or `FC_WEIGHT_BOLD` (200), so
500 and 600 are identical. The payload reads the caller's GDI weight (0–1000)
and maps it:

| GDI | 0 | 100 | 200 | 300 | 400 | 500 | 600 | 700 | 800 | 900 |
|---|---|---|---|---|---|---|---|---|---|---|
| Fontconfig | 80 | 0 | 40 | 50 | 80 | 100 | 180 | 200 | 205 | 210 |

GDI weight 0 is `FW_DONTCARE` and maps to normal.

### Default UI font

`IsFontForeignLanguageCapable()` whitelists `Helvetica`; on Windows the only
entry is `Marlett`. GMod's scheme uses Helvetica heavily, so that font skipped
the fallback path. The patch makes the function return false, giving every
font the normal range split.

## Patch layout

For build `93297017` the sites are:

| Address | Original | Patched |
|---|---|---|
| `0x1FA000` | `call FcFontMatch@plt` | `call gmod_fontmatch` |
| `0x1FA0E2` | `and $0xffffff88,%eax` / `lea 0xc8(%rax),%r9d` | `call gmod_weight` + nops |
| `0x1F8CE6` | `call GetFontFileName` | `call gmod_call_getfile` |
| `0x1F80D0` | `mov whitelist(%rip),%rdi` | `xor eax,eax; ret` |
| four `R_X86_64_RELATIVE` addends | language fonts | payload string |

The payload is about 900 bytes of position-independent code appended to the
executable `PT_LOAD`, whose `p_filesz`/`p_memsz` are extended to cover it. It
uses no writable memory and adds no dynamic imports. `FcPatternGetInteger` is
not in the module's import table, so it is resolved with `dlsym` at runtime.

## Across game updates

A game update moves code and data but normally leaves the patched functions
unchanged. `patch_gmod_fonts.py` therefore locates each site by structure:

| Anchor | Identifies |
|---|---|
| the only `call FcFontMatch@plt` | the font-match helper |
| the only `and $0xffffff88,%eax; lea 0xc8(%rax),%r9d` | the weight collapse |
| the function containing it that also calls the match helper and references `Tahoma`, `slant`, `weight` | `GetFontFileName` |
| its single caller and the `mov %ecx,disp8(%rbp)` in its prologue | `CreateOrFindWin32Font` and the weight frame slot |
| the only RIP-relative load from a relocation whose addend is `Helvetica` | `IsFontForeignLanguageCapable` |
| `russian` / `japanese` / `thai` and their relocations | the fallback language table |

It then relocates the payload against the new build's PLT stubs and
`GetFontFileName` address, and recomputes the weight displacement from the
caller's prologue. Everything is required to be unique and every original
byte is checked before anything is written.

If an update recompiles the weight computation into a different shape, stops
spilling the weight to the frame, adds or removes an `FcFontMatch` call,
restructures the fallback table, or leaves no padding after the executable
segment, the patcher refuses and changes nothing. A mis-applied code patch is
worse than no patch.

`--map` prints where every anchor landed without writing anything:

```sh
python3 patch_gmod_fonts.py --map bin/linux64/vguimatsurface_client.so
```
