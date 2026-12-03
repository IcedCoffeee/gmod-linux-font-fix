# fontspy — the font pipeline probe

`fontspy.so` is an `LD_PRELOAD` shim that logs every fontconfig query the game
makes and the face each query resolves to:

```
pid=4242 q="Tahoma" w=200 s=0 sz=12 -> "DejaVu Sans" "Bold" w=200 s=0 /usr/share/fonts/.../DejaVuSans-Bold.ttf
```

`w` is the fontconfig weight (0–210), `s` is the slant (0 roman, 100 italic).
The part before `->` is what the game asked for; the part after is what
fontconfig picked. Nothing is changed.

## Build

No dev packages are needed:

```sh
cc -O2 -fPIC -shared -o fontspy.so fontspy.c
```

## Run

Put this in Garry's Mod's Steam launch options, replacing the two paths:

```
GMOD_ENABLE_LD_PRELOAD=1 LD_PRELOAD=/absolute/path/to/fontspy.so GMOD_FONTSPY_LOG=/absolute/path/to/gmod-fontspy.log %command%
```

Start the game, let the font test sheet appear, wait a few seconds, then quit.
Send `gmod-fontspy.log`.

If the game does not start, remove the options and send the error.
