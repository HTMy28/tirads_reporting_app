; AutoHotkey v2 – המרת ניסוח TI-RADS לנקבית ואיחוד מאפיינים לשורה אחת
#Requires AutoHotkey v2.0+
#SingleInstance Force
#Warn
SetTitleMatchMode "RegEx"
A_SendMode := "Input"

; ====== קיצור דרך ======
^!#t:: TransformSelection()

; ====== פונקציה ראשית ======
TransformSelection() {
    orig := CopySelectionText()
    if (orig = "")
        return

    ; ננקה רווחים מיותרים בקצוות ונאחד קווים שבורים כפולים
    txt := CleanupText(orig)

    ; נעבד כל "קשרית מס' …" כבלוק נפרד
    blocks := SplitIntoNoduleBlocks(txt)

    for i, block in blocks {
        blocks[i] := RephraseNoduleBlock(block)
    }

    out := RTrim(JoinWithDoubleNewline(blocks), "`r`n")
    PasteText(out)
}

; ====== עיבוד בלוק של קשרית ======
RephraseNoduleBlock(block) {
    ; נשמור קווים לפי סוג
    lines := StrSplit(block, "`n", " `t`r")
    noduleLine := ""
    tiradsLine := ""
    recommendationLines := []
    narrativeKeep := []
    attrs := Map()  ; composition, echogenicity, shape, margins, foci, foci_extra

    for _, L in lines {
        if RegExMatch(L, "^\s*TI-?RADS\s*:", &m) {
            tiradsLine := EnsureLineEndsWithPeriod(L)
            continue
        }
        if RegExMatch(L, "ACR TI-?RADS|מומלץ|אין צורך במעקב", &m) {
            recommendationLines.Push(EnsureLineEndsWithPeriod(L))
            continue
        }
        if RegExMatch(L, "^\s*קשרית\s*מס'", &m) {
            ; עיבוד נוסף של שורת הקשרית - שינוי בין-קוטבי לבין-קוטבית
            L := RegExReplace(L, "\bבינ?-?קוטבי\b", "בין-קוטבית")
            noduleLine := EnsureLineEndsWithComma(L)
            continue
        }
        ; אם יש משפט נרטיבי שמכיל כבר TRX בסוף – נשמור אותו ונשקול להשמיט TI-RADS נפרד
        if RegExMatch(L, "TR[1-5]\.?$") {
            narrativeKeep.Push(EnsureLineEndsWithPeriod(L))
            continue
        }

        ; לכידת מאפיינים לפי כותרות
        if RegExMatch(L, "^\s*הרכב\s*:\s*(.+)$", &m) {
            attrs["composition"] := FeminizeComposition(m[1])
            continue
        }
        if RegExMatch(L, "^\s*אקוגניות\s*:\s*(.+)$", &m) {
            attrs["echogenicity"] := FeminizeEchogenicity(m[1])
            continue
        }
        if RegExMatch(L, "^\s*צורה\s*:\s*(.+)$", &m) {
            attrs["shape"] := FeminizeShape(m[1])
            continue
        }
        if RegExMatch(L, "^\s*גבולות\s*:\s*(.+)$", &m) {
            attrs["margins"] := NormalizeMargins(m[1])
            continue
        }
        if RegExMatch(L, "^\s*מוקדים\s+אקוגניים\s*:\s*(.+)$", &m) {
            attrs["foci"] := NormalizeFoci(m[1])
            continue
        }
        if RegExMatch(L, "^\s*מוקדים\s+אקוגניים\s+נוספים\s*:\s*(.+)$", &m) {
            attrs["foci_extra"] := NormalizeFoci(m[1])  ; אותה נורמליזציה
            continue
        }

        ; שורה כללית – נשמור אם רלוונטית (כמו קווי הפרדה או כותרות אונה)
        if (Trim(L) != "") {
            ; הסרת "בהיקף" מיותר מ"הסתיידויות פריפריות בהיקף"
            L := RegExReplace(L, "\bפריפריות\s+בהיקף\b", "פריפריות")
            ; תיקון בין-קוטבי לבין-קוטבית גם בשורות כלליות
            L := RegExReplace(L, "\bבינ?-?קוטבי\b", "בין-קוטבית")
            ; תיקון היפראקוגני להיפראקוגנית
            L := RegExReplace(L, "\bהיפראקוגני\b", "היפראקוגנית")
            narrativeKeep.Push(EnsureLineEndsWithPeriodOrDash(L))
        }
    }

    ; בניית שורת מאפיינים מאוחדת (ללא תגיות)
    attrParts := []
    For key, val in attrs {
        if (val != "")
            attrParts.Push(val)
    }
    attrJoined := JoinWithComma(attrParts)

    outLines := []

    if (noduleLine != "")
        outLines.Push(noduleLine)

    ; אם יש מאפיינים – נוסיף אותם בשורה אחת
    if (attrJoined != "") {
        ; אם שורת הקשרית נגמרת בפסיק, לא נוסיף עוד פסיק מיותר
        if (outLines.Length = 0) {
            outLines.Push(EnsureLineEndsWithComma("קשרית — "))
        }
        outLines[outLines.Length] := TrimRightComma(outLines[outLines.Length]) . ", " . RTrim(attrJoined, ".") . "."
    }

    ; אם קיימת שורה נרטיבית עם TRX בקצה – נשמור אותה ונשמיט TI-RADS כפול
    if (narrativeKeep.Length) {
        for _, L in narrativeKeep
            outLines.Push(L)
        ; אם יש נרטיב עם TRX, לא נכפה הוספת TI-RADS בנפרד
        if (!HasInlineTR(narrativeKeep) && tiradsLine != "")
            outLines.Push(tiradsLine)
    } else {
        if (tiradsLine != "")
            outLines.Push(tiradsLine)
    }

    ; המלצות – תמיד בסוף כבלוק נפרד (עשוי להכיל יותר משורה)
    for _, L in recommendationLines
        outLines.Push(L)

    return JoinWithNewline(outLines)
}

