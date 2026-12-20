#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <wchar.h>

// KiriKiriZ x86 ABI interfaces (verified directly against plugin/krkrsteam.dll)
struct iTVPFunctionExporter {
    virtual bool __stdcall QueryFunctions(const wchar_t **name, void **function, unsigned int count) = 0;
    virtual bool __stdcall QueryFunctionsByNarrowString(const char **name, void **function, unsigned int count) = 0;
};

struct tTVPContinuousEventCallbackIntf {
    virtual void __stdcall OnContinuousCallback(uint64_t tick) = 0;
};

struct MiniTTSTR {
    void *Ptr;
};

// Zero-padded tTJSVariant placeholder (tvtVoid == 0)
struct MiniVariant {
    unsigned char raw[64];
};

typedef void (__stdcall *FnTJSStringCtorW)(MiniTTSTR *self, const wchar_t *str);
typedef void (__stdcall *FnTJSVariantStringRelease)(void *self);
typedef void (__stdcall *FnTVPExecuteExpression)(const MiniTTSTR *content, MiniVariant *result);
typedef void (__stdcall *FnTVPAddContinuousEventHook)(tTVPContinuousEventCallbackIntf *cb);
typedef void (__stdcall *FnTVPRemoveContinuousEventHook)(tTVPContinuousEventCallbackIntf *cb);
typedef void (__stdcall *FnTVPAddLog)(const MiniTTSTR *line);

static FnTJSStringCtorW g_strCtorW = nullptr;
static FnTJSVariantStringRelease g_varStrRelease = nullptr;
static FnTVPExecuteExpression g_execExpr = nullptr;
static FnTVPAddContinuousEventHook g_addHook = nullptr;
static FnTVPRemoveContinuousEventHook g_remHook = nullptr;
static FnTVPAddLog g_addLog = nullptr;

static const wchar_t *LOG_PATH = L"d:\\Projects\\Senrenbanka\\docs\\engine_inspect\\probe_tpm.log";

static void LogLine(const char *msg) {
    FILE *f = _wfopen(LOG_PATH, L"ab");
    if (!f) {
        wchar_t exePath[MAX_PATH] = {0};
        GetModuleFileNameW(nullptr, exePath, MAX_PATH);
        wchar_t *sl = wcsrchr(exePath, L'\\');
        if (sl) *(sl + 1) = L'\0';
        wcscat(exePath, L"_mod_tpm.log");
        f = _wfopen(exePath, L"ab");
    }
    if (f) {
        fprintf(f, "[%lu] %s\r\n", (unsigned long)GetTickCount(), msg);
        fclose(f);
    }
}

static void ExecTJS(const wchar_t *expr) {
    if (!g_execExpr || !g_strCtorW) return;
    MiniTTSTR s;
    s.Ptr = nullptr;
    g_strCtorW(&s, expr);
    MiniVariant res;
    memset(&res, 0, sizeof(res));
    g_execExpr(&s, &res);
    if (s.Ptr && g_varStrRelease) {
        g_varStrRelease(s.Ptr);
        s.Ptr = nullptr;
    }
}

struct ModBootCallback : public tTVPContinuousEventCallbackIntf {
    uint64_t lastTick;
    int attempts;
    bool done;

    ModBootCallback() : lastTick(0), attempts(0), done(false) {}

