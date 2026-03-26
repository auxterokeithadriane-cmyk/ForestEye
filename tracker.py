import ee
import sqlite3
import datetime
import smtplib
from email.message import EmailMessage
from contextlib import closing

YOUR_PROJECT_ID = 'druid-1-491411' 
BUUG_LAT = 7.7333
BUUG_LON = 123.0667
LOCATION_NAME = "Buug Natural Biotic Area"
HEALTHY_THRESHOLD = 0.6

SENDER_EMAIL = "druidwatch@gmail.com"       
APP_PASSWORD = "druidwatchoverme2213@"  
RECEIVER_EMAIL = "auxterokeithadriane@gmail.com"

def setup_database() -> None:

    with closing(sqlite3.connect('habitat_data.db')) as conn:
        with closing(conn.cursor()) as cursor:
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS vegetation_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    location_name TEXT,
                    latitude REAL,
                    longitude REAL,
                    ndvi_score REAL,
                    date_recorded TEXT
                )
            ''')
            conn.commit()

def get_ndvi_from_gee(lat: float, lon: float, project_id: str):
    """Fetches the 30-day median NDVI score from Google Earth Engine."""
    try:
        ee.Initialize(project=project_id)
    except Exception as e:
        print(f"Earth Engine initialization failed: {e}")
        return None

    point = ee.Geometry.Point([lon, lat])
    today = datetime.datetime.now()
    thirty_days_ago = today - datetime.timedelta(days=30)
    
    start_date = thirty_days_ago.strftime('%Y-%m-%d')
    end_date = today.strftime('%Y-%m-%d')
    
    print(f"Fetching Sentinel-2 data from {start_date} to {end_date}...")

    sentinel = ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED") \
        .filterBounds(point) \
        .filterDate(start_date, end_date) \
        .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20))

    if sentinel.size().getInfo() == 0:
        print("No cloud-free images found in the last 30 days.")
        return None

    def calculate_ndvi(image):
        ndvi = image.normalizedDifference(['B8', 'B4']).rename('NDVI')
        return image.addBands(ndvi)

    with_ndvi = sentinel.map(calculate_ndvi)
    latest_image = with_ndvi.median()

    ndvi_data = latest_image.select('NDVI').reduceRegion(
        reducer=ee.Reducer.first(),
        geometry=point,
        scale=10 
    ).getInfo()

    return ndvi_data.get('NDVI', None)

def log_to_database(location: str, lat: float, lon: float, ndvi: float) -> None:
    """Saves the fetched NDVI data into the SQLite database."""
    log_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with closing(sqlite3.connect('habitat_data.db')) as conn:
        with closing(conn.cursor()) as cursor:
            cursor.execute('''
                INSERT INTO vegetation_logs (location_name, latitude, longitude, ndvi_score, date_recorded)
                VALUES (?, ?, ?, ?, ?)
            ''', (location, lat, lon, ndvi, log_time))
            conn.commit()
            
    print(f"SUCCESS: Logged {location} NDVI ({ndvi:.4f}) at {log_time}.")


def send_email_alert(ndvi_score: float) -> None:
    """Sends an email notification if the NDVI score drops below a safe threshold."""
    msg = EmailMessage()
    msg['Subject'] = "⚠️ ALERT: Buug Habitat Health Drop"
    msg['From'] = SENDER_EMAIL
    msg['To'] = RECEIVER_EMAIL
    
    msg.set_content(
        f"Automated Alert from your Habitat Tracker.\n\n"
        f"The latest satellite reading for the Buug Natural Biotic Area shows an NDVI score of {ndvi_score:.4f}.\n"
        f"This has dropped below the healthy canopy threshold of {HEALTHY_THRESHOLD}.\n\n"
        f"Please check your database and generate a trend graph to investigate."
    )

    try:
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
            smtp.login(SENDER_EMAIL, APP_PASSWORD)
            smtp.send_message(msg)
        print("Alert triggered: Warning email sent successfully!")
    except Exception as e:
        print(f"Failed to send email alert. Error details: {e}")

if __name__ == "__main__":
    print("--- Starting Habitat Health Tracker ---")
    
    setup_database()
    current_ndvi = get_ndvi_from_gee(BUUG_LAT, BUUG_LON, YOUR_PROJECT_ID)
    
    if current_ndvi is not None and isinstance(current_ndvi, (int, float)):
        log_to_database(LOCATION_NAME, BUUG_LAT, BUUG_LON, current_ndvi)
        
        if current_ndvi < HEALTHY_THRESHOLD:
            print(f"Warning: NDVI ({current_ndvi:.4f}) is below {HEALTHY_THRESHOLD}. Sending alert...")
            send_email_alert(current_ndvi)
        else:
            print(f"Habitat is healthy (NDVI: {current_ndvi:.4f}). No alert needed.")
    else:
        print("Skipping database log and alerts: Invalid or missing satellite data.")
            
    print("--- Pipeline Complete ---")
