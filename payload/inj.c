/*
 * Code appended to vguimatsurface_client.so by patch_gmod_fonts.py.
 *
 * It is linked once against the stock module's PLT and font functions (see
 * inj.ld); the patcher rewrites those call sites for whatever build it is
 * patching. Everything lives on the stack, so the payload needs no writable
 * data and can sit in the executable segment.
 *
 * Entry points:
 *   gmod_fontmatch      replaces the FcFontMatch call inside FontMatch().
 *   gmod_weight         replaces the 80/200 weight collapse in GetFontFileName().
 *   gmod_call_getfile   supplies the real weight to GetFontFileName().
 *   gmod_getfile_test   three-argument test entry used by docs/harnesses/.
 *   gmod_fontdata       replaces the font manager's font-data loader; asks the
 *                       loader's cache for a face-specific key.
 *   gmod_fontdata_key   builds that key (family, weight, flags) and calls the
 *                       real loader.
 */
typedef struct _FcPattern FcPattern;
typedef struct _FcConfig FcConfig;

#define HIDDEN __attribute__((visibility("hidden")))

/* 16 bytes, matches fontconfig's FcValue ABI (type + padding + union). */
typedef struct {
    int type;
    int pad;
    union {
        int i;
        unsigned int b;
        double d;
        const unsigned char *s;
        void *p;
    } u;
} FCValue;

extern FcPattern *FcFontMatch(FcConfig *, FcPattern *, int *) HIDDEN;
extern FcPattern *FcPatternCreate(void) HIDDEN;
extern void FcPatternDestroy(FcPattern *) HIDDEN;
extern int FcPatternAdd(FcPattern *, const char *, FCValue, int) HIDDEN;
extern int FcPatternGetString(const FcPattern *, const char *, int,
                              unsigned char **) HIDDEN;
extern int FcConfigSubstitute(FcConfig *, FcPattern *, int) HIDDEN;
extern void FcDefaultSubstitute(FcPattern *) HIDDEN;
extern void *dlopen(const char *, int) HIDDEN;
extern void *dlsym(void *, const char *) HIDDEN;

#define FC_RESULT_MATCH 0
#define FC_TYPE_INTEGER 1
#define FC_TYPE_STRING 3
#define FC_SLANT_ROMAN 0
#define FC_SLANT_ITALIC 100
#define FC_SLANT_OBLIQUE 110
#define FC_WEIGHT_NORMAL 80
#define FC_MATCH_PATTERN 0

typedef int (*getint_fn)(const FcPattern *, const char *, int, int *);

static getint_fn resolve_getint(void) {
    void *h = dlopen("libfontconfig.so.1", 0x1 | 0x4 | 0x100);
    if (!h) h = dlopen("libfontconfig.so.1", 0x1 | 0x100);
    if (!h) return 0;
    return (getint_fn)dlsym(h, "FcPatternGetInteger");
}

static FcPattern *retry_match(int weight, int slant) {
    FcPattern *p = FcPatternCreate();
    if (!p) return 0;
    FCValue v;
    v.type = FC_TYPE_STRING;
    v.pad = 0;
    v.u.s = (const unsigned char *)"sans-serif";
    FcPatternAdd(p, "family", v, 0);
    v.type = FC_TYPE_INTEGER;
    v.u.i = slant;
    FcPatternAdd(p, "slant", v, 0);
    v.u.i = weight;
    FcPatternAdd(p, "weight", v, 0);
    FcConfigSubstitute(0, p, FC_MATCH_PATTERN);
    FcDefaultSubstitute(p);
    int r = 0;
    FcPattern *m = FcFontMatch(0, p, &r);
    FcPatternDestroy(p);
    return m;
}

FcPattern *gmod_fontmatch(FcConfig *cfg, FcPattern *pat, int *res) {
    FcPattern *m = FcFontMatch(cfg, pat, res);
    if (!m) return m;

    getint_fn getint = resolve_getint();
    if (!getint) return m;

    int want = FC_SLANT_ROMAN;
    int got = FC_SLANT_ROMAN;
    if (getint(pat, "slant", 0, &want) != FC_RESULT_MATCH) return m;
    if (getint(m, "slant", 0, &got) != FC_RESULT_MATCH) got = FC_SLANT_ROMAN;
    if (want == got) return m;
    if (want == FC_SLANT_ITALIC && got == FC_SLANT_OBLIQUE) return m;

    int weight = FC_WEIGHT_NORMAL;
    getint(pat, "weight", 0, &weight);

    FcPattern *m2 = retry_match(weight, want);
    if (m2) {
        int g2 = FC_SLANT_ROMAN;
        if (getint(m2, "slant", 0, &g2) == FC_RESULT_MATCH &&
            (g2 == want ||
             (want == FC_SLANT_ITALIC && g2 == FC_SLANT_OBLIQUE))) {
            FcPatternDestroy(m);
            return m2;
        }
        FcPatternDestroy(m2);
    }
    return m;
}

