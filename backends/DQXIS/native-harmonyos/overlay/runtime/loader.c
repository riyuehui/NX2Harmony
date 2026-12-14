/* Native ARM64 module loader. Guest images and generated metadata stay local. */
#include "runtime.h"
#include "totk_ui_lang.h"
#include "platform.h"
#include <dlfcn.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <fcntl.h>
#include <string.h>
#include <sys/mman.h>
#include "mprotect_stats.h"
#include <sys/stat.h>
#include <unistd.h>
#include <signal.h>
#include <sys/ucontext.h>
#include "host_os.h"   /* Mach VM / CommonCrypto / libkern on Darwin, their Linux / Android counterparts elsewhere */
#include "host_tp.h"
#include "game_data.h"
#include "code_guard.h"
#include "game_patches.h"
#include "game_version.h"
#include "frame_lag.h"
#include "guest_clock.h"
#include "crash_chain.h"
#include <errno.h>
#if TOTK_PINNED
#include "totk_pins.h"   /* scripts/make_pins_header.py from assets/expected-v1.4.3.json (android/Makefile) */
#endif
#if defined(__APPLE__)
pthread_key_t runtime_keys[8];   /* Linux / Android: host_tp.c */
#endif
#if defined(TOTK_GAME_UO)
/* runtime/uo_hle.c: Unicorn Overlord's own host answers (runtime_uo_override), asked here for every symbolic relocation
   before runtime_override and the shared chain. services.c's runtime_override names its game-specific hooks (Kirby's,
   Mario Kart World's) itself; for this game that file is outside the change's write scope, and relocate is the one place a
   guest import is bound, so asking the table here gives the same semantics: a name answered there wins, NULL leaves the
   name to runtime_override and the shared chain. */
void *runtime_uo_override(const char *name);
#endif
static uint64_t timer_calls, svc_calls;
_Noreturn void runtime_fail(const char *message) { fprintf(stderr,"[totk] FAIL: %s\n",message); exit(1); }
static void need(bool c,const char *m) { if(!c) runtime_fail(m); }
/* The three modules' tables (layout, symbols, relocations, gates) derived from the player's verified rewrites:
   runtime-tables.bin in the game data folder (game_data.h; scripts/prepare_runtime.py on a PC, the app's setup on the
   device), mapped at start. Nothing of them is compiled in, so one build of this program serves every player. Every count
   and offset is checked before use; each module's SHA-256 in the file binds it to its image (map_module). A pinned build
   (TOTK_PINNED: the Android 1.4.3 runtime) also refuses tables or modules other than the pinned ones, so a file made from
   other inputs is stopped here rather than misbehaving later. */
#ifdef TOTK_GAME_ZA
#define NM 2   /* Pokémon Legends: Z-A: main and sdk (no subsdk0) */
#elif defined(TOTK_GAME_UO)
/* Unicorn Overlord (Asia) 1.05: main and sdk, the load order of its NPDM (prepared/uo/game.tsv: no subsdk0, the game has
   no movie module), as the Z-A block above. gen_embed_ohos.py embeds the same two for --version uo262144. */
#define NM 2
#if TOTK_PINNED
#error "Unicorn Overlord is not pinned: the pinned table below holds Tears of the Kingdom's three 1.4.3 modules"
#endif
#elif defined(TOTK_GAME_MKW)
/* Mario Kart World 1.8.0: main, subsdk0 (movie), subsdk1 (nn::ecli / Mono), sdk, Horizon's and nxnative's load order
   (docs/review/sdk21-and-mono.md 5): runtime_symbol takes the first definition and module_inits runs DT_INIT in this
   order. subsdk1 must load: main binds nn::ecli::Allocate / Deallocate to it strongly (relocate, "strong import"). */
#define NM 4
#if TOTK_PINNED
#error "Mario Kart World is not pinned: the pinned table below holds Tears of the Kingdom's three 1.4.3 modules"
#endif
#else
#define NM 3
#endif
static Module modules[NM];
#if defined(TOTK_GAME_UO)
/* Each symbol's visibility (st_other & 3) from runtime-tables.bin's reserved byte (uo/prepare_runtime_uo.py writes it as
   mkw/prepare_runtime_mkw.py and ksa/prepare_runtime_ksa.py do). runtime.h's Symbol carries the field for the MKW and KSA
   builds only (the record's layout is shared and unchanged), so it is kept beside the modules here; the load-order binding
   below needs it: a hidden definition is not preempted, a default-visibility one is.
   module_interposed: references to a module's own exports bound to an earlier module's definition (load order), printed
   once after the relocation pass. */
static unsigned char *module_visibility[NM];
static unsigned module_interposed[NM];
#endif
static uint64_t probe_plt,probe_slot;   /* main's original PLT stub of nn::os::GetSystemTick and its GOT slot (probe) */
#define PROBE_PLT probe_plt
#define PROBE_SLOT probe_slot
typedef struct {char magic[8],version[8];uint32_t nmodule,format;uint64_t probe_plt,probe_slot,strings,strings_size,size;} TablesHeader;
typedef struct {char name[16],digest[72];uint64_t file_size,image_size,file_image_len,text_end,ro_off,data_off,patch_off,key_off,init,ctor_flag,init_array,init_size,symbols,relocs,gates;uint32_t nsym,nreloc,ngate,reserved;} TablesModule;
typedef struct {uint64_t value,size;uint32_t name;uint8_t defined,binding,type,reserved;} TablesSymbol;
_Static_assert(sizeof(TablesHeader)==64&&sizeof(TablesModule)==224&&sizeof(TablesSymbol)==24&&sizeof(Reloc)==24&&sizeof(Gate)==24,"runtime-tables.bin layout");
static int gate_order(const void *a,const void *b){uint64_t x=((const Gate *)a)->ret,y=((const Gate *)b)->ret;return (x>y)-(x<y);}
static int tables_range(uint64_t size,uint64_t off,uint64_t count,uint64_t each){return off%8==0&&off<=size&&count<=(size-off)/each;}
static void load_tables(void) {
 char path[4096];runtime_game_data_path("runtime-tables.bin",path,sizeof path);
 int fd=open(path,O_RDONLY|O_CLOEXEC);
 if(fd<0){fprintf(stderr,"[totk] %s: %s\n",path,strerror(errno));runtime_fail("game tables missing (the app's setup, build_android.py or build_app.py writes them)");}
 struct stat st;need(fstat(fd,&st)==0&&st.st_size>=(off_t)sizeof(TablesHeader)&&st.st_size<(1LL<<30),"game tables size");
 const uint8_t *b=mmap(NULL,(size_t)st.st_size,PROT_READ,MAP_PRIVATE,fd,0);close(fd);need(b!=MAP_FAILED,"map game tables");
 const TablesHeader *h=(const void *)b;uint64_t size=(uint64_t)st.st_size;
#ifdef TOTK_PIN_ANDROID_RUNTIME_TABLES_SHA256
 {char hex[65];host_sha256_hex(b,(size_t)size,hex);
  if(strcmp(hex,TOTK_PIN_ANDROID_RUNTIME_TABLES_SHA256)){fprintf(stderr,"[totk] %s: SHA-256 %s, pinned " TOTK_PIN_ANDROID_RUNTIME_TABLES_SHA256 "\n",path,hex);runtime_fail("game tables differ from the pinned 1.4.3 tables (run the app's setup again)");}}
#endif
 need(!memcmp(h->magic,"TOTKTAB1",8)&&h->format==2&&h->size==size,"game tables format");   /* format 2: the record carries image_size / file_image_len (FAR layout) */
 if(strncmp(h->version,TOTK_GAME_DIR,sizeof h->version)){fprintf(stderr,"[totk] game tables are for %.8s, this program for " TOTK_GAME_DIR "\n",h->version);runtime_fail("game tables of another game version");}
 need(h->nmodule==NM&&tables_range(size,sizeof *h,NM,sizeof(TablesModule))&&h->strings_size>0&&tables_range(size,h->strings,h->strings_size,1)&&!b[h->strings+h->strings_size-1],"game tables layout");
 const char *strings=(const char *)b+h->strings;
#if defined(TOTK_GAME_ZA) || defined(TOTK_GAME_UO)
 static const char *const names[NM]={"main","sdk"};
#elif defined(TOTK_GAME_MKW)
 static const char *const names[NM]={"main","subsdk0","subsdk1","sdk"};   /* mkw/prepare_runtime_mkw.py writes them in this order */
#else
 static const char *const names[NM]={"main","subsdk0","sdk"};
#endif

#if TOTK_PINNED
 static const char *const pinned[NM]={TOTK_PIN_ANDROID_REWRITTEN_SHA256_MAIN,TOTK_PIN_ANDROID_REWRITTEN_SHA256_SUBSDK0,TOTK_PIN_ANDROID_REWRITTEN_SHA256_SDK};
#endif
 for(unsigned i=0;i<NM;i++){
  const TablesModule *t=(const TablesModule *)(b+sizeof *h)+i;Module *m=&modules[i];
  need(!t->name[sizeof t->name-1]&&!strcmp(t->name,names[i])&&strnlen(t->digest,sizeof t->digest)==64,"game tables module");
#if TOTK_PINNED
  if(strcmp(t->digest,pinned[i])){fprintf(stderr,"[totk] game tables: %s %s, pinned %s\n",t->name,t->digest,pinned[i]);runtime_fail("game tables name a module other than the pinned 1.4.3 rewrite");}
#endif
  need(tables_range(size,t->symbols,t->nsym,sizeof(TablesSymbol))&&tables_range(size,t->relocs,t->nreloc,sizeof(Reloc))&&tables_range(size,t->gates,t->ngate,sizeof(Gate)),"game tables bounds");
  *m=(Module){.name=t->name,.digest=t->digest,.file_size=t->file_size,.image_size=t->image_size,.file_image_len=t->file_image_len,.text_end=t->text_end,.ro_off=t->ro_off,.data_off=t->data_off,.patch_off=t->patch_off,.key_off=t->key_off,
   .init=t->init,.ctor_flag=t->ctor_flag,.init_array=t->init_array,.init_size=t->init_size,.nsym=t->nsym,.relocs=(const Reloc *)(b+t->relocs),.nreloc=t->nreloc,
   .gates=(const Gate *)(b+t->gates),.ngate=t->ngate};
  Symbol *symbols=calloc(t->nsym?t->nsym:1,sizeof *symbols);need(symbols!=NULL,"game tables memory");
  const TablesSymbol *ts=(const TablesSymbol *)(b+t->symbols);
#if defined(TOTK_GAME_UO)
  unsigned char *visibility=malloc(t->nsym?t->nsym:1);need(visibility!=NULL,"game tables memory");
#endif
  for(unsigned k=0;k<t->nsym;k++){need(ts[k].name<h->strings_size,"game tables symbol name");
   symbols[k]=(Symbol){.name=strings+ts[k].name,.value=ts[k].value,.size=ts[k].size,.defined=ts[k].defined,.binding=ts[k].binding,.type=ts[k].type
#if defined(TOTK_GAME_MKW) || defined(TOTK_GAME_KSA) || defined(TOTK_GAME_DQXIS)   /* ksa/prepare_runtime_ksa.py writes it as mkw/prepare_runtime_mkw.py does; dqxis/prepare_runtime_dqxis.py the same */
    ,.visibility=ts[k].reserved&3
#endif
   };
#if defined(TOTK_GAME_UO)
   visibility[k]=ts[k].reserved&3;
#endif
  }
#if defined(TOTK_GAME_UO)
  module_visibility[i]=visibility;
#endif
  m->symbols=symbols;
  /* runtime_dispatch finds a gate by binary search: sorted here too, so tables from any writer work. */
  Gate *gates=malloc((t->ngate?t->ngate:1)*sizeof *gates);need(gates!=NULL,"game tables memory");
  memcpy(gates,b+t->gates,t->ngate*sizeof *gates);qsort(gates,t->ngate,sizeof *gates,gate_order);
  for(unsigned k=1;k<t->ngate;k++)need(gates[k].ret>gates[k-1].ret,"game tables: two gates with one return address");
  m->gates=gates;
 }
 probe_plt=h->probe_plt;probe_slot=h->probe_slot;
 fprintf(stderr,"[totk] game tables %s: %u modules,",path,NM);
 for(unsigned i=0;i<NM;i++)fprintf(stderr," %s %u",modules[i].name,modules[i].nreloc);
 fprintf(stderr," relocations\n");
}
static size_t page_up(size_t x) { return (x+0x3fff)&~(size_t)0x3fff; }
/* FAR（patch_nso.py）：补丁区在基址之前 FRONT 字节，patch_off 存的是补码，按 int64_t 读为负。补丁区长度由文件尺寸减
   文件中映像部分得到（NEAR 时 file_image_len == patch_off，与原算术一致）。模块的映射范围因此可能低于 base：
   module_lo / module_hi 是所有「地址是否属于本模块」判定的统一口径，m->size 仍只表示基址之上的跨度。
   FAR (patch_nso.py): the patch area sits FRONT bytes before the base; patch_off is stored two's-complement and reads
   negative as int64_t. The patch length is the file size minus the file's image part (under NEAR file_image_len ==
   patch_off, the previous arithmetic). A module's mapping can therefore start below base: module_lo / module_hi are
   the single criterion for "does this address belong to the module", m->size still being the extent above the base. */
