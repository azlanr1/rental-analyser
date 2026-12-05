import os
import joblib
import pandas as pd
from flask import Flask, request, jsonify

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
model = joblib.load(os.path.join(BASE_DIR, "model", "rent_model.joblib"))

NUMERIC = ["bedrooms", "bathrooms", "avg_distance_to_nearest_station", "nearest_station_count"]
CATEGORICAL = ["let_type", "furnish_type", "property_group", "postcode_area"]
DEFAULT_STATION_COUNT = 3   # near-constant in the data, so not asked from the user

# Read the allowed options (e.g. postcode areas) straight from the trained model
encoder = model.named_steps["prep"].named_transformers_["cat"]
OPTIONS = {col: [str(c) for c in cats] for col, cats in zip(CATEGORICAL, encoder.categories_)}

app = Flask(__name__)


@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "model": "Gradient Boosting"})


@app.route("/api/options")
def options():
    return jsonify(OPTIONS)


@app.route("/api/predict", methods=["POST"])
def predict():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Request body must be JSON"}), 400

    data.setdefault("nearest_station_count", DEFAULT_STATION_COUNT)
    missing = [f for f in NUMERIC + CATEGORICAL if f not in data]
    if missing:
        return jsonify({"error": f"Missing fields: {missing}"}), 400

    try:
        row = pd.DataFrame([{f: data[f] for f in NUMERIC + CATEGORICAL}])
        row[NUMERIC] = row[NUMERIC].astype(float)
    except (ValueError, TypeError):
        return jsonify({"error": "Numeric fields must be numbers"}), 400

    prediction = float(model.predict(row)[0])
    return jsonify({"predicted_rent": round(prediction, 2), "model": "Gradient Boosting"})


if __name__ == "__main__":
    app.run(port=5001, debug=True)