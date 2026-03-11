import re
import json
from datetime import datetime
import pandas as pd
import numpy as np

def date_to_doy(date_str):
    if not date_str or date_str == '(NA)' or date_str.strip() == '':
        return np.nan
    try:
        date_str = date_str.replace('Sept', 'Sep')
        dt = datetime.strptime(date_str.strip(), "%b %d")
        return dt.timetuple().tm_yday
    except Exception:
        return np.nan

with open('/Volumes/SageData/planting_harvest_dates/parsed_raw.json', 'r') as f:
    tables = json.load(f)

crop_dfs = {}
for crop, states_data in tables.items():
    records = []
    for row in states_data:
        state = row['State']
        raw = row['RawData']
        raw = raw.replace('Sept', 'Sep')
        
        # We can extract planting and harvesting strings based on roughly where the columns are
        # But it varies. Let's just find all matches of Month Day or (NA).
        # We know (NA) replaces "Most active" range, meaning we miss one element compared to expected 8.
        # Let's replace "(NA)" with "(NA) (NA)" if it's in the middle? 
        # Actually, let's just find the first planting date and first harvest date.
        # But how do we distinguish planting from harvesting if there are fewer items?
        # Let's split by the large spaces if possible.
        # The easiest way: split raw by '-' to separate Most Active ranges, or just use findall.
        # The planting section is the first half, harvesting is the second.
        
        matches = re.finditer(r'([A-Z][a-z]{2}\s\d+|\(NA\))', raw)
        tokens = [m.group(1) for m in matches]
        
        # If tokens are exactly 8, great.
        # If there are fewer, it's mostly due to (NA).
        # We know planting dates are roughly index 0 to 3, harvest dates are the rest.
        # Actually, if there is a '-' missing because of (NA), that means Most Active is NA.
        # Let's just find the index in the raw string. The midpoint is usually around index 30-40 of 'raw'.
        # Let's look at raw string length. It is usually 70-80 chars. 
        # Harvest starts roughly after character 38.
        
        harvest_start_idx = len(raw) // 2
        
        planting_matches = [m.group(1) for m in re.finditer(r'([A-Z][a-z]{2}\s\d+|\(NA\))', raw[:38])]
        harvest_matches = [m.group(1) for m in re.finditer(r'([A-Z][a-z]{2}\s\d+|\(NA\))', raw[38:])]
        
        plant_doy = np.nan
        harvest_doy = np.nan
        
        # Pick the second date ideally (Most Active Start), else first
        if len(planting_matches) >= 2 and planting_matches[1] != '(NA)':
            plant_doy = date_to_doy(planting_matches[1])
        elif len(planting_matches) >= 1 and planting_matches[0] != '(NA)':
            plant_doy = date_to_doy(planting_matches[0])
            
        if len(harvest_matches) >= 2 and harvest_matches[1] != '(NA)':
            harvest_doy = date_to_doy(harvest_matches[1])
        elif len(harvest_matches) >= 1 and harvest_matches[0] != '(NA)':
            harvest_doy = date_to_doy(harvest_matches[0])
            
        records.append({
            "State": state,
            "RawData": raw,
            "Planting_DOY": plant_doy,
            "Harvest_DOY": harvest_doy
        })
        
    if records:
        df = pd.DataFrame(records)
        df = df.dropna(subset=['Planting_DOY', 'Harvest_DOY'], how='all')
        if len(df) > 0:
            crop_dfs[crop] = df

import os
os.makedirs('/Volumes/SageData/planting_harvest_dates/tables', exist_ok=True)
for crop, df in crop_dfs.items():
    safe_name = crop.replace(' ', '_').replace(',', '')
    # make tidy tables
    out_df = df[['State', 'Planting_DOY', 'Harvest_DOY']].copy()
    out_df.to_csv(f'/Volumes/SageData/planting_harvest_dates/tables/{safe_name}.csv', index=False)

print(f"Saved {len(crop_dfs)} tables.")