__attribute__((unused)) static int module_far(const Module *m){return (int64_t)m->patch_off<0;}
__attribute__((unused)) static int64_t module_patch_off(const Module *m){return (int64_t)m->patch_off;}
__attribute__((unused)) static uint64_t module_patch_len(const Module *m){return m->file_size-m->file_image_len;}
__attribute__((unused)) static uint64_t module_lo(const Module *m){int64_t po=(int64_t)m->patch_off;return po<0?(uint64_t)((int64_t)(uintptr_t)m->base+po):(uintptr_t)m->base;}
__attribute__((unused)) static uint64_t module_hi(const Module *m){return (uintptr_t)m->base+m->size;}
static unsigned hash_name(const char *s) { unsigned h=2166136261u; for(;*s;s++)h=(h^(uint8_t)*s)*16777619u;return h; }
static void make_hash(Module *m) {
 unsigned cap=16;while(cap<m->nsym*2)cap<<=1;
 m->hash=calloc(cap,sizeof(unsigned));need(m->hash!=NULL,"symbol hash allocation");m->hash_mask=cap-1;
 for(unsigned i=1;i<m->nsym;i++)if(m->symbols[i].defined) {
  const char *s=m->symbols[i].name;unsigned p=hash_name(s)&m->hash_mask;
  while(m->hash[p]&&strcmp(s,m->symbols[m->hash[p]].name))p=(p+1)&m->hash_mask;
  if(!m->hash[p])m->hash[p]=i;
 }
}
static void *module_symbol(Module *m,const char *name) {
 unsigned p=hash_name(name)&m->hash_mask;
 while(m->hash[p]) {
  const Symbol *s=&m->symbols[m->hash[p]];
  if(!strcmp(name,s->name))return s->value<m->key_off?m->base+s->value:NULL;
  p=(p+1)&m->hash_mask;
 }
 return NULL;
}
void *runtime_symbol(const char *name) {
 for(unsigned i=0;i<NM;i++){void *p=module_symbol(&modules[i],name);if(p)return p;}
 return NULL;
}
#if defined(TOTK_GAME_MKW) || defined(TOTK_GAME_KSA) || defined(TOTK_GAME_UO) || defined(TOTK_GAME_DQXIS)
/* A symbol's visibility (st_other & 3): the record's own field for the MKW, KSA and DQXIS builds, the tables' reserved byte kept
   beside the modules for Unicorn Overlord (runtime.h's Symbol has no field there). */
static unsigned symbol_visibility(const Module *m,unsigned index) {
#if defined(TOTK_GAME_UO)
 return module_visibility[m-modules]?module_visibility[m-modules][index]:0;
#else
 return m->symbols[index].visibility;
#endif
}
/* The first definition in load order (main subsdk0 subsdk1 sdk) that another module can bind to: global or weak, default
   visibility. Horizon's rtld resolves a module's references to its own exports this way too (the ELF default), so
   Mario Kart World's main, which defines its own malloc / free / operator new / delete, also serves sdk's own calls to
   them: bound to sdk's copies, blocks from main's allocator reached sdk's free, and CentralHeap::Free stopped the game
   at nnmem_nlib_debug_break (mkw-p4-boot1). nxnative dm/host/loader.c resolve_sym, docs/reference/services.md "Global
   symbol resolution in load order" (Fire Emblem Engage's operator delete). Kirby Star Allies (main subsdk0 sdk): more
   than one module defines operator new / delete (the plain, array and nothrow forms), some nn::sf and libc++ inline
   functions and their _ZTI / _ZTS type info, which every module's references must reach in the first one, as on the
   console (nxnative resolves every game this way, dm/host/loader.c:416). Unicorn Overlord (main sdk, SDK 16.2.4): sdk has
   15,200 relocations naming its own exports (uo/prepare_runtime_uo.py writes the visibility for exactly this), of which the
   names main also exports are libc++ stream vtables / construction vtables and nn::os::SystemEvent's destructor, so the
   references go to main's copies as on the console. */
static void *global_symbol(const char *name) {
 for(unsigned i=0;i<NM;i++){Module *m=&modules[i];unsigned p=hash_name(name)&m->hash_mask;
  while(m->hash[p]){const Symbol *s=&m->symbols[m->hash[p]];
   if(!strcmp(name,s->name)){if(s->binding!=0&&symbol_visibility(m,m->hash[p])==0&&s->value<m->key_off)return m->base+s->value;break;}
   p=(p+1)&m->hash_mask;}
 }
 return NULL;
}
#endif
/* The module table is filled at start (load_tables, map_module) on the boot thread, while other threads (the companion's
   JNI poll on the second screen) may already ask for a base: until it is published they get NULL, as before any load. */
static int modules_published;
uint8_t *runtime_module_base(const char *name){if(!__atomic_load_n(&modules_published,__ATOMIC_ACQUIRE))return NULL;for(unsigned i=0;i<NM;i++)if(!strcmp(modules[i].name,name))return modules[i].base;return NULL;}
/* Is pc in a module's original code (not in the patch area, where rewritten windows and gates are)? Called from a signal
   handler (threads.c, asynchronous preemption): only reads the module table. */
int runtime_guest_code_pc(uint64_t pc){for(unsigned i=0;i<NM;i++){uint64_t b=(uintptr_t)modules[i].base;if(b&&pc>=b&&pc-b<modules[i].text_end)return 1;}return 0;}   /* BotW, and TOTK on Android */
/* Is pc in the game's own code (main), not in the SDK or other system modules? TOTK's preemption (threads.c) only
   switches threads there: the SDK's user-mode locks spin on cores the lock holder is expected to keep. */
int runtime_game_code_pc(uint64_t pc){for(unsigned i=0;i<NM;i++){uint64_t b=(uintptr_t)modules[i].base;if(b&&pc>=b&&pc-b<modules[i].text_end)return !strcmp(modules[i].name,"main");}return 0;}
/* RELRO in newer SDKs protects relocated data after linking. Keep permissions at
 * the guest's 4 KiB granularity. A Darwin 16 KiB page receives the union of its
 * four guest permissions, so protecting an edge never removes access from an
 * adjacent writable object. Whole interior pages are actually made read-only. */
static pthread_mutex_t module_permission_lock=PTHREAD_MUTEX_INITIALIZER;
static unsigned char *module_permissions[NM];
static unsigned module_page_permission(unsigned i,uint64_t off){
 Module *m=&modules[i];
 if(off<m->data_off)return off<page_up(m->text_end)?5:1;
 if(off>=m->key_off)return (!module_far(m)&&off>=m->patch_off)?5:1;   /* FAR：补丁区在基址之下，off>=key_off 不会是补丁区 | FAR: the patch area is below the base */
 return module_permissions[i]?module_permissions[i][(off-m->data_off)/4096]:3;
}
uint64_t runtime_module_permission(uint64_t address,uint64_t size,unsigned permission){
 if(address&4095)return 0xcc01;
 if(!size||(size&4095))return 0xca01;
 if(permission!=0&&permission!=1&&permission!=3)return 0xd801;
 for(unsigned i=0;i<NM;i++){
  Module *m=&modules[i];uint64_t base=(uintptr_t)m->base;
  if(address<base||address-base<m->data_off||address-base>=m->key_off||size>m->key_off-(address-base))continue;
  uint64_t off=address-base;
  pthread_mutex_lock(&module_permission_lock);
  if(!module_permissions[i]){size_t count=(m->key_off-m->data_off+4095)/4096;module_permissions[i]=malloc(count);need(module_permissions[i]!=NULL,"module permission table");memset(module_permissions[i],3,count);}
  for(uint64_t p=0;p<size/4096;p++)if(module_permissions[i][(off-m->data_off)/4096+p]&16){pthread_mutex_unlock(&module_permission_lock);return 0xd401;}
  memset(module_permissions[i]+(off-m->data_off)/4096,permission,size/4096);
  uint64_t lo=off&~0x3fffULL,hi=page_up(off+size);
  for(uint64_t page=lo;page<hi;page+=0x4000){
   unsigned combined=0;for(unsigned p=0;p<4;p++)combined|=module_page_permission(i,page+p*4096);
   int prot=(combined&1?PROT_READ:0)|(combined&2?PROT_WRITE:0);
   need(!(combined&4),"module permission overlaps executable page");
   need(runtime_mprotect(m->base+page,0x4000,prot,NVN_DIRTY_MP_MODULE)==0,"module data permission");
  }
  pthread_mutex_unlock(&module_permission_lock);
  fprintf(stderr,"[totk] %s data permission +%#llx size=%#llx perm=%u\n",m->name,(unsigned long long)off,(unsigned long long)size,permission);
  return 0;
 }
#if defined(TOTK_GAME_KSA) || defined(TOTK_GAME_UO) || defined(TOTK_GAME_DQXIS)
 /* Kirby Star Allies' main imports nn::os::SetMemoryPermission; Unicorn Overlord's SDK 16 makes the same SVC call for its
    own memory blocks, and DRAGON QUEST XI S's SDK 7.3.2 does the same for its heap and its 4.375 GB alias region. A range outside the modules is heap or alias memory, which services.c owns
    (runtime_guest_memory_permission: accepted as nxnative accepts it, dm/host/hle_svc.c:713-718). */
 return runtime_guest_memory_permission(address,size,permission);
#endif
 return 0xd401;
}
uint64_t runtime_module_lock_permission(uint64_t address,uint64_t size,unsigned mask,unsigned attribute){
 if(address&4095)return 0xcc01;
 if(!size||(size&4095))return 0xca01;
#if defined(TOTK_GAME_KSA) || defined(TOTK_GAME_UO) || defined(TOTK_GAME_DQXIS)
 /* Uncached (mask 8, attribute 0 or 8) on heap or mapped alias memory: services.c accepts it as nxnative accepts svc 0x02
    and 0x03 alike (dm/host/hle_svc.c:713), with one [RED] line; the SDK aborts on a failure. A range outside those two
    regions (UINT64_MAX) is answered as before. Kirby Star Allies and Unicorn Overlord both reach it (the same SVCs). */
 if(mask==8&&!(attribute&~8u)){uint64_t result=runtime_guest_memory_attribute(address,size,mask,attribute);if(result!=UINT64_MAX)return result;}
#endif
 /* The only module attribute used by the SDK is the irreversible RELRO lock. */
 if(mask!=16||attribute!=16)return 0xd801;
 for(unsigned i=0;i<NM;i++){
  Module *m=&modules[i];uint64_t start=(uintptr_t)m->base;
  if(address<start||address-start<m->data_off||address-start>=m->key_off||size>m->key_off-(address-start))continue;
  pthread_mutex_lock(&module_permission_lock);
  if(!module_permissions[i]){size_t count=(m->key_off-m->data_off+4095)/4096;module_permissions[i]=malloc(count);need(module_permissions[i]!=NULL,"module attribute table");memset(module_permissions[i],3,count);}
  size_t first=(address-start-m->data_off)/4096;
  for(uint64_t p=0;p<size/4096;p++)module_permissions[i][first+p]|=16;
  pthread_mutex_unlock(&module_permission_lock);return 0;
 }
 return 0xd401;
}
int runtime_module_query(uint64_t address,uint64_t *base,uint64_t *size,unsigned *state,unsigned *permission,unsigned *attribute){
 for(unsigned i=0;i<NM;i++){
  Module *m=&modules[i];uint64_t start=(uintptr_t)m->base;
  if(address<start||address-start>=m->key_off)continue;
  uint64_t off=(address-start)&~4095ULL,lo=off,hi=off+4096;
  pthread_mutex_lock(&module_permission_lock);
  unsigned perm=module_page_permission(i,off);int data=off>=m->data_off;
  uint64_t limit=data?m->data_off:0,end=data?m->key_off:m->data_off;
  while(lo>limit&&module_page_permission(i,lo-4096)==perm)lo-=4096;
  while(hi<end&&module_page_permission(i,hi)==perm)hi+=4096;
  pthread_mutex_unlock(&module_permission_lock);
  *base=start+lo;*size=hi-lo;*state=data?4:3;*permission=perm&7;*attribute=perm&16;return 1;
 }
 return 0;
}
void runtime_describe_address(uint64_t a,char *out,size_t n){for(unsigned i=0;i<NM;i++)if(a>=module_lo(&modules[i])&&a<module_hi(&modules[i])){snprintf(out,n,"%s+0x%llx",modules[i].name,(unsigned long long)(a-(uintptr_t)modules[i].base));return;}Dl_info di;if(dladdr((void *)(uintptr_t)a,&di)&&di.dli_sname){snprintf(out,n,"%s+0x%llx",di.dli_sname,(unsigned long long)(a-(uintptr_t)di.dli_saddr));return;}snprintf(out,n,"0x%llx",(unsigned long long)a);}
/* Guest frame-pointer chain. Guest threads run on guest stacks (not the host pthread stack), so frames are read with
   host_safe_read (a bad pointer ends the walk instead of faulting); the chain must grow upwards. */
