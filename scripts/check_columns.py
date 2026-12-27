import pandas as pd
import os

# Load data
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
file_path = os.path.join(ROOT_DIR, "data", "raw", "DATA RUMAH.xlsx")
if not os.path.exists(file_path):
    print(f"File not found: {file_path}")
else:
    df = pd.read_excel(file_path)
    print("--- Columns ---")
    print(df.columns.tolist())
    
    # Check if there is any location-like column
    print("\n--- Sample Data (First 3 rows) ---")
    print(df.head(3))
