/* Breath of the Wild: a guest fault (SIGSEGV / SIGBUS / SIGABRT / SIGILL / SIGFPE) would
   kill the process with no trace beyond hiview's backtrace (the guest library is stripped). This
   handler dumps every guest thread's wait state and return chain into crash.log (the same file the
   IPC failures use) and then lets the default action happen. Installed from game_thread before the
   game starts. */
#include <signal.h>
#include <fcntl.h>
#include <unistd.h>
#include <string.h>
#include <stdio.h>
#include <stdint.h>
#include <stddef.h>
#include <ucontext.h>
void runtime_dump_threads(void);
extern int host_safe_read(uint64_t a, void *out, size_t n);   /* host_os.c: reads a guest address */
static void crash_handler(int sig, siginfo_t *si, void *uc) {
    int fd = open("/data/storage/el2/base/haps/entry/files/crash.log", O_WRONLY | O_CREAT | O_APPEND, 0644);
    if (fd >= 0) {
        char b[160];
        ucontext_t *u = (ucontext_t *)uc;
        uintptr_t pc = u->uc_mcontext.pc, lr = u->uc_mcontext.regs[30];
        int n = snprintf(b, sizeof b, "\n[botw-crash] signal %d fault pc %#llx lr %#llx addr %#llx\n",
                         sig, (unsigned long long)pc, (unsigned long long)lr, (unsigned long long)si->si_addr);
        write(fd, b, n);
        /* which mapping holds the faulting pc (guest module, host library, or something else) */
        FILE *m = fopen("/proc/self/maps", "r");
        if (m) { char line[512]; while (fgets(line, sizeof line, m)) { uintptr_t lo = (uintptr_t)strtoull(line, NULL, 16); char *d = strchr(line, '-'); uintptr_t hi = d ? (uintptr_t)strtoull(d + 1, NULL, 16) : lo + 0x1000; if (pc >= lo && pc < hi) { char b2[256]; int n2 = snprintf(b2, sizeof b2, "[botw-dbg] fault pc in: %s", line); write(fd, b2, n2); break; } } fclose(m); }
        close(fd);
    }
    /* a fault in a system library: walk the guest stack from sp (host_safe_read handles
       guest addresses; a raw read would fault). Frames are raw; symbolize offline against the
       logged module bases. */
    if (fd >= 0) {
        ucontext_t *u2 = (ucontext_t *)uc;
        uintptr_t sp = u2->uc_mcontext.regs[31];
        char b3[128];
        int n3 = snprintf(b3, sizeof b3, "[botw-dbg] stack walk from %#llx\n", (unsigned long long)sp);
        write(fd, b3, n3);
        for (int i = 0; i < 24; i++) {
            uintptr_t v = 0, next = 0;
            if (sp == 0 || sp & 15) break;
            if (!host_safe_read(sp, &v, 8)) break;
            if (!host_safe_read(sp + 8, &next, 8)) break;
            int n4 = snprintf(b3, sizeof b3, "  [%02d] %#llx\n", i, (unsigned long long)v);
            write(fd, b3, n4);
            if (next <= sp || next > sp + 0x40000) break;
            sp = next;
        }
    }
    runtime_dump_threads();
    signal(sig, SIG_DFL);
    raise(sig);
}
void botw_crash_dump_install(void) {
    { int fd=open("/data/storage/el2/base/haps/entry/files/crash.log",O_WRONLY|O_CREAT|O_APPEND,0644); if(fd>=0){ char b[48]; int n=snprintf(b,sizeof b,"[botw-dbg] handler installed\n"); write(fd,b,n); close(fd);} }
    struct sigaction sa;
    memset(&sa, 0, sizeof sa);
    sa.sa_sigaction = crash_handler;
    sa.sa_flags = SA_SIGINFO;
    sigaction(SIGSEGV, &sa, NULL);
    sigaction(SIGBUS, &sa, NULL);
    sigaction(SIGABRT, &sa, NULL);
    sigaction(SIGILL, &sa, NULL);
    sigaction(SIGFPE, &sa, NULL);
    /* the guest library's mapping is the modules: record its start so a crash pc
       (absolute, as hiview reports it) can be turned into a module offset. */
    FILE *m = fopen("/proc/self/maps", "r");
    if (m) {
        char line[512];
        while (fgets(line, sizeof line, m)) {
            if (strstr(line, "libtotk_guest.so")) {
                uintptr_t base = (uintptr_t)strtoull(line, NULL, 16);
                int fd = open("/data/storage/el2/base/haps/entry/files/crash.log", O_WRONLY | O_CREAT | O_APPEND, 0644);
                if (fd >= 0) { char b[96]; int n = snprintf(b, sizeof b, "[botw-dbg] guest lib base %#llx\n", (unsigned long long)base); write(fd, b, n); close(fd); }
                break;
            }
        }
        fclose(m);
    }
}