void runtime_trace_guest(uint64_t fp,uint64_t lr) {
 for(unsigned n=0;n<16;n++) {
  for(unsigned i=0;i<NM;i++)if(lr>=module_lo(&modules[i])&&lr<module_hi(&modules[i]))fprintf(stderr,"[totk] caller %s+0x%llx\n",modules[i].name,(unsigned long long)(lr-(uintptr_t)modules[i].base));
  if(!fp||fp%8)break;uint64_t f[2];
  if(!host_safe_read(fp,f,16))break;
  lr=f[1];if(f[0]<=fp||f[0]-fp>(64u<<20))break;fp=f[0];
 }
}
static void *required(const char *name) { void *p=runtime_symbol(name);if(!p){fprintf(stderr,"missing %s\n",name);runtime_fail("required symbol");}return p; }
/* The rewriter reads the host thread's slot base through a different register for Darwin (tpidrro_el0) and for
   Linux / Android (tpidr_el0, third_party/d2r/hostreg.py; DM_HOST_TP=tpidr_el0). An image made for the other one
   would read a meaningless base, so refuse it: its patch area must not contain the other register's mrs. */
__attribute__((unused)) static void check_host_register(const Module *m) {
#if defined(__APPLE__)
 const uint32_t ours=0xD53BD060u,theirs=0xD53BD040u;
#else
 const uint32_t ours=0xD53BD040u,theirs=0xD53BD060u;
#endif
 unsigned n_ours=0;
 /* 按补丁区自身的跨度扫描：FAR 时它在基址之前（patch_off 为负），文件偏移不能当内存偏移用。NEAR 时 plen 与原来一致。
    Scan the patch area by its own extent: under FAR it precedes the base (patch_off negative), so a file offset cannot
    serve as a memory offset. Under NEAR plen covers exactly what the old loop did. */
 const int64_t po=module_patch_off(m);const int64_t pend=po+(int64_t)module_patch_len(m);
 for(int64_t o=po;o+4<=pend;o+=4){uint32_t w;memcpy(&w,m->base+o,4);
  if((w&~31u)==theirs)runtime_fail("module was rewritten for another host OS (thread-pointer register); rewrite it for this one");
  if((w&~31u)==ours)n_ours++;}
 need(n_ours>0,"rewritten module reads no thread slots");
}
#if TARGET_OS_IPHONE
/* iOS: code written into memory at run time cannot execute, so ios/tools/gen_embed.py compiles each rewritten image into
   this executable: the text (with the game patches already applied on the Mac, TOTK_EXPORT_IOS) and the patch area go
   into the r-x segment __TOTKX, everything between them (rodata, data, bss, key page) into the rw segment __TOTK<name>W.
   Here one contiguous range is reserved and the three parts are vm_remap'ed back to their original relative offsets:
   code pages shared with the signed executable (copy=FALSE, r-x), the data part copy-on-write. Main's extra private
   page after the image (real-time frame step) stays plain zero-filled memory from the reservation. */
#include <mach-o/getsect.h>
#include <mach-o/ldsyms.h>
#include "ios_embed.h"
static void remap_at(Module *m,uintptr_t to,const void *from,size_t size,boolean_t copy,vm_prot_t need_prot) {
 mach_vm_address_t a=to;vm_prot_t cur=0,max=0;
 kern_return_t kr=mach_vm_remap(mach_task_self(),&a,size,0,VM_FLAGS_FIXED|VM_FLAGS_OVERWRITE,mach_task_self(),(uintptr_t)from,copy,&cur,&max,VM_INHERIT_NONE);
 if(kr!=KERN_SUCCESS||a!=to){fprintf(stderr,"[totk] %s vm_remap %p -> %#lx (%#zx bytes) failed: %d\n",m->name,from,(unsigned long)to,size,kr);runtime_fail("remap embedded module");}
 need((cur&need_prot)==need_prot,"embedded module permissions after remap");
}
static void digest_hex(const void *p,size_t n,char hex[65]){unsigned char d[32];CC_SHA256(p,(CC_LONG)n,d);for(unsigned i=0;i<32;i++)snprintf(hex+i*2,3,"%02x",d[i]);}
static void map_module(Module *m,const char *dir) {
 (void)dir;
 /* iOS 的嵌入路径未携带 FAR 布局（补丁区在基址之前）：宁可停下也不误映。DQXIS 只走 TOTK_OHOS 与通用 mmap 路径。
    The iOS embed path does not carry the FAR layout (patch area before the base): stop rather than map it wrongly. */
 need(!module_far(m),"FAR layout (patch area before the base) is not carried by the iOS embed path");
 const IosEmbed *e=NULL;for(unsigned i=0;i<sizeof(ios_embed)/sizeof(*ios_embed);i++)if(!strcmp(ios_embed[i].name,m->name))e=&ios_embed[i];
 need(e!=NULL,"module missing from ios_embed.h");
 char sx0[17],sx1[17],sw[17];snprintf(sx0,sizeof sx0,"__%sx0",m->name);snprintf(sx1,sizeof sx1,"__%sx1",m->name);snprintf(sw,sizeof sw,"__TOTK%sW",m->name);
 unsigned long z0=0,zw=0,z1=0;
 const uint8_t *x0=getsectiondata(&_mh_execute_header,"__TOTKX",sx0,&z0),*w=getsectiondata(&_mh_execute_header,sw,"__img",&zw),*x1=getsectiondata(&_mh_execute_header,"__TOTKX",sx1,&z1);
 need(x0&&w&&x1,"embedded module sections missing");
 need(z0==page_up(m->text_end)&&z0+zw==m->patch_off&&m->patch_off+z1==page_up(m->file_size),"embedded module layout");
 need(!((uintptr_t)x0&0x3fff)&&!((uintptr_t)w&0x3fff)&&!((uintptr_t)x1&0x3fff),"embedded sections not 16 KiB aligned");
 char hex[65];
 digest_hex(x0,z0,hex);need(!strcmp(hex,e->x0),"embedded text SHA256 differs from the exported patched text");
 digest_hex(w,zw,hex);need(!strcmp(hex,e->w),"embedded data SHA256 differs from verified rewrite");
 digest_hex(x1,z1,hex);need(!strcmp(hex,e->x1),"embedded patch area SHA256 differs from verified rewrite");
 m->size=page_up(m->file_size)+(!strcmp(m->name,"main")?0x4000:0);
 mach_vm_address_t base=0;need(mach_vm_allocate(mach_task_self(),&base,m->size,VM_FLAGS_ANYWHERE)==KERN_SUCCESS,"reserve module range");
 remap_at(m,base,x0,z0,FALSE,VM_PROT_READ|VM_PROT_EXECUTE);
 remap_at(m,base+z0,w,zw,TRUE,VM_PROT_READ|VM_PROT_WRITE);
 remap_at(m,base+m->patch_off,x1,z1,FALSE,VM_PROT_READ|VM_PROT_EXECUTE);
 m->base=(uint8_t *)(uintptr_t)base;
 need(m->key_off%0x4000==0&&m->key_off+0x4000<=m->patch_off&&m->patch_off<m->size,"key and patch layout");
 uint64_t *key=(void *)(m->base+m->key_off);
 for(unsigned i=0;i<8;i++)key[i]=runtime_keys[i]*8;
 make_hash(m);
 fprintf(stderr,"[totk] mapped embedded %s at %p size=%zu symbols=%u\n",m->name,m->base,m->size,m->nsym);
}
#elif defined(TOTK_OHOS)
/* HarmonyOS, like iOS, executes code only from signed files. native-harmonyos/gen_embed_ohos.py links each rewritten module
   into libtotk_guest.so (signed with the app): a linker script puts the patched text (x0, r-x; the game patches applied
   at build by native-harmonyos/tools/export_text.c, as TOTK_EXPORT_IOS does for iOS), the data part (w: rodata, data, bss,
   key page; rw-, copy-on-write) and the patch area (x1, r-x) at their original offsets from the module base, and main's
   private page (tail, rw-) after its image, so the library's mapping is the module: nothing is remapped. The library's
   table gives each part's address and SHA-256 and the full verified image's SHA-256, which must be the one these tables
   were made for (m->digest, scripts/prepare_runtime.py). */
typedef struct { char name[16]; const uint8_t *base, *w, *x1, *tail; uint64_t x0_size, w_size, x1_size, tail_size; char dx0[65], dw[65], dx1[65], dimage[65]; } TotkGuestModule;
static const TotkGuestModule *guest_modules;
static void map_module(Module *m,const char *dir) {
 (void)dir;
 if(!guest_modules){
  const char *lib=getenv("TOTK_GUEST_LIB");if(!lib||!*lib)lib="libtotk_guest.so";
  void *h=dlopen(lib,RTLD_NOW|RTLD_LOCAL);
  if(!h){fprintf(stderr,"[totk] dlopen %s: %s\n",lib,dlerror());runtime_fail("open the signed guest library (libtotk_guest.so)");}
  guest_modules=dlsym(h,"totk_guest_modules");need(guest_modules!=NULL,"guest library has no module table");
 }
 const TotkGuestModule *e=NULL;for(unsigned i=0;i<NM;i++)if(!strcmp(guest_modules[i].name,m->name))e=&guest_modules[i];
 need(e!=NULL,"module missing from libtotk_guest.so");
 need(!strcmp(e->dimage,m->digest),"libtotk_guest.so was built from another rewrite than runtime-tables.bin");
  /* FAR：.so 里补丁区（x1）在基址之前 FRONT，text（x0）在基址，w 覆盖 rodata+data+bss+键页直到 image_size，tail 接在其后。
     NEAR：x0+w 到 patch_off，x1 接在其后到 page_up(file_size)。 */
  /* FAR: in the .so the patch area (x1) is FRONT before the base, text (x0) at the base, w covers rodata+data+bss+key
     page up to image_size, tail after it. NEAR: x0+w up to patch_off, x1 following it to page_up(file_size). */
  const int64_t po=module_patch_off(m);const uint64_t plen=module_patch_len(m);
  const uint64_t img=module_far(m)?m->image_size:m->file_size;
  m->size=page_up(img)+(!strcmp(m->name,"main")?0x4000:0);
  if(module_far(m)){
   need(e->x0_size==page_up(m->text_end)&&e->x0_size+e->w_size==m->image_size&&e->x1_size==page_up(plen)&&
        e->tail_size==m->size-page_up(m->image_size),"embedded module layout (FAR)");
   need(!((uintptr_t)e->base&0x3fff)&&e->w==e->base+e->x0_size&&e->x1==e->base+po&&(!e->tail_size||e->tail==e->base+m->image_size),
        "embedded module parts are not at their module offsets (FAR)");
  }else{
   need(e->x0_size==page_up(m->text_end)&&e->x0_size+e->w_size==m->patch_off&&m->patch_off+e->x1_size==page_up(m->file_size)&&
        e->tail_size==m->size-page_up(m->file_size),"embedded module layout");
   need(!((uintptr_t)e->base&0x3fff)&&e->w==e->base+e->x0_size&&e->x1==e->base+m->patch_off&&(!e->tail_size||e->tail==e->base+page_up(m->file_size)),
        "embedded module parts are not at their module offsets");
  }
 char hex[65];
 host_sha256_hex(e->base,e->x0_size,hex);need(!strcmp(hex,e->dx0),"embedded text SHA256 differs from the exported patched text");
 host_sha256_hex(e->w,e->w_size,hex);need(!strcmp(hex,e->dw),"embedded data SHA256 differs from verified rewrite");
 host_sha256_hex(e->x1,e->x1_size,hex);need(!strcmp(hex,e->dx1),"embedded patch area SHA256 differs from verified rewrite");
  m->base=(uint8_t *)(uintptr_t)e->base;
  need(m->key_off%0x4000==0,"key page alignment");
  if(module_far(m))need(m->key_off+0x4000==m->image_size&&po+(int64_t)page_up(plen)<=0,"key and patch layout (FAR)");
  else need(m->key_off+0x4000<=m->patch_off&&m->patch_off<m->size,"key and patch layout");
  check_host_register(m);
 uint64_t *key=(void *)(m->base+m->key_off);
 for(unsigned i=0;i<8;i++)key[i]=runtime_slot_off[i];
 make_hash(m);
 fprintf(stderr,"[totk] mapped embedded %s at %p size=%zu symbols=%u\n",m->name,m->base,m->size,m->nsym);
}
#else
static void map_module(Module *m,const char *dir) {
 char path[4096];need(snprintf(path,sizeof(path),"%s/%s.patched.bin",dir,m->name)<(int)sizeof(path),"image path");
 FILE *f=fopen(path,"rb");need(f!=NULL,"open patched module");
 struct stat st;need(fstat(fileno(f),&st)==0&&(size_t)st.st_size==m->file_size,"patched module size");
 /* The main module gets one private, writable page after its rewritten image. The
    real-time frame-step patch reads its two floats from this page via ADRP. */
  /* FAR：文件是「映像部分 + 补丁区」两段，内存里补丁区在基址之前 FRONT，所以先预留 FRONT + size，再把两段分别读入；
     SHA-256 按文件顺序流式算（映像部分 + 补丁区），与对整文件哈希同值。NEAR 时 below=0、一次读入，与原行为一致。
     FAR: the file is an image part followed by the patch area, while in memory the patch area is FRONT before the base,
     so reserve FRONT + size and read the two parts separately; the SHA-256 is streamed in file order (image part then
     patch area), the same value as hashing the whole file. Under NEAR below=0 and one read, as before. */
  const int64_t po=module_patch_off(m);const uint64_t plen=module_patch_len(m),fil=m->file_image_len;
  const uint64_t img=module_far(m)?m->image_size:m->file_size;
  const size_t below=module_far(m)?(size_t)(-po):0;
  m->size=page_up(img)+(!strcmp(m->name,"main")?0x4000:0);
  uint8_t *res=mmap(NULL,below+m->size,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);
  need(res!=MAP_FAILED,"map module");m->base=res+below;
  if(module_far(m)){need(fread(m->base,1,fil,f)==fil,"read image part");need(fread(m->base+po,1,plen,f)==plen,"read patch area");}
  else need(fread(m->base,1,m->file_size,f)==m->file_size,"read image");
  fclose(f);
  char hex[65];{host_sha256_ctx c;unsigned char d[32];host_sha256_init(&c);host_sha256_update(&c,m->base,fil);
   host_sha256_update(&c,m->base+po,plen);host_sha256_final(&c,d);for(unsigned i=0;i<32;i++)snprintf(hex+i*2,3,"%02x",d[i]);}
  need(!strcmp(hex,m->digest),"image SHA256 differs from verified rewrite");
  need(m->key_off%0x4000==0,"key page alignment");
  if(module_far(m))need(m->key_off+0x4000==m->image_size&&po+(int64_t)page_up(plen)<=0,"key and patch layout (FAR)");
  else need(m->key_off+0x4000<=m->patch_off&&m->patch_off<m->size,"key and patch layout");
 check_host_register(m);
 uint64_t *key=(void *)(m->base+m->key_off);
#if defined(__APPLE__)
 for(unsigned i=0;i<8;i++)key[i]=runtime_keys[i]*8;
#else
 for(unsigned i=0;i<8;i++)key[i]=runtime_slot_off[i];
#endif
 make_hash(m);
 fprintf(stderr,"[totk] mapped %s size=%zu symbols=%u\n",m->name,m->size,m->nsym);
}
/* TOTK_EXPORT_IOS=<dir>: after the game patches, write each module's text [0, page_up(TEXT_END)) for ios/tools/gen_embed.py.
   Relocations never reach the text (they start at DATA_OFF), so the exported bytes differ from the verified image only at
   the patch sites; the count is printed and checked by the generator. */
