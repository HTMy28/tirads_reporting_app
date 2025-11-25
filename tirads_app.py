# TI-RADS Builder v0.5 — Hebrew, Offline, RTL-friendly output (Dark default)
# Windows 11, Python 3.10+ (no external deps)
#
# v0.5 changes:
# - Default to DARK mode (light is optional via toggle).
# - Summary size format: round to 1 decimal, then drop trailing .0 (e.g., 5, 5.5).
# - D1/D2/D3 inputs on a SINGLE row in the nodule editor.
# - All windows resizable.
# - Added main-GUI checkbox to include teleradiology note line.
# - Cleaned file tail; removed duplicated/garbled code fragments; fixed all unterminated strings.
# - Added optional self-tests: run `py tirads_builder.py --selftest`.

import sys
import tkinter as tk
from tkinter import ttk, messagebox
import re
try:
    import ctypes
    from ctypes import wintypes
    HAS_CTYPES = True
except ImportError:
    HAS_CTYPES = False

# ---------- Constants ----------
LOBES_ORDER = ["אונה ימנית", "איסטמוס", "אונה שמאלית"]
POLES = ["קוטב עליון", "בין-קוטבית", "קוטב תחתון"]
DEPTHS = ["קדמית", "אמצעית", "אחורית"]
UNIT_OPTIONS = ["ס\"מ (cm)", "מ\"מ (mm)"]
TELERAD_NOTE = "הערה: הפענוח נכתב ע\"פ תמונות בלבד לאחר עיון בתמונות מרחוק (טלרדיולוגיה)."

COMPOSITION_OPTIONS = [
    ("ציסטי / כמעט ציסטי לחלוטין", 0),
    ("ספוגי", 0),
    ("מעורב - ציסטי וסולידי", 1),
    ("סולידי / כמעט סולידי לחלוטין", 2),
    ("לא ניתן לקבוע", 2),
]
ECHOGENICITY_OPTIONS = [
    ("אנאקואית", 0),
    ("היפראקוגנית", 1),
    ("איזואקוגנית", 1),
    ("היפואקוגנית", 2),
    ("היפואקוגנית מאוד", 3),
    ("לא ניתן לקבוע", 1),
]
SHAPE_OPTIONS = [
    ("לא גבוהה יותר מאשר רחבה", 0),
    ("גבוהה יותר מאשר רחבה", 3),
]
MARGINS_OPTIONS = [
    ("גבולות חלקים", 0),
    ("גבולות אינם מוגדרים היטב", 0),
    ("גבול לובולרי/לא סדיר", 2),
    ("חדירה מחוץ לבלוטת התריס", 3),
    ("לא ניתן לקבוע", 0),
]
# Echogenic foci — ADDITIVE (ignored when spongiform/cystic override is active)
FOCI_FIELDS = [
    ("מוקדים אקוגניים מנוקדים/מיקרוקלציפקציות", 3, "micro"),
    ("הסתיידויות פריפריות", 2, "peripheral"),  # Fixed: removed redundant "בהיקף"
    ("הסתיידויות מאקרוסקופיות", 1, "macro"),
    ("ארטיפקטים גדולים של זנב שביט", 0, "comet"),
]

# ACR 2017 thresholds (cm)
THRESHOLDS = {
    "TR3": {"FU": 1.5, "FNA": 2.5},
    "TR4": {"FU": 1.0, "FNA": 1.5},
    "TR5": {"FU": 0.5, "FNA": 1.0},
}

# VS Code-style dark palette for beautiful dark theme
DARK_BG = "#1e1e1e"          # VS Code main background
DARK_FG = "#d4d4d4"          # VS Code main text
DARK_SUB = "#252526"         # VS Code secondary background
DARK_ENTRY_BG = "#3c3c3c"    # VS Code input background
DARK_SEL_BG = "#264f78"      # VS Code selection background
DARK_SEL_FG = "#ffffff"      # VS Code selection text
DARK_BUTTON_BG = "#0e639c"   # VS Code button background
DARK_BUTTON_HOVER = "#1177bb" # VS Code button hover
DARK_ACCENT = "#007acc"      # VS Code accent blue
DARK_SUCCESS = "#4ec9b0"     # VS Code teal/cyan for success
DARK_WARNING = "#dcdcaa"     # VS Code yellow for warnings
DARK_ERROR = "#f44747"       # VS Code red for errors

# ---------- Helpers ----------

def parse_number(val: str) -> float:
    if not val:
        return 0.0
    s = val.strip().replace(" ", "").replace(",", ".")
    try:
        return float(s)
    except Exception:
        s2 = re.sub(r"[^0-9\.]", "", s)
        try:
            return float(s2)
        except Exception:
            return 0.0


def to_cm(value: float, unit_label: str) -> float:
    if unit_label.startswith("מ\"מ") or "mm" in unit_label:
        return round(value / 10.0, 3)
    return round(value, 3)


def fmt_cm(val: float) -> str:
    """Body format: always one decimal (e.g., 5.0, 5.5)."""
    try:
        return f"{val:.1f}"
    except Exception:
        return "0.0"


def fmt_cm_summary(val: float) -> str:
    """Summary format: one decimal, then strip trailing .0 (e.g., 5, 5.5)."""
    s = fmt_cm(val)
    return s[:-2] if s.endswith(".0") else s


def heb_mul_sign() -> str:
    return "×"


def dash_sep() -> str:
    return "—"


def join_dims_cm(*vals) -> str:
    parts = [fmt_cm(v) for v in vals if v and v > 0]
    if not parts:
        return "לא נמדד"
    if len(parts) == 1:
        return f"{parts[0]} ס\"מ"
    return f"{(' ' + heb_mul_sign() + ' ').join(parts)} ס\"מ"


def tr_order(tr: str) -> int:
    return {"TR5": 5, "TR4": 4, "TR3": 3, "TR2": 2, "TR1": 1}.get(tr, 0)


def set_window_dark_title_bar(window):
    """Set Windows dark mode title bar for the window"""
    if not HAS_CTYPES:
        return
    try:
        # Get the window handle
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        if not hwnd:
            hwnd = ctypes.windll.user32.FindWindowW(None, window.title())
        
        if hwnd:
            # Windows 10/11 dark mode title bar
            # DWMWA_USE_IMMERSIVE_DARK_MODE = 20
            value = ctypes.c_int(1)  # Enable dark mode
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, 20, ctypes.byref(value), ctypes.sizeof(value)
            )
    except Exception:
        # Fallback - try alternative method
        try:
            hwnd = window.winfo_id()
            value = ctypes.c_int(1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, 20, ctypes.byref(value), ctypes.sizeof(value)
            )
        except Exception:
            pass  # Silently fail if dark title bar isn't supported