; ====== מיפויים ונורמליזציות ======

FeminizeComposition(s) {
    ; המרה לנקבית וקיצור התגית
    s := Trim(s)
    
    ; הוצאת התגית "הרכב:" אם נשארה
    s := RegExReplace(s, "^\s*הרכב\s*:\s*", "")
    
    ; אם זה הרכב מעורב - נשמור "הרכב מעורב" ונשאיר בלשון זכר
    if RegExMatch(s, "\bמעורב\s*-\s*ציסטי\s+וסולידי\b") {
        ; אם לא מתחיל ב"הרכב", נוסיף
        if !RegExMatch(s, "^\s*הרכב\s+מעורב") {
            s := "הרכב " . s
        }
        return s
    }
    
    ; אחרת - נסיר "הרכב" ונמיר לנקבית
    s := RegExReplace(s, "^\s*הרכב\s+", "")
    
    ; ציסטי -> ציסטית | כמעט ציסטי לחלוטין -> כמעט ציסטית לחלוטין
    s := RegExReplace(s, "\bציסטי\b", "ציסטית")
    s := RegExReplace(s, "כמעט\s+ציסטי\s+לחלוטין", "כמעט ציסטית לחלוטין")
    
    ; ספוגי -> ספוגית
    s := RegExReplace(s, "\bספוגי\b", "ספוגית")
    
    ; סולידי -> סולידית | כמעט סולידי לחלוטין -> כמעט סולידית לחלוטין
    s := RegExReplace(s, "\bסולידי\b", "סולידית")
    s := RegExReplace(s, "כמעט\s+סולידי\s+לחלוטין", "כמעט סולידית לחלוטין")
    
    return s
}

FeminizeEchogenicity(s) {
    s := Trim(s)
    s := RegExReplace(s, "^\s*אקוגניות\s*:\s*", "")
    s := RegExReplace(s, "\bאנאקואי(ת)?\b", "אנאקואית")
    s := RegExReplace(s, "\bהיפראקוגני(ת)?\b", "היפראקוגנית")
    s := RegExReplace(s, "\bאיזואקוגני(ת)?\b", "איזואקוגנית")
    s := RegExReplace(s, "\bהיפואקוגני(ת)?\b", "היפואקוגנית")
    s := RegExReplace(s, "\bהיפואקוגני(?:ת)?\s+מאוד\b", "היפואקוגנית מאוד")
    return s
}

FeminizeShape(s) {
    s := Trim(s)
    s := RegExReplace(s, "^\s*צורה\s*:\s*", "")
    ; “לא גבוהה יותר מאשר רחבה” / “גבוהה יותר מאשר רחבה” – כבר נקבי
    return s
}

