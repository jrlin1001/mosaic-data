// Mosaic Data portable launcher for Windows x64.
// Only Kernel32 is required. No shell, PATH lookup or file associations.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>

enum { CAP = 32768 };
static WCHAR base[CAP], interpreter[CAP], script[CAP], args[CAP];
static STARTUPINFOW startup;
static PROCESS_INFORMATION child;

// All strings are Unicode. Windows includes the final NUL in its command limit.
static BOOL append(WCHAR *dst, const WCHAR *src) {
    DWORD i = 0;
    while (dst[i]) ++i;
    while (*src && i < CAP - 1) dst[i++] = *src++;
    dst[i] = 0;
    return *src == 0;
}

static void fail(const char *message) {
    DWORD n = 0, count;
    while (message[n]) ++n;
    WriteFile(GetStdHandle(STD_ERROR_HANDLE), message, n, &count, NULL);
    DWORD owner;
    if (GetConsoleProcessList(&owner, 1) == 1) Sleep(6000);
    ExitProcess(1);
}

// The executable name has special quoting rules. Copy the rest verbatim so
// Windows CPython receives all original quotes, backslashes and empty values.
static const WCHAR *tail(void) {
    const WCHAR *p = GetCommandLineW();
    BOOL quoted = FALSE;
    while (*p) {
        if (*p == L'"') quoted = !quoted;
        else if (!quoted && (*p == L' ' || *p == L'\t')) break;
        ++p;
    }
    return p;
}

static BOOL WINAPI on_break(DWORD event) {
    // Python receives the same console event and handles shutdown itself.
    return event == CTRL_C_EVENT || event == CTRL_BREAK_EVENT;
}

void mainCRTStartup(void) {
    DWORD n = GetModuleFileNameW(NULL, base, CAP);
    if (!n || n >= CAP) fail("Mosaic Data could not locate the program folder.\r\n");
    while (n && base[n - 1] != L'\\' && base[n - 1] != L'/') --n;
    if (!n) fail("Mosaic Data needs an absolute program path.\r\n");
    base[n] = 0;
    if (!append(interpreter, base) || !append(interpreter, L"runtime\\python.exe") ||
        !append(script, base) || !append(script, L"bridge.py") ||
        !append(args, L"\"") || !append(args, interpreter) ||
        !append(args, L"\" -B -u -X utf8 \"") || !append(args, script) ||
        !append(args, L"\"") || !append(args, tail()))
        fail("Mosaic Data command line too long. Use a shorter path.\r\n");

    if (GetFileAttributesW(script) == INVALID_FILE_ATTRIBUTES)
        fail("Missing bridge.py. Extract the entire Mosaic Data ZIP before opening.\r\n");
    startup.cb = sizeof(startup);
    SetConsoleCtrlHandler(on_break, TRUE);
    if (!CreateProcessW(interpreter, args, NULL, NULL, FALSE, 0,
                        NULL, NULL, &startup, &child))
        fail("Cannot launch runtime\\python.exe. Extract the entire ZIP to a local folder.\r\n");
    CloseHandle(child.hThread);
    DWORD code = 1;
    if (WaitForSingleObject(child.hProcess, INFINITE) == WAIT_OBJECT_0)
        GetExitCodeProcess(child.hProcess, &code);
    CloseHandle(child.hProcess);
    ExitProcess(code);
}
