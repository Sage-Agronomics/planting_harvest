import re
import json

def parse_file(filepath):
    with open(filepath, 'r') as f:
        text = f.read()

    tables = {}
    lines = text.split('\n')
    current_table = None
    
    for i, line in enumerate(lines):
        if i > 500 and 'Usual Planting and Harvesting Dates by Crop - Alabama' in line:
            break
            
        m = re.match(r'^(.*?) Usual Planting and Harvesting Dates - States', line)
        if m:
            crop_name = m.group(1).strip()
            if '.....' in line:
                continue
            
            if crop_name not in tables:
                tables[crop_name] = []
            current_table = crop_name
            continue
            
        if current_table:
            # Match states, watch out for notes like 1/ "New England 1/ ...."
            state_match = re.match(r'^([A-Za-z\s0-9/]+)\.+:(.*)', line)
            if state_match:
                state = state_match.group(1).strip()
                # Remove "1/" or similar from state
                state = re.sub(r'\d+/', '', state).strip()
                
                rest = state_match.group(2).strip()
                if state and rest and '1,000 acres' not in rest:
                    tables[current_table].append({"State": state, "RawData": rest})

    return tables

tables = parse_file('/Volumes/SageData/planting_harvest_dates/planting_harvest.txt')
for k, v in tables.items():
    print(f"{k}: {len(v)} states")

with open('/Volumes/SageData/planting_harvest_dates/parsed_raw.json', 'w') as f:
    json.dump(tables, f, indent=2)
