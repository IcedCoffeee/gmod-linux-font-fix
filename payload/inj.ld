/* Link addresses for the payload. The module symbols are the stock build's
 * PLT stubs and font functions; patch_gmod_fonts.py relocates every external
 * call for the module it is patching. The addresses only make the one-off
 * link succeed and are not an ABI. */
OUTPUT_FORMAT(elf64-x86-64)
SECTIONS {
  . = 0x24e1ee;
  .text : { *(.text*) *(.rodata*) }
  /DISCARD/ : { *(.eh_frame*) *(.comment*) *(.note*) *(.data*) *(.bss*) }
}
FcFontMatch = 0xf64b0;
FcPatternCreate = 0xf5fd0;
FcPatternDestroy = 0xf63b0;
FcPatternAdd = 0xf6330;
FcPatternGetString = 0xf5f90;
FcConfigSubstitute = 0xf6260;
FcDefaultSubstitute = 0xf5de0;
dlopen = 0xf6460;
dlsym = 0xf6640;
gmod_getfontfile = 0x1fa070;

gmod_real_fontdata = 0x10d950;
