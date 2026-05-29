# populate_bom.py
import json
import os
import re
from networker import FetchData

def populate_bom_from_api(input_json_path, output_json_path, progress_signal=None):
    if not os.path.exists(input_json_path): return

    with open(input_json_path, 'r', encoding='utf-8') as f:
        ui_components = json.load(f)

    historical_map = {}
    if os.path.exists(output_json_path):
        try:
            with open(output_json_path, 'r', encoding='utf-8') as f:
                historical_list = json.load(f)
                historical_map = {item["id"]: item for item in historical_list}
        except Exception:
            historical_map = {}

    caps_to_fetch, res_to_fetch = [], []

    for comp in ui_components:
        comp_id = comp.get("id")
        ref, val = comp.get("reference", ""), comp.get("value", "")
        prefix = re.match(r"^([A-Za-z]+)", ref).group(1).upper() if ref else ""
        
        if prefix not in ['C', 'R']: continue
        hist = historical_map.get(comp_id)
        
        is_changed = True
        if hist:
            val_match = (val == hist.get("value") or (val == "100nF" and hist.get("value") == "0.1uF"))
            pkg_match = (comp.get("Desired Package") == hist.get("Desired Package"))
            pwr_match = (comp.get("Power") == hist.get("Power"))
            tol_match = (comp.get("Tol") == hist.get("Tol"))
            type_match = True if prefix != 'C' else (comp.get("Capacitor Type") == hist.get("Capacitor Type"))
            
            if val_match and pkg_match and pwr_match and tol_match and type_match and hist.get("MPN"):
                is_changed = False 

        if is_changed:
            if comp_id in historical_map: del historical_map[comp_id]
            if prefix == 'C': caps_to_fetch.append(comp)
            elif prefix == 'R': res_to_fetch.append(comp)

    total_tasks = len(caps_to_fetch) + len(res_to_fetch)
    
    if total_tasks == 0:
        if progress_signal: progress_signal.emit(100, "All items up to date.")
        with open(output_json_path, 'w', encoding='utf-8') as out_f:
            json.dump(list(historical_map.values()), out_f, indent=4)
        return

    current_task_idx = 0

    def handle_progress(status_text):
        if not progress_signal: return
        percentage = int((current_task_idx / total_tasks) * 100)
        progress_signal.emit(percentage, status_text)

    # 1. Capacitors Pass
    for cap in caps_to_fetch:
        val = cap.get("value")
        desired_pkg = cap.get("Desired Package", "0603")
        if desired_pkg in ["", "Any"]: desired_pkg = "0603"
        handle_progress(f"[{cap.get('reference')}] Fetching fresh parameters...")
        
        res = FetchData([val], category="6332", preferred_footprint=desired_pkg)
        current_task_idx += 1
        if res and res[0].get("MPN"):
            historical_map[cap.get("id")] = {
                "id": cap.get("id"), "reference": cap.get("reference"), "value": "100nF" if val in ["0.1uF","0.1uf"] else val,
                "Power": cap.get("Power"), "Tol": cap.get("Tol"), "Capacitor Type": cap.get("Capacitor Type", "Ceramic"),
                "Desired Package": desired_pkg, "Package": res[0]["Package"], "MPN": res[0]["MPN"],
                "Link to webpage": res[0]["Link to webpage"], "Link to datasheet": res[0]["Link to datasheet"], "Description": res[0]["Description"]
            }

    # 2. Resistors Pass
    for res in res_to_fetch:
        val = res.get("value")
        desired_pkg = res.get("Desired Package", "0603")
        if desired_pkg in ["", "Any"]: desired_pkg = "0603"
        handle_progress(f"[{res.get('reference')}] Fetching fresh parameters...")
        
        results = FetchData([val], category="6309", preferred_footprint=desired_pkg)
        current_task_idx += 1
        if results and results[0].get("MPN"):
            historical_map[res.get("id")] = {
                "id": res.get("id"), "reference": res.get("reference"), "value": val,
                "Power": res.get("Power"), "Tol": res.get("Tol"), "Desired Package": desired_pkg,
                "Package": results[0]["Package"], "MPN": results[0]["MPN"], "Link to webpage": results[0]["Link to webpage"],
                "Link to datasheet": results[0]["Link to datasheet"], "Description": results[0]["Description"]
            }

    final_output_list = []
    for comp in ui_components:
        comp_id = comp.get("id")
        if comp_id in historical_map:
            final_output_list.append(historical_map[comp_id])
        else:
            prefix = re.match(r"^([A-Za-z]+)", comp.get("reference", "")).group(1).upper()
            fallback_entry = {
                "id": comp_id, "reference": comp.get("reference"), "value": comp.get("value"),
                "Power": comp.get("Power"), "Tol": comp.get("Tol"), "Desired Package": comp.get("Desired Package"),
                "Package": "", "MPN": "", "Link to webpage": "", "Link to datasheet": "", "Description": "No inventory match."
            }
            if prefix == 'C': fallback_entry["Capacitor Type"] = comp.get("Capacitor Type", "Ceramic")
            final_output_list.append(fallback_entry)

    with open(output_json_path, 'w', encoding='utf-8') as out_f:
        json.dump(final_output_list, out_f, indent=4)
        
    if progress_signal: progress_signal.emit(100, "Done!")