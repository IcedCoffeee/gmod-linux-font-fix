# ⚠️ This project is AI slop

I did my best to guide it into creating sane code and documentation, but i am not that familiar with RE or binary patching.

# Garry's Mod Linux font fix

The native Linux x86-64 build of Garry's Mod chooses fonts through a different
code path than the Windows build. Five defects in
`bin/linux64/vguimatsurface_client.so` cause text to render italic when roman
was requested, `weight` to be ignored, and non-Latin characters to disappear.

This patch adds a small payload to that module and redirects five sites to
it. No other game files are touched.

| Stock | Patched | Proton (reference) |
|---|---|---|
| ![Stock](docs/images/stock.png) | ![Patched](docs/images/patched.png) | ![Proton](docs/images/proton.png) |

The test sheet requests six families at weights 100–900 in roman and italic.
Stock ignores weight, reuses whichever scheme face loaded first for every
variant, and loses the fallback glyphs. Patched matches the Proton reference
for weight, slant and coverage; see [Limitations](#limitations) for the
remaining font-substitution differences. The sheet itself is in
[`test-sheet/`](test-sheet/).

## Install

Close Garry's Mod, then:

```sh
./install.sh /path/to/GarrysMod
```

The module is backed up beside itself as
`vguimatsurface_client.so.stock-<timestamp>`, patched, and replaced. Python 3
is required. To replace an existing patch, run `--restore` first; the
installer does not overwrite a patched module.

## Revert

```sh
./install.sh --restore /path/to/GarrysMod
```

This restores the newest backup. Verifying the game files in Steam also works.

## After a game update

Steam replaces the module, so run `install.sh` again. Sites are located by
code structure rather than build hash; if an anchor is missing or ambiguous,
nothing is written. The payload goes in its own read-execute segment, so a
build with little padding after its executable segment is fine.

## Check

```sh
./install.sh --check /path/to/GarrysMod
```

## What is wrong

| # | Stock behavior | Cause | Patch |
|---|---|---|---|
| 1 | one face per family for every weight and style | font-file cache keyed by family name | per-face key for Fontconfig faces; registered fonts keep their name |
| 2 | weight 100–900 renders regular (bold only when the name says "bold") | weight collapsed to 80/200 before Fontconfig | real GDI weight mapped to Fontconfig's scale |
| 3 | roman text renders italic | `FcFontMatch` scores slant instead of filtering | retry `sans-serif` when the returned slant disagrees |
| 4 | Cyrillic, Greek and symbols missing | fallback map resolves to `Helvetica` / `system` / `win98japanese`, which Fontconfig substitutes | fallback is `DejaVu Sans` |
| 5 | the default UI font gets no fallback face | `Helvetica` is whitelisted as foreign-capable | whitelist disabled |

[How it works](docs/HOW-IT-WORKS.md) has the module code behind each row;
[verification](docs/VERIFICATION.md) has the tests.

## Requirements

- Garry's Mod, Linux x86-64.
- `DejaVu Sans` (installed by default on mainstream distributions).

## Limitations

- There is no GDI-style font linking for CJK. `DejaVu Sans` has no CJK glyphs,
  so CJK text still depends on the requested font containing them.
- Text size follows the substitute font's metrics. Helvetica resolves to TeX
  Gyre Heros on many systems, whose cell height is large relative to its em,
  so it renders about 20% smaller than Proton's Arial-metric substitute. This
  is a fontconfig alias difference, not a patch defect.
