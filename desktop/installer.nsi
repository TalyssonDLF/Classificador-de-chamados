Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
!include "WinVer.nsh"
Name "Nexo"
OutFile "../web/downloads/Nexo-1.0.0-Windows-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\Nexo"
RequestExecutionLevel user
SetCompressor /SOLID lzma
!define MUI_ICON "Nexo.ico"
!define MUI_UNICON "Nexo.ico"
!define MUI_FINISHPAGE_RUN "$INSTDIR\Nexo.exe"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "PortugueseBR"
Function .onInit
  ${IfNot} ${RunningX64}
  ${OrIfNot} ${AtLeastWin10}
    MessageBox MB_ICONSTOP "Use Windows 10 ou 11 de 64 bits."
    Abort
  ${EndIf}
FunctionEnd
Section "Nexo"
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  File "/oname=Nexo.exe" "target/x86_64-pc-windows-gnu/release/nexo.exe"
  File "target/WebView2Loader.dll"
  File "target/Avisos.txt"
  WriteUninstaller "$INSTDIR\Desinstalar.exe"
  CreateShortcut "$SMPROGRAMS\Nexo.lnk" "$INSTDIR\Nexo.exe"
  CreateShortcut "$DESKTOP\Nexo.lnk" "$INSTDIR\Nexo.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Nexo" "DisplayName" "Nexo"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Nexo" "DisplayVersion" "1.0.0"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Nexo" "DisplayIcon" "$INSTDIR\Nexo.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Nexo" "UninstallString" '$\"$INSTDIR\Desinstalar.exe$\"'
SectionEnd
Section "Uninstall"
  SetShellVarContext current
  Delete "$DESKTOP\Nexo.lnk"
  Delete "$SMPROGRAMS\Nexo.lnk"
  Delete "$INSTDIR\Nexo.exe"
  Delete "$INSTDIR\WebView2Loader.dll"
  Delete "$INSTDIR\Avisos.txt"
  Delete "$INSTDIR\Desinstalar.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Nexo"
SectionEnd