# ---------- Data Classes ----------
class Nodule:
    def __init__(self, idx: int):
        self.idx = idx
        self.lobe = LOBES_ORDER[0]
        self.pole = POLES[1]
        self.depth = DEPTHS[1]
        self.free_loc = ""
        self.omit_location = False
        self.unit_label = UNIT_OPTIONS[0]
        self.d1_cm = 0.0
        self.d2_cm = 0.0
        self.d3_cm = 0.0
        self.comp_label, self.comp_pts = COMPOSITION_OPTIONS[0]
        self.echo_label, self.echo_pts = ECHOGENICITY_OPTIONS[2]
        self.shape_label, self.shape_pts = SHAPE_OPTIONS[0]
        self.margins_label, self.margins_pts = MARGINS_OPTIONS[0]
        self.foci = {key: False for _, _, key in FOCI_FIELDS}
        self.rim_obscures = False  # rim calcifications obscure features → TR4

    def is_override_benign(self) -> bool:
        return self.comp_label in ("ציסטי / כמעט ציסטי לחלוטין", "ספוגי") and not self.rim_obscures

    def max_dim(self) -> float:
        return max(self.d1_cm, self.d2_cm, self.d3_cm)

    def foci_points(self) -> int:
        if self.is_override_benign():
            return 0
        pts = 0
        for _, p, key in FOCI_FIELDS:
            if self.foci.get(key, False):
                pts += p
        return pts

    def total_points(self) -> int:
        if self.rim_obscures:
            return 4  # force TR4-equivalent
        if self.is_override_benign():
            return 0
        return int(self.comp_pts + self.echo_pts + self.shape_pts + self.margins_pts + self.foci_points())

    def tr_label(self) -> str:
        if self.rim_obscures:
            return "TR4"
        pts = self.total_points()
        if pts == 0:
            return "TR1"
        if pts == 2:
            return "TR2"
        if pts == 3:
            return "TR3"
        if 4 <= pts <= 6:
            return "TR4"
        return "TR5"

    def location_string(self) -> str:
        if self.omit_location:
            return ""
        base = f"{self.pole}, {self.depth}"
        if self.free_loc.strip():
            base += f", {self.free_loc.strip()}"
        return base

    def dims_string(self) -> str:
        return join_dims_cm(self.d1_cm, self.d2_cm, self.d3_cm)

    def breakdown_lines(self) -> list:
        lines = []
        if self.rim_obscures:
            lines.append("הסתיידויות פריפריות מסתירות את שאר המאפיינים, TR4.")
            return lines
        
        # Collect attributes for one flowing sentence
        attributes = []
        
        # Add composition with "הרכב" prefix
        attributes.append(f"הרכב {self.comp_label}")
        
        if not self.is_override_benign():
            # Add other attributes without labels
            attributes.append(self.echo_label)
            attributes.append(self.shape_label)
            attributes.append(self.margins_label)
            
            # Handle foci
            foci_list = []
            for label, p, key in FOCI_FIELDS:
                if self.foci.get(key, False):
                    foci_list.append(label)
            
            if foci_list:
                attributes.extend(foci_list)
            else:
                attributes.append("ללא מוקדים אקוגניים")
        
        # Join with Hebrew list formatting (a, b, c ו-d) and add final period
        if attributes:
            consolidated = join_hebrew_list(attributes) + "."
            lines.append(consolidated)
        
        return lines

def join_hebrew_list(items):
    """Join list items with proper Hebrew formatting: a, b, c ו-d"""
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    elif len(items) == 2:
        return f"{items[0]} ו{items[1]}"
    else:
        # For 3+ items: "a, b, c ו-d"
        return ", ".join(items[:-1]) + f" ו{items[-1]}"


class ExamModel:
    def __init__(self):
        self.has_prior = False
        self.parenchyma_hetero = False
        self.global_unit_label = UNIT_OPTIONS[0]     # cm by default for lobes
        self.isthmus_unit_label = UNIT_OPTIONS[1]    # mm by default for isthmus
        self.right = [0.0, 0.0, 0.0]
        self.left = [0.0, 0.0, 0.0]
        self.isthmus = 0.0
        self.doppler_normal = True
        self.any_prior_fna = False
        self.add_parathyroid_line = False
        self.add_nodes_line = False
        self.add_salivary_line = False
        self.add_telerad_note = False
        self.nodules = []
        self._next_id = 1

    def add_nodule(self) -> Nodule:
        n = Nodule(self._next_id)
        self._next_id += 1
        self.nodules.append(n)
        return n

    def delete_nodule(self, idx: int):
        self.nodules = [n for n in self.nodules if n.idx != idx]

    def sort_body_and_renumber(self):
        def lobe_key(n: Nodule):
            return LOBES_ORDER.index(n.lobe)
        def tr_rank(n: Nodule):
            return -tr_order(n.tr_label())
        def size_key(n: Nodule):
            return -n.max_dim()
        self.nodules.sort(key=lambda n: (lobe_key(n), tr_rank(n), size_key(n)))
        for i, n in enumerate(self.nodules, start=1):
            n.idx = i

    def sorted_for_summary(self):
        return sorted(self.nodules, key=lambda n: (-tr_order(n.tr_label()), -n.max_dim(), n.idx))


