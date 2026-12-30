#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define Q 34
#define CAP 8388608
static char *put(char *o, const char *s) { while (*s) *o++ = *s++; return o; }
static char *slurp(const char *path) {
    FILE *f = fopen(path, "rb"); long n; char *b; size_t g;
    if (!f) return NULL;
    fseek(f, 0, SEEK_END); n = ftell(f); fseek(f, 0, SEEK_SET);
    b = (char *)malloc((size_t)n + 1); if (!b) { fclose(f); return NULL; }
    g = fread(b, 1, (size_t)n, f); b[g] = 0; fclose(f); return b;
}
static void esc(const char *in, char *out, size_t cap) {
    size_t o = 0; const char *p;
    for (p = in; *p && o + 8 < cap; p++) {
        unsigned char c = (unsigned char)*p;
        if (c == 34 || c == 92) { out[o++] = 92; out[o++] = (char)c; }
        else if (c == 10) { out[o++] = 92; out[o++] = 110; }
        else if (c == 13) { out[o++] = 92; out[o++] = 114; }
        else if (c == 9) { out[o++] = 92; out[o++] = 116; }
        else if (c < 32) { out[o++] = 92; out[o++] = 117; sprintf(out + o, "%04x", c); o += 4; }
        else out[o++] = (char)c;
    }
    out[o] = 0;
}
static void unesc(const char *in, size_t len, char *out, size_t cap) {
    size_t o = 0, i = 0;
    while (i < len && o + 4 < cap) {
        if (in[i] != 92) { out[o++] = in[i++]; continue; }
        i++;
        if (i >= len) break;
        if (in[i] == 'n') out[o++] = 10;
        else if (in[i] == 'r') out[o++] = 13;
        else if (in[i] == 't') out[o++] = 9;
        else if (in[i] == 'u') { i += 4; out[o++] = 63; }
        else out[o++] = in[i];
        i++;
    }
    out[o] = 0;
}
static char *field(const char *text, const char *key, int last) {
    char pat[128]; char *at = NULL, *scan = (char *)text;
    sprintf(pat, "%c%s%c", Q, key, Q);
    while ((scan = strstr(scan, pat)) != NULL) { at = scan; scan += strlen(pat); }
    if (!at) return NULL;
    if (!last) at = strstr((char *)text, pat);
    at += strlen(pat);
    while (*at == ' ' || *at == ':') at++;
    if (*at != Q) return NULL;
    return at + 1;
}
static void emit(const char *text, const char *key, int last) {
    char *v = field(text, key, last), *e;
    size_t len;
    char *plain;
    if (!v) { printf("%s=absent\n", key); return; }
    e = v;
    while (*e) { if (*e == 92 && e[1]) { e += 2; continue; } if (*e == Q) break; e++; }
    len = (size_t)(e - v);
    plain = (char *)malloc(len + 8);
    if (!plain) return;
    unesc(v, len, plain, len + 8);
    printf("%s=%s\n", key, plain[0] ? plain : "(empty)");
    free(plain);
}
int main(int argc, char **argv) {
    char *cmd, *escaped, *payload, *script, *line, *text, *o;
    HANDLE inR = NULL, inW = NULL, outR = NULL, outW = NULL;
    SECURITY_ATTRIBUTES sa; STARTUPINFOA si; PROCESS_INFORMATION pi;
    DWORD total = 0, got = 0, code = 0, written = 0;
    if (argc < 3) { printf("usage: de_exec <host> <command-file>\n"); return 2; }
    cmd = slurp(argv[2]);
    if (!cmd) { printf("command-file-absent\n"); return 2; }
    escaped = (char *)malloc(CAP); payload = (char *)malloc(CAP);
    script = (char *)malloc(CAP); line = (char *)malloc(4096); text = (char *)malloc(CAP);
    if (!escaped || !payload || !script || !line || !text) return 2;
    esc(cmd, escaped, CAP);
    o = payload;
    o = put(o, "{"); *o++ = Q; o = put(o, "command"); *o++ = Q; *o++ = ':';
    *o++ = Q; o = put(o, escaped); *o++ = Q; *o++ = ',';
    *o++ = Q; o = put(o, "timeout_ms"); *o++ = Q; o = put(o, ":180000}"); *o = 0;
    o = script;
    o = put(o, "cat > /tmp/de_exec_payload.json <<'DE_EXEC_PAYLOAD_9F3A'\n");
    o = put(o, payload); *o++ = 10;
    o = put(o, "DE_EXEC_PAYLOAD_9F3A\npopit-call shell.exec ");
    *o++ = Q; o = put(o, "$(cat /tmp/de_exec_payload.json)"); *o++ = Q; *o++ = 10; *o = 0;
    o = line;
    o = put(o, "wsl.exe -d Debian -u root -- /usr/bin/ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new -o ConnectTimeout=10 -i /root/m0/id_ed25519 root@");
    o = put(o, argv[1]); o = put(o, " sh -s"); *o = 0;
    sa.nLength = sizeof(sa); sa.lpSecurityDescriptor = NULL; sa.bInheritHandle = TRUE;
    if (!CreatePipe(&inR, &inW, &sa, 0)) return 2;
    if (!CreatePipe(&outR, &outW, &sa, 0)) return 2;
    SetHandleInformation(inW, HANDLE_FLAG_INHERIT, 0);
    SetHandleInformation(outR, HANDLE_FLAG_INHERIT, 0);
    ZeroMemory(&si, sizeof(si)); si.cb = sizeof(si); si.dwFlags = STARTF_USESTDHANDLES;
    si.hStdInput = inR; si.hStdOutput = outW; si.hStdError = outW;
    ZeroMemory(&pi, sizeof(pi));
    if (!CreateProcessA(NULL, line, NULL, NULL, TRUE, 0, NULL, NULL, &si, &pi)) {
        printf("process-failed %lu\n", (unsigned long)GetLastError()); return 2;
    }
    CloseHandle(inR); CloseHandle(outW);
    WriteFile(inW, script, (DWORD)strlen(script), &written, NULL);
    CloseHandle(inW);
    while (total + 4096 < CAP && ReadFile(outR, text + total, 4096, &got, NULL) && got > 0) total += got;
    text[total] = 0;
    WaitForSingleObject(pi.hProcess, 240000);
    GetExitCodeProcess(pi.hProcess, &code);
    printf("exit=%lu host=%s bytes=%lu\n", (unsigned long)code, argv[1], (unsigned long)total);
    emit(text, "task_id", 0);
    emit(text, "call_digest", 0);
    emit(text, "caller_fingerprint", 0);
    emit(text, "tls", 0);
    puts("--- stdout ---");
    emit(text, "stdout", 1);
    puts("--- end ---");
    return 0;
}