static void export_ios_text(const char *rewritten,const char *out) {
 for(unsigned i=0;i<NM;i++){Module *m=&modules[i];char path[4096];size_t n=page_up(m->text_end);
  need(snprintf(path,sizeof path,"%s/%s.patched.bin",rewritten,m->name)<(int)sizeof path,"image path");
  FILE *f=fopen(path,"rb");need(f!=NULL,"open patched module");uint8_t *orig=malloc(n);need(orig&&fread(orig,1,n,f)==n,"read original text");fclose(f);
  unsigned diff=0;for(size_t k=0;k<n;k+=4)if(memcmp(orig+k,m->base+k,4))diff++;free(orig);
  need(snprintf(path,sizeof path,"%s/%s.x0.bin",out,m->name)<(int)sizeof path,"export path");
  f=fopen(path,"wb");need(f&&fwrite(m->base,1,n,f)==n&&fclose(f)==0,"write exported text");
  printf("%s text_bytes=%zu patched_words=%u\n",m->name,n,diff);}
}
#endif
#if defined(TOTK_GAME_KSA) || defined(TOTK_GAME_DQXIS)
/* Kirby Star Allies' boot log (memory-input finding 9): the imports of main and subsdk0 in nn::hid, nn::fs, nn::account and
   movie:: that no host override answered, so relocate bound them to the SDK's own code (sdk's, or subsdk0's movie
   library), whose client code may reach a service this runtime does not serve. Noted per import (a GLOB_DAT and a
   JUMP_SLOT of one import count once) and listed once after the relocation pass;    names and module offsets only. DRAGON QUEST XI S keeps the same note: its profile lists the service gaps (ec, oe, pctl,
   album, friends, fs) this pass is how they are found on the device. */
typedef struct {unsigned module,symbol,to;uint64_t off;} SdkImport;
static SdkImport *sdk_imports;static unsigned nsdk_imports,sdk_imports_cap;
static void note_sdk_import(const Module *m,unsigned symbol,uintptr_t target){
 static const char *const watched[]={"_ZN2nn3hid","_ZNK2nn3hid","_ZN2nn2fs","_ZNK2nn2fs","_ZN2nn7account","_ZNK2nn7account","_ZN5movie","_ZNK5movie"};
 if(strcmp(m->name,"main")&&strcmp(m->name,"subsdk0"))return;
 const char *name=m->symbols[symbol].name;int hit=0;
 for(size_t i=0;i<sizeof watched/sizeof *watched&&!hit;i++)hit=!strncmp(name,watched[i],strlen(watched[i]));
#if defined(TOTK_GAME_DQXIS)
 /* DRAGON QUEST XI S reaches the network and the console identity through Unreal's online subsystem (nnMain ->
    nn::nifm::Initialize -> sm "nifm:u" on the second boot). The same note widened to those namespaces, so the SDK 7.3.2
    manglings this host has to answer are read from the device instead of guessed: offline_host.c was written for SDK 20-22
    and Wonder, and Unicorn Overlord already found two of its names mangled differently on an older SDK (uo_hle.c:373). */
 static const char *const more[]={"_ZN2nn4nifm","_ZN2nn6socket","_ZN2nn3ssl","_ZN2nn4bcat","_ZN2nn3ldn","_ZN2nn7friends","_ZN2nn5prepo","_ZN2nn3ngc","_ZN2nn3nsd","_ZN2nn8settings","_ZN2nn2oe","_ZN2nn6crypto","_ZN2nn3err","nnsocket"};
 for(size_t i=0;i<sizeof more/sizeof *more&&!hit;i++)hit=!strncmp(name,more[i],strlen(more[i]));
#endif
 if(!hit)return;
 unsigned to=NM;for(unsigned i=0;i<NM;i++){uintptr_t b=(uintptr_t)modules[i].base;if(b&&target>=b&&target-b<modules[i].text_end)to=i;}
 if(to==NM||!strcmp(modules[to].name,"main"))return;   /* not the SDK's code (data, or the game's own) */
 unsigned mi=(unsigned)(m-modules);
 for(unsigned i=0;i<nsdk_imports;i++)if(sdk_imports[i].module==mi&&sdk_imports[i].symbol==symbol)return;
 if(nsdk_imports==sdk_imports_cap){unsigned cap=sdk_imports_cap?sdk_imports_cap*2:64;SdkImport *p=realloc(sdk_imports,cap*sizeof *p);need(p!=NULL,"import note memory");sdk_imports=p;sdk_imports_cap=cap;}
 sdk_imports[nsdk_imports++]=(SdkImport){mi,symbol,to,target-(uintptr_t)modules[to].base};
}
static void list_sdk_imports(void){
 const char *scope="nn::hid / nn::fs / nn::account / movie::";
#if defined(TOTK_GAME_DQXIS)
 scope="nn::hid / fs / account / movie / nifm / socket / ssl / bcat / ldn / friends / prepo / ngc / nsd / settings / oe / crypto / err";
#endif
 fprintf(stderr,"[totk] %s%s imports of main and subsdk0 bound to the SDK's own code (no host override): %u\n",nsdk_imports?"[RED] ":"",scope,nsdk_imports);
 for(unsigned i=0;i<nsdk_imports;i++){const SdkImport *e=&sdk_imports[i];
  fprintf(stderr,"[totk]   %s %s -> %s+%#llx\n",modules[e->module].name,modules[e->module].symbols[e->symbol].name,modules[e->to].name,(unsigned long long)e->off);}
 free(sdk_imports);sdk_imports=NULL;nsdk_imports=sdk_imports_cap=0;
}
#endif
static void relocate(Module *m) {
 for(unsigned i=0;i<m->nreloc;i++) {
  const Reloc *r=&m->relocs[i];
  need(r->where>=m->data_off&&r->where+8<=m->key_off&&r->symbol<m->nsym,"relocation bounds");
  uintptr_t v;
  if(r->kind==1027) { need(r->addend>=0&&(uint64_t)r->addend<m->key_off,"relative addend");v=(uintptr_t)m->base+r->addend;m->relative++; }
  else {
   need(r->kind==257||r->kind==1025||r->kind==1026,"relocation kind");
   const Symbol *s=&m->symbols[r->symbol];void *p=r->kind==1026?runtime_observer(s->name):NULL;
#if defined(TOTK_GAME_UO)
   if(!p)p=runtime_uo_override(s->name);   /* the game's own answers first (runtime/uo_hle.c) */
#endif
   if(!p)p=runtime_override(s->name);
   if(p)p=runtime_hle_wrap_named(p,s->name);   /* host replacements run on the thread's host stack */
#if defined(TOTK_GAME_KSA) || defined(TOTK_GAME_DQXIS)
   int host=p!=NULL;   /* answered by an observer or override (list_sdk_imports) */
#endif
#if defined(TOTK_GAME_MKW) || defined(TOTK_GAME_KSA) || defined(TOTK_GAME_UO) || defined(TOTK_GAME_DQXIS)
   if(!p&&s->defined&&s->value<m->key_off){uint8_t *self=m->base+s->value;   /* local / hidden: itself; else load order */
    p=s->binding==0||symbol_visibility(m,r->symbol)!=0?NULL:global_symbol(s->name);if(!p)p=self;
    else if((uint8_t *)p!=self){
#if defined(TOTK_GAME_UO)
     module_interposed[m-modules]++;
#else
     m->interposed++;
#endif
    }}
   else
#endif
   if(!p)p=s->defined?(s->value<m->key_off?m->base+s->value:NULL):runtime_symbol(s->name);
   if(!p&&s->binding!=2){fprintf(stderr,"%s unresolved %s\n",m->name,s->name);runtime_fail("strong import unresolved");}
   if(!p)m->weak++;
   if(p&&!s->defined)m->cross++;
#if defined(TOTK_GAME_KSA) || defined(TOTK_GAME_DQXIS)
   if(!host&&p&&!s->defined)note_sdk_import(m,r->symbol,(uintptr_t)p);
#endif
   v=(uintptr_t)p+(r->kind==1026?0:r->addend);m->symbolic++;
  }
  memcpy(m->base+r->where,&v,8);
 }
}
static void verify_identity(int negative) {
 unsigned checked=0;void *original=required("nnMain");
 for(unsigned i=0;i<NM;i++)for(unsigned j=0;j<modules[i].nreloc;j++) {
  Module *m=&modules[i];const Reloc *r=&m->relocs[j];
  if(r->kind==1027||r->kind==1026||strcmp(m->symbols[r->symbol].name,"nnMain"))continue;
  uintptr_t actual;memcpy(&actual,m->base+r->where,8);
  if(negative){actual=(uintptr_t)runtime_observer("nnMain");memcpy(m->base+r->where,&actual,8);}
  need(actual==(uintptr_t)original,"guest nnMain address identity changed");checked++;
 }
 need(checked>0,"nnMain identity reference missing");
}
static void seal(Module *m) {
 size_t rx=page_up(m->text_end),ro_end=m->data_off&~(size_t)0x3fff;
 need(rx<=ro_end,"text/data overlap");
#if TARGET_OS_IPHONE || defined(TOTK_OHOS)
 if(ro_end>rx)need(runtime_mprotect(m->base+rx,ro_end-rx,PROT_READ,NVN_DIRTY_MP_MODULE)==0,"rodata R");   /* code parts are already r-x shared pages */
 need(runtime_mprotect(m->base+m->key_off,0x4000,PROT_READ,NVN_DIRTY_MP_MODULE)==0,"key page R");
 return;
#endif
 need(runtime_mprotect(m->base,rx,PROT_READ|PROT_EXEC,NVN_DIRTY_MP_MODULE)==0,"text RX");
 if(ro_end>rx)need(runtime_mprotect(m->base+rx,ro_end-rx,PROT_READ,NVN_DIRTY_MP_MODULE)==0,"rodata R");
 need(runtime_mprotect(m->base+m->key_off,0x4000,PROT_READ,NVN_DIRTY_MP_MODULE)==0,"key page R");
  /* 补丁区按自身跳度：FAR 时在基址之前（po 为负）；NEAR 时 page_up(plen) == page_up(file_size)-patch_off，范围不变。
     The patch area by its own extent: under FAR before the base (po negative); under NEAR page_up(plen) equals
     page_up(file_size) - patch_off, so the range is unchanged. */
  const int64_t po=module_patch_off(m);const size_t psz=(size_t)page_up(module_patch_len(m));
  need(runtime_mprotect(m->base+po,psz,PROT_READ|PROT_EXEC,NVN_DIRTY_MP_MODULE)==0,"patch RX");
  host_icache_flush(m->base,rx);host_icache_flush(m->base+po,psz);
}
/* off 是相对基址的有符号偏移：FAR 时补丁区与它前面的空洞为负。空洞在 OHOS 下是同一个 r-x 加载段里的文件补零（r-x），
   在通用 mmap 路径下是匿名预留（rw-）。m->size 只覆盖基址之上，check_permissions 从 module_lo 起扫。
   off is a signed offset from the base: under FAR the patch area and the gap before it are negative. The gap is file
   zero padding inside the same r-x load segment under OHOS (r-x), anonymous reservation in the generic mmap path (rw-).
   m->size covers only above the base; check_permissions starts at module_lo. */
