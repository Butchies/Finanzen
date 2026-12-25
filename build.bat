@echo off
rem Baut FinanzMonitor.exe mit dem in Windows enthaltenen Compiler
cd /d "%~dp0"
"%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /codepage:65001 /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:System.Security.dll /out:FinanzMonitor.exe src\*.cs
pause