    virtual void __stdcall OnContinuousCallback(uint64_t tick) override {
        if (done) return;
        if (lastTick != 0 && tick - lastTick < 500) return;
        lastTick = tick;
        attempts++;

        char buf[128];
        sprintf(buf, "OnContinuousCallback attempt=%d tick=%llu", attempts, (unsigned long long)tick);
        LogLine(buf);

        // Once kag is ready, mount patch2.xp3 and run probe_init.tjs (or mod_bootstrap.tjs)
        const wchar_t *bootExpr =
            L"((function(){"
            L" if (typeof global.kag == 'undefined' || global.kag === void) return 0;"
            L" if (global.__scmBooted) return 1;"
            L" global.__scmBooted = true;"
            L" var p2 = System.exePath + 'patch2.xp3';"
            L" if (Storages.isExistentStorage(p2)) {"
            L"   Storages.addAutoPath(p2 + '>');"
            L" }"
            L" if (Storages.isExistentStorage('mod_bootstrap.tjs')) {"
            L"   Scripts.execStorage('mod_bootstrap.tjs');"
            L" } else if (Storages.isExistentStorage('probe_init.tjs')) {"
            L"   Scripts.execStorage('probe_init.tjs');"
            L" }"
            L" return 1;"
            L"})())";

        ExecTJS(bootExpr);

        // Check via a marker flag set by TJS or stop after enough attempts
        // Actually check by reading a tiny global flag through a wrapper file or just keep checking?
        // Safer: unhook on attempt where marker exists in a temp file written by bootExpr?
        // Better: call a tiny helper checking if __scmBooted is true using a known sentinel in res!
        if (g_execExpr && g_strCtorW) {
            MiniTTSTR s;
            s.Ptr = nullptr;
            g_strCtorW(&s, L"(global.__scmBooted ? 1 : 0)");
            MiniVariant res;
            memset(&res, 0, sizeof(res));
            g_execExpr(&s, &res);
            if (s.Ptr && g_varStrRelease) {
                g_varStrRelease(s.Ptr);
            }
            // In TJS2 tTJSVariant: tvtVoid=0, tvtObject=1, tvtString=2, tvtOctet=3, tvtInteger=4, tvtReal=5
            int32_t vtype = *(int32_t *)(res.raw);
            int64_t vval = *(int64_t *)(res.raw + 8);
            sprintf(buf, "  check __scmBooted: type=%d val=%lld", (int)vtype, (long long)vval);
            LogLine(buf);
            if ((vtype == 4 && vval == 1) || attempts >= 60) {
                done = true;
                if (g_remHook) {
                    g_remHook(this);
                    LogLine("Removed continuous event hook.");
                }
            }
        }
    }
};

static ModBootCallback g_callback;
static bool g_hooked = false;

static void *QuerySym(iTVPFunctionExporter *exp, const char *sig) {
    void *fn = nullptr;
    bool ok = exp->QueryFunctionsByNarrowString(&sig, &fn, 1);
    char buf[256];
    snprintf(buf, sizeof(buf), "SYM %-72s -> ok=%d ptr=%p", sig, ok ? 1 : 0, fn);
    LogLine(buf);
    return ok ? fn : nullptr;
}

extern "C" __declspec(dllexport) HRESULT __stdcall V2Link(iTVPFunctionExporter *exporter) {
    LogLine("=== V2Link called ===");
    if (!exporter) {
        LogLine("ERROR: exporter is null");
        return E_FAIL;
    }

    g_strCtorW      = (FnTJSStringCtorW)QuerySym(exporter, "tTJSString::tTJSString(const tjs_char *)");
    g_varStrRelease = (FnTJSVariantStringRelease)QuerySym(exporter, "void tTJSVariantString::Release()");
    g_execExpr      = (FnTVPExecuteExpression)QuerySym(exporter, "void ::TVPExecuteExpression(const ttstr &,tTJSVariant *)");
    g_addHook       = (FnTVPAddContinuousEventHook)QuerySym(exporter, "void ::TVPAddContinuousEventHook(tTVPContinuousEventCallbackIntf *)");
    g_remHook       = (FnTVPRemoveContinuousEventHook)QuerySym(exporter, "void ::TVPRemoveContinuousEventHook(tTVPContinuousEventCallbackIntf *)");
    g_addLog        = (FnTVPAddLog)QuerySym(exporter, "void ::TVPAddLog(const ttstr &)");

    if (g_strCtorW && g_execExpr && g_addHook) {
        g_callback.lastTick = 0;
        g_callback.attempts = 0;
        g_callback.done = false;
        g_addHook(&g_callback);
        g_hooked = true;
        LogLine("Registered continuous event hook OK.");
    } else {
        LogLine("ERROR: missing required engine symbols.");
    }
    return S_OK;
}

extern "C" __declspec(dllexport) HRESULT __stdcall V2Unlink() {
    LogLine("=== V2Unlink called ===");
    if (g_hooked && g_remHook) {
        g_remHook(&g_callback);
        g_hooked = false;
    }
    return S_OK;
}

BOOL WINAPI DllMain(HINSTANCE hInst, DWORD reason, LPVOID) {
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(hInst);
    }
    return TRUE;
}