NormalizeMargins(s) {
    s := Trim(s)
    s := RegExReplace(s, "^\s*גבולות\s*:\s*", "")
    ; חלקים -> גבול חלק
    s := RegExReplace(s, "^\s*חלקים\b", "גבול חלק")
    ; אינו מוגדר היטב -> גבול אינו מוגדר היטב (גם עם ובלי התחלת שורה)
    s := RegExReplace(s, "^\s*אינו\s+מוגדר\s+היטב\b", "גבול אינו מוגדר היטב")
    s := RegExReplace(s, "\bאינו\s+מוגדר\s+היטב\b", "גבול אינו מוגדר היטב")
    ; גבול לובולרי/לא סדיר – נשאיר
    ; חדירה מחוץ לבלוטת התריס – נשאיר
    return s
}

NormalizeFoci(s) {
    s := Trim(s)
    s := RegExReplace(s, "^\s*מוקדים\s+אקוגניים(?:\s*נוספים)?\s*:\s*", "")
    ; “ללא” -> “ללא מוקדים אקוגניים (0)”
    if RegExMatch(s, "^\s*ללא\s*(\(0\))?") {
        return "ללא מוקדים אקוגניים (0)"
    }
    ; השאר – נשאיר כמות שהוא (כולל ניקוד נקודות)
    return s
}

; ====== Utilities ======
CopySelectionText() {
    prev := A_Clipboard
    A_Clipboard := ""
    Send "^c"
    ClipWait 0.5
    txt := A_Clipboard
    A_Clipboard := prev
    return txt
}

PasteText(s) {
    prev := A_Clipboard
    A_Clipboard := s
    Send "^v"
    Sleep 30
    A_Clipboard := prev
}

CleanupText(s) {
    s := RegExReplace(s, "[ \t]+$", "",, -1) ; הסרת רווחים בסוף שורות
    s := RegExReplace(s, "(?:\r\n|\r)", "`n") ; נרמול סוף שורה
    return Trim(s, "`n ")
}

SplitIntoNoduleBlocks(s) {
    ; נפריד לפי רווח כפול או מעבר שורה ריק – אך נשמר רצפים של קשרית
    arr := []
    cur := ""
    for line in StrSplit(s, "`n") {
        if (Trim(line) = "") {
            if (cur != "") {
                arr.Push(RTrim(cur, "`n"))
                cur := ""
            }
            continue
        }
        ; אם זו התחלה של קשרית חדשה ויש לנו תוכן קודם – נסגור בלוק
        if RegExMatch(line, "^\s*קשרית\s*מס'") && (cur != "") {
            arr.Push(RTrim(cur, "`n"))
            cur := ""
        }
        cur .= line . "`n"
    }
    if (cur != "")
        arr.Push(RTrim(cur, "`n"))
    return arr
}

; ====== Helper function for joining arrays ======
StrJoin(arr, delimiter) {
    if (arr.Length = 0)
        return ""
    result := arr[1]
    Loop arr.Length - 1 {
        result .= delimiter . arr[A_Index + 1]
    }
    return result
}

JoinWithComma(parts) {
    if (parts.Length = 0)
        return ""
    return StrJoin(parts, ", ")
}

JoinWithNewline(lines) {
    return StrJoin(lines, "`n")
}
JoinWithDoubleNewline(blocks) {
    return StrJoin(blocks, "`n`n")
}

EnsureLineEndsWithPeriod(s) {
    s := RTrim(s)
    s := RegExReplace(s, "[\.\x{05BE}]\s*$", "") ; בלי נקודה/מַקָּף גבוה בסוף
    return s . "."
}
EnsureLineEndsWithComma(s) {
    s := RTrim(s)
    s := RegExReplace(s, "[,]\s*$", "")
    return s . ","
}
EnsureLineEndsWithPeriodOrDash(s) {
    s := RTrim(s)
    if RegExMatch(s, "[-=]+$") ; קווי מפריד לשימור
        return s
    return EnsureLineEndsWithPeriod(s)
}
TrimRightComma(s) {
    return RegExReplace(RTrim(s), ",\s*$", "")
}
HasInlineTR(lines) {
    for _, L in lines {
        if RegExMatch(L, "TR[1-5]\.?$")
            return true
    }
    return false
}
