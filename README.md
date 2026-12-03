# Garry's Mod Linux font fix

Patches `bin/linux64/vguimatsurface_client.so` in the native Linux x86-64
build of Garry's Mod to fix five font defects:

- a font's weight and italic flag now select the matching face instead of
  reusing whichever face was loaded first for that family;
- fonts created with `italic = false` no longer render italic;
- `weight` is honoured instead of collapsing to regular or bold;
- characters outside Latin-1 (Cyrillic, Greek, the "Lenny" face, …) fall back
  to a font that actually contains them;
- the default UI font receives the same fallback.

## Install

Close Garry's Mod, then:

```sh
./install.sh /path/to/GarrysMod
```

The module is backed up next to itself as
`vguimatsurface_client.so.stock-<timestamp>`, patched, verified, and replaced.
Python 3 is required.

## Revert

```sh
./install.sh --restore /path/to/GarrysMod
```

This restores the newest backup. Verifying the game files in Steam also
works.

## After a game update

Steam replaces the module, so run `install.sh` again. The patch sites are
located by the structure of the code rather than by build hash, so the same
command keeps working across updates. If the code cannot be identified
unambiguously, nothing is changed.

## Check status

```sh
./install.sh --check /path/to/GarrysMod
```

## Requirements

- Garry's Mod, Linux x86-64.
- `DejaVu Sans` (installed by default on mainstream desktop distributions).

## Limitations

CJK text still depends on the requested font containing those glyphs: DejaVu
Sans has no CJK coverage, and the Linux font stack has no equivalent of
Windows' GDI font linking. Everything Tahoma covers on Windows (Latin
Extended, Greek, Cyrillic, Hebrew, Arabic, Thai) is covered.

## How it works

The module asks Fontconfig for a font file, then trusts the answer. Five
things are wrong with that path: a family-level file cache returns the first
face loaded for a family for every later weight and style, the fallback family
is `Helvetica` rather than the Windows `Tahoma`, the returned face may be
italic even when roman was requested, the weight is reduced to normal/bold
before Fontconfig sees it, and the default UI font is excluded from fallback
entirely.

The fix adds a small position-independent payload to the module and redirects
five call sites to it. No other game files are touched.

Read [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md) for the mechanism and
[docs/VERIFICATION.md](docs/VERIFICATION.md) for what was tested.
