# Verification

## Method

The module was loaded out of process with `dlopen`, using `libtier0_client.so`
and `libvstdlib_client.so` from the game, and its internal font functions were
called directly at their recovered offsets. This exercises the real binary,
not a reimplementation. The same harnesses were run against stock and patched
copies.

## Builds tested

| Build | Size | Patch result |
|---|---|---|
| `92cdca73…` | 2,775,867 | applied; full matrix passed |
| `93297017…` | 2,779,963 | applied; full matrix passed |

These differ by roughly 0x3700 bytes of `.text` and 0x1000 of `.rodata`, so
the structural locator was tested against a real layout shift.

## Results

**Font resolution matrix** — 52 families × italic on/off × 6 GDI weights
(0, 100, 300, 400, 600, 900) = 624 requests, per build:

```
checked 624 requests, 0 null, 0 roman leaks
```

A "roman leak" is a request with `italic = false` whose returned face has a
non-zero Fontconfig slant. Stock fails this for several families; the patched
modules return zero.

**Weight mapping** — measured against Lato, which ships nine weights:

| GDI weight | Returned face | Fontconfig weight |
|---|---|---|
| 0 | Lato Regular | 80 |
| 100 | Lato Hairline | 45 |
| 300 | Lato Light | 50 |
| 400 | Lato Regular | 80 |
| 500 | Lato Medium | 100 |
| 600 | Lato Semibold | 180 |
| 700 | Lato Bold | 200 |
| 800 | Lato Heavy | 205 |
| 900 | Lato Black | 210 |

**Fallback** — `GetForeignFallbackFontName()` returns `DejaVu Sans` for
english, russian, japanese, thai and korean on both builds. FreeType's
`FT_Get_Char_Index` confirms the old face (Nimbus Sans) has none of U+0361,
U+035C, U+0296, while DejaVu Sans has all three.

**Module loading** — both patched modules `dlopen` normally and
`CreateInterface("VGUI_Surface030")` returns a valid interface, as it does on
the stock module.

**Installer** — exercised on copies of both builds: fresh install, re-run
(no-op), `--check`, `--restore`, and a deliberately corrupted build (refused,
no file written).

## What the harnesses do not cover

The out-of-process harnesses call `GetFontFileName()` directly through the
test entry. In the game, `CreateOrFindWin32Font()` first asks the surface
font-data loader for cached file data and skips `GetFontFileName()` on a hit.
That cache is keyed by family name only, so the first face loaded for a
family wins regardless of weight or slant. The harnesses never had the
loader installed, so they could not see this.

`diagnostics/fontspy.c` logs the real game's fontconfig queries and exposed
the difference: a stock and a patched run each produced only the ~25
startup-font queries, and none of the test sheet's 72 fonts. Every test font
was served from the family cache after its scheme face. The stock log was all
`w=80`/`w=200`; the first patch showed real weights for the fonts that did
miss the cache (`Trebuchet MS` 900 -> `w=210` -> Trebuchet Bold,
`Helvetica` 800 -> `w=205` -> TeX Gyre Heros Bold), which is what the cache
was masking.

The v3 patch passes the loader a key that includes the weight and flags, so
the cache keeps one file per face: the correctness of the v2 in-game run
(real weights and slants per family) is preserved, while repeated fonts of
the same face at different sizes still hit the cache and do not re-run
Fontconfig or reload the file.

The v2 in-game log contained 580 queries for a map plus the sheet, with the
expected files: `Verdana` 100 -> `verdana.ttf`, 600+ -> `verdanab.ttf`,
italic -> `verdanai.ttf`; `Trebuchet MS` 700+ -> `trebucbd.ttf`;
`Helvetica` 700+ -> `texgyreheros-bold.otf`; Tahoma (Bitstream Vera Sans)
400 -> `DejaVuSans.ttf`, 700+ -> `DejaVuSans-Bold.ttf`, italic ->
`DejaVuSans-Oblique.ttf`. The uniform rows and the roman/italic collapse were
gone.

## Harnesses

`docs/harnesses/` contains the C programs used:

- `probe2.c` — family × flags × weight sweep, plus fallback languages;
- `stress.c` — the 624-request matrix and roman-leak counter;
- `cover.c` — codepoint coverage check with FreeType.

They need `libfontconfig1-dev` and `libfreetype-dev`. Each takes the patched
module and the test entry's offset; `probe2` and `stress` also take the
offsets of `GetForeignFallbackFontName` and `IsFontForeignLanguageCapable`
for the build under test. Build with:

```sh
cc -O1 -o probe2 probe2.c $(pkg-config --cflags --libs fontconfig) -ldl
cc -O1 -o stress stress.c $(pkg-config --cflags --libs fontconfig) -ldl
cc -O1 -o cover cover.c $(pkg-config --cflags --libs freetype2)
```

Run with `LD_LIBRARY_PATH` pointing at the game's `libtier0_client.so` and
`libvstdlib_client.so`.
