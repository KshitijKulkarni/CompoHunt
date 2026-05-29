# networker.py
import json
import urllib.request
import re

def parse_to_uf_float(magnitude_str, unit):
    try:
        val = float(magnitude_str)
        unit_lower = unit.lower()
        if "n" in unit_lower: return val / 1000.0
        elif "p" in unit_lower: return val / 1000000.0
        return val  
    except ValueError:
        return None

def get_resistor_search_keys(raw_val):
    OMEGA = "\u03a9"
    cleaned = re.sub(r"R$|r$", "", raw_val.strip())
    match = re.match(r"^([0-9.]+)\s*([a-zA-Z]*)$", cleaned)
    if not match: return [raw_val]
    mag_str, prefix = match.group(1), match.group(2)
    if not prefix: return [f"{mag_str} {OMEGA}"]
    elif prefix.lower() == "k": return [f"{mag_str} k{OMEGA}"]
    elif prefix.lower() == "m": return [f"{mag_str} M{OMEGA}"]
    return [raw_val]

def get_capacitor_search_keys(raw_val):
    API_MU = "\u00b5"
    cleaned = re.sub(r"uF|uf", f"{API_MU}F", raw_val, flags=re.IGNORECASE)
    match = re.match(rf"^([0-9.]+)\s*([a-zA-Z{API_MU}]+)$", cleaned.strip())
    if not match: return []
    mag_str, unit = match.group(1), match.group(2)
    
    if unit.lower() == "nf": unit = "nF"
    elif unit.lower() == "pf": unit = "pF"
    elif unit == f"{API_MU}f": unit = f"{API_MU}F"
    
    uf_val = parse_to_uf_float(mag_str, unit)
    keys_to_try = []

    if uf_val is not None:
        if uf_val < 1.0:
            nf_val = uf_val * 1000.0
            keys_to_try.append(f"{int(nf_val)} nF" if nf_val.is_integer() else f"{nf_val:.1f} nF")
            keys_to_try.append(f"{uf_val:.2f} {API_MU}F")
            keys_to_try.append(f"{mag_str} {unit}")
        elif uf_val.is_integer():
            keys_to_try.append(f"{int(uf_val)} {API_MU}F")
            keys_to_try.append(f"{mag_str} {unit}")
    else:
        keys_to_try.append(f"{mag_str} {unit}")

    if "n" in unit.lower() and uf_val is not None:
        alt_uf = f"0.10 {API_MU}F" if uf_val == 0.1 else f"{uf_val} {API_MU}F"
        if alt_uf not in keys_to_try: keys_to_try.append(alt_uf)

    final_unique_keys = []
    for k in keys_to_try:
        if k not in final_unique_keys: final_unique_keys.append(k)
    return final_unique_keys

def FetchData(value_list, category="6332", preferred_footprint="0603", progress_callback=None):
    """Loops sequentially through values, passing diagnostic status updates back to the UI."""
    matched_components = []
    DataURL = "https://www.lioncircuits.com/api/parameter-search"
    headers = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"}
    
    filter_shortname = "resistance" if category == "6309" else "capacitance"
    ALL_PACKAGES = ["0603", "0805", "0402", "1206"]
    packages_to_try = [preferred_footprint] + [pkg for pkg in ALL_PACKAGES if pkg != preferred_footprint]

    total_items = len(value_list)
    
    for idx, raw_val in enumerate(value_list):
        search_keys = get_resistor_search_keys(raw_val) if category == "6309" else get_capacitor_search_keys(raw_val)
        if not search_keys:
            continue

        found_match = False

        for bucket_key in search_keys:
            if found_match: break
                
            for pkg in packages_to_try:
                # Fire UI update messages via the tracking callback function pointer
                if progress_callback:
                    msg = f"[{raw_val}] Checking footprint {pkg} ({bucket_key})..."
                    progress_callback(idx, total_items, msg)

                payload = {
                    "category": category, "searchquery": "",
                    "filters": [
                        {"shortname": filter_shortname, "buckets": [{"key": bucket_key}]},
                        {"shortname": "case_package", "buckets": [{"key": pkg}]}
                    ],
                    "page": 1, "size": 10, "sort": "relevance",
                }

                try:
                    data_bytes = json.dumps(payload).encode('utf-8')
                    req = urllib.request.Request(DataURL, data=data_bytes, headers=headers, method="POST")
                    with urllib.request.urlopen(req, timeout=10.0) as response:
                        if response.status != 200: continue
                        res_json = json.loads(response.read().decode('utf-8'))
                        if res_json.get("results", {}).get("total_results", 0) == 0: continue
                        results_list = res_json.get("results", {}).get("results", [])
                        if not results_list: continue

                        top_match = None
                        for candidate in results_list:
                            if candidate.get("datasheet", "").strip():
                                top_match = candidate
                                break
                        if top_match is None: top_match = results_list[0]

                        matched_components.append({
                            "raw_input": raw_val, "MPN": top_match.get("mpn", ""),
                            "Link to webpage": f"https://www.lioncircuits.com/parts/{top_match.get('mpn', '')}",
                            "Link to datasheet": top_match.get("datasheet", ""),
                            "Description": top_match.get("description", ""), "Package": pkg
                        })
                        found_match = True
                        break
                except Exception:
                    pass

            if found_match: break

    return matched_components