import os
import json

geojson_dir = "geojsons"
files = [f for f in os.listdir(geojson_dir) if f.endswith('.geojson')]

cropData = {}
options_html = ""

for f in sorted(files):
    crop = f.replace('.geojson', '')
    title = crop.replace("_", " ")
    with open(os.path.join(geojson_dir, f), 'r') as jf:
        data = json.load(jf)
        cropData[crop] = data
    
    options_html += f'            <option value="{crop}">{title}</option>\n'

html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Crop Planting & Harvesting Map</title>
    
    <!-- Leaflet CSS -->
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
    
    <style>
        body, html {{
            margin: 0;
            padding: 0;
            height: 100%;
            font-family: 'Inter', Roboto, sans-serif;
            background-color: #121212;
            color: #ffffff;
        }}
        #map {{
            width: 100%;
            height: 100vh;
        }}
        #controls {{
            position: absolute;
            top: 20px;
            right: 20px;
            background: rgba(30,30,30, 0.85);
            backdrop-filter: blur(10px);
            padding: 20px;
            border-radius: 12px;
            box-shadow: 0 4px 15px rgba(0,0,0,0.5);
            z-index: 1000;
            width: 320px;
        }}
        h2 {{margin-top: 0; font-size: 1.2rem; color: #4CAF50; border-bottom: 1px solid #444; padding-bottom: 10px;}}
        .form-group {{
            margin-bottom: 15px;
        }}
        label {{
            display: block;
            margin-bottom: 5px;
            font-size: 0.9rem;
            color: #ccc;
        }}
        select, input[type=range] {{
            width: 100%;
            padding: 8px;
            border-radius: 6px;
            border: 1px solid #444;
            background: #2a2a2a;
            color: white;
        }}
        .radio-group {{
            display: flex;
            flex-direction: column;
            gap: 8px;
        }}
        .btn {{
            display: block;
            width: 100%;
            padding: 10px;
            border: none;
            background: #4CAF50;
            color: white;
            font-weight: bold;
            border-radius: 6px;
            cursor: pointer;
            transition: background 0.2s;
            margin-top: 10px;
        }}
        .btn:hover {{
            background: #45a049;
        }}
        .legend {{
            background: rgba(30,30,30,0.85);
            backdrop-filter: blur(10px);
            padding: 15px;
            border-radius: 8px;
            color: white;
            line-height: 24px;
        }}
        .legend i {{
            width: 18px;
            height: 18px;
            float: left;
            margin-right: 8px;
            opacity: 0.8;
            border-radius: 50%;
        }}
    </style>
</head>
<body>

<div id="map"></div>

<div id="controls">
    <h2>Crop Phenology Map</h2>
    
    <div class="form-group">
        <label for="cropSelect">Select Crop:</label>
        <select id="cropSelect">
{options_html}        </select>
    </div>
    
    <div class="form-group">
        <label>Property to Display:</label>
        <div class="radio-group">
            <label><input type="radio" name="displayProp" value="Planting_DOY" checked> Planting (DOY)</label>
            <label><input type="radio" name="displayProp" value="Harvest_DOY"> Harvest (DOY)</label>
            <label><input type="radio" name="displayProp" value="Veg_Length"> Vegetation Length (Days)</label>
        </div>
    </div>
    
    <div class="form-group">
        <label for="opacitySlider">Layer Opacity: <span id="opacityValue">70%</span></label>
        <input type="range" id="opacitySlider" min="0" max="100" value="70">
    </div>
    
    <button class="btn" id="exportBtn">Export GeoJSON</button>
</div>

<!-- Leaflet JS -->
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<!-- D3 for color scales -->
<script src="https://d3js.org/d3.v7.min.js"></script>

<script>
    const cropData = {json.dumps(cropData)};

    // Initialize map
    const map = L.map('map').setView([39.8283, -98.5795], 4);
    
    // Base layers
    const satellite = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}', {{
        attribution: 'Tiles &copy; Esri &mdash; Source: Esri, i-cubed, USDA, USGS, AEX, GeoEye, Getmapping, Aerogrid, IGN, IGP, UPR-EGP, and the GIS User Community'
    }}).addTo(map);

    const streets = L.tileLayer('https://{{s}}.basemaps.cartocdn.com/dark_all/{{z}}/{{x}}/{{y}}{{r}}.png', {{
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>'
    }});

    L.control.layers({{
        "Satellite": satellite,
        "Streets (Dark)": streets
    }}).addTo(map);

    let currentLayer = null;
    let currentGeojson = null;
    let legend = null;

    // Color scale mapping (Day of year 0 to 365)
    function getColor(d, maxVal=365.0) {{
        if (d === null || isNaN(d)) return '#00000000'; // Transparent if na
        // Cap the value to prevent interpolation errors
        let ratio = d / maxVal;
        if (ratio > 1) ratio = 1;
        if (ratio < 0) ratio = 0;
        return d3.interpolateTurbo(ratio);
    }}

    function styleFeature(feature) {{
        const prop = document.querySelector('input[name="displayProp"]:checked').value;
        const val = feature.properties[prop];
        
        const opacity = parseInt(document.getElementById('opacitySlider').value) / 100.0;
        
        if (val === null || val === undefined) {{
             return {{
                 fillColor: 'transparent',
                 weight: 0,
                 fillOpacity: 0
             }};
        }}

        // If veg length, max value might be different, let's just stick to 365 for relative scale clarity
        return {{
            fillColor: getColor(val, 365.0),
            weight: 0.5,
            opacity: opacity,
            color: '#ffffff',
            fillOpacity: opacity
        }};
    }}

    function loadCropData(crop) {{
        if (currentLayer) {{
            map.removeLayer(currentLayer);
        }}
        
        const data = cropData[crop];
        if (!data) {{
            console.error("No data found for", crop);
            currentGeojson = null;
            return;
        }}

        currentGeojson = data;
        
        currentLayer = L.geoJSON(data, {{
            style: styleFeature,
            onEachFeature: function (feature, layer) {{
                const p = feature.properties;
                let popup = `<strong>${{p.Crop}}</strong><br/>`;
                popup += `Planting (DOY): ${{p.Planting_DOY !== null && p.Planting_DOY !== undefined ? p.Planting_DOY : 'N/A'}}<br/>`;
                popup += `Harvest (DOY): ${{p.Harvest_DOY !== null && p.Harvest_DOY !== undefined ? p.Harvest_DOY : 'N/A'}}<br/>`;
                popup += `Veg Length: ${{p.Veg_Length !== null && p.Veg_Length !== undefined ? p.Veg_Length + ' days' : 'N/A'}}`;
                layer.bindTooltip(popup, {{sticky: true}});
            }}
        }}).addTo(map);
        
        // Fit bounds
        if (currentLayer.getBounds().isValid()) {{
            map.fitBounds(currentLayer.getBounds());
        }}
    }}

    function updateStyle() {{
        if (currentLayer) {{
            currentLayer.setStyle(styleFeature);
        }}
        updateLegend();
    }}

    // Event Listeners
    document.getElementById('cropSelect').addEventListener('change', (e) => loadCropData(e.target.value));
    
    document.querySelectorAll('input[name="displayProp"]').forEach(radio => {{
        radio.addEventListener('change', updateStyle);
    }});

    document.getElementById('opacitySlider').addEventListener('input', (e) => {{
        document.getElementById('opacityValue').innerText = e.target.value + '%';
        updateStyle();
    }});

    document.getElementById('exportBtn').addEventListener('click', () => {{
        if (!currentGeojson) {{
            alert("No data available to export.");
            return;
        }}
        const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(currentGeojson));
        const anchor = document.createElement('a');
        anchor.setAttribute("href", dataStr);
        anchor.setAttribute("download", document.getElementById('cropSelect').value + ".geojson");
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
    }});

    function updateLegend() {{
        if (legend) {{
            map.removeControl(legend);
        }}
        legend = L.control({{position: 'bottomright'}});
        legend.onAdd = function (map) {{
            const div = L.DomUtil.create('div', 'info legend');
            const prop = document.querySelector('input[name="displayProp"]:checked').value;
            const grades = [0, 60, 120, 180, 240, 300, 365];
            
            if (prop === 'Veg_Length') {{
                div.innerHTML = '<h4>Duration (Days)</h4>';
            }} else {{
                div.innerHTML = '<h4>Day of Year (DOY)</h4>';
            }}
            
            for (let i = 0; i < grades.length; i++) {{
                const next = grades[i + 1];
                div.innerHTML +=
                    '<i style="background:' + getColor(grades[i] + (next ? (next-grades[i])/2 : 0), 365.0) + '"></i> ' +
                    grades[i] + (next ? ' &ndash; ' + next + '<br>' : '+');
            }}
            return div;
        }};
        legend.addTo(map);
    }}

    // Initial load
    updateLegend();
    loadCropData(document.getElementById('cropSelect').value);

</script>
</body>
</html>
"""

with open('index.html', 'w') as f:
    f.write(html_content)

print("Generated self-contained index.html with Veg_Length support.")
