#Requires AutoHotkey v2.0
#SingleInstance Force
SetTitleMatchMode 2  ; Partial title matching

; Path to the TI-RADS executable
exePath := "C:\projects\tirads_reporting_app\dist\tirads_app.exe"
workingDir := "C:\projects\tirads_reporting_app"
appTitle := "TI-RADS Builder"  ; Simplified title matching

RunOrActivate() {
    global exePath, workingDir, appTitle
    ; Check if window exists
    if WinExist(appTitle) {
        WinActivate(appTitle)
        return
    }
    ; Launch the app if not found
    try {
        Run(exePath, workingDir)
    }
    catch Error as e {
        MsgBox("Error launching app: " . e.Message, "TI-RADS Error", "Icon!")
    }
}

; Main hotkey: Ctrl+Alt+T
^!t::RunOrActivate()

; Text expansion with CapsLock
#HotIf GetKeyState("CapsLock", "T")
::TIRADSTEMPGO::
{
    Send("{BS 12}")
    RunOrActivate()
}
#HotIf
