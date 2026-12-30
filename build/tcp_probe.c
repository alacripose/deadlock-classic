#include <winsock2.h>
#include <ws2tcpip.h>
#include <stdio.h>
#include <stdlib.h>
#pragma comment(lib, "ws2_32.lib")

int main(int argc, char **argv) {
    WSADATA w; SOCKET s; struct sockaddr_in a; struct timeval tv;
    fd_set wf, rf; int rc; char buf[256];
    if (argc < 3) { printf("usage: tcp_probe <host> <port>\n"); return 2; }
    WSAStartup(MAKEWORD(2, 2), &w);
    s = socket(AF_INET, SOCK_STREAM, 0);
    a.sin_family = AF_INET;
    a.sin_port = htons((u_short)atoi(argv[2]));
    a.sin_addr.s_addr = inet_addr(argv[1]);
    if (a.sin_addr.s_addr == INADDR_NONE) { printf("bad-host\n"); return 2; }
    { u_long nb = 1; ioctlsocket(s, FIONBIO, &nb); }
    rc = connect(s, (struct sockaddr *)&a, sizeof(a));
    if (rc != 0 && WSAGetLastError() != WSAEWOULDBLOCK) {
        printf("connect=error code=%d\n", WSAGetLastError());
        return 2;
    }
    FD_ZERO(&wf); FD_SET(s, &wf);
    tv.tv_sec = 4; tv.tv_usec = 0;
    rc = select(0, NULL, &wf, NULL, &tv);
    if (rc == 0) { printf("connect=timeout port=%s\n", argv[2]); return 4; }
    printf("connect=ok port=%s\n", argv[2]);
    send(s, "GET /health.json HTTP/1.1\r\nHost: probe\r\nConnection: close\r\n\r\n", 57, 0);
    FD_ZERO(&rf); FD_SET(s, &rf);
    tv.tv_sec = 4; tv.tv_usec = 0;
    rc = select(0, NULL, &rf, NULL, &tv);
    if (rc == 0) { printf("reply=timeout\n"); return 5; }
    rc = recv(s, buf, sizeof(buf) - 1, 0);
    if (rc > 0) { buf[rc] = 0; printf("reply-bytes=%d first=%.24s\n", rc, buf); }
    else printf("reply=closed\n");
    closesocket(s);
    WSACleanup();
    return 0;
}