static unsigned expected_protection(const Module *m,int64_t off) {
  const int64_t po=module_patch_off(m);
  const uint64_t img=module_far(m)?m->image_size:m->file_size;
  if(off<0){
   if(off>=po&&off<po+(int64_t)page_up(module_patch_len(m)))return PROT_READ|PROT_EXEC;
#if defined(TOTK_OHOS)
   return PROT_READ|PROT_EXEC;
#else
   return PROT_READ|PROT_WRITE;
#endif
  }
  if(off>=(int64_t)page_up(img))return PROT_READ|PROT_WRITE;
  if(off<(int64_t)page_up(m->text_end))return PROT_READ|PROT_EXEC;
  if(!module_far(m)&&off>=(int64_t)m->patch_off)return PROT_READ|PROT_EXEC;
  if(off<(int64_t)(m->data_off&~0x3fffULL)||off==(int64_t)m->key_off)return PROT_READ;
  return PROT_READ|PROT_WRITE;
}
#if defined(__APPLE__)
static void check_permissions(Module *m) {
  mach_vm_address_t a=module_lo(m),end=(uintptr_t)m->base+m->size;
 while(a<end) {
  mach_vm_size_t size=0;vm_region_basic_info_data_64_t info;mach_msg_type_number_t count=VM_REGION_BASIC_INFO_COUNT_64;mach_port_t obj=0;
  mach_vm_address_t requested=a;
  need(mach_vm_region(mach_task_self(),&a,&size,VM_REGION_BASIC_INFO_64,(vm_region_info_t)&info,&count,&obj)==KERN_SUCCESS&&a==requested&&size>0,"mapped region query");
  if(obj)mach_port_deallocate(mach_task_self(),obj);
  int64_t off=(int64_t)(a-(uintptr_t)m->base);
  vm_prot_t expected=(vm_prot_t)expected_protection(m,off);
  need(info.protection==expected,"module permission mismatch");a+=size;
 }
}
#else
/* Linux merges neighbouring mappings with equal permissions, so a /proc/self/maps entry can start before the module
   or cover several of its parts: check every 16 KiB unit of the module against the entry that contains it. */
static void check_permissions(Module *m) {
  uint64_t base=(uintptr_t)m->base,a=module_lo(m),end=base+m->size;
 while(a<end) {
  uint64_t lo=0,size=0,prot=0;
  need(host_region(a,&lo,&size,&prot)&&lo<=a&&lo+size>a,"mapped region query");
  uint64_t hi=lo+size<end?lo+size:end;
  for(uint64_t p=a;p<hi;p+=0x4000)need((prot&7)==expected_protection(m,(int64_t)(p-base)),"module permission mismatch");
  a=hi;
 }
}
#endif
typedef struct {void *tls,*tlr,*dummy,*signal_stack;} ThreadEnvironment;
static pthread_key_t environment_key;
#define SIGNAL_STACK_SIZE (256u<<10)
static void environment_destroy(void *p) {
 ThreadEnvironment *e=p;if(!e)return;
 if(e->signal_stack){stack_t off={.ss_flags=SS_DISABLE};sigaltstack(&off,NULL);free(e->signal_stack);}
 free(e->dummy);free(e->tlr);free(e->tls);free(e);
}
void runtime_thread_init(void) {
 need(!pthread_getspecific(environment_key),"duplicate guest thread environment");
 ThreadEnvironment *e=calloc(1,sizeof(*e));need(e!=NULL,"thread environment");
 e->tls=calloc(1,8192);e->tlr=calloc(1,0x200);e->dummy=calloc(1,0x400);
 need(e->tls&&e->tlr&&e->dummy,"thread environment allocation");
 /* Faults and emulated instructions are handled off the guest stack, which can be as small as 4 KiB. */
 e->signal_stack=malloc(SIGNAL_STACK_SIZE);need(e->signal_stack!=NULL,"signal stack allocation");
 stack_t ss={.ss_sp=e->signal_stack,.ss_size=SIGNAL_STACK_SIZE,.ss_flags=0};need(sigaltstack(&ss,NULL)==0,"install signal stack");memcpy((uint8_t *)e->tlr+0x1f8,&e->dummy,8);
 need(pthread_setspecific(environment_key,e)==0,"thread ownership");
#if defined(__APPLE__)
 need(pthread_setspecific(runtime_keys[0],NULL)==0,"thread ownership");
 need(pthread_setspecific(runtime_keys[1],e->tls)==0&&pthread_setspecific(runtime_keys[2],e->tlr)==0&&pthread_setspecific(runtime_keys[3],(void *)runtime_gate)==0,"thread slots");
 uintptr_t tp;__asm__ volatile("mrs %0,tpidrro_el0":"=r"(tp));
 need((tp&7)==0,"unaligned raw Darwin TSD incompatible with patches");
 for(unsigned i=0;i<4;i++){void *raw;memcpy(&raw,(void *)(tp+runtime_keys[i]*8),8);need(raw==pthread_getspecific(runtime_keys[i]),"Darwin TSD layout");}
#else
 /* Linux / Android: this thread's own slot block, reached through TPIDR_EL0 + 16 (host_tp.h). */
 runtime_slots_thread_attach();
 runtime_slot_set(0,NULL);runtime_slot_set(1,e->tls);runtime_slot_set(2,e->tlr);runtime_slot_set(3,(void *)runtime_gate);
#if defined(TOTK_OHOS)   /* slots at the key-page offsets from TP (host_tp.h) */
 need(runtime_slot_get(1)==e->tls&&runtime_slot_get(2)==e->tlr&&runtime_slot_get(3)==(void *)runtime_gate,"HarmonyOS thread slot layout");
#else
 uint64_t *slots=(uint64_t *)runtime_host_slots();
 need(slots&&slots[1]==(uintptr_t)e->tls&&slots[2]==(uintptr_t)e->tlr&&slots[3]==(uintptr_t)(void *)runtime_gate,"Linux thread slot layout");
#endif
#endif
}
/* Horizon ThreadLocalRegion of the calling guest thread (svc 0x21 IPC buffer). */
void *runtime_thread_local_region(void) {
#if defined(__APPLE__)
 return pthread_getspecific(runtime_keys[2]);
#else
 return runtime_slot_get(2);
#endif
}
static void thread_cleanup(void) {
 ThreadEnvironment *e=pthread_getspecific(environment_key);pthread_setspecific(environment_key,NULL);
#if defined(__APPLE__)
 for(unsigned i=0;i<4;i++)pthread_setspecific(runtime_keys[i],NULL);
#else
 for(unsigned i=0;i<4;i++)runtime_slot_set(i,NULL);
 runtime_slots_thread_detach();
#endif
 environment_destroy(e);
}
uint64_t runtime_now_ns(void) {return host_now_ns();}
void runtime_dispatch(uint64_t ret,uint64_t *regs) {
 for(unsigned i=0;i<NM;i++) {
  uintptr_t b=(uintptr_t)modules[i].base;if(!b||ret<b)continue;
  unsigned lo=0,hi=modules[i].ngate;   // prepare_runtime.py and make_fixture.py emit sorted unique return addresses
  while(lo<hi){unsigned m=lo+(hi-lo)/2;if(b+modules[i].gates[m].ret<ret)lo=m+1;else hi=m;}
  if(lo==modules[i].ngate||b+modules[i].gates[lo].ret!=ret)continue;
  const Gate *g=&modules[i].gates[lo];
  if(g->timer){
   need(g->arg<31&&g->arg!=18,"timer target register");regs[g->arg]=guest_clock_ns_to_ticks(runtime_now_ns());__atomic_fetch_add(&timer_calls,1,__ATOMIC_RELAXED);return;}
  __atomic_fetch_add(&svc_calls,1,__ATOMIC_RELAXED);runtime_svc(g->arg,regs,modules[i].name,g->original);return;
 }
 runtime_fail("unknown gate return address");
}
/* Signal diagnostics use only stack buffers + write; no guest continuation. */
__thread sigjmp_buf *runtime_fault_guard;
static void signal_hex(const char *label,uint64_t value) {
 char b[128];size_t n=0;while(*label)b[n++]=*label++;b[n++]='0';b[n++]='x';
 for(int i=15;i>=0;i--)b[n++]="0123456789abcdef"[(value>>(i*4))&15];b[n++]='\n';write(2,b,n);
}
/* CTR_EL0 for 128-byte host cache lines: DminLine=IminLine=5 (32 words), ERG=CWG=5, PIPT I-cache, IDC/DIC clear. */
#define HOST_CTR_EL0 0x8555c005ULL
#ifdef GAME_TOTK   /* TOTK addresses (GAME_ADDR) */
/* #57: the same optional reference as below (object+0x6b0, a holder whose first word is the target) can outlive its
   holder: after long play the freed holder's memory held other data (the low region's base, two floats 1.0), the caller
   at GAME_ADDR(0x15ecb0c) passed that word as the target, and the callee faulted reading the target's id (+0x10). The
   callee takes a null target, but its caller then uses the word again, so the target is treated as absent where it is
   read: the callee's frame is popped (its prologue decoded: frame size and the callee-saved registers it stored), the
   caller resumes at its "no target" branch, and the stale reference is cleared as in the load-time case. Only this exact
   signature is handled: fault at the callee's ldr w8,[x22,#0x10] with x1 == x22 and the address x22+0x10, return address
   right after the caller's bl, and the caller's instructions as expected. */
