#include <windows.h>
#include <shellapi.h>
int WINAPI WinMain(HINSTANCE a,HINSTANCE b,LPSTR args,int show){
 const wchar_t *url=L"https://butchies-groove.duckdns.org:8931/";
 if((INT_PTR)ShellExecuteW(NULL,L"open",url,NULL,NULL,SW_SHOWNORMAL)<=32){
  MessageBoxW(NULL,L"Kein HTTPS-Browser gefunden.",L"Gezeiten",MB_ICONERROR);return 1;
 }
 return 0;
}
