# Verification

## Method

Two layers, both against the real binary:

- out of process: `dlopen` the module with the game's `libtier0_client.so` and
  `libvstdlib_client.so`, call its internal font functions at recovered
  offsets, and compare stock with patched;
- in game: `diagnostics/fontspy.so` logs every Fontconfig query and the file
  it resolves to while the test sheet is open.

The screenshots and in-game queries come from a client addon test sheet that
requests Tahoma, Verdana, Trebuchet MS, Arial, Courier New and Helvetica at
weights 100–900, plus roman, italic and a mixed-script line. The addon is in
[`test-sheet/`](../test-sheet/).

The out-of-process results were collected on a Debian x86-64 host with Lato
installed; the in-game results and screenshots come from the NixOS test
system, which resolves Helvetica to TeX Gyre Heros.

## Builds

| Build | Size | Result |
|---|---|---|
| `92cdca73…` | 2,775,867 | patched; matrix passed |
| `93297017…` | 2,779,963 | patched; matrix passed |
| `6c1f376a…` | 2,779,963 | patched; matrix passed |

The three builds have different `.text` layouts and addresses, so the
structural locator was tested against two layout shifts. Payload placement is
independent of the padding after the executable segment.

## Face selection

52 families × italic on/off × GDI weights 0, 100, 300, 400, 600, 900 = 624
requests on each of the three builds:

```
checked 624 requests, 0 null, 0 roman leaks
```

A roman leak is `italic = false` with a returned face whose Fontconfig slant
is non-zero. Stock fails this for several families; patched returns zero.

In-game, the probe shows the expected file for each face:

```
q="Verdana" w=100 → verdana.ttf
q="Verdana" w=200 → verdanab.ttf
q="Verdana" w=80 s=100 → verdanai.ttf
q="Trebuchet MS" w=210 → trebucbd.ttf
q="Helvetica" w=205 → texgyreheros-bold.otf
q="Bitstream Vera Sans" w=80 → DejaVuSans.ttf        (Tahoma stand-in)
q="Bitstream Vera Sans" w=200 → DejaVuSans-Bold.ttf
q="Bitstream Vera Sans" s=100 → DejaVuSans-Oblique.ttf
```

The harnesses call `GetFontFileName` directly, so they do not exercise the
font-data cache above it. That cache is checked by the thunk in
`payload/inj.c`: registered/shipped fonts are found under their plain name
(`AddCustomFontFile` inserts them there), and Fontconfig-resolved faces use
`family#weight#flags`, so a different size of the same face reuses the entry.

## Weight mapping

Measured against Lato, which ships nine weights:

| GDI weight | Returned face | Face FC weight |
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

## Fallback

On the patched module the fallback function returns `DejaVu Sans` for every
language; stock returns `Helvetica`, `system` or `win98japanese` from its
lookup table. FreeType's `FT_Get_Char_Index` confirms the stock fallback face
on the test system (Nimbus Sans) has none of U+0361, U+035C, U+0296, while
DejaVu Sans has all three. The screenshots show Cyrillic, Greek, the combining
marks, ✓ and ← in every family.

## Installer

Exercised on copies of all three builds: fresh install, `--check`, re-run
(no-op), `--restore`, and a deliberately corrupted module (refused, nothing
written).

## Harnesses

`docs/harnesses/` contains the C programs used:

- `probe2.c`: family × flags × weight sweep, plus fallback languages;
- `stress.c`: the 624-request matrix and roman-leak counter;
- `cover.c`: codepoint coverage with FreeType.

They need `libfontconfig1-dev` and `libfreetype-dev`. Build:

```sh
cd docs/harnesses
cc -O1 -o probe2 probe2.c $(pkg-config --cflags --libs fontconfig) -ldl
cc -O1 -o stress stress.c $(pkg-config --cflags --libs fontconfig) -ldl
cc -O1 -o cover cover.c $(pkg-config --cflags --libs freetype2)
```

Run with `LD_LIBRARY_PATH` pointing at the game's `libtier0_client.so` and
`libvstdlib_client.so`:

```
probe2  MODULE ENTRY [FOREIGN]
stress  MODULE ENTRY [CAPABLE]
```

`ENTRY` is `gmod_getfile_test` from `payload/meta.json` added to the payload
address the patcher prints. `FOREIGN` and `CAPABLE` are the addresses of
`GetForeignFallbackFontName` and `IsFontForeignLanguageCapable` in the module.
Module-relative addresses for the tested builds:

| Build | ENTRY | FOREIGN | CAPABLE |
|---|---|---|---|
| `93297017…` | `0x4e30a9` | `0x1f81b0` | `0x1f80d0` |
| `92cdca73…` | `0x4e20a9` | `0x1f74e0` | `0x1f7400` |
| `6c1f376a…` | `0x4e30a9` | `0x1f8a00` | `0x1f8920` |

The defaults in `probe2.c` and `stress.c` are the `93297017` addresses.

## Screenshots

| Stock | Patched | Proton (reference) |
|---|---|---|
| ![Stock](images/stock.png) | ![Patched](images/patched.png) | ![Proton](images/proton.png) |
