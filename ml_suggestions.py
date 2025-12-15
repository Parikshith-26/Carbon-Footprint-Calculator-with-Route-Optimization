import sqlite3
import os
import pickle
from sklearn.neighbors import KNeighborsClassifier
import pandas as pd

MODEL_PATH = "models/ml_model.pkl"
os.makedirs("models", exist_ok=True)

def train_and_save_model(db_path):
    conn = sqlite3.connect(db_path)
    df = pd.read_sql_query("SELECT start,end,distance,mode,fuel FROM trips", conn)
    conn.close()
    if len(df) < 2:
        return None

    X = df[["distance"]]
    y = df["end"]
    model = KNeighborsClassifier(n_neighbors=1)
    model.fit(X, y)
    with open(MODEL_PATH, "wb") as f:
        pickle.dump(model, f)
    return model

def get_suggestion(db_path, current_start):
    if not os.path.exists(MODEL_PATH):
        return None
    with open(MODEL_PATH, "rb") as f:
        model = pickle.load(f)

    conn = sqlite3.connect(db_path)
    df = pd.read_sql_query("SELECT * FROM trips", conn)
    conn.close()
    if df.empty:
        return None

    last_trip = df[df["start"] == current_start]
    if last_trip.empty:
        return None
    distance = last_trip.iloc[-1]["distance"]
    suggestion = model.predict([[distance]])[0]
    return suggestion