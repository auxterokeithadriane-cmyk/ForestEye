import ee
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

PROJECT_ID = 'druid-1-491411'
ee.Initialize(project=PROJECT_ID)


LAT = 7.733  
LON = 123.05  
LOCATION_NAME = "Buug Natural Biotic Area"

area = ee.Geometry.Point([LON, LAT]).buffer(500) 

start_date = '2020-01-01'
end_date = '2026-03-26'

print(f"Fetching Scientific Data for {LOCATION_NAME}...")

def mask_clouds(image):
    qa = image.select('QA60')
    cloud_bit_mask = 1 << 10
    cirrus_bit_mask = 1 << 11
    mask = qa.bitwiseAnd(cloud_bit_mask).eq(0).And(
           qa.bitwiseAnd(cirrus_bit_mask).eq(0))
    
    return image.updateMask(mask).divide(10000)


collection = ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED") \
    .filterBounds(area) \
    .filterDate(start_date, end_date) \
    .map(mask_clouds)

def calculate_ndvi(image):
    ndvi = image.normalizedDifference(['B8', 'B4']).rename('NDVI')
    return image.addBands(ndvi)

with_ndvi = collection.map(calculate_ndvi)

def extract_data(image):
    date = image.date().format('YYYY-MM-dd')
    ndvi = image.select('NDVI').reduceRegion(
        reducer=ee.Reducer.mean(),
        geometry=area,
        scale=10
    ).get('NDVI')
    return ee.Feature(None, {'date': date, 'NDVI': ndvi})

features = ee.FeatureCollection(with_ndvi.map(extract_data))
data = features.getInfo()['features']

records = []
for f in data:
    props = f['properties']
    if props.get('NDVI') is not None:
        records.append({'Date': props['date'], 'NDVI': props['NDVI']})

df = pd.DataFrame(records)
df['Date'] = pd.to_datetime(df['Date'])
df = df.sort_values('Date')

df_monthly = df.set_index('Date').resample('ME').max().dropna().reset_index()

df_monthly['Smooth_NDVI'] = df_monthly['NDVI'].rolling(window=3, min_periods=1).mean()

print("Generating high-accuracy visualization...")

plt.figure(figsize=(14, 7))

plt.scatter(df_monthly['Date'], df_monthly['NDVI'], color='#90ee90', alpha=0.5, label='Monthly Max (Cloud Filtered)')

plt.plot(df_monthly['Date'], df_monthly['Smooth_NDVI'], color='#2ca02c', linewidth=2.5, label='3-Month Health Trend')

plt.axhline(y=0.6, color='red', linestyle=':', label='Health Threshold (0.6)')

plt.title(f"Scientific Habitat Health Trend: {LOCATION_NAME}\n(Cloud-Masked & Area-Averaged)", fontsize=14)
plt.ylabel("NDVI Score (0 to 1)")
plt.ylim(0, 1.0)
plt.grid(True, alpha=0.3)
plt.legend()
plt.show()