static int stale_target_reference(int num,siginfo_t *info,ucontext_t *u){
 if((num!=SIGSEGV&&num!=SIGBUS)||!modules[0].base)return 0;
#ifdef TOTK_GAME_ZA
 (void)info;(void)u;return 0;   /* a Tears of the Kingdom code signature */
#endif
 const uint32_t *site=(const uint32_t *)(uintptr_t)(modules[0].base+GAME_ADDR(0x15ecb0c));   /* ldr x21,[x8] */
 uint64_t pc=UC_PC(u),*x=UC_X(u);
 if((site[1]&0xff00001fu)!=0xb4000015u||(site[6]&0xfc000000u)!=0x94000000u)return 0;   /* cbz x21; bl */
 if(UC_LR(u)!=(uintptr_t)(site+7)||x[1]!=x[22]||(uintptr_t)info->si_addr!=x[22]+0x10)return 0;
 /* The caller's ldr x8,[x19,#0x6b0] and ldr x21,[x8], and the callee's faulting ldr w8,[x22,#0x10], by SHA-256 (code_guard.h). */
 const uint32_t words[3]={site[-2],site[0],*(const uint32_t *)(uintptr_t)pc};
 if(!code_guard_words(words,3,"bd421ad811477cf3679c885f38f2346e07700868d08b025af141e6c199649104"))return 0;
 int32_t bl=(int32_t)(site[6]<<6)>>6,skip=(int32_t)((site[1]>>5)<<13)>>13;
 const uint32_t *callee=site+6+bl,*resume=site+1+skip;
 int64_t frame=0;unsigned saved[32]={0};int nsaved=0;uint64_t at[32];
 for(const uint32_t *i=callee;i<callee+12&&(uintptr_t)i<pc;i++){uint32_t w=*i;unsigned rt=w&31,rt2=(w>>10)&31,rn=(w>>5)&31;int64_t imm7=((int64_t)(int32_t)(((w>>15)&0x7f)<<25)>>25)*8;
  if((w&0xffc00000u)==0xa9800000u&&rn==31&&rt==29&&rt2==30&&imm7<0&&!frame){frame=-imm7;saved[nsaved]=29;at[nsaved++]=0;saved[nsaved]=30;at[nsaved++]=8;}   /* stp x29,x30,[sp,#-N]! */
  else if((w&0xffc00000u)==0xa9000000u&&rn==31&&frame&&nsaved<30){saved[nsaved]=rt;at[nsaved++]=(uint64_t)imm7;saved[nsaved]=rt2;at[nsaved++]=(uint64_t)imm7+8;}   /* stp xa,xb,[sp,#o] */
  else if((w&0xffc00000u)==0xf9000000u&&rn==31&&frame&&nsaved<31){saved[nsaved]=rt;at[nsaved++]=((w>>10)&0xfff)*8;}}   /* str xa,[sp,#o] */
 if(!frame||frame>0x100)return 0;
 uint64_t sp=UC_SP(u),stack[32];
 if(!host_safe_read(sp,stack,(size_t)frame))return 0;
 for(int i=0;i<nsaved;i++){if(at[i]+8>(uint64_t)frame)return 0;uint64_t v=stack[at[i]/8];
  if(saved[i]==29)UC_FP(u)=v;else if(saved[i]==30)UC_LR(u)=v;else if(saved[i]<29)x[saved[i]]=v;}
 UC_SP(u)=sp+(uint64_t)frame;UC_PC(u)=(uintptr_t)resume;
 uint64_t stale=x[21];uintptr_t field=x[19]+0x6b0;uint64_t holder=0,word=0;   /* the caller's x19 = the object, x21 = the stale word */
 if(host_safe_read(field,&holder,8)&&holder&&
    host_safe_read(holder,&word,8)&&word==stale)
  __atomic_compare_exchange_n((uint64_t *)field,&holder,0,false,__ATOMIC_SEQ_CST,__ATOMIC_SEQ_CST);
 static const char note[]="[totk] ignored a stale optional target reference (#57)\n";write(2,note,sizeof(note)-1);
 return 1;
}
#endif
static void crash(int num,siginfo_t *info,void *context) {
 ucontext_t *u=context;
#ifdef GAME_BOTW
 if(num==SIGTRAP){extern int botw_jq_hook(void *);if(botw_jq_hook(context))return;}   /* TOTK_JQ_CHECK diagnostics (game_patches_botw.c) */
#endif
/* Tears of the Kingdom's crash fixups (TOTK addresses). Kirby Star Allies and Unicorn Overlord have no GAME_TOTK
   (game_version.h), so stale_target_reference is not compiled for them, and their GAME_ADDR are 0: neither fixup applies
   to their code. */
#if !defined(GAME_BOTW) && !defined(GAME_NS2) && !defined(TOTK_GAME_KSA) && !defined(TOTK_GAME_UO) && !defined(TOTK_GAME_DQXIS)
#if defined(TOTK_GAME_V143) && TARGET_OS_OSX
 if(num==SIGTRAP){extern int runtime_diag_watch_trap(void *);if(runtime_diag_watch_trap(context))return;}   /* #61 frmwatch (diagnostic) */
#endif
 if(stale_target_reference(num,info,u))return;
 /* During save load, this optional game object can contain a tagged invalid
    reference. Treat it as absent, as the following cbz path expects (TOTK). */
 if(num==SIGSEGV&&modules[0].base&&
    UC_PC(u)==(uintptr_t)modules[0].base+GAME_ADDR(0x15ecb0c)&&
    (uintptr_t)info->si_addr==0xffff0000ffffffffULL&&
    UC_X(u)[8]==0xffff0000ffffffffULL){
  uintptr_t field=UC_X(u)[19]+0x6b0;
  uint64_t current=0;
  if(host_safe_read(field,&current,sizeof(current))&&
     current==0xffff0000ffffffffULL){
   uint64_t expected=current;
   if(__atomic_compare_exchange_n((uint64_t *)field,&expected,0,false,__ATOMIC_SEQ_CST,__ATOMIC_SEQ_CST)){
    static const char note[]="[totk] ignored invalid optional menu reference\n";
    write(2,note,sizeof(note)-1);
    UC_X(u)[8]=0;
    UC_PC(u)-=4;
    return;
   }
  }
 }
#endif
 /* EL0 cache maintenance that Darwin traps but Horizon allows: emulate exactly two encodings (SDK only). */
 if(num==SIGILL){uint32_t insn=*(const uint32_t *)(uintptr_t)UC_PC(u);unsigned rt=insn&31;
  if((insn&~31u)==0xd53b0020u){if(rt!=31)UC_X(u)[rt]=HOST_CTR_EL0;UC_PC(u)+=4;return;}   /* mrs Xt, CTR_EL0 */
  if((insn&~31u)==0xd50b7e20u){uintptr_t a=rt==31?0:(uintptr_t)UC_X(u)[rt];host_dcache_flush((void *)(a&~(uintptr_t)127),128);UC_PC(u)+=4;return;}   /* dc civac, Xt */
 }
 if((num==SIGBUS||num==SIGSEGV)&&runtime_fault_guard){sigjmp_buf *g=runtime_fault_guard;runtime_fault_guard=NULL;siglongjmp(*g,1);}   /* guarded host read of guest memory (uniform snapshot copies) */
 if(runtime_gfx_fault(info->si_addr,(host_uc_esr(u)>>6)&1,context))return;uint64_t pc=UC_PC(u),fp=UC_FP(u);
 /* A real crash from here on. One report: the first crashing thread writes it, any other waits for it (at most 5 s; its
    registers are in the tombstone's thread list), and a crash inside the report goes straight on (crash_chain.h). */
 {int claim=crash_chain_claim();if(claim==CRASH_CHAIN_OTHER)crash_chain_wait(num);if(claim==CRASH_CHAIN_NESTED)crash_chain_forward(num,info,context);}
 signal_hex("[totk] signal=",num);signal_hex("fault=",(uintptr_t)info->si_addr);signal_hex("esr=",host_uc_esr(u));
 {uint64_t ra=0,rs=0,rp=0;
  if(host_region((uintptr_t)info->si_addr,&ra,&rs,&rp)){signal_hex("region=",ra);signal_hex("region size=",rs);signal_hex("region prot=",rp);}}signal_hex("pc=",pc);signal_hex("lr=",UC_LR(u));signal_hex("fp=",fp);
#ifndef GAME_BOTW
 #define HOST_FRAME_NAME 1
#endif
 /* a fault in a host function: name it, with the offset in its file (addr2line -e totk-native <offset>) */
 {Dl_info di;for(int k=0;k<2;k++){uint64_t a=k?UC_LR(u):pc;if(dladdr((void *)(uintptr_t)a,&di)){write(2,k?"lr host ":"pc host ",8);if(di.dli_sname){write(2,di.dli_sname,strlen(di.dli_sname));signal_hex(" +",a-(uintptr_t)di.dli_saddr);}signal_hex(" file offset=",a-(uintptr_t)di.dli_fbase);}}}
#ifdef GAME_BOTW
 /* Diagnostics (TOTK_CRASH_THREADS=1): what every other guest thread was doing at the fault (wait states, last SVC chains,
    and the live pc of the ones running), to see a job running into data another thread is rebuilding. Once per process. */
 {static int dumped;if(getenv("TOTK_CRASH_THREADS")&&!__atomic_fetch_add(&dumped,1,__ATOMIC_SEQ_CST)){extern void runtime_dump_threads(void);runtime_dump_threads();}}
#endif
 for(unsigned i=0;i<NM;i++)if(pc>=module_lo(&modules[i])&&pc<module_hi(&modules[i])){write(2,modules[i].name,strlen(modules[i].name));signal_hex(" offset=",pc-(uintptr_t)modules[i].base);}
 for(unsigned i=0;i<29;i++)signal_hex("x=",UC_X(u)[i]);signal_hex("sp=",UC_SP(u));
 for(unsigned depth=0;depth<24&&fp&&!(fp&15);depth++){uint64_t frame[2];if(!host_safe_read(fp,frame,16))break;signal_hex("frame lr=",frame[1]);
#ifdef HOST_FRAME_NAME
  {Dl_info di;if(dladdr((void *)(uintptr_t)frame[1],&di)&&di.dli_fbase){   /* host code only: guest modules are not in the dynamic linker's list */if(di.dli_sname){write(2,"  host ",7);write(2,di.dli_sname,strlen(di.dli_sname));}signal_hex(" file offset=",frame[1]-(uintptr_t)di.dli_fbase);}}
#endif
  for(unsigned i=0;i<NM;i++)if(frame[1]>=module_lo(&modules[i])&&frame[1]<module_hi(&modules[i])){write(2,modules[i].name,strlen(modules[i].name));signal_hex(" offset=",frame[1]-(uintptr_t)modules[i].base);}if(frame[0]==fp)break;fp=frame[0];   /* host-stack switch: frames may move between stacks */}
 /* TOTK_CRASH_MEM=<reg>[:<signed offset>[:<bytes>]]: dump words at register+offset; TOTK_CRASH_MEM_FOLLOW=k1,k2,...: for each
    listed word index, dump 0x100 bytes at that pointer and the ASCII of every readable pointer inside it (data-structure faults). */
 {const char *e=getenv("TOTK_CRASH_MEM");if(e){unsigned r=(unsigned)strtoul(e,NULL,0);const char *c=strchr(e,':');int64_t off=c?strtoll(c+1,NULL,0):0;const char *c2=c?strchr(c+1,':'):NULL;
  uint64_t len=c2?strtoull(c2+1,NULL,0):0x100;if(len>0x1000)len=0x1000;if(r<29){uint64_t a=UC_X(u)[r]+(uint64_t)off,w[512];signal_hex("mem at=",a);
  if(host_safe_read(a,w,len)){unsigned nw=(unsigned)(len/8);for(unsigned i=0;i<nw;i++){signal_hex("m=",w[i]);}
   const char *f=getenv("TOTK_CRASH_MEM_FOLLOW");while(f&&*f){unsigned k=(unsigned)strtoul(f,NULL,0);uint64_t v[32];if(k<nw&&host_safe_read(w[k],v,sizeof(v))){
     signal_hex("follow word=",k);signal_hex("follow at=",w[k]);for(unsigned i=0;i<32;i++){signal_hex("f=",v[i]);
      if(v[i]>=0x100000000ULL&&v[i]<0x800000000000ULL){char t[128];if(host_safe_read(v[i],t,120)){
       unsigned printable=0;for(unsigned j=0;j<120&&t[j];j++)if(t[j]>=0x20&&t[j]<0x7f)printable++;else break;
       if(printable>=3){char b[160];size_t n=0;const char *lab="  str=";while(*lab)b[n++]=*lab++;for(unsigned j=0;j<printable&&j<120;j++)b[n++]=t[j];b[n++]='\n';write(2,b,n);}}}}}
    const char *nx=strchr(f,',');f=nx?nx+1:NULL;}}}}}
 {const char *hw=getenv("TOTK_CRASH_HEAPWALK");if(hw){unsigned r=(unsigned)strtoul(hw,NULL,0);const char *c=strchr(hw,':');int64_t off=c?strtoll(c+1,NULL,0):0;uint64_t hp=0,hh[32];
  if(r<29&&host_safe_read(UC_X(u)[r]+(uint64_t)off,&hp,8)&&host_safe_read(hp,hh,sizeof(hh))){
   uint64_t start=hh[5],size=hh[6];signal_hex("heapwalk heap=",hp);signal_hex("heapwalk start=",start);signal_hex("heapwalk size=",size);
   if(start==hp&&size<0x40000000ULL){uint64_t sentinel=hp+0xc8,p=0;unsigned count=0;   /* sead::ExpHeap use list: OffsetList node at +0xc8, blocks linked by their 16-byte ListNode */
    if(!host_safe_read(sentinel+8,&p,8))p=0;
    while(p&&p!=sentinel&&count<20000){uint64_t h[4],d0=0;if(!host_safe_read(p,h,32))break;
     host_safe_read(p+0x20,&d0,8);
     char b[200];size_t n=0;const char *lab="blk off=";while(*lab)b[n++]=*lab++;
     uint64_t vals[4]={p-start,h[3],h[2],d0};const char *labs[4]={""," size="," attr="," data0="};
     for(unsigned k=0;k<4;k++){const char *l=labs[k];while(*l)b[n++]=*l++;b[n++]='0';b[n++]='x';for(int i=15;i>=0;i--)b[n++]="0123456789abcdef"[(vals[k]>>(i*4))&15];}
     b[n++]='\n';write(2,b,n);p=h[1];count++;}}}}}
 /* TOTK_CRASH_HEAPFIND=<reg>: locate the sead::Heap (self pointer at +0x28, size at +0x30) whose range contains the register's
    address by scanning backwards page by page (resource heaps are page-aligned in the alias region), then walk and dump it. */
 {const char *hf=getenv("TOTK_CRASH_HEAPFIND");if(hf){unsigned r=(unsigned)strtoul(hf,NULL,0);uint64_t a=r<29?UC_X(u)[r]:0,found=0;
  for(uint64_t pg=a&~0xfffULL;pg&&a-pg<(256ULL<<20);pg-=0x1000){uint64_t hh[8];if(!host_safe_read(pg,hh,sizeof hh))continue;
   if(hh[5]==pg&&hh[6]>=0x1000&&hh[6]<0x40000000ULL&&a<pg+hh[6]){found=pg;break;}}
  signal_hex("heapfind reg value=",a);signal_hex("heapfind heap=",found);
  if(found){uint64_t hh[32];if(host_safe_read(found,hh,sizeof hh)){
   char t[128];if(hh[4]>=0x100000000ULL&&host_safe_read(hh[4],t,120)){unsigned pr=0;for(unsigned j=0;j<120&&t[j];j++)if(t[j]>=0x20&&t[j]<0x7f)pr++;else break;char b[160];size_t n=0;const char *lab="heapfind name=";while(*lab)b[n++]=*lab++;for(unsigned j=0;j<pr;j++)b[n++]=t[j];b[n++]='\n';write(2,b,n);}
   signal_hex("heapfind size=",hh[6]);signal_hex("heapfind freelist head=",hh[22]);signal_hex("heapfind free count=",hh[24]&0xffffffff);
   uint64_t sentinel=found+0xc8,p=0;unsigned count=0;if(!host_safe_read(sentinel+8,&p,8))p=0;
   while(p&&p!=sentinel&&count<20000){uint64_t h[4],d0=0;if(!host_safe_read(p,h,32))break;host_safe_read(p+0x20,&d0,8);
    char b[200];size_t n=0;const char *lab="blk off=";while(*lab)b[n++]=*lab++;uint64_t vals[4]={p-found,h[3],h[2],d0};const char *labs[4]={""," size="," attr="," data0="};
    for(unsigned k=0;k<4;k++){const char *l=labs[k];while(*l)b[n++]=*l++;b[n++]='0';b[n++]='x';for(int i=15;i>=0;i--)b[n++]="0123456789abcdef"[(vals[k]>>(i*4))&15];}b[n++]='\n';write(2,b,n);p=h[1];count++;}
   const char *dp=getenv("TOTK_CRASH_HEAPDUMP");if(dp){int fd=open(dp,O_WRONLY|O_CREAT|O_TRUNC,0644);if(fd>=0){uint64_t done=0;static char buf2[65536];while(done<hh[6]){uint64_t n=hh[6]-done;if(n>sizeof buf2)n=sizeof buf2;
    if(!host_safe_read(found+done,buf2,n))break;if(write(fd,buf2,(size_t)n)!=(ssize_t)n)break;done+=n;}close(fd);signal_hex("heapdump bytes=",done);}}}}}}
 /* TOTK_CRASH_HEAPDUMP=<path>: also write the walked heap's bytes (same heap as TOTK_CRASH_HEAPWALK) to a file for offline comparison. */
 {const char *hw=getenv("TOTK_CRASH_HEAPWALK"),*dp=getenv("TOTK_CRASH_HEAPDUMP");if(hw&&dp){unsigned r=(unsigned)strtoul(hw,NULL,0);const char *c=strchr(hw,':');int64_t off=c?strtoll(c+1,NULL,0):0;uint64_t hp=0,hh[8];
  if(r<29&&host_safe_read(UC_X(u)[r]+(uint64_t)off,&hp,8)&&host_safe_read(hp,hh,sizeof(hh))&&hh[5]==hp&&hh[6]<0x40000000ULL){
   int fd=open(dp,O_WRONLY|O_CREAT|O_TRUNC,0644);if(fd>=0){uint64_t done=0;static char buf[65536];while(done<hh[6]){uint64_t n=hh[6]-done;if(n>sizeof buf)n=sizeof buf;
    if(!host_safe_read(hp+done,buf,n))break;if(write(fd,buf,(size_t)n)!=(ssize_t)n)break;done+=n;}close(fd);signal_hex("heapdump bytes=",done);}}}}
 crash_chain_forward(num,info,context);   /* the previous handler (on Android the tombstone and the logcat backtrace), then the end */
}
static void *probe_thread(void *unused) {
 (void)unused;runtime_thread_init();
 typedef uint64_t (*Fn)(void);Fn fn=(Fn)(void *)(modules[0].base+PROBE_PLT);uint64_t previous=0;
 for(unsigned i=0;i<1000;i++){uint64_t current=fn();need(current>=previous&&current>0,"cross-module clock result");previous=current;}
 thread_cleanup();return NULL;
}
static void probe(void) {
 uintptr_t slot;memcpy(&slot,modules[0].base+PROBE_SLOT,8);
 need(slot==(uintptr_t)required("_ZN2nn2os13GetSystemTickEv"),"main PLT GOT resolution");
 pthread_t threads[4];for(unsigned i=0;i<4;i++)need(pthread_create(&threads[i],NULL,probe_thread,NULL)==0,"probe thread");
 for(unsigned i=0;i<4;i++)need(pthread_join(threads[i],NULL)==0,"join probe");need(timer_calls==4000,"timer gate count");
 printf("{\"status\":\"pass\",\"execution\":\"native arm64 main PLT -> sdk -> host timer -> return\",\"calls\":4000,\"threads\":4,\"modules\":[");
 for(unsigned i=0;i<NM;i++){Module *m=&modules[i];printf("%s{\"name\":\"%s\",\"relative\":%u,\"symbolic\":%u,\"cross\":%u,\"weak_zero\":%u}",i?",":"",m->name,m->relative,m->symbolic,m->cross,m->weak);}
 puts("],\"scope\":\"cross-module calls; constructors and game entry not run\"}");
}
int runtime_module_offset(uint64_t pc,const char **name,uint64_t *off) {
 for(unsigned i=0;i<NM;i++)if(pc>=module_lo(&modules[i])&&pc<module_hi(&modules[i])){*name=modules[i].name;*off=pc-(uintptr_t)modules[i].base;return 1;}
 return 0;
}
uintptr_t runtime_frame_controller_return_pc(void) {
#if defined(GAME_BOTW) || defined(GAME_NS2)
 return 0; /* no survey on Breath of the Wild or a Switch 2 game */
#elif defined(TOTK_GAME_ZA) || defined(TOTK_GAME_KSA) || defined(TOTK_GAME_UO) || defined(TOTK_GAME_DQXIS)
 return 0; /* Tears of the Kingdom's frame controller (Kirby Star Allies, Unicorn Overlord and DRAGON QUEST XI S: GAME_ADDR 0, no TOTK framework) */
#elif defined(TOTK_GAME_V143)
 /* Always capture the system/controller for cheap FPS policy diagnostics.
    Saved x19 is at caller x29+0x38; v143 controller is sys+0x200. */
 return (uintptr_t)modules[0].base+GAME_ADDR(0x8f6cbc);
#else
 return (uintptr_t)modules[0].base + GAME_ADDR(0x8f6cbc);
#endif
}
/* 1.4.3's frame end waits a second sync after the frame-end sync (main+0x2db998): *(G + 0xb8 + 8 * i) with
   G = *(main+0x3accde8) and i = *(u32 *)(G + 0x160) (two entries, the index flips between them). 1 if s is one of the two,
   for TOTK_FRAME_LAG; other versions: not known here, 0. */
