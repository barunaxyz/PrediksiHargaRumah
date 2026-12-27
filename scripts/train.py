import pandas as pd
import numpy as np
import yaml
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.compose import TransformedTargetRegressor
from sklearn.metrics import mean_absolute_percentage_error, r2_score
import joblib
import os
import sys
import json
import datetime

# Paths
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT_DIR, "config", "params.yaml")
DATA_PATH = os.path.join(ROOT_DIR, "data", "raw", "DATA RUMAH.xlsx")
MODEL_DIR = os.path.join(ROOT_DIR, "api", "models")
MODEL_1_PATH = os.path.join(MODEL_DIR, "model_1.pkl")
MODEL_2_PATH = os.path.join(MODEL_DIR, "model_2.pkl")
METRICS_PATH = os.path.join(MODEL_DIR, "metrics.json")

def load_config():
    with open(CONFIG_PATH, "r") as f:
        return yaml.safe_load(f)

def train():
    print("Starting training process...")
    config = load_config()
    features = config.get("prediktor", ["LB", "LT", "KT", "KM", "GRS"])
    target = config.get("label", ["HARGA"])[0]

    x_train_path = os.path.join(ROOT_DIR, config["train_set_path"][0])
    y_train_path = os.path.join(ROOT_DIR, config["train_set_path"][1])
    x_test_path = os.path.join(ROOT_DIR, config["test_set_path"][0])
    y_test_path = os.path.join(ROOT_DIR, config["test_set_path"][1])

    # 1. Load Data (prefer prepared pickles from data_preparation.py)
    if all(os.path.exists(p) for p in [x_train_path, y_train_path, x_test_path, y_test_path]):
        print("Loading prepared train/test datasets from data/processed/...")
        X_train = joblib.load(x_train_path)[features]
        y_train = joblib.load(y_train_path)[target]
        X_test = joblib.load(x_test_path)[features]
        y_test = joblib.load(y_test_path)[target]
    elif os.path.exists(DATA_PATH):
        print("Prepared pickles not found; loading raw Excel...")
        df = pd.read_excel(DATA_PATH).dropna(subset=features + [target])
        X = df[features]
        y = df[target]
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.3, random_state=10)
    else:
        print(f"Error: Neither prepared pickles nor {DATA_PATH} found.")
        sys.exit(1)

    # 2. Outlier Removal (IQR on training target only, to avoid test leakage)
    Q1 = y_train.quantile(0.25)
    Q3 = y_train.quantile(0.75)
    IQR = Q3 - Q1
    lower_bound = Q1 - 1.5 * IQR
    upper_bound = Q3 + 1.5 * IQR

    train_mask = (y_train >= lower_bound) & (y_train <= upper_bound)
    X_train_clean = X_train[train_mask]
    y_train_clean = y_train[train_mask]
    print(f"Train shape after outlier removal: {X_train_clean.shape} (Original train: {X_train.shape}), Test shape: {X_test.shape}")
    
    # 4. Train Model 1 (Linear Regression) - Primary
    print("Training Model 1 (Linear Regression)...")
    model1 = LinearRegression()
    model1.fit(X_train_clean, y_train_clean)
    
    # Evaluate Model 1
    y_pred1 = model1.predict(X_test)
    mape1 = mean_absolute_percentage_error(y_test, y_pred1)
    r2_1 = r2_score(y_test, y_pred1)
    
    print("Model 1 Performance:")
    print(f"MAPE: {mape1:.2%}")
    print(f"R2 Score: {r2_1:.4f}")
    
    # 5. Train Model 2 (HistGradientBoosting with Log-Target) - Advanced Model
    print("Training Model 2 (HistGradientBoosting Regressor - Log Target)...")
    model2 = TransformedTargetRegressor(
        regressor=HistGradientBoostingRegressor(
            max_depth=6,
            learning_rate=0.05,
            max_iter=200,
            min_samples_leaf=10,
            random_state=42,
        ),
        func=np.log1p,
        inverse_func=np.expm1,
    )
    model2.fit(X_train_clean, y_train_clean)
    
    # Evaluate Model 2
    y_pred2 = model2.predict(X_test)
    mape2 = mean_absolute_percentage_error(y_test, y_pred2)
    r2_2 = r2_score(y_test, y_pred2)
    
    print("Model 2 Performance:")
    print(f"MAPE: {mape2:.2%}")
    print(f"R2 Score: {r2_2:.4f}")
    
    # 6. Save Models (compressed to keep repo size small)
    os.makedirs(MODEL_DIR, exist_ok=True)
    joblib.dump(model1, MODEL_1_PATH, compress=3)
    joblib.dump(model2, MODEL_2_PATH, compress=3)
    print(f"Models saved to {MODEL_DIR}")

    # 7. Save Metrics
    metrics_data = {
        "model1": {
            "name": "Linear Regression",
            "mape": float(mape1),
            "r2": float(r2_1)
        },
        "model2": {
            "name": "HistGradientBoosting (Log Target)",
            "mape": float(mape2),
            "r2": float(r2_2)
        },
        "last_updated": datetime.datetime.now().strftime("%d %B %Y %H:%M")
    }
    
    with open(METRICS_PATH, "w") as f:
        json.dump(metrics_data, f, indent=4)
    print(f"Metrics saved to {METRICS_PATH}")

if __name__ == "__main__":
    train()
