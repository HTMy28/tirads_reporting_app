#Requires AutoHotkey v2.0
#SingleInstance Force
SetTitleMatchMode "RegEx"

; Path to the TI-RADS executable
exePath := "C:\projects\tirads_reporting_app\dist\tirads_app.exe"
workingDir := "C:\projects\tirads_reporting_app"
appTitle := "TI-RADS|TIRADS|tirads"  ; More flexible window title matching

; Test if the executable exists
if !FileExist(exePath) {
    MsgBox "Executable not found at: " exePath, "Error", "Icon! T3"
    ExitApp
}

RunOrActivate() {
    global exePath, workingDir, appTitle
    ; Debug message
    MsgBox "Attempting to run: " exePath, "Debug", "T2"
    
    if WinExist("i)" appTitle) {
        WinActivate
        MsgBox "Window found and activated", "Debug", "T1"
        return
    }
    try {
        ; Run the executable directly
        Run('"' exePath '"', workingDir)
        MsgBox "Executable started successfully", "Debug", "T2"
    }
    catch Error as e {
        MsgBox "Error starting app:`nPath: " exePath "`nWorking Dir: " workingDir "`n`nError: " e.Message, "TI-RADS Error", "Icon! T5"
    }
}

; Simple test hotkey
F12:: RunOrActivate()

; Original hotkeys
#HotIf GetKeyState("CapsLock", "T")
::TIRADSTEMPGO::{
    Send "{BS 12}"
    RunOrActivate()
}
#HotIf

^!t:: RunOrActivate()