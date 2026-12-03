/*
 * fontspy — LD_PRELOAD probe for Garry's Mod's Linux font path.
 *
 * Logs every Fontconfig query the game makes, and the face each query
 * resolves to. It changes no behaviour and links against nothing.
 *
 * Build:   cc -O2 -fPIC -shared -o fontspy.so fontspy.c
 * Use:     GMOD_ENABLE_LD_PRELOAD=1 LD_PRELOAD=/abs/path/fontspy.so \
 *          GMOD_FONTSPY_LOG=$HOME/gmod-fontspy.log %command%
 *
 * Default log path is $HOME/gmod-fontspy.log.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

typedef struct _FcPattern FcPattern;
typedef struct _FcConfig FcConfig;
typedef unsigned char FcChar8;

#define FC_FAMILY "family"
#define FC_STYLE  "style"
#define FC_FILE   "file"
#define FC_WEIGHT "weight"
#define FC_SLANT  "slant"
#define FC_SIZE   "size"

typedef int (*get_str_fn)(const FcPattern *, const char *, int, FcChar8 **);
typedef int (*get_int_fn)(const FcPattern *, const char *, int, int *);
typedef FcPattern *(*match_fn)(FcConfig *, FcPattern *, int *);

static get_str_fn p_get_str;
static get_int_fn p_get_int;
static match_fn p_match;
static int resolved;

static void resolve(void) {
    if (resolved) return;
    resolved = 1;
    /* vguimatsurface dlopens libfontconfig locally, so RTLD_NEXT/DEFAULT
       may not see it from a global preload.  Open it ourselves (the loader
       returns the existing copy) and bind against its handle. */
    void *h = dlopen("libfontconfig.so.1", RTLD_LAZY | RTLD_GLOBAL);
    if (!h) h = dlopen("libfontconfig.so", RTLD_LAZY | RTLD_GLOBAL);
    if (h) {
        p_match    = (match_fn)dlsym(h, "FcFontMatch");
        p_get_str  = (get_str_fn)dlsym(h, "FcPatternGetString");
        p_get_int  = (get_int_fn)dlsym(h, "FcPatternGetInteger");
    }
    if (!p_match)   p_match   = (match_fn)dlsym(RTLD_NEXT, "FcFontMatch");
    if (!p_get_str) p_get_str = (get_str_fn)dlsym(RTLD_NEXT, "FcPatternGetString");
    if (!p_get_int) p_get_int = (get_int_fn)dlsym(RTLD_NEXT, "FcPatternGetInteger");
}

static FILE *out(void) {
    static FILE *f;
    if (!f) {
        const char *p = getenv("GMOD_FONTSPY_LOG");
        if (!p) {
            const char *home = getenv("HOME");
            static char path[4096];
            if (home) snprintf(path, sizeof path, "%s/gmod-fontspy.log", home);
            else snprintf(path, sizeof path, "/tmp/gmod-fontspy.log");
            p = path;
        }
        f = fopen(p, "a");
        if (!f) f = stderr;
        else setvbuf(f, NULL, _IOLBF, 0);
    }
    return f;
}

FcPattern *FcFontMatch(FcConfig *cfg, FcPattern *pat, int *res) {
    resolve();
    if (!p_match) return 0;

    FcChar8 *qf = 0, *qf2 = 0;
    int qw = -1, qs = -1, qsz = -1;
    if (p_get_str) {
        p_get_str(pat, FC_FAMILY, 0, &qf);
        p_get_str(pat, FC_FAMILY, 1, &qf2);
    }
    if (p_get_int) {
        p_get_int(pat, FC_WEIGHT, 0, &qw);
        p_get_int(pat, FC_SLANT, 0, &qs);
        p_get_int(pat, FC_SIZE, 0, &qsz);
    }

    FcPattern *m = p_match(cfg, pat, res);

    FcChar8 *mf = 0, *ms = 0, *mfile = 0;
    int mw = -1, msl = -1;
    if (m && p_get_str) {
        p_get_str(m, FC_FAMILY, 0, &mf);
        p_get_str(m, FC_STYLE, 0, &ms);
        p_get_str(m, FC_FILE, 0, &mfile);
        p_get_int(m, FC_WEIGHT, 0, &mw);
        p_get_int(m, FC_SLANT, 0, &msl);
    }

    fprintf(out(), "pid=%d q=\"%s\"%s%s w=%d s=%d sz=%d -> \"%s\" \"%s\" w=%d s=%d %s\n",
            (int)getpid(),
            qf ? (char *)qf : "?",
            qf2 ? " alt=" : "", qf2 ? (char *)qf2 : "",
            qw, qs, qsz,
            mf ? (char *)mf : "?", ms ? (char *)ms : "?", mw, msl,
            mfile ? (char *)mfile : "(no file)");
    fflush(out());
    return m;
}
