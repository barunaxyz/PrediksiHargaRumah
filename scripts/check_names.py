import os
import pandas as pd

# Load data
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
file_path = os.path.join(ROOT_DIR, "data", "raw", "DATA RUMAH.xlsx")
df = pd.read_excel(file_path)
print("--- NAMA RUMAH Samples ---")
print(df['NAMA RUMAH'].head(10))
