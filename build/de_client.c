#include <windows.h>
#include <winhttp.h>
#include <wincrypt.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#pragma comment(lib, "winhttp.lib")
#pragma comment(lib, "crypt32.lib")
#define Q 34

static void wide(const char *in, wchar_t *out, int cap) {
    MultiByteToWideChar(CP_UTF8, 0, in, -1, out, cap);
}

static void hexhash(const BYTE *bytes, DWORD len, char *out) {
    DWORD i;
    for (i = 0; i < len; i++) sprintf(out + i * 2, "%02x", bytes[i]);
    out[len * 2] = 0;
}

static char *slurp(const char *path, DWORD *len) {
    FILE *f = fopen(path, "rb"); long n; char *b; size_t g;
    *len = 0;
    if (!f) return NULL;
    fseek(f, 0, SEEK_END); n = ftell(f); fseek(f, 0, SEEK_SET);
    b = (char *)malloc((size_t)n + 1);
    if (!b) { fclose(f); return NULL; }
    g = fread(b, 1, (size_t)n, f); b[g] = 0; fclose(f);
    *len = (DWORD)g;
    return b;
}

static void emit_escaped(const char *text, DWORD len) {
    DWORD i;
    for (i = 0; i < len; i++) {
        unsigned char c = (unsigned char)text[i];
        if (c == 34 || c == 92) { putchar(92); putchar((char)c); }
        else if (c == 10) { putchar(92); putchar('n'); }
        else if (c == 13) { putchar(92); putchar('r'); }
        else if (c == 9) { putchar(92); putchar('t'); }
        else if (c < 32) putchar(' ');
        else putchar((char)c);
    }
}

int main(int argc, char **argv) {
    wchar_t whost[256], wpath[1024], wmethod[16], wheaders[1024];
    HINTERNET session, connect, request;
    DWORD flags, size, status = 0, read = 0, total = 0;
    char *body = NULL, *buffer;
    char path[1024];
    DWORD body_len = 0;
    PCCERT_CONTEXT cert = NULL;
    BYTE hash[64];
    DWORD hash_len = sizeof(hash);
    char pin[200], pinned[200];
    int pinned_ok = 0;
    int have_headers = 0;
    if (argc < 6) {
        printf("usage: de_client <host> <port> <method> <path-without-leading-slash> <body-file|-> <pinned-sha256> [headers]\n");
        return 2;
    }
    if (argv[4][0] == '/') strncpy(path, argv[4], sizeof(path) - 1);
    else { path[0] = '/'; strncpy(path + 1, argv[4], sizeof(path) - 2); }
    path[sizeof(path) - 1] = 0;
    wide(argv[1], whost, 256);
    wide(argv[3], wmethod, 16);
    wide(path, wpath, 1024);
    if (strcmp(argv[5], "-") != 0) body = slurp(argv[5], &body_len);
    strcpy(pinned, argv[6]);
    if (argc > 7 && strlen(argv[7]) > 0) { wide(argv[7], wheaders, 1024); have_headers = 1; }
    session = WinHttpOpen(L"deadlock-classic-tls-test/1", WINHTTP_ACCESS_TYPE_DEFAULT_PROXY,
                          WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
    if (!session) { printf("open-failed\n"); return 2; }
    connect = WinHttpConnect(session, whost, (INTERNET_PORT)atoi(argv[2]), 0);
    if (!connect) { printf("connect-failed\n"); return 2; }
    request = WinHttpOpenRequest(connect, wmethod, wpath, NULL, WINHTTP_NO_REFERER,
                                 WINHTTP_DEFAULT_ACCEPT_TYPES, WINHTTP_FLAG_SECURE);
    if (!request) { printf("request-failed\n"); return 2; }
    flags = SECURITY_FLAG_IGNORE_UNKNOWN_CA | SECURITY_FLAG_IGNORE_CERT_CN_INVALID
          | SECURITY_FLAG_IGNORE_CERT_DATE_INVALID;
    WinHttpSetOption(request, WINHTTP_OPTION_SECURITY_FLAGS, &flags, sizeof(flags));
    if (!WinHttpSendRequest(request,
                            have_headers ? wheaders : WINHTTP_NO_ADDITIONAL_HEADERS,
                            have_headers ? (DWORD)-1L : 0,
                            body_len ? body : WINHTTP_NO_REQUEST_DATA, body_len, body_len, 0)) {
        printf("{\"held\":false,\"code\":\"send-failed\",\"error\":%lu}\n", GetLastError());
        return 2;
    }
    if (!WinHttpReceiveResponse(request, NULL)) {
        printf("{\"held\":false,\"code\":\"receive-failed\",\"error\":%lu}\n", GetLastError());
        return 2;
    }
    size = sizeof(status);
    WinHttpQueryHeaders(request, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER,
                        WINHTTP_HEADER_NAME_BY_INDEX, &status, &size, WINHTTP_NO_HEADER_INDEX);
    size = sizeof(cert);
    if (WinHttpQueryOption(request, WINHTTP_OPTION_SERVER_CERT_CONTEXT, &cert, &size) && cert) {
        if (CryptHashCertificate(0, CALG_SHA_256, 0, cert->pbCertEncoded, cert->cbCertEncoded,
                                 hash, &hash_len)) {
            hexhash(hash, hash_len, pin);
            if (_stricmp(pin, pinned) == 0) pinned_ok = 1;
        }
        CertFreeCertificateContext(cert);
    }
    buffer = (char *)malloc(65536);
    printf("{\"method\":%c%s%c,\"path\":%c%s%c,\"status\":%lu,\"tls\":%cTLS%c,"
           "\"cert_sha256\":%c%s%c,\"pinned\":%s,\"body\":%c",
           Q, argv[3], Q, Q, path, Q, (unsigned long)status, Q, Q,
           Q, hash_len ? pin : "absent", Q, pinned_ok ? "match" : "mismatch", Q);
    while (buffer && WinHttpReadData(request, buffer, 65536, &read) && read > 0) {
        emit_escaped(buffer, read);
        total += read;
    }
    printf("%c,\"bytes\":%lu}\n", Q, (unsigned long)total);
    if (buffer) free(buffer);
    WinHttpCloseHandle(request);
    WinHttpCloseHandle(connect);
    WinHttpCloseHandle(session);
    return pinned_ok ? 0 : 3;
}
