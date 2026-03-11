import pandas as pd
import geopandas as gpd
from shapely.geometry import Point, Polygon
import numpy as np
from scipy.interpolate import griddata
import os
import json
import warnings
warnings.filterwarnings('ignore')

try:
    pass
except:
    pass

import urllib.request
if not os.path.exists('us-states.json'):
    url = 'https://raw.githubusercontent.com/PublicaMundi/MappingAPI/master/data/geojson/us-states.json'
    urllib.request.urlretrieve(url, 'us-states.json')

states = gpd.read_file('us-states.json')
states['name'] = states['name'].str.lower()
state_centroids = {}
for idx, row in states.iterrows():
    if row['name'] not in ['alaska', 'hawaii', 'puerto rico']:
        state_centroids[row['name']] = row['geometry'].centroid

os.makedirs('geojsons', exist_ok=True)
csv_files = [f for f in os.listdir('tables') if f.endswith('.csv')]
grid_res = 0.5 # 0.5 degree resolution finer grid

for f in csv_files:
    crop_name = f.replace('.csv', '')
    df = pd.read_csv(f'tables/{f}')
    df['State'] = df['State'].str.lower()
    
    pts = []
    plant_vals = []
    harv_vals = []
    
    valid_geoms = []
    
    for idx, row in df.iterrows():
        s = row['State']
        if s in state_centroids:
            pts.append((state_centroids[s].x, state_centroids[s].y))
            plant_vals.append(row['Planting_DOY'])
            harv_vals.append(row['Harvest_DOY'])
            valid_geoms.append(states[states['name'] == s].geometry.values[0])
            
    if len(pts) < 3:
        continue
        
    pts = np.array(pts)
    plant_vals = np.array(plant_vals)
    harv_vals = np.array(harv_vals)
    
    valid_p = ~np.isnan(plant_vals)
    valid_h = ~np.isnan(harv_vals)
    
    from shapely.ops import unary_union
    union_poly = unary_union(valid_geoms)
    # limit to land ONLY, no convex hull
    land_poly = union_poly
    
    minx, miny, maxx, maxy = land_poly.bounds
    x_grid = np.arange(np.floor(minx), np.ceil(maxx), grid_res)
    y_grid = np.arange(np.floor(miny), np.ceil(maxy), grid_res)
    xx, yy = np.meshgrid(x_grid, y_grid)
    
    grid_pts = np.c_[xx.ravel(), yy.ravel()]
    
    p_interp = None
    h_interp = None
    
    if valid_p.sum() >= 3:
        p_interp = griddata(pts[valid_p], plant_vals[valid_p], grid_pts, method='linear')
        p_nearest = griddata(pts[valid_p], plant_vals[valid_p], grid_pts, method='nearest')
        p_interp = np.where(np.isnan(p_interp), p_nearest, p_interp)
        
    if valid_h.sum() >= 3:
        h_interp = griddata(pts[valid_h], harv_vals[valid_h], grid_pts, method='linear')
        h_nearest = griddata(pts[valid_h], harv_vals[valid_h], grid_pts, method='nearest')
        h_interp = np.where(np.isnan(h_interp), h_nearest, h_interp)
        
    geoms = []
    props_list = []
    
    for i, pt in enumerate(grid_pts):
        gx, gy = pt[0], pt[1]
        poly = Polygon([
            (gx - grid_res/2, gy - grid_res/2),
            (gx + grid_res/2, gy - grid_res/2),
            (gx + grid_res/2, gy + grid_res/2),
            (gx - grid_res/2, gy + grid_res/2)
        ])
        
        if poly.intersects(land_poly):
            intersected = poly.intersection(land_poly)
            if intersected.area > 0:
                p_val = round(float(p_interp[i]), 1) if p_interp is not None and not np.isnan(p_interp[i]) else None
                h_val = round(float(h_interp[i]), 1) if h_interp is not None and not np.isnan(h_interp[i]) else None
                
                if p_val is not None or h_val is not None:
                    veg_val = None
                    if p_val is not None and h_val is not None:
                        if h_val >= p_val:
                            veg_val = round(h_val - p_val, 1)
                        else:
                            veg_val = round(365 - p_val + h_val, 1)

                    geoms.append(intersected)
                    props_list.append({
                        'Planting_DOY': p_val,
                        'Harvest_DOY': h_val,
                        'Veg_Length': veg_val,
                        'Crop': crop_name.replace('_', ' ')
                    })
                    
    if len(geoms) > 0:
        gdf = gpd.GeoDataFrame(props_list, geometry=geoms, crs="EPSG:4326")
        gdf.to_file(f'geojsons/{crop_name}.geojson', driver='GeoJSON')
        print(f"Generated GeoJSON for {crop_name}")

print("Done.")
