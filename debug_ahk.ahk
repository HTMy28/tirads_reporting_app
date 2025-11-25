#Requires AutoHotkey v2.0
#SingleInstance Force

; Simple test script
F12::
{
    MsgBox "Test hotkey works!", "AutoHotkey Test", "T2"
    return
}

; Test launching the executable
F11::
{
    exePath := "C:\projects\tirads_reporting_app\dist\tirads_app.exe"
    try {
        Run('"' exePath '"')
        MsgBox "App launched!", "Success", "T2"
    }
    catch Error as e {
        MsgBox "Error: " e.Message, "Failed", "T3"
    }
    return
}