# bom_parser.py
import os
import re
import json

def load_bom_data(json_file_path):
    """
    Parses a component JSON file and outputs R, C, D lists matching the structural sequences:
    Resistors: [Ref, Value, Power, Tol, Desired Pkg, Best Match Pkg, MPN, Provider, Link, Datasheet, Id]
    Capacitors: [Ref, Value, Power, Tol, Cap Type, Desired Pkg, Best Match Pkg, MPN, Provider, Link, Datasheet, Id]
    """
    resistors, capacitors, diodes = [], [], []
    
    if not os.path.exists(json_file_path):
        return [], [], []

    try:
        with open(json_file_path, 'r', encoding='utf-8') as f:
            components = json.load(f)
    except (json.JSONDecodeError, IOError):
        return [], [], []

    for comp in components:
        ref = comp.get("reference", "")
        val = comp.get("value", "")
        comp_id = comp.get("id", "")
        if not ref:
            continue
            
        match = re.match(r"^([A-Za-z]+)", ref)
        if not match:
            continue
        prefix = match.group(1).upper()
        
        power = comp.get("Power", "Any")
        tol = comp.get("Tol", "Any")
        desired_pkg = comp.get("Desired Package", "0603")
        best_match_pkg = comp.get("Package", "") 
        mpn = comp.get("MPN", "")
        provider = "LionParts" if mpn else ""
        link = comp.get("Link to webpage", "")
        datasheet = comp.get("Link to datasheet", "")

        if prefix == 'R':
            row_data = [ref, val, power, tol, desired_pkg, best_match_pkg, mpn, provider, link, datasheet, comp_id]
            resistors.append(row_data)
        elif prefix == 'C':
            cap_type = comp.get("Capacitor Type", "Ceramic")
            row_data = [ref, val, power, tol, cap_type, desired_pkg, best_match_pkg, mpn, provider, link, datasheet, comp_id]
            capacitors.append(row_data)
        elif prefix == 'D':
            row_data = [ref, val, power, tol, desired_pkg, best_match_pkg, mpn, provider, link, datasheet, comp_id]
            diodes.append(row_data)

    def natural_sort_key(item):
        return [int(text) if text.isdigit() else text.lower() for text in re.split(r'(\d+)', item[0])]

    resistors.sort(key=natural_sort_key)
    capacitors.sort(key=natural_sort_key)
    diodes.sort(key=natural_sort_key)

    return resistors, capacitors, diodes