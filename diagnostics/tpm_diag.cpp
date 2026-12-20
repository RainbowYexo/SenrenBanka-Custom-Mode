#include <windows.h>
#include <stdio.h>

static HMODULE g_hMod = nullptr;
static const wchar_t *LOG_PATH = L"d:\\Projects\\Senrenbanka\\diagnostics\\results\\exp2_tpm_diag.log";

static void DiagLog(const char *tag, void *ptr) {
    wchar_t selfPath[MAX_PATH] = {0};
    if (g_hMod) {
        GetModuleFileNameW(g_hMod, selfPath, MAX_PATH);
    }
    char selfUtf8[MAX_PATH * 2] = {0};
    WideCharToMultiByte(CP_UTF8, 0, selfPath, -1, selfUtf8, sizeof(selfUtf8) - 1, nullptr, nullptr);

    FILE *f = _wfopen(LOG_PATH, L"ab");
    if (f) {
        fprintf(f, "[%lu] %s ptr=%p path=%s\r\n",
                (unsigned long)GetTickCount(), tag, ptr, selfUtf8);
        fclose(f);
    }
}

extern "C" __declspec(dllexport) HRESULT __stdcall V2Link(void *exporter) {
    DiagLog("V2Link CALLED", exporter);
    return S_OK;
}

extern "C" __declspec(dllexport) HRESULT __stdcall V2Unlink() {
    DiagLog("V2Unlink CALLED", nullptr);
    return S_OK;
}

BOOL WINAPI DllMain(HINSTANCE hInst, DWORD reason, LPVOID) {
    if (reason == DLL_PROCESS_ATTACH) {
        g_hMod = hInst;
        DisableThreadLibraryCalls(hInst);
        DiagLog("DllMain ATTACH", (void *)hInst);
    }
    return TRUE;
}
