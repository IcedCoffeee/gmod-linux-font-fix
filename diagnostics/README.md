# fontspy

An `LD_PRELOAD` probe used to verify the patch. It logs every Fontconfig query
and the face each query resolves to, and changes no behavior.

```
pid=4242 q="Verdana" w=200 s=0 sz=12 -> "Verdana" "Bold" w=200 s=0 /.../verdanab.ttf
```

`q`, `w`, `s` are the requested family, Fontconfig weight and slant; the part
after `->` is the returned family, style, weight, slant and file.

## Build

No development packages are needed:

```sh
cc -O2 -fPIC -shared -o fontspy.so fontspy.c
```

## Run

Add this to Garry's Mod's Steam launch options, replacing the paths:

```
GMOD_ENABLE_LD_PRELOAD=1 LD_PRELOAD=/absolute/path/fontspy.so GMOD_FONTSPY_LOG=/absolute/path/gmod-fontspy.log %command%
```

Open the test sheet, wait a few seconds, quit, and read the log. If the game
does not start, remove the options; the probe is diagnostic only.
