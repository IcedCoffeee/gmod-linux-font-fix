#include <ft2build.h>
#include FT_FREETYPE_H
#include <stdio.h>
static int has(FT_Face f, unsigned cp){ return FT_Get_Char_Index(f, cp) != 0; }
int main(int c,char**v){
  FT_Library lib; FT_Init_FreeType(&lib);
  FT_Face f;
  if (FT_New_Face(lib, v[1], 0, &f)) { printf("cannot load %s\n", v[1]); return 1; }
  printf("%-52s family=%-22s\n", v[1], f->family_name);
  unsigned cps[]={0x00E9,0x0100,0x0361,0x035C,0x0296,0x03B1,0x0416,0x044F,0x2014,0x20AC,0x4E00,0x3042};
  const char*names[]={"e-acute","A-macron","U+0361 lenny","U+035C lenny","U+0296 lenny","alpha","Cyrillic Zhe","Cyrillic ya","emdash","euro","CJK yi","kana a"};
  for(unsigned i=0;i<sizeof(cps)/sizeof(cps[0]);i++)
    printf("  %-16s U+%04X %s\n", names[i], cps[i], has(f,cps[i])?"yes":"NO");
  FT_Done_Face(f); FT_Done_FreeType(lib); return 0;
}