int runtime_frame_end_sync2(uintptr_t s) {
#if defined(TOTK_GAME_V143) && !defined(GAME_BOTW)
 uintptr_t g=modules[0].base?*(const uintptr_t *)(uintptr_t)(modules[0].base+0x3accde8):0;
 return g&&s&&(s==*(const uintptr_t *)(g+0xb8)||s==*(const uintptr_t *)(g+0xc0));
#elif defined(TOTK_GAME_MKW)
 /* Mario Kart World 1.8.0 (docs/review/frame-end-sync-v917504.md, P6 L0): the frame-end wait main+0x69cfa0 (the
    framework's vtable +0x110, called from main+0x69cd70) waits nvnSyncWait(*(G+0xa8), -1) at +0xa4 every frame (+0x214
    when the swap count changes), G = *(main+0x37be900); the present main+0x25b6e0 (vtable +0xf8, on the present thread)
    fences it after its submit (+0x8c, ALL_GPU_COMMANDS_COMPLETE). One sync, made once at graphics init (main+0xa94224):
    TOTK's group 2 without the pair. The window's acquire sync *(*(fw+0x150)+0x78) the same function waits first is TOTK's
    group 1; the HLE fences it at 0 (never blocks), so it is not mapped, and runtime_frame_controller_return_pc stays 0
    (find_game_sys would read MKW's framework with TOTK 1.4.3's layout). Checked before the OoT branch on purpose.
    Only TOTK_FRAME_LAG / TOTK_OHOS_SYNC_LAG (frame_lag_target), TOTK_FRAME_TIMELINE, TOTK_LQ_TRACE and
    TOTK_OHOS_MKW_FE ask (hle_nvn.c frame_end_group): with none of them set this never runs.
    The first call checks the words this rests on (FE 5.2, the rewritten main; the guest library's text is the same):
    the GOT word of &G, the two loads of G+0xa8 and the two calls. Any mismatch: one red line, then 0 for good. */
 static int checked;   /* 0 not yet, 1 the words match, -1 they do not */
 int st=__atomic_load_n(&checked,__ATOMIC_ACQUIRE);
 if(!st&&modules[0].base){
  static const struct { uint32_t off, word; } w[]={
   {0x69cfc4,0xf94526b5},   /* frame-end wait +0x24: ldr x21,[x21,#0xa48]  (&G) */
   {0x69d038,0xf94056c0},   /* +0x98: ldr x0,[x22,#0xa8]  (B) */
   {0x69d044,0xd63f0100},   /* +0xa4: blr x8  (nvnSyncWait) */
   {0x25b758,0xf94056a1},   /* present +0x78: ldr x1,[x21,#0xa8]  (B) */
   {0x25b76c,0xd63f0100}};  /* present +0x8c: blr x8  (nvnQueueFenceSync) */
  uintptr_t base=(uintptr_t)modules[0].base,got;memcpy(&got,(const void *)(base+0x36d3a48),8);
  int got_ok=got==base+0x37be900,ok=got_ok,bad=-1;
  for(unsigned i=0;ok&&i<sizeof w/sizeof *w;i++){uint32_t v;memcpy(&v,(const void *)(base+w[i].off),4);if(v!=w[i].word){ok=0;bad=(int)i;}}
  int want=0;
  if(__atomic_compare_exchange_n(&checked,&want,ok?1:-1,0,__ATOMIC_ACQ_REL,__ATOMIC_ACQUIRE)){
   if(ok)fprintf(stderr,"[totk] frame-end sync (P6 L0): group 2 = *(*(main+0x37be900)+0xa8); words checked\n");
   else if(!got_ok)fprintf(stderr,"[totk] 【红】frame-end sync (P6 L0): main+0x36d3a48 holds %#llx, not &G (main+0x37be900 = %#llx): group 2 not mapped (frame-end-sync-v917504.md 5.2)\n",(unsigned long long)got,(unsigned long long)(base+0x37be900));
   else fprintf(stderr,"[totk] 【红】frame-end sync (P6 L0): main+%#x is not %#x: group 2 not mapped (frame-end-sync-v917504.md 5.2)\n",w[bad].off,w[bad].word);
  }
  st=__atomic_load_n(&checked,__ATOMIC_ACQUIRE);
 }
 if(st<=0)return 0;
 uintptr_t g=*(const uintptr_t *)(uintptr_t)(modules[0].base+0x37be900);
 return g&&s&&s==*(const uintptr_t *)(g+0xa8);
#elif defined(TOTK_GAME_OOT)
 /* Ocarina of Time 1.3.1072: the same frame controller. The render thread fences *(G + 0xb8 + 8 * i) after the present
    (main+0x570378 .. 0x5703a8, i = *(u32 *)(G + 0x164)) and the main thread waits for it before it builds the next frame
    (main+0x40cdb4 .. 0x40cddc, i = *(u32 *)(G + 0x168), timeout -1), with G = *(main+0x4e7f6c8). On the phone that wait
    was 21 - 26 ms of every frame at the platform view (oot-a103, TOTK_SYNC_LOG): a frame took the replay of its big
    submission plus the GPU's work left after it, and the GPU idled until the next frame's first heavy slot. */
 uintptr_t g=modules[0].base?*(const uintptr_t *)(uintptr_t)(modules[0].base+0x4e7f6c8):0;
 return g&&s&&(s==*(const uintptr_t *)(g+0xb8)||s==*(const uintptr_t *)(g+0xc0));
#else
 (void)s;return 0;
#endif
}
uint64_t runtime_image_bytes(void) { uint64_t total=0;for(unsigned i=0;i<NM;i++)total+=modules[i].key_off;return page_up(total); }
static void loader_ready(void) { fprintf(stderr,"[totk] rtld callback: modules linked\n"); }
static void module_inits(void) {
 fprintf(stderr,"[totk] SDK startup returned; running module constructors\n");
 for(unsigned i=0;i<NM;i++){char detail[128];snprintf(detail,sizeof detail,TOTK_UI("运行 %s 游戏模块初始化代码（%u/%u）","Running the %s game module initializers (%u/%u)"),modules[i].name,i+1,(unsigned)NM);runtime_boot_status(TOTK_UI("初始化游戏模块","Initializing game modules"),detail);fprintf(stderr,"[totk] ENTER %s DT_INIT\n",modules[i].name);((void(*)(void))(modules[i].base+modules[i].init))();uint32_t state;memcpy(&state,modules[i].base+modules[i].ctor_flag,4);need(state==2,"DT_INIT deferred or skipped constructors");
 fprintf(stderr,"[totk] RETURN %s DT_INIT state=%u init_array_count=%llu\n",modules[i].name,state,(unsigned long long)(modules[i].init_size/8));}
}
void runtime_startup_checkpoint(uintptr_t caller) {
 if(!getenv("TOTK_VERIFY_STARTUP"))return;
#if defined(TOTK_GAME_MKW) || defined(TOTK_GAME_KSA) || defined(TOTK_GAME_UO) || defined(TOTK_GAME_DQXIS)
 /* The checkpoint is Tears of the Kingdom's (nnMain returning into GAME_ADDR(0xe995c4)); game_version.h gives Mario Kart
    World, Kirby Star Allies and Unicorn Overlord 0 there, so instead of comparing against main+0 the probe says it has
    nothing to check. */
 (void)caller;runtime_fail("TOTK_VERIFY_STARTUP: no startup checkpoint for " GAME_NAME);
#endif
 need(caller==(uintptr_t)modules[0].base+GAME_ADDR(0xe995c4),"checkpoint not reached from original nnMain");
 for(unsigned i=0;i<NM;i++){uint32_t state;memcpy(&state,modules[i].base+modules[i].ctor_flag,4);need(state==2,"constructor checkpoint state");}
 printf("{\"status\":\"pass\",\"phase\":4,\"original_nnMain_return_pc\":\"0x%x\",\"scope\":\"all DT_INIT constructor loops completed; original nnMain prefix executed; stops at focus setup\"}\n", GAME_ADDR(0xe995c4));fflush(stdout);_exit(0);
}
#if !defined(GAME_BOTW) && !defined(GAME_SDK_OLD)   /* the 5-argument Start's third callback (SDK 15 and later) */
static void module_finis(void) { runtime_fail("guest exited: module finalizers not yet implemented"); }
#endif
static void boot(void) {
 fprintf(stderr,"[totk] game version %s\n", TOTK_GAME_VERSION);
 runtime_boot_status(TOTK_UI("启动游戏运行环境","Starting the game runtime"),TOTK_UI("连接游戏代码与 macOS 系统服务","Connecting the game code to macOS system services"));
 runtime_thread_init();uint32_t main_handle=svc_thread_main_init();
#if defined(GAME_BOTW) || defined(GAME_SDK_OLD)
 /* SDK 7.3.2 (Breath of the Wild): Start(handle, arg, rtld callback, module initializers). The order inside is the one of
    TOTK's SDK 15 (libc0, nnosInitialize, callback, libc1, InitializeSdkModule, nninitStartup, libc2, callback, nnMain), but
    after nnMain it calls nninitFinalizeSdkModule and quick-exits itself instead of a third callback. */
 /* SDK 4.4.1 (Kirby Star Allies, GAME_SDK_OLD) defines only this 4-argument form (_ZN2nn4init5StartEmmPFvvES2_ at
    sdk+0x6edb0), and its body has the same order (checked offline in the original sdk: _init_libc0, nnosInitialize(x0,
    x1), the x2 callback, _init_libc1, nninitInitializeSdkModule, nninitStartup, _init_libc2, the x3 callback, nnMain,
    nninitFinalizeSdkModule, then a tail call of nnosQuickExit); nxnative runs the same steps one by one for every SDK
    (dm/host/main.c:25-39). The module initializers then find each module's ctor_flag at 2 as module_inits expects: SDK
    4.4.1's __nnmusl_init_dso answers 1 (deferred) only for a module initialized before the one that holds nnMain, and
    main comes first in this load order. */
 /* Host functions called from the main thread run on a stack of their own (8 MiB, guard page), as on every other guest
    thread: the host-stack slot is then set while it runs guest code and cleared inside host code, which is how an
    asynchronous preemption signal tells the two apart (threads.c preempt_signal). Without it a better thread that only
    runs on core 0 waited for the main thread's next SVC (botw.md). */
#if defined(GAME_BOTW)
 int main_host_stack=!getenv("TOTK_MAIN_PREEMPT")||strcmp(getenv("TOTK_MAIN_PREEMPT"),"0");
#else
 /* Kirby Star Allies (GAME_SDK_OLD): off unless TOTK_MAIN_HOST_STACK=1. nn::init::Start reaches nnosInitialize,
    nninitStartup and nnMain through the observers (runtime_observer), which runtime_hle_wrap_named wraps, so with the
    stack set the thunk (hle_stack.S runtime_hle_switch) moves nnMain and the whole game loop onto this mapping and clears
    the slot: the main thread is then never preempted asynchronously anyway (threads.c tk_preempt_signal refuses a thread
    whose slot is 0), and its guest code runs on a stack svc 0x06 does not describe as Stack (services.c reports only the
    thread's own stack, host_thread_stack), where nn::os looks for the main thread's stack. nxnative runs the main
    thread's guest code on that thread's own stack (dm/host/main.c:20), as Tears of the Kingdom's path here does. */
 const char *main_stack_env=getenv("TOTK_MAIN_HOST_STACK");int main_host_stack=main_stack_env&&!strcmp(main_stack_env,"1");
 fprintf(stderr,"[totk] main thread: guest code on %s\n",main_host_stack?"an 8 MiB host-service stack (TOTK_MAIN_HOST_STACK=1, as Breath of the Wild)":"the thread's own stack (TOTK_MAIN_HOST_STACK=1 moves it to an 8 MiB host-service stack)");
#endif
 if(main_host_stack){extern void runtime_hle_stack_set(uintptr_t top);size_t n=8u<<20;void *hs=mmap(NULL,n,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);
  need(hs!=MAP_FAILED&&runtime_mprotect(hs,0x4000,PROT_NONE,NVN_DIRTY_MP_STACK)==0,"main thread host-service stack");runtime_hle_stack_set((uintptr_t)hs+n-64);}
#ifdef GAME_SDK_OLD
 fprintf(stderr,"[totk] ENTER original nn::init::Start (4 arguments, " GAME_NAME ")\n");
#else
 fprintf(stderr,"[totk] ENTER original nn::init::Start (SDK 7)\n");
#endif
 ((void(*)(uint64_t,uint64_t,void(*)(void),void(*)(void)))required("_ZN2nn4init5StartEmmPFvvES2_"))(main_handle,0,loader_ready,module_inits);
#else
 fprintf(stderr,"[totk] ENTER original nn::init::Start sdk+0xfa060\n");
 ((void(*)(uint64_t,uint64_t,void(*)(void),void(*)(void),void(*)(void)))required("_ZN2nn4init5StartEmmPFvvES2_S2_"))(main_handle,0,loader_ready,module_inits,module_finis);
#endif
 runtime_fail("SDK Start unexpectedly returned");
}
/* Host aborts (e.g. Metal validation assertions) print the host call stack, then go on to the previous SIGABRT action
   (crash_chain.h: on Android the tombstone, with the abort message). */
