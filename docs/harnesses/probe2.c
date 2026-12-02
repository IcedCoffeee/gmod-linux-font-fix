// Probe the patched module through its test entry (name, flags, gdiWeight).
#define _GNU_SOURCE
#include <dlfcn.h>
#include <link.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fontconfig/fontconfig.h>

typedef char *(*getfile3_fn)(const char *, int, int);

static int slant_of_file(const char *file) {
    FcPattern *p = FcPatternCreate();
    FcPatternAddString(p, FC_FILE, (const FcChar8 *)file);
    FcConfigSubstitute(0, p, FcMatchPattern);
    FcDefaultSubstitute(p);
    FcResult r;
    FcPattern *m = FcFontMatch(0, p, &r);
    int slant = -1;
    if (m) {
        FcPatternGetInteger(m, FC_SLANT, 0, &slant);
        FcPatternDestroy(m);
    }
    FcPatternDestroy(p);
    return slant;
}

int main(int argc, char **argv) {
    void *h = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    if (!h) { fprintf(stderr, "dlopen: %s\n", dlerror()); return 2; }
    struct link_map *lm;
    dlinfo(h, RTLD_DI_LINKMAP, &lm);
    unsigned char *base = (unsigned char *)lm->l_addr;
    unsigned long off = strtoul(argv[2], NULL, 0);
    getfile3_fn getfile = (getfile3_fn)(base + off);
    unsigned long foff = argc > 3 ? strtoul(argv[3], NULL, 0) : 0x1f81b0;
    const char *(*foreign)(void *) = (void *)(base + foff);

    printf("# base %p entry %p\n", (void *)base, (void *)getfile);

    struct { const char *name; int flags; int weight; } t[] = {
        {"Arial", 0, 400}, {"Arial", 1, 400},
        {"Comic Sans MS", 0, 400}, {"Comic Sans MS", 1, 400},
        {"Comic Sans MS", 0, 700},
        {"Times New Roman", 0, 400}, {"Courier New", 0, 400},
        {"Tahoma", 0, 400}, {"Helvetica", 0, 400},
        {"Noto Sans", 0, 100}, {"Noto Sans", 0, 300}, {"Noto Sans", 0, 400},
        {"Noto Sans", 0, 500}, {"Noto Sans", 0, 600}, {"Noto Sans", 0, 700},
        {"Noto Sans", 0, 900}, {"Noto Sans", 0, 0},
        {"Arial Black", 0, 400},
        {NULL, 0, 0}
    };
    int bad = 0;
    for (int i = 0; t[i].name; i++) {
        char *f = getfile(t[i].name, t[i].flags, t[i].weight);
        int sl = f ? slant_of_file(f) : -2;
        printf("%-16s flags=%d w=%-4d slant=%-3d %s\n", t[i].name, t[i].flags,
               t[i].weight, sl, f ? f : "(null)");
        if (t[i].flags == 0 && sl > 0) {
            printf("  !! roman request returned slant %d\n", sl);
            bad++;
        }
        free(f);
    }
    printf("\nroman-request italic leaks: %d\n", bad);

    void *mgr = calloc(1, 0x200);
    const char *langs[] = {"english", "russian", "japanese", "thai", "korean", NULL};
    for (int i = 0; langs[i]; i++) {
        memset(mgr, 0, 0x200);
        strncpy((char *)mgr + 0x50, langs[i], 63);
        printf("foreign(%s) = %s\n", langs[i], foreign(mgr));
    }
    return bad ? 1 : 0;
}
