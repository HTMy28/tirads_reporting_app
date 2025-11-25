#!/usr/bin/env python3
"""Test script to debug combobox display issues"""

import tkinter as tk
from tkinter import ttk

# Test constants
UNIT_OPTIONS = ["ס\"מ (cm)", "מ\"מ (mm)"]

def test_combo():
    root = tk.Tk()
    root.title("Combobox Test")
    root.geometry("400x200")
    
    # Create variables
    var1 = tk.StringVar(value=UNIT_OPTIONS[0])
    var2 = tk.StringVar(value=UNIT_OPTIONS[1])
    
    # Create comboboxes
    label1 = ttk.Label(root, text="Test 1:")
    label1.pack(pady=5)
    
    combo1 = ttk.Combobox(root, textvariable=var1, values=UNIT_OPTIONS, state="readonly", width=15)
    combo1.pack(pady=5)
    
    label2 = ttk.Label(root, text="Test 2:")
    label2.pack(pady=5)
    
    combo2 = ttk.Combobox(root, textvariable=var2, values=UNIT_OPTIONS, state="readonly", width=15)
    combo2.pack(pady=5)
    
    # Try different methods to set values
    def set_values():
        print(f"Setting values: {UNIT_OPTIONS[0]}, {UNIT_OPTIONS[1]}")
        
        # Method 1: StringVar
        var1.set(UNIT_OPTIONS[0])
        var2.set(UNIT_OPTIONS[1])
        
        # Method 2: current()
        combo1.current(0)
        combo2.current(1)
        
        # Method 3: direct set()
        combo1.set(UNIT_OPTIONS[0])
        combo2.set(UNIT_OPTIONS[1])
        
        print(f"Variable values: {var1.get()}, {var2.get()}")
        print(f"Combobox values: {combo1.get()}, {combo2.get()}")
    
    # Set immediately and after delay
    root.after(100, set_values)
    
    # Button to test manually
    test_btn = ttk.Button(root, text="Set Values", command=set_values)
    test_btn.pack(pady=10)
    
    root.mainloop()

if __name__ == "__main__":
    test_combo()