# ---------- UI ----------
class NoduleEditor(tk.Toplevel):
    def __init__(self, master, nodule: Nodule, on_save, on_add_another):
        super().__init__(master)
        self.title("עריכת קשרית TI-RADS")
        self.nodule = nodule
        self.on_save = on_save
        self.on_add_another = on_add_another
        self.resizable(True, True)
        self.grab_set()
        
        # Set dark background immediately
        self.configure(bg=DARK_BG)

        pad = 6
        row = 0
        # Location fields
        ttk.Label(self, text="אונה:").grid(row=row, column=2, sticky="e", padx=pad, pady=pad)
        self.lobe_var = tk.StringVar(value=self.nodule.lobe)
        ttk.Combobox(self, textvariable=self.lobe_var, values=LOBES_ORDER, state="readonly", width=18, justify="right").grid(row=row, column=3, sticky="e")

        ttk.Label(self, text="מיקום (קוטב):").grid(row=row, column=0, sticky="e", padx=pad)
        self.pole_var = tk.StringVar(value=self.nodule.pole)
        ttk.Combobox(self, textvariable=self.pole_var, values=POLES, state="readonly", width=18, justify="right").grid(row=row, column=1, sticky="e")

        row += 1
        ttk.Label(self, text="עומק:").grid(row=row, column=2, sticky="e", padx=pad, pady=pad)
        self.depth_var = tk.StringVar(value=self.nodule.depth)
        ttk.Combobox(self, textvariable=self.depth_var, values=DEPTHS, state="readonly", width=18, justify="right").grid(row=row, column=3, sticky="e")

        ttk.Label(self, text="תיאור חופשי:").grid(row=row, column=0, sticky="e", padx=pad)
        self.free_var = tk.StringVar(value=self.nodule.free_loc)
        ttk.Entry(self, textvariable=self.free_var, width=22, justify="right").grid(row=row, column=1, sticky="e")

        # Units + Dimensions (same row)
        row += 1
        ttk.Label(self, text="יחידת קלט (קשרית):").grid(row=row, column=2, sticky="e", padx=pad)
        self.unit_var = tk.StringVar(value=self.nodule.unit_label)
        self.unit_combo = ttk.Combobox(self, textvariable=self.unit_var, values=UNIT_OPTIONS, state="readonly", width=12, justify="right")
        self.unit_combo.grid(row=row, column=3, sticky="e")

        ttk.Label(self, text="מידות:").grid(row=row, column=0, sticky="e", padx=pad)
        row += 1
        # D1 × D2 × D3 on ONE row - centered with orange attention background
        self.d1_var = tk.StringVar(value="")
        self.d2_var = tk.StringVar(value="")
        self.d3_var = tk.StringVar(value="")
        
        # Create a centered frame for dimensions with orange background
        dims_frame = ttk.Frame(self)
        dims_frame.grid(row=row, column=0, columnspan=8, pady=8)
        dims_frame.configure(style='Dims.TFrame')
        
        # Configure orange background style for dimensions
        try:
            master.style.configure('Dims.TFrame', background='#ff8c00', relief='raised', borderwidth=2)
            master.style.configure('Dims.TLabel', background='#ff8c00', foreground='#000000', font=('Segoe UI', 9, 'bold'))
            master.style.configure('Dims.TEntry', fieldbackground='#ffffff', foreground='#000000', font=('Consolas', 10, 'bold'))
        except:
            pass
        
        # Layout D1, D2, D3 in a centered, prominent way
        ttk.Label(dims_frame, text="D1:", style='Dims.TLabel').grid(row=0, column=0, padx=(8, 2), pady=4)
        d1_entry = ttk.Entry(dims_frame, textvariable=self.d1_var, width=8, justify="center", style='Dims.TEntry')
        d1_entry.grid(row=0, column=1, padx=2, pady=4)
        
        ttk.Label(dims_frame, text="×", style='Dims.TLabel').grid(row=0, column=2, padx=4, pady=4)
        
        ttk.Label(dims_frame, text="D2:", style='Dims.TLabel').grid(row=0, column=3, padx=2, pady=4)
        d2_entry = ttk.Entry(dims_frame, textvariable=self.d2_var, width=8, justify="center", style='Dims.TEntry')
        d2_entry.grid(row=0, column=4, padx=2, pady=4)
        
        ttk.Label(dims_frame, text="×", style='Dims.TLabel').grid(row=0, column=5, padx=4, pady=4)
        
        ttk.Label(dims_frame, text="D3:", style='Dims.TLabel').grid(row=0, column=6, padx=2, pady=4)
        d3_entry = ttk.Entry(dims_frame, textvariable=self.d3_var, width=8, justify="center", style='Dims.TEntry')
        d3_entry.grid(row=0, column=7, padx=(2, 8), pady=4)

        # Feature dropdowns
        row += 1
        ttk.Label(self, text="הרכב:").grid(row=row, column=2, sticky="e", padx=pad, pady=(pad, 0))
        self.comp_var = tk.StringVar(value=self.nodule.comp_label)
        ttk.Combobox(self, textvariable=self.comp_var, values=[l for l, _ in COMPOSITION_OPTIONS], state="readonly", width=28, justify="right").grid(row=row, column=3, sticky="e")

        ttk.Label(self, text="אקוגניות:").grid(row=row, column=0, sticky="e", padx=pad)
        self.echo_var = tk.StringVar(value=self.nodule.echo_label)
        ttk.Combobox(self, textvariable=self.echo_var, values=[l for l, _ in ECHOGENICITY_OPTIONS], state="readonly", width=28, justify="right").grid(row=row, column=1, sticky="e")

        row += 1
        ttk.Label(self, text="צורה:").grid(row=row, column=2, sticky="e", padx=pad)
        self.shape_var = tk.StringVar(value=self.nodule.shape_label)
        ttk.Combobox(self, textvariable=self.shape_var, values=[l for l, _ in SHAPE_OPTIONS], state="readonly", width=28, justify="right").grid(row=row, column=3, sticky="e")

        ttk.Label(self, text="גבולות:").grid(row=row, column=0, sticky="e", padx=pad)
        self.margins_var = tk.StringVar(value=self.nodule.margins_label)
        ttk.Combobox(self, textvariable=self.margins_var, values=[l for l, _ in MARGINS_OPTIONS], state="readonly", width=28, justify="right").grid(row=row, column=1, sticky="e")

        # Echogenic foci + rim-obscures
        row += 1
        ttk.Label(self, text="מוקדים אקוגניים (אדיטיבי):").grid(row=row, column=0, sticky="w", padx=pad, pady=(pad, 0), columnspan=8)
        row += 1
        self.foci_vars = {}
        col = 0
        for label, pts, key in FOCI_FIELDS:
            var = tk.BooleanVar(value=self.nodule.foci.get(key, False))
            self.foci_vars[key] = var
            ttk.Checkbutton(self, text=f"{label} (+{pts})", variable=var).grid(row=row, column=col, sticky="w", padx=pad)
            col += 1
            if col > 3:
                col = 0
                row += 1
        row += 1
        self.rim_var = tk.BooleanVar(value=self.nodule.rim_obscures)
        ttk.Checkbutton(self, text="הסתיידויות היקפיות — מסתיר מאפיינים (TR4)", variable=self.rim_var).grid(row=row, column=0, sticky='w', padx=pad, columnspan=8)

        # Omit location
        row += 1
        self.omit_loc_var = tk.BooleanVar(value=self.nodule.omit_location)
        ttk.Checkbutton(self, text="לא לציין מיקום", variable=self.omit_loc_var).grid(row=row, column=0, sticky='w', padx=pad, columnspan=8)

        # Live score + preview
        row += 1
        self.score_lbl = ttk.Label(self, text="")
        self.score_lbl.grid(row=row, column=0, columnspan=8, sticky="e", padx=pad, pady=(pad, 0))
        row += 1
        ttk.Label(self, text="תצוגה מקדימה:").grid(row=row, column=7, sticky="e", padx=pad)
        row += 1
        self.preview = tk.Text(self, width=90, height=9, wrap="word")
        self.preview.grid(row=row, column=0, columnspan=8, sticky="nsew", padx=pad)
        self.preview.configure(state="disabled")

        # Make preview stretch with resize
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        self.columnconfigure(2, weight=1)
        self.columnconfigure(3, weight=1)
        self.columnconfigure(4, weight=1)
        self.columnconfigure(5, weight=1)
        self.columnconfigure(6, weight=1)
        self.columnconfigure(7, weight=1)
        self.rowconfigure(row, weight=1)

        # Buttons
        row += 1
        btns = ttk.Frame(self)
        btns.grid(row=row, column=0, columnspan=8, sticky="ew", pady=(pad, pad))
        ttk.Button(btns, text="שמור והוסף עוד", command=self.save_and_add).pack(side="right", padx=4)
        ttk.Button(btns, text="שמירה", command=self.save).pack(side="right", padx=4)
        ttk.Button(btns, text="ביטול", command=self.destroy).pack(side="right")

        # Binds
        for v in (self.lobe_var, self.pole_var, self.depth_var, self.free_var,
                  self.comp_var, self.echo_var, self.shape_var, self.margins_var,
                  self.unit_var, self.d1_var, self.d2_var, self.d3_var):
            v.trace_add("write", lambda *args: self.update_live())
        for var in self.foci_vars.values():
            var.trace_add("write", lambda *args: self.update_live())
        self.rim_var.trace_add("write", lambda *args: self.update_live())
        self.omit_loc_var.trace_add("write", lambda *args: self.update_live())

        # Initialize D fields
        if self.nodule.d1_cm:
            self.d1_var.set(fmt_cm(self.nodule.d1_cm))
        if self.nodule.d2_cm:
            self.d2_var.set(fmt_cm(self.nodule.d2_cm))
        if self.nodule.d3_cm:
            self.d3_var.set(fmt_cm(self.nodule.d3_cm))

        self.update_live()
        self.apply_dark_mode(True)  # Start with dark mode enabled
        
        # Force dark theme on all widgets in this window
        self.configure(bg=DARK_BG)
        
        # Comprehensive dark theme application with delay to ensure all widgets are created
        self.after(50, lambda: self._apply_dark_to_widget_comprehensive(self))
        
        # Apply Windows dark mode title bar
        self.after(100, lambda: set_window_dark_title_bar(self))
        
        try:
            # Apply the same theme styles as the main window
            master_style = master.style
            for widget in self.winfo_children():
                self._apply_dark_to_widget(widget)
        except Exception:
            pass
    
    def _apply_dark_to_widget(self, widget):
        """Recursively apply dark theme to all widgets"""
        try:
            widget_class = widget.winfo_class()
            if widget_class in ('Frame', 'Toplevel'):
                widget.configure(bg=DARK_BG)
            elif widget_class == 'Label':
                widget.configure(bg=DARK_BG, fg=DARK_FG)
            elif widget_class == 'Entry':
                widget.configure(bg=DARK_ENTRY_BG, fg=DARK_FG, insertbackground=DARK_ACCENT)
            elif widget_class == 'Listbox':
                widget.configure(bg=DARK_ENTRY_BG, fg=DARK_FG, selectbackground=DARK_SEL_BG, selectforeground=DARK_SEL_FG)
            elif widget_class == 'Text':
                widget.configure(
                    bg=DARK_ENTRY_BG, 
                    fg=DARK_FG, 
                    insertbackground=DARK_ACCENT,
                    selectbackground=DARK_SEL_BG,
                    selectforeground=DARK_SEL_FG,
                    highlightbackground=DARK_BG,
                    highlightcolor=DARK_ACCENT,
                    highlightthickness=1,
                    borderwidth=0,
                    relief='flat'
                )
            
            # Recursively apply to children
            for child in widget.winfo_children():
                self._apply_dark_to_widget(child)
        except Exception:
            pass
    
    def _apply_dark_to_widget_comprehensive(self, widget):
        """More comprehensive dark theme application"""
        try:
            # Force all standard tkinter widgets to dark theme
            if hasattr(widget, 'configure'):
                try:
                    widget.configure(bg=DARK_BG)
                except:
                    pass
                    
            widget_class = widget.winfo_class()
            if widget_class == 'Text':
                # Extra aggressive Text widget theming
                widget.configure(
                    bg=DARK_ENTRY_BG,
                    fg=DARK_FG,
                    insertbackground=DARK_ACCENT,
                    selectbackground=DARK_SEL_BG,
                    selectforeground=DARK_SEL_FG,
                    highlightbackground=DARK_BG,
                    highlightcolor=DARK_ACCENT,
                    highlightthickness=1,
                    borderwidth=0,
                    relief='flat',
                    font=('Consolas', 10)
                )
                # Force update the widget
                widget.update()
            
            # Recursively apply to all children
            for child in widget.winfo_children():
                self._apply_dark_to_widget_comprehensive(child)
                
        except Exception:
            pass

    def apply_dark_mode(self, enabled: bool):
        if enabled:
            # Apply VS Code-style dark theme to the preview text widget
            try:
                self.preview.configure(
                    bg=DARK_ENTRY_BG, 
                    fg=DARK_FG, 
                    insertbackground=DARK_ACCENT,
                    selectbackground=DARK_SEL_BG,
                    selectforeground=DARK_SEL_FG,
                    highlightbackground=DARK_BG,
                    highlightcolor=DARK_ACCENT,
                    highlightthickness=1,
                    borderwidth=0,
                    relief='flat',
                    font=('Consolas', 10)
                )
                # Also configure the window background
                self.configure(bg=DARK_BG)
            except Exception:
                pass
        else:
            # Light mode
            try:
                self.preview.configure(
                    bg='#ffffff', 
                    fg='#000000', 
                    insertbackground='#000000',
                    selectbackground='#0078d4',
                    selectforeground='#ffffff',
                    highlightbackground='#ffffff',
                    highlightcolor='#0078d4'
                )
                self.configure(bg='#ffffff')
            except Exception:
                pass

    def update_live(self):
        unit = self.unit_var.get()
        d1 = to_cm(parse_number(self.d1_var.get()), unit)
        d2 = to_cm(parse_number(self.d2_var.get()), unit)
        d3 = to_cm(parse_number(self.d3_var.get()), unit)

        comp_label = self.comp_var.get(); comp_pts = next(p for (l, p) in COMPOSITION_OPTIONS if l == comp_label)
        echo_label = self.echo_var.get(); echo_pts = next(p for (l, p) in ECHOGENICITY_OPTIONS if l == echo_label)
        shape_label = self.shape_var.get(); shape_pts = next(p for (l, p) in SHAPE_OPTIONS if l == shape_label)
        margins_label = self.margins_var.get(); margins_pts = next(p for (l, p) in MARGINS_OPTIONS if l == margins_label)

        rim = bool(self.rim_var.get())
        omit_loc = bool(self.omit_loc_var.get())
        is_override = (comp_label in ("ציסטי / כמעט ציסטי לחלוטין", "ספוגי")) and not rim
        foci_pts = 0 if is_override else sum(p for _, p, key in FOCI_FIELDS if self.foci_vars[key].get())
        total = (4 if rim else (0 if is_override else (comp_pts + echo_pts + shape_pts + margins_pts + foci_pts)))
        tr = ("TR4" if rim else ("TR1" if total == 0 else ("TR2" if total == 2 else ("TR3" if total == 3 else ("TR4" if 4 <= total <= 6 else "TR5")))))
        mx = max(d1, d2, d3)
        self.score_lbl.config(text=f"סה\"כ נקודות: {total} | {tr} | קוטר מרבי: {fmt_cm(mx)} ס\"מ")

        # Build live preview
        loc = "" if omit_loc else f"{self.pole_var.get()}, {self.depth_var.get()}"
        if self.free_var.get().strip():
            loc = (loc + ", " + self.free_var.get().strip()).strip(", ")
        head_parts = [p for p in [loc, join_dims_cm(d1, d2, d3)] if p]
        head = f" {dash_sep()} ".join(head_parts) if head_parts else join_dims_cm(d1, d2, d3)
        lines = [head]
        if rim:
            lines.append("הסתיידויות פריפריות בהיקף מסתירות את שאר המאפיינים, TR4.")
        else:
            lines.append(f"הרכב: {comp_label} ({comp_pts})")
            if not is_override:
                lines.append(f"אקוגניות: {echo_label} ({echo_pts})")
                lines.append(f"צורה: {shape_label} ({shape_pts})")
                lines.append(f"גבולות: {margins_label} ({margins_pts})")
                ftxt = []
                for label, p, key in FOCI_FIELDS:
                    if self.foci_vars[key].get():
                        ftxt.append(f"{label} ({p})")
                lines.append("מוקדים אקוגניים: " + (", ".join(ftxt) if ftxt else "ללא (0)"))
        lines.append(f"TI-RADS: {tr} (סה\"כ {total} נק׳).")

        self.preview.configure(state="normal")
        self.preview.delete("1.0", tk.END)
        self.preview.insert("1.0", "\n".join(lines))
        self.preview.configure(state="disabled")

    # Save helpers
    def save_common(self):
        n = self.nodule
        n.lobe = self.lobe_var.get()
        n.pole = self.pole_var.get()
        n.depth = self.depth_var.get()
        n.free_loc = self.free_var.get()
        n.omit_location = bool(self.omit_loc_var.get())
        n.unit_label = self.unit_var.get()
        n.d1_cm = to_cm(parse_number(self.d1_var.get()), n.unit_label)
        n.d2_cm = to_cm(parse_number(self.d2_var.get()), n.unit_label)
        n.d3_cm = to_cm(parse_number(self.d3_var.get()), n.unit_label)
        n.comp_label, n.comp_pts = next((l, p) for (l, p) in COMPOSITION_OPTIONS if l == self.comp_var.get())
        n.echo_label, n.echo_pts = next((l, p) for (l, p) in ECHOGENICITY_OPTIONS if l == self.echo_var.get())
        n.shape_label, n.shape_pts = next((l, p) for (l, p) in SHAPE_OPTIONS if l == self.shape_var.get())
        n.margins_label, n.margins_pts = next((l, p) for (l, p) in MARGINS_OPTIONS if l == self.margins_var.get())
        for _, _, key in FOCI_FIELDS:
            n.foci[key] = bool(self.foci_vars[key].get())
        n.rim_obscures = bool(self.rim_var.get())

    def save(self):
        self.save_common()
        if callable(self.on_save):
            self.on_save(self.nodule)
        self.destroy()

    def save_and_add(self):
        self.save_common()
        if callable(self.on_save):
            self.on_save(self.nodule)
        if callable(self.on_add_another):
            self.on_add_another()
        self.destroy()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("TI-RADS Builder — Hebrew")
        self.geometry("1080x820")
        self.minsize(1020, 740)
        self.resizable(True, True)
        self.model = ExamModel()
        self.style = ttk.Style(self)
        self.dark_mode = True  # DARK default
        try:
            self.option_add('*justify', 'right')
        except Exception:
            pass
        self.build_ui()
        self.apply_theme(self.dark_mode)
        
        # Apply Windows dark mode title bar
        self.after(100, lambda: set_window_dark_title_bar(self))

    def apply_theme(self, dark: bool):
        try:
            self.style.theme_use('clam')
        except Exception:
            pass
            
        if dark:
            # VS Code-style dark theme
            bg, fg, sub, ebg = DARK_BG, DARK_FG, DARK_SUB, DARK_ENTRY_BG
            
            # Main window background
            self.configure(bg=bg)
            
            # Configure menu bar to be dark - comprehensive approach
            try:
                # Main menu styling
                self.option_add('*Menu.background', bg)
                self.option_add('*Menu.foreground', fg)
                self.option_add('*Menu.activeBackground', DARK_SEL_BG)
                self.option_add('*Menu.activeForeground', DARK_SEL_FG)
                self.option_add('*Menu.selectColor', DARK_ACCENT)
                self.option_add('*Menu.relief', 'flat')
                self.option_add('*Menu.borderWidth', '0')
                
                # Toplevel and Frame defaults
                self.option_add('*Toplevel.background', bg)
                self.option_add('*Frame.background', bg)
                self.option_add('*Label.background', bg)
                self.option_add('*Label.foreground', fg)
                
                # Text widget defaults
                self.option_add('*Text.background', ebg)
                self.option_add('*Text.foreground', fg)
                self.option_add('*Text.insertBackground', DARK_ACCENT)
                self.option_add('*Text.selectBackground', DARK_SEL_BG)
                self.option_add('*Text.selectForeground', DARK_SEL_FG)
                
                # Entry widget defaults
                self.option_add('*Entry.background', ebg)
                self.option_add('*Entry.foreground', fg)
                self.option_add('*Entry.insertBackground', DARK_ACCENT)
                self.option_add('*Entry.selectBackground', DARK_SEL_BG)
                self.option_add('*Entry.selectForeground', DARK_SEL_FG)
                
                # Listbox defaults
                self.option_add('*Listbox.background', ebg)
                self.option_add('*Listbox.foreground', fg)
                self.option_add('*Listbox.selectBackground', DARK_SEL_BG)
                self.option_add('*Listbox.selectForeground', DARK_SEL_FG)
            except Exception:
                pass
            
            # Configure all ttk widget styles with VS Code colors
            style_configs = {
                'TFrame': {'background': bg},
                'TLabelframe': {'background': sub, 'foreground': fg, 'borderwidth': 1, 'relief': 'solid'},
                'TLabelframe.Label': {'background': bg, 'foreground': DARK_ACCENT, 'font': ('Segoe UI', 9, 'bold')},
                'TLabel': {'background': bg, 'foreground': fg, 'font': ('Segoe UI', 9)},
                'TButton': {
                    'background': DARK_BUTTON_BG,
                    'foreground': DARK_SEL_FG,
                    'borderwidth': 0,
                    'focuscolor': 'none',
                    'font': ('Segoe UI', 9)
                },
                'TCheckbutton': {
                    'background': bg,
                    'foreground': fg,
                    'focuscolor': 'none',
                    'font': ('Segoe UI', 9)
                },
                'TEntry': {
                    'fieldbackground': ebg,
                    'foreground': fg,
                    'insertcolor': DARK_ACCENT,
                    'borderwidth': 1,
                    'relief': 'solid',
                    'font': ('Consolas', 9)
                },
                'TCombobox': {
                    'fieldbackground': ebg,
                    'background': ebg,
                    'foreground': fg,
                    'selectbackground': DARK_SEL_BG,
                    'selectforeground': DARK_SEL_FG,
                    'insertcolor': DARK_ACCENT,
                    'borderwidth': 1,
                    'relief': 'solid',
                    'font': ('Consolas', 9)
                }
            }
            
            # Apply all style configurations
            for style, config in style_configs.items():
                self.style.configure(style, **config)
            
            # Configure button hover effects
            self.style.map('TButton',
                background=[('active', DARK_BUTTON_HOVER), ('pressed', DARK_ACCENT)],
                foreground=[('active', DARK_SEL_FG), ('pressed', DARK_SEL_FG)]
            )
            
            # Configure checkbutton hover effects
            self.style.map('TCheckbutton',
                background=[('active', bg), ('selected', bg)],
                foreground=[('active', DARK_ACCENT), ('selected', DARK_SUCCESS)]
            )
            
            # Configure entry focus effects
            self.style.map('TEntry',
                focuscolor=[('focus', DARK_ACCENT)],
                bordercolor=[('focus', DARK_ACCENT)]
            )
            
            # Configure combobox effects
            self.style.map('TCombobox',
                focuscolor=[('focus', DARK_ACCENT)],
                bordercolor=[('focus', DARK_ACCENT)]
            )
            
            # Special fix for combobox display issue with dark theme
            self.style.configure('TCombobox', 
                fieldbackground=DARK_ENTRY_BG,  # Changed from ebg to DARK_ENTRY_BG
                background=DARK_ENTRY_BG,       # Changed from ebg to DARK_ENTRY_BG  
                foreground=DARK_FG,
                arrowcolor=DARK_FG,
                bordercolor=DARK_ACCENT,
                lightcolor=DARK_ENTRY_BG,
                darkcolor=DARK_ENTRY_BG,
                insertcolor=DARK_ACCENT,
                selectbackground=DARK_SEL_BG,
                selectforeground=DARK_SEL_FG
            )
            
            # Map states for combobox
            self.style.map('TCombobox',
                fieldbackground=[('readonly', DARK_ENTRY_BG)],
                foreground=[('readonly', DARK_FG)]
            )
            
            # Theme standard tkinter widgets (listbox)
            try:
                self.listbox.configure(
                    bg=ebg,
                    fg=fg,
                    selectbackground=DARK_SEL_BG,
                    selectforeground=DARK_SEL_FG,
                    insertbackground=DARK_ACCENT,
                    highlightbackground=bg,
                    highlightcolor=DARK_ACCENT,
                    highlightthickness=1,
                    borderwidth=0,
                    font=('Consolas', 9)
                )
            except Exception:
                pass
                
            # Custom orange styling for critical measurement inputs
            self.style.configure('GlandDims.TEntry', 
                fieldbackground='#ff8c00',  # Orange background 
                foreground='#000000',       # Black text
                insertcolor='#000000',      # Black cursor
                borderwidth=1,
                relief='solid',
                font=('Consolas', 10, 'bold')
            )
                
            # Recursively apply dark theme to all widgets to catch any stubborn ones
            self._apply_dark_to_all_widgets(self)
                
        else:
            # Light mode - clean system defaults
            self.configure(bg='#ffffff')
            
            # Reset menu colors to default
            try:
                self.option_add('*Menu.background', '#ffffff')
                self.option_add('*Menu.foreground', '#000000')
                self.option_add('*Menu.activeBackground', '#0078d4')
                self.option_add('*Menu.activeForeground', '#ffffff')
            except Exception:
                pass
            
            light_configs = {
                'TFrame': {'background': '#ffffff'},
                'TLabelframe': {'background': '#f0f0f0', 'foreground': '#000000'},
                'TLabelframe.Label': {'background': '#ffffff', 'foreground': '#0066cc'},
                'TLabel': {'background': '#ffffff', 'foreground': '#000000'},
                'TButton': {'background': '#e1e1e1', 'foreground': '#000000'},
                'TCheckbutton': {'background': '#ffffff', 'foreground': '#000000'},
                'TEntry': {'fieldbackground': '#ffffff', 'foreground': '#000000'},
                'TCombobox': {'fieldbackground': '#ffffff', 'background': '#ffffff', 'foreground': '#000000'}
            }
            
            for style, config in light_configs.items():
                self.style.configure(style, **config)
            
            try:
                self.listbox.configure(
                    bg='#ffffff',
                    fg='#000000',
                    selectbackground='#0078d4',
                    selectforeground='#ffffff'
                )
            except Exception:
                pass
                
    def _apply_dark_to_all_widgets(self, widget):
        """Recursively apply dark theme to all widgets to eliminate stubborn white backgrounds"""
        try:
            widget_class = widget.winfo_class()
            if widget_class in ('Frame', 'Toplevel', 'Tk'):
                widget.configure(bg=DARK_BG)
            elif widget_class == 'Label':
                widget.configure(bg=DARK_BG, fg=DARK_FG)
            elif widget_class == 'Text':
                widget.configure(
                    bg=DARK_ENTRY_BG, 
                    fg=DARK_FG, 
                    insertbackground=DARK_ACCENT,
                    selectbackground=DARK_SEL_BG,
                    selectforeground=DARK_SEL_FG,
                    highlightbackground=DARK_BG,
                    highlightcolor=DARK_ACCENT,
                    highlightthickness=1,
                    borderwidth=0,
                    relief='flat'
                )
            elif widget_class == 'Entry':
                widget.configure(
                    bg=DARK_ENTRY_BG, 
                    fg=DARK_FG, 
                    insertbackground=DARK_ACCENT,
                    selectbackground=DARK_SEL_BG,
                    selectforeground=DARK_SEL_FG,
                    highlightbackground=DARK_BG,
                    highlightcolor=DARK_ACCENT
                )
            elif widget_class == 'Listbox':
                widget.configure(
                    bg=DARK_ENTRY_BG, 
                    fg=DARK_FG, 
                    selectbackground=DARK_SEL_BG, 
                    selectforeground=DARK_SEL_FG,
                    highlightbackground=DARK_BG,
                    highlightcolor=DARK_ACCENT
                )
            
            # Recursively apply to all children
            for child in widget.winfo_children():
                self._apply_dark_to_all_widgets(child)
                
        except Exception:
            pass
    
    def _set_unit_defaults(self):
        """Explicitly set unit combobox default values after full initialization"""
        try:
            # Be very explicit about setting the values
            self.global_unit_var.set("ס\"מ (cm)")
            self.isth_unit_var.set("מ\"מ (mm)")
            
            self.global_unit_combo.set("ס\"מ (cm)")
            self.isth_unit_combo.set("מ\"מ (mm)")
            
            # Also try using current() method
            self.global_unit_combo.current(0)
            self.isth_unit_combo.current(1)
            
            # Force update
            self.update_idletasks()
            
        except Exception as e:
            print(f"Error setting unit defaults: {e}")

    def build_ui(self):
        pad = 8
        header = ttk.Label(self, text="בדיקת סונר מכוונת לבלוטת התריס:", font=("Segoe UI", 12, "bold"), anchor='e')
        header.pack(anchor="e", padx=pad, pady=(pad, 2))
        sep_line = ttk.Label(self, text="========================", font=("Consolas", 10), anchor='e')
        sep_line.pack(anchor="e", padx=pad, pady=(0, pad))

        # Top controls
        top = ttk.Frame(self)
        top.pack(fill="x", padx=pad)

        self.has_prior_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(top, text="יש בדיקה קודמת", variable=self.has_prior_var).grid(row=0, column=8, sticky="e", padx=pad)

        self.hetero_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(top, text="מרקם הטרוגני", variable=self.hetero_var).grid(row=0, column=7, sticky="e", padx=pad)

        self.dopp_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(top, text="צביעת דופלר תקינה, ללא הפרמיה (גלאנד)", variable=self.dopp_var).grid(row=0, column=6, sticky="e", padx=pad)

        self.prior_fna_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(top, text="קיימת קשרית/ות עם FNA קודם (להציג הסתייגות ACR)", variable=self.prior_fna_var).grid(row=0, column=5, sticky="e", padx=pad)

        self.telerad_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(top, text="הוסף הערת טלרדיולוגיה", variable=self.telerad_var).grid(row=0, column=4, sticky="e", padx=pad)

        ttk.Label(top, text="יחידת קלט (בלוטה):").grid(row=0, column=3, sticky="e")
        self.global_unit_var = tk.StringVar()
        # Create a frame to hold both the display and dropdown
        unit_frame = ttk.Frame(top)
        unit_frame.grid(row=0, column=2, sticky="e", padx=(0, pad))
        # Display label that always shows the current unit
        self.global_unit_display = ttk.Label(unit_frame, text="ס\"מ (cm)", 
                                           relief="solid", borderwidth=1, 
                                           background=DARK_ENTRY_BG, foreground=DARK_FG,
                                           width=12, anchor="center")
        self.global_unit_display.pack()
        # Hidden combobox for functionality
        self.global_unit_combo = ttk.Combobox(unit_frame, textvariable=self.global_unit_var, values=UNIT_OPTIONS, state="readonly")
        self.global_unit_combo.pack_forget()  # Hide it initially
        # Click handler to show/hide dropdown
        def toggle_global_unit():
            if self.global_unit_combo.winfo_viewable():
                self.global_unit_combo.pack_forget()
                self.global_unit_display.pack()
            else:
                self.global_unit_display.pack_forget()
                self.global_unit_combo.pack()
                self.global_unit_combo.focus()
        def unit_selected(event=None):
            selected = self.global_unit_var.get()
            self.global_unit_display.config(text=selected)
            self.global_unit_combo.pack_forget()
            self.global_unit_display.pack()
        self.global_unit_display.bind("<Button-1>", lambda e: toggle_global_unit())
        self.global_unit_combo.bind("<<ComboboxSelected>>", unit_selected)
        # Set default value 
        self.global_unit_var.set("ס\"מ (cm)")

        ttk.Label(top, text="יחידת קלט (איסטמוס):").grid(row=0, column=1, sticky="e")
        self.isth_unit_var = tk.StringVar()
        # Same approach for isthmus
        isth_frame = ttk.Frame(top)
        isth_frame.grid(row=0, column=0, sticky="e")
        self.isth_unit_display = ttk.Label(isth_frame, text="מ\"מ (mm)", 
                                         relief="solid", borderwidth=1,
                                         background=DARK_ENTRY_BG, foreground=DARK_FG,
                                         width=12, anchor="center")
        self.isth_unit_display.pack()
        self.isth_unit_combo = ttk.Combobox(isth_frame, textvariable=self.isth_unit_var, values=UNIT_OPTIONS, state="readonly")
        self.isth_unit_combo.pack_forget()
        def toggle_isth_unit():
            if self.isth_unit_combo.winfo_viewable():
                self.isth_unit_combo.pack_forget()
                self.isth_unit_display.pack()
            else:
                self.isth_unit_display.pack_forget()
                self.isth_unit_combo.pack()
                self.isth_unit_combo.focus()
        def isth_selected(event=None):
            selected = self.isth_unit_var.get()
            self.isth_unit_display.config(text=selected)
            self.isth_unit_combo.pack_forget()
            self.isth_unit_display.pack()
        self.isth_unit_display.bind("<Button-1>", lambda e: toggle_isth_unit())
        self.isth_unit_combo.bind("<<ComboboxSelected>>", isth_selected)
        # Set default value
        self.isth_unit_var.set("מ\"מ (mm)")

        # Optional lines toggles
        opts = ttk.Frame(self)
        opts.pack(fill='x', padx=pad, pady=(4,0))
        self.parathy_var = tk.BooleanVar(value=False)
        self.nodes_var = tk.BooleanVar(value=False)
        self.saliva_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(opts, text="הוסף שורת פרתירואיד", variable=self.parathy_var).grid(row=0, column=2, sticky='e', padx=pad)
        ttk.Checkbutton(opts, text="הוסף שורת לימפאדנופתיה/רקמות רכות", variable=self.nodes_var).grid(row=0, column=1, sticky='e', padx=pad)
        ttk.Checkbutton(opts, text="הוסף שורת בלוטות רוק", variable=self.saliva_var).grid(row=0, column=0, sticky='e', padx=pad)

        # Gland sizes with orange highlighting for measurements
        sizes = ttk.LabelFrame(self, text="מידות בלוטה (קלט לפי היחידה; פלט תמיד ס\"מ)")
        sizes.pack(fill="x", padx=pad, pady=(pad, 0))
        self.rL = tk.StringVar(); self.rW = tk.StringVar(); self.rAP = tk.StringVar()
        self.lL = tk.StringVar(); self.lW = tk.StringVar(); self.lAP = tk.StringVar()
        self.isth = tk.StringVar()

        ttk.Label(sizes, text="אונה ימנית L×W×AP:").grid(row=0, column=6, sticky="e", padx=pad, pady=pad)
        ttk.Entry(sizes, textvariable=self.rAP, width=6, justify='center', style='GlandDims.TEntry').grid(row=0, column=5)
        ttk.Label(sizes, text=heb_mul_sign()).grid(row=0, column=4)
        ttk.Entry(sizes, textvariable=self.rW, width=6, justify='center', style='GlandDims.TEntry').grid(row=0, column=3)
        ttk.Label(sizes, text=heb_mul_sign()).grid(row=0, column=2)
        ttk.Entry(sizes, textvariable=self.rL, width=6, justify='center', style='GlandDims.TEntry').grid(row=0, column=1)

        ttk.Label(sizes, text="אונה שמאלית L×W×AP:").grid(row=0, column=12, sticky="e", padx=pad)
        ttk.Entry(sizes, textvariable=self.lAP, width=6, justify='center', style='GlandDims.TEntry').grid(row=0, column=11)
        ttk.Label(sizes, text=heb_mul_sign()).grid(row=0, column=10)
        ttk.Entry(sizes, textvariable=self.lW, width=6, justify='center', style='GlandDims.TEntry').grid(row=0, column=9)
        ttk.Label(sizes, text=heb_mul_sign()).grid(row=0, column=8)
        ttk.Entry(sizes, textvariable=self.lL, width=6, justify='center', style='GlandDims.TEntry').grid(row=0, column=7)

        ttk.Label(sizes, text="איסטמוס (עובי):").grid(row=0, column=13, sticky="e", padx=pad)
        ttk.Entry(sizes, textvariable=self.isth, width=6, justify='center', style='GlandDims.TEntry').grid(row=0, column=14)

        # Middle band
        band = ttk.Frame(self)
        band.pack(fill="both", expand=True, padx=pad, pady=(pad, 0))

        left = ttk.Frame(band)
        left.pack(side="left", fill="both", expand=True)
        ttk.Label(left, text="קשריות (מספור רציף; אוטו-מיון פעיל)").pack(anchor="e")
        self.listbox = tk.Listbox(left)
        self.listbox.pack(fill="both", expand=True)

        right = ttk.Frame(band)
        right.pack(side="right", fill="y")
        ttk.Button(right, text="הוסף קשרית", command=self.add_nodule).pack(fill="x", pady=4)
        ttk.Button(right, text="ערוך קשרית", command=self.edit_selected).pack(fill="x", pady=4)
        ttk.Button(right, text="מחק קשרית", command=self.delete_selected).pack(fill="x", pady=4)
        ttk.Button(right, text="מיין/מספר מחדש", command=self.sort_and_refresh).pack(fill="x", pady=4)
        ttk.Button(right, text="יצירת דוח → העתקה ל-Clipboard", command=self.generate_report).pack(fill="x", pady=(12,4))

        # Footer/status + theme toggle
        bottom = ttk.Frame(self)
        bottom.pack(fill='x', padx=pad, pady=(2, pad))
        self.status = ttk.Label(bottom, text="")
        self.status.pack(side='right')
        self.dark_var = tk.BooleanVar(value=True)  # Start with dark mode enabled
        dark_toggle = ttk.Checkbutton(bottom, text='מצב כהה', variable=self.dark_var, command=lambda: self.apply_theme(self.dark_var.get()))
        dark_toggle.pack(side='left')

        # Apply dark theme on startup and also to new elements
        self.apply_theme(True)
        
        # Force apply dark theme to all widgets after UI creation
        self.after(100, lambda: self._apply_dark_to_all_widgets(self))
        
        # Ensure unit comboboxes show their values after everything is initialized
        self.after(200, lambda: self._set_unit_defaults())
        self.after(400, lambda: self._set_unit_defaults())  # Try again in case first attempt failed

        # Shortcuts
        self.bind("<Control-g>", lambda e: self.generate_report())
        self.bind("<Control-n>", lambda e: self.add_nodule())
        self.bind("<Delete>", lambda e: self.delete_selected())

    # ---- Actions ----
    def add_nodule(self):
        n = self.model.add_nodule()
        def on_save(_):
            self.model.sort_body_and_renumber()
            self.refresh_list()
        def on_add_another():
            self.add_nodule()
        editor = NoduleEditor(self, n, on_save, on_add_another)
        # Apply current theme to new editor
        editor.apply_dark_mode(self.dark_var.get())

    def get_selected_nodule(self):
        sel = self.listbox.curselection()
        if not sel:
            return None
        idx = sel[0]
        if idx < 0 or idx >= len(self.model.nodules):
            return None
        return self.model.nodules[idx]

    def edit_selected(self):
        n = self.get_selected_nodule()
        if not n:
            messagebox.showinfo("TI-RADS", "בחר קשרית לעריכה")
            return
        def on_save(_):
            self.model.sort_body_and_renumber()
            self.refresh_list()
        def on_add_another():
            self.add_nodule()
        editor = NoduleEditor(self, n, on_save, on_add_another)
        # Apply current theme to editor
        editor.apply_dark_mode(self.dark_var.get())

    def delete_selected(self):
        n = self.get_selected_nodule()
        if not n:
            return
        if messagebox.askyesno("מחיקה", f"למחוק קשרית מס' {n.idx}?"):
            self.model.delete_nodule(n.idx)
            self.model.sort_body_and_renumber()
            self.refresh_list()

    def sort_and_refresh(self):
        self.model.sort_body_and_renumber()
        self.refresh_list()

    def refresh_list(self):
        self.listbox.delete(0, tk.END)
        for n in self.model.nodules:
            mx = fmt_cm(n.max_dim())
            self.listbox.insert(tk.END, f"#{n.idx} | {n.lobe} | {mx} ס\"מ | {n.tr_label()}")

    # ---- Recommendation text ----
    def recommendation_text(self, tr: str, mx_cm: float) -> str:
        if tr in ("TR1", "TR2"):
            return "אין צורך במעקב לפי ACR TI-RADS 2017."
        rules = THRESHOLDS.get(tr)
        if not rules:
            return ""
        if mx_cm >= rules["FNA"]:
            return "מומלץ FNA לפי 2017 ACR TI-RADS."
        elif mx_cm >= rules["FU"]:
            return "מומלץ מעקב סונוגרפי לפי 2017 ACR TI-RADS."
        else:
            return "אין צורך במעקב לפי ACR TI-RADS 2017."

    # ---- Report generation ----
    def generate_report(self):
        self.model.has_prior = bool(self.has_prior_var.get())
        self.model.parenchyma_hetero = bool(self.hetero_var.get())
        self.model.doppler_normal = bool(self.dopp_var.get())
        self.model.any_prior_fna = bool(self.prior_fna_var.get())
        self.model.add_parathyroid_line = bool(self.parathy_var.get())
        self.model.add_nodes_line = bool(self.nodes_var.get())
        self.model.add_salivary_line = bool(self.saliva_var.get())
        self.model.add_telerad_note = bool(self.telerad_var.get())
        self.model.global_unit_label = self.global_unit_var.get()
        self.model.isthmus_unit_label = self.isth_unit_var.get()
        try:
            gu = self.model.global_unit_label
            iu = self.model.isthmus_unit_label
            self.model.right = [to_cm(parse_number(self.rL.get()), gu), to_cm(parse_number(self.rW.get()), gu), to_cm(parse_number(self.rAP.get()), gu)]
            self.model.left = [to_cm(parse_number(self.lL.get()), gu), to_cm(parse_number(self.lW.get()), gu), to_cm(parse_number(self.lAP.get()), gu)]
            self.model.isthmus = to_cm(parse_number(self.isth.get()), iu)
        except Exception:
            pass

        self.model.sort_body_and_renumber()

        lines = []
        if self.model.add_telerad_note:
            lines.append(TELERAD_NOTE)
            lines.append("")
        lines.append("בדיקת סונר מכוונת לבלוטת התריס:")
        lines.append("========================")

        if not self.model.has_prior:
            lines.append("אין בידינו בדיקות קודמות להשוואה.")
        else:
            lines.append("שינוי מבדיקה קודמת:")
            lines.append("ללא שינוי מהותי בגודל או במאפיינים בהשוואה לבדיקה קודמת.")
        lines.append("")

        # Parenchyma + Doppler
        if not self.model.parenchyma_hetero:
            lines.append("בלוטת התריס במיקום ומרקם תקינים.")
        else:
            lines.append("בלוטת התריס במיקום תקין.")
            lines.append("אונות הבלוטה מראות מרקם הטרוגני.")
        if self.model.doppler_normal:
            lines.append("צביעת דופלר תקינה, ללא הפרמיה.")
        lines.append("")

        # Sizes block
        rL, rW, rAP = self.model.right
        lL, lW, lAP = self.model.left
        W = self.model.isthmus
        lines.append(f"מימדי האונה הימנית: {join_dims_cm(rL, rW, rAP)}.")
        lines.append(f"מימדי האונה השמאלית: {join_dims_cm(lL, lW, lAP)}.")
        lines.append(f"האיסטמוס בעובי כ-{fmt_cm(W)} ס\"מ.")

        # Optional pre-nodules lines
        if self.model.add_parathyroid_line or self.model.add_nodes_line or self.model.add_salivary_line:
            lines.append("")
        if self.model.add_parathyroid_line:
            lines.append("לא הודגם ממצא החשוד לאדנומה של בלוטת הפראתירואיד.")
        if self.model.add_nodes_line:
            lines.append("אין עדות ללמפאדנופתיה או לממצא פוקלי ברקמות הרכות בצוואר בגובה הנסרק.")
        if self.model.add_salivary_line:
            lines.append("בלוטת הרוק משני הצדדים הודגמו במראה תקין ללא עדות לאבנים וללא עדות להרחבה של צינורות הרוק.")

        # Nodules section
        if len(self.model.nodules) == 0:
            lines.append("")
            lines.append("אין עדות לממצא פוקלי בבלוטת התריס.")
        else:
            lines.append("")
            lines.append("הודגמו קשריות בבלוטת התריס:" if len(self.model.nodules) > 1 else "הודגמה קשרית בבלוטת התריס:")
            lines.append("========================")
            for lobe in LOBES_ORDER:
                loben = [n for n in self.model.nodules if n.lobe == lobe]
                if not loben:
                    continue
                lines.append(lobe)
                lines.append("----------")
                for n in loben:
                    # Build header with comma after dimensions
                    loc = n.location_string()
                    if loc:
                        head = f"{loc}, מימדיה כ-{n.dims_string()},"
                    else:
                        head = f"מימדיה כ-{n.dims_string()},"
                    lines.append(f"קשרית מס' {n.idx}: {head}")
                    
                    # Get breakdown lines and append TR score to the last one
                    breakdown = n.breakdown_lines()
                    if breakdown:
                        # Remove period from last line and add TR score
                        last_line = breakdown[-1].rstrip('.')
                        breakdown[-1] = f"{last_line} (סה\"כ {n.total_points()} נק׳), {n.tr_label()}."
                        for bl in breakdown:
                            lines.append(bl)
                    else:
                        # Fallback if no breakdown lines
                        lines.append(f"(סה\"כ {n.total_points()} נק׳), {n.tr_label()}.")
                    rec = self.recommendation_text(n.tr_label(), n.max_dim())
                    if rec:
                        lines.append(rec)
                    lines.append("")

        # Summary (TR desc → size desc) with cleaned cm formatting
        lines.append("סיכום והמלצות:")
        lines.append("==========")
        if len(self.model.nodules) == 0:
            lines.append("אין ממצאים פוקליים בבלוטת התריס.")
        else:
            for n in self.model.sorted_for_summary():
                mx = fmt_cm_summary(n.max_dim())
                act = self.recommendation_text(n.tr_label(), n.max_dim())
                lines.append(f"קשרית מס' {n.idx}: {n.tr_label()} ({mx} ס\"מ): {act}")

        if self.model.any_prior_fna:
            lines.append("")
            lines.append("ההמלצות למעקב לפי 2017 ACR TI-RADS אינן חלות על קשריות שעברו דגימת FNA, המשך המעקב הינו לפי שיקול הרופא המטפל.")

        text = "\n".join(lines)
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.update()
            self.status.config(text="הדוח נוצר והועתק ללוח. בצעו הדבקה (Ctrl+V) בחלון הדיווח.")
            # Removed annoying messagebox - status bar message is enough!
        except Exception as e:
            # Still show error messages since those are important
            messagebox.showerror("שגיאה", f"נכשלה העתקה ללוח:\n{e}")


# ---------- Self tests (run with --selftest) ----------
def _run_selftests():
    # cm formatting
    assert fmt_cm(5.0) == "5.0"
    assert fmt_cm(5.5) == "5.5"
    assert fmt_cm_summary(5.0) == "5"
    assert fmt_cm_summary(5.5) == "5.5"
    # dims join
    assert join_dims_cm(1.2, 0.8, 0.7) == "1.2 × 0.8 × 0.7 ס\"מ"
    assert join_dims_cm(0, 0, 0) == "לא נמדד"
    # TR rim-obscures override
    n = Nodule(1)
    n.rim_obscures = True
    assert n.tr_label() == "TR4"
    assert any("מסתירות" in line for line in n.breakdown_lines())
    print("Selftests OK")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        _run_selftests()
        sys.exit(0)
    app = App()
    app.mainloop()
