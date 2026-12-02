// Stress the patched module: many families x flags x weights; report any
// roman request that came back italic/oblique, and any crash.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <link.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fontconfig/fontconfig.h>

typedef char *(*g3)(const char *, int, int);

static int slant_info(const char *file, char *fam, int famlen) {
    FcPattern *p = FcPatternCreate();
    FcPatternAddString(p, FC_FILE, (const FcChar8 *)file);
    FcConfigSubstitute(0, p, FcMatchPattern);
    FcDefaultSubstitute(p);
    FcResult r;
    FcPattern *m = FcFontMatch(0, p, &r);
    int sl = -1;
    if (m) {
        FcPatternGetInteger(m, FC_SLANT, 0, &sl);
        FcChar8 *f = 0;
        if (fam && famlen && FcPatternGetString(m, FC_FAMILY, 0, &f) == 0)
            snprintf(fam, famlen, "%s", (char *)f);
        FcPatternDestroy(m);
    }
    FcPatternDestroy(p);
    return sl;
}

int main(int argc, char **argv) {
    void *h = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    if (!h) { fprintf(stderr, "dlopen: %s\n", dlerror()); return 2; }
    struct link_map *lm;
    dlinfo(h, RTLD_DI_LINKMAP, &lm);
    unsigned char *b = (unsigned char *)lm->l_addr;
    g3 g = (g3)(b + strtoul(argv[2], NULL, 0));
    unsigned long coff = argc > 3 ? strtoul(argv[3], NULL, 0) : 0x1f80d0;
    int (*capable)(void *, const char *) = (void *)(b + coff);

    const char *fams[] = {
        "Arial", "Helvetica", "Tahoma", "Verdana", "Trebuchet MS",
        "Times New Roman", "Courier New", "Courier", "Arial Black",
        "Comic Sans MS", "Georgia", "Garamond", "Impact", "Lucida Console",
        "Lucida Sans Unicode", "Palatino Linotype", "Book Antiqua",
        "MS Sans Serif", "MS Serif", "Small Fonts", "Marlett",
        "Symbol", "Wingdings", "Webdings", "Z003", "URW Chancery L",
        "Nimbus Sans", "Nimbus Roman", "Nimbus Mono PS", "DejaVu Sans",
        "DejaVu Serif", "DejaVu Sans Mono", "Liberation Sans",
        "Liberation Serif", "Liberation Mono", "Noto Sans", "Noto Serif",
        "Noto Sans CJK JP", "Lato", "FreeSans", "FreeSerif", "FreeMono",
        "sans-serif", "serif", "monospace", "system-ui", "Roboto",
        "Segoe UI", "Microsoft YaHei", "SimSun", "Meiryo", "Malgun Gothic",
        NULL
    };
    int leaks = 0, n = 0, nulls = 0;
    for (int i = 0; fams[i]; i++) {
        for (int flags = 0; flags <= 1; flags++) {
            for (int wi = 0; wi < 6; wi++) {
                int w = (int[]){0, 100, 300, 400, 600, 900}[wi];
                char *f = g(fams[i], flags, w);
                n++;
                if (!f) { nulls++; continue; }
                char fam[128] = "";
                int sl = slant_info(f, fam, sizeof fam);
                if (flags == 0 && sl > 0) {
                    leaks++;
                    printf("LEAK roman->slant %d: %-20s w=%-4d -> %s (%s)\n",
                           sl, fams[i], w, fam, f);
                }
                if (flags == 0 && sl < 0) {
                    printf("unknown slant: %s -> %s\n", fams[i], f);
                }
                free(f);
            }
        }
    }
    printf("checked %d requests, %d null, %d roman leaks\n", n, nulls, leaks);
    printf("capable(Helvetica)=%d capable(Marlett)=%d\n",
           capable(NULL, "Helvetica"), capable(NULL, "Marlett"));
    return leaks ? 1 : 0;
}