#if !defined(__ANDROID__) || __ANDROID_API__ >= 33
#include <execinfo.h>
#endif
static void abort_report(int num,siginfo_t *info,void *context) {
 {int claim=crash_chain_claim();if(claim==CRASH_CHAIN_OTHER)crash_chain_wait(num);if(claim==CRASH_CHAIN_NESTED)crash_chain_forward(num,info,context);}
#if defined(__ANDROID__) && __ANDROID_API__ < 33
 write(2,"[totk] host abort\n",18);   /* bionic has backtrace() from API level 33 */
#else
 {void *frames[64];int n=backtrace(frames,64);write(2,"[totk] host abort, call stack:\n",31);backtrace_symbols_fd(frames,n,2);}
#endif
 /* frame-pointer walk (the unwinder above stops inside libc's allocator): host function and file offset per frame */
 {uint64_t fp=(uint64_t)(uintptr_t)__builtin_frame_address(0);write(2,"[totk] frames:\n",15);
  for(int d=0;d<40&&fp&&!(fp&15);d++){uint64_t fr[2];if(!host_safe_read(fp,fr,16))break;Dl_info di;
   if(dladdr((void *)(uintptr_t)fr[1],&di)&&di.dli_fname){const char *f=strrchr(di.dli_fname,'/');f=f?f+1:di.dli_fname;write(2,"  ",2);write(2,f,strlen(f));if(di.dli_sname){write(2," ",1);write(2,di.dli_sname,strlen(di.dli_sname));}signal_hex(" file offset=",fr[1]-(uintptr_t)di.dli_fbase);}
   else signal_hex("  lr=",fr[1]);
   if(fr[0]<=fp)break;fp=fr[0];}}
 crash_chain_forward(num,info,context);
}
int main(int argc,char **argv) {
 need(argc==3,"usage: totk-native rewritten-dir probe|boot");
 /* One game or GPU probe at a time (memory, GPU time): wait for the slot before anything is loaded. */
 if(!strcmp(argv[2],"boot")||!strncmp(argv[2],"probe-gpu",9))runtime_game_slot_acquire(argv[2]);
 if(strcmp(argv[2],"boot"))setenv("TOTK_PROBE_GPU","1",1);   /* standalone probes submit GPU work; the game does not unless TOTK_GPU_ALLOW_SUBMIT=1 */
 else unsetenv("TOTK_PROBE_GPU");
#if defined(__APPLE__)
 need(sysconf(_SC_PAGESIZE)==0x4000,"expected 16KB Apple pages");
#else
 /* Module layout (key page, patch area, permissions) is in 16 KiB units, so 4 KiB and 16 KiB kernels both work. */
 need(sysconf(_SC_PAGESIZE)==0x1000||sysconf(_SC_PAGESIZE)==0x4000,"expected 4KB or 16KB pages");
#endif
 /* Chained (crash_chain.h): the previous actions are kept and get each signal after our report. */
 struct sigaction a={0};a.sa_sigaction=crash;a.sa_flags=SA_SIGINFO|SA_ONSTACK;sigemptyset(&a.sa_mask);
 crash_chain_install(SIGSEGV,&a);crash_chain_install(SIGBUS,&a);crash_chain_install(SIGILL,&a);crash_chain_install(SIGTRAP,&a);
 {struct sigaction ab={0};ab.sa_sigaction=abort_report;ab.sa_flags=SA_SIGINFO|SA_ONSTACK;sigemptyset(&ab.sa_mask);crash_chain_install(SIGABRT,&ab);}
#if defined(__APPLE__)
 for(unsigned i=0;i<8;i++)need(pthread_key_create(&runtime_keys[i],NULL)==0&&runtime_keys[i]!=0,"allocate Darwin key");
 runtime_hle_stack_init((uint64_t)runtime_keys[4]*8);
#else
 runtime_slots_process_init();
 runtime_hle_stack_init(runtime_slot_off[4]);
#endif
 need(pthread_key_create(&environment_key,environment_destroy)==0,"thread environment key");
 load_tables();
 for(unsigned i=0;i<NM;i++)map_module(&modules[i],argv[1]);
 __atomic_store_n(&modules_published,1,__ATOMIC_RELEASE);
 for(unsigned i=0;i<NM;i++)relocate(&modules[i]);
#if defined(TOTK_GAME_MKW) || defined(TOTK_GAME_KSA) || defined(TOTK_GAME_DQXIS)
 for(unsigned i=0;i<NM;i++)fprintf(stderr,"[totk] %s: %u references to its own exports bound to an earlier module (load order)\n",modules[i].name,modules[i].interposed);
#elif defined(TOTK_GAME_UO)
 for(unsigned i=0;i<NM;i++)fprintf(stderr,"[totk] %s: %u references to its own exports bound to an earlier module (load order)\n",modules[i].name,module_interposed[i]);
#endif
#if defined(TOTK_GAME_KSA) || defined(TOTK_GAME_DQXIS)
 list_sdk_imports();
#endif
 for(unsigned i=0;i<NM;i++)if(!strcmp(modules[i].name,"main"))runtime_game_patches(&modules[i]);
#if !TARGET_OS_IPHONE && !defined(TOTK_OHOS)
 if(!strcmp(argv[2],"export-ios")){const char *out=getenv("TOTK_EXPORT_IOS");need(out!=NULL,"export-ios needs TOTK_EXPORT_IOS=<dir>");export_ios_text(argv[1],out);return 0;}
#endif
 verify_identity(!strcmp(argv[2],"probe-identity-negative"));
 for(unsigned i=0;i<NM;i++){seal(&modules[i]);check_permissions(&modules[i]);}
 if(!strcmp(argv[2],"probe-gpu-pool-retire")||!strcmp(argv[2],"probe-gpu-tex-slots")||!strcmp(argv[2],"probe-gpu-arg-epoch")||!strcmp(argv[2],"probe-gpu-anomaly")||!strcmp(argv[2],"probe-gpu-vertex-streams")||!strcmp(argv[2],"probe-gpu-layer-merge")||!strcmp(argv[2],"probe-gpu-cube-merge")||!strcmp(argv[2],"probe-gpu-texture-retire")||!strcmp(argv[2],"probe-gpu-linear-rt")||!strcmp(argv[2],"probe-gpu-storage-view")||!strcmp(argv[2],"probe-gpu-compressed-alias")||!strcmp(argv[2],"probe-gpu-upload-batch")||!strcmp(argv[2],"probe-gpu-ds-clear")||!strcmp(argv[2],"probe-gpu-ub-rename")||!strcmp(argv[2],"probe-gpu-ubo-snapshot")||!strcmp(argv[2],"probe-gpu-drv-c0")||!strcmp(argv[2],"probe-gpu-dispatch-chain")||!strcmp(argv[2],"probe-gpu-copy-alias")||!strcmp(argv[2],"probe-gpu-srgb-view")||!strcmp(argv[2],"probe-gpu-depth-output"))runtime_gpu_path_probe(argv[2]);else if(!strcmp(argv[2],"probe-memory"))runtime_memory_probe();else if(!strcmp(argv[2],"probe-gfx"))runtime_gfx_probe(0);else if(!strcmp(argv[2],"probe-vpool"))runtime_vpool_probe();else if(!strcmp(argv[2],"probe-gpu-widen")||!strcmp(argv[2],"probe-gpu-blockrt")||!strcmp(argv[2],"probe-gpu-midclear")||!strcmp(argv[2],"probe-gpu-winding")||!strcmp(argv[2],"probe-gpu-tile"))runtime_gpu_path_probe(argv[2]);else if(!strcmp(argv[2],"probe-audio"))runtime_audio_probe();else if(!strcmp(argv[2],"probe-gfx-negative"))runtime_gfx_probe(1);else if(!strcmp(argv[2],"probe"))probe();else if(!strcmp(argv[2],"probe-fs"))runtime_fs_probe();else if(!strcmp(argv[2],"probe-swkbd"))runtime_swkbd_probe();else if(!strcmp(argv[2],"probe-save"))runtime_save_probe();else if(!strcmp(argv[2],"boot")){if(getenv("TOTK_VERIFY_STARTUP")||getenv("TOTK_HEADLESS"))boot();else runtime_front_run(boot);}else runtime_fail("unknown mode");return 0;
}