/*
 * The surface module caches loaded font files. Two kinds of entries share the
 * cache:
 *
 *   - fonts registered by the engine or game (shipped faces, icon fonts) are
 *     inserted under the plain family name;
 *   - faces this patch resolves through Fontconfig are inserted under a key
 *     that also carries the weight and flags.
 *
 * Check the plain name first, or registered fonts are treated as unknown
 * families: Fontconfig substitutes a text face and symbol glyphs render as
 * letters. The face key is only used when the plain name is not registered,
 * so system families still get one file per weight/style while their sizes
 * share an entry.
 */
extern void *gmod_real_fontdata(const char *, int *, const char *);

static char *gmod_put_uint(char *p, unsigned int v) {
    char tmp[10];
    int n = 0;
    do {
        tmp[n++] = (char)('0' + v % 10);
        v /= 10;
    } while (v);
    while (n) *p++ = tmp[--n];
    return p;
}

__attribute__((used, visibility("hidden")))
void *gmod_fontdata_key(const char *name, int *size, const char *filename,
                        int weight, int flags) {
    if (!filename) {
        void *registered = gmod_real_fontdata(name, size, 0);
        if (registered) return registered;
    }

    char key[256];
    char *p = key;
    const char *n = name;
    while (*n && p < key + 200) *p++ = *n++;
    *p++ = '#';
    p = gmod_put_uint(p, (unsigned int)weight);
    *p++ = '#';
    p = gmod_put_uint(p, (unsigned int)flags);
    *p = 0;
    return gmod_real_fontdata(key, size, filename);
}

/* Installer marker (searched by install.sh). */
__attribute__((used, visibility("hidden")))
const char gmod_marker[] = "gmod-fontfix";

/* Linux stand-in for the Windows fallback face (Tahoma).  Referenced by the
 * patcher through the payload symbol table; never read from C. */
__attribute__((used, visibility("hidden")))
const char gmod_fallback_name[] = "DejaVu Sans";

/*
 * GDI lfWeight (0..1000) -> fontconfig weight.
 * 0 means FW_DONTCARE and maps to normal, as GDI does.
 */
__asm__(
    ".text\n"
    ".globl gmod_weight\n"
    ".type gmod_weight,@function\n"
    "gmod_weight:\n"
    "    test %eax,%eax\n"
    "    je 1f\n"
    "    mov 0x10(%rbp),%r10d\n"   /* weight pushed by gmod_call_getfile */
    "    test %r10d,%r10d\n"
    "    jle 2f\n"
    "    xor %r9d,%r9d\n"
    "    cmp $150,%r10d\n"
    "    jl 3f\n"
    "    mov $40,%r9d\n"
    "    cmp $250,%r10d\n"
    "    jl 3f\n"
    "    mov $50,%r9d\n"
    "    cmp $350,%r10d\n"
    "    jl 3f\n"
    "    mov $80,%r9d\n"
    "    cmp $450,%r10d\n"
    "    jl 3f\n"
    "    mov $100,%r9d\n"
    "    cmp $550,%r10d\n"
    "    jl 3f\n"
    "    mov $180,%r9d\n"
    "    cmp $650,%r10d\n"
    "    jl 3f\n"
    "    mov $200,%r9d\n"
    "    cmp $750,%r10d\n"
    "    jl 3f\n"
    "    mov $205,%r9d\n"
    "    cmp $850,%r10d\n"
    "    jl 3f\n"
    "    mov $210,%r9d\n"
    "3:  ret\n"
    "2:  mov $80,%r9d\n"
    "    ret\n"
    "1:  mov $200,%r9d\n"
    "    ret\n"
    ".size gmod_weight,.-gmod_weight\n"
    "\n"
    /* Called where CreateOrFindWin32Font calls GetFontFileName(). */
    ".globl gmod_call_getfile\n"
    ".type gmod_call_getfile,@function\n"
    "gmod_call_getfile:\n"
    "    mov -0x48(%rbp),%eax\n"    /* saved `weight` argument */
    "    push %rax\n"
    "    call gmod_getfontfile\n"
    "    add $8,%rsp\n"
    "    ret\n"
    ".size gmod_call_getfile,.-gmod_call_getfile\n"
    "\n"
    /* Test entry: char *gmod_getfile_test(const char*, int flags, int gdiWeight) */
    ".globl gmod_getfile_test\n"
    ".type gmod_getfile_test,@function\n"
    "gmod_getfile_test:\n"
    "    mov %edx,%eax\n"
    "    push %rax\n"
    "    call gmod_getfontfile\n"
    "    add $8,%rsp\n"
    "    ret\n"
    ".size gmod_getfile_test,.-gmod_getfile_test\n"
    "\n"
    /* Entry installed at font-manager+0x48.  The caller (CreateOrFindWin32Font)
     * has the weight at -0x48(%rbp) and the flags at 0x10(%rbp). */
    ".globl gmod_fontdata\n"
    ".type gmod_fontdata,@function\n"
    "gmod_fontdata:\n"
    "    mov -0x48(%rbp),%ecx\n"
    "    mov 0x10(%rbp),%r8d\n"
    "    jmp gmod_fontdata_key\n"
    ".size gmod_fontdata,.-gmod_fontdata\n"
);
