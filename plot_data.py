import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
from contextlib import closing
import os

def fetch_data() -> pd.DataFrame:
    
    db_file = 'habitat_data.db'
    
    if not os.path.exists(db_file):
        print("Database not found. Please run tracker.py first to collect data.")
        return pd.DataFrame()

    query = '''
        SELECT date_recorded, ndvi_score 
        FROM vegetation_logs 
        WHERE location_name = 'Buug Natural Biotic Area'
        ORDER BY date_recorded ASC
    '''
    
    try:
        with closing(sqlite3.connect(db_file)) as conn:
            df = pd.read_sql_query(query, conn)
            return df
    except sqlite3.OperationalError:
        print("Table 'vegetation_logs' does not exist yet. Run tracker.py first.")
        return pd.DataFrame()


def plot_trend(df: pd.DataFrame) -> None:
    """Generates a line graph of the NDVI scores over time."""
    if df.empty:
        print("No data available to plot.")
        return

    df['date_recorded'] = pd.to_datetime(df['date_recorded'])
    
    plt.figure(figsize=(10, 6))
    plt.plot(df['date_recorded'], df['ndvi_score'], marker='o', linestyle='-', color='#2ca02c', linewidth=2)
    
    plt.title('Habitat Health (NDVI) Over Time\nBuug Natural Biotic Area', fontsize=14, fontweight='bold')
    plt.xlabel('Date Recorded', fontsize=12)
    plt.ylabel('NDVI Score (0.0 to 1.0)', fontsize=12)
    plt.ylim(0, 1)
    
    plt.grid(True, linestyle='--', alpha=0.7)
    plt.axhline(y=0.6, color='red', linestyle=':', label='Healthy Canopy Threshold (0.6)')
    plt.legend()
    
    plt.gcf().autofmt_xdate()
    
    plt.tight_layout() 
    plt.savefig('habitat_health_chart.png')
    print("Chart saved as 'habitat_health_chart.png'")
    
    plt.show()

if __name__ == "__main__":
    print("Fetching data from SQL...")
    habitat_data = fetch_data()
    
    if not habitat_data.empty:
        print("Generating plot...")
        plot_trend(habitat_data)