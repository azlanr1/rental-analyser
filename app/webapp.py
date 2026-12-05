import os
from functools import wraps

import pandas as pd
import requests
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

API_URL = "http://127.0.0.1:5001"

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-secret-change-me")

# ---------- Authentication ----------
# Demo account. Passwords are stored as hashes, never as plain text.
USERS = {"manager": generate_password_hash("rent2026")}

# ---------- Business rule settings (from the model's test-set % error) ----------
FAIR_BAND = 15         # about the median % error (16.5%)
CLEAR_BAND = 30        # about the 75th percentile % error (28.9%)
HIGH_END_LIMIT = 4500  # model under-predicts expensive properties above this
LOW_END_LIMIT = 659    # lowest rent in the training data
SCRAPED_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "..", "data", "scraped", "all_listings.csv")
MIN_LISTINGS = 5       # areas with fewer listings than this are marked unreliable


def login_required(view):
    """Send users to the login page if they are not logged in."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user" not in session:
            flash("Please log in first.")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def get_options():
    """Ask the API for the valid dropdown choices."""
    try:
        r = requests.get(f"{API_URL}/api/options", timeout=5)
        r.raise_for_status()
        return r.json()
    except requests.RequestException:
        return None


def validate(form, options):
    """Business rules for the input. Returns (data for the API, current rent, errors)."""
    errors = []
    data = {}

    for field in ["property_group", "postcode_area", "furnish_type", "let_type"]:
        value = form.get(field)
        if value not in options.get(field, []):
            errors.append(f"Please choose a valid {field.replace('_', ' ')}.")
        data[field] = value

    def number(field, label, low, high, whole=False):
        try:
            value = float(form.get(field, ""))
        except ValueError:
            errors.append(f"{label} must be a number.")
            return None
        if whole and not value.is_integer():
            errors.append(f"{label} must be a whole number.")
            return None
        if not (low <= value <= high):
            errors.append(f"{label} must be between {low} and {high}.")
            return None
        return value

    data["bedrooms"] = number("bedrooms", "Bedrooms", 0, 7, whole=True)
    data["bathrooms"] = number("bathrooms", "Bathrooms", 1, 5, whole=True)
    data["avg_distance_to_nearest_station"] = number(
        "avg_distance_to_nearest_station", "Distance to station", 0, 10)
    current_rent = number("current_rent", "Current rent", 100, 20000)

    # Rules that check fields against each other
    if data["property_group"] == "Studio" and data["bedrooms"] not in (None, 0):
        errors.append("A studio must have 0 bedrooms.")
    if data["property_group"] != "Studio" and data["bedrooms"] == 0:
        errors.append("0 bedrooms is only valid for a studio.")

    return data, current_rent, errors


def price_verdict(current, predicted):
    """Business rule: compare the current rent with the predicted market rent."""
    diff_pct = (current - predicted) / predicted * 100
    if abs(diff_pct) <= FAIR_BAND:
        return "Fairly priced", "fair", diff_pct
    if diff_pct < 0:
        label = "Under-priced" if diff_pct < -CLEAR_BAND else "Possibly under-priced"
        return label, "under", diff_pct
    label = "Over-priced" if diff_pct > CLEAR_BAND else "Possibly over-priced"
    return label, "over", diff_pct


@app.route("/")
def home():
    return redirect(url_for("predict"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if username in USERS and check_password_hash(USERS[username], password):
            session["user"] = username
            return redirect(url_for("predict"))
        flash("Incorrect username or password.")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/predict", methods=["GET", "POST"])
@login_required
def predict():
    options = get_options()
    if options is None:
        flash("The prediction service is not available. Please make sure the API is running.")
        return render_template("predict.html", options={}, form={}, errors=[])

    if request.method == "GET":
        return render_template("predict.html", options=options, form={}, errors=[])

    # 1. Check the input against the business rules
    data, current_rent, errors = validate(request.form, options)
    if errors:
        return render_template("predict.html", options=options, form=request.form, errors=errors)

    # 2. Ask the API (and so the AI model) for the market rent
    try:
        r = requests.post(f"{API_URL}/api/predict", json=data, timeout=10)
        r.raise_for_status()
        predicted = r.json()["predicted_rent"]
    except (requests.RequestException, KeyError):
        flash("Could not get a prediction from the API. Please try again.")
        return render_template("predict.html", options=options, form=request.form, errors=[])

    # 3. Apply the pricing rule and any warnings
    verdict, css, diff_pct = price_verdict(current_rent, predicted)
    warnings = []
    if predicted > HIGH_END_LIMIT or current_rent > HIGH_END_LIMIT:
        warnings.append("High-end property: the model tends to under-estimate rents above "
                        "£4,500, so this result is less reliable.")
    if predicted < LOW_END_LIMIT:
        warnings.append("This estimate is below the lowest rent in the training data (£659), "
                        "so it is unreliable. There are few similar properties in the data.")
    if data["property_group"] == "Shared":
        warnings.append("Shared properties are priced per room in the training data, "
                        "so enter the rent for one room.")
    if data["postcode_area"] in ("Unknown", "Other"):
        warnings.append("The postcode area is not specific, so the estimate is less precise.")

    diff_money = current_rent - predicted
    details = {
        "Property type": data["property_group"],
        "Postcode area": data["postcode_area"],
        "Bedrooms": int(data["bedrooms"]),
        "Bathrooms": int(data["bathrooms"]),
        "Distance to station": f"{data['avg_distance_to_nearest_station']} miles",
        "Furnishing": data["furnish_type"],
        "Let type": data["let_type"],
    }
    return render_template(
        "result.html",
        verdict=verdict, css=css, warnings=warnings, details=details,
        predicted=f"£{predicted:,.0f}",
        current=f"£{current_rent:,.0f}",
        difference=f"{diff_pct:+.1f}% ({'+' if diff_money >= 0 else '-'}£{abs(diff_money):,.0f})",
        fair_band=FAIR_BAND,
    )



@app.route("/trends")
@login_required
def trends():
    if not os.path.exists(SCRAPED_PATH):
        return render_template("trends.html", rows=[], chart=None)

    df = pd.read_csv(SCRAPED_PATH)
    df = df[df["postcode_area"] != "Unknown"]
    dates = sorted(df["scraped_date"].unique())
    first, latest = dates[0], dates[-1]

    # Median rent for each postcode area on each scrape date
    medians = df.groupby(["postcode_area", "scraped_date"])["rent"].median().unstack()
    latest_counts = df[df["scraped_date"] == latest].groupby("postcode_area").size()

    rows = []
    for area, count in latest_counts.items():
        latest_val = medians.loc[area, latest]
        first_val = medians.loc[area].get(first)
        if first == latest or pd.isna(first_val):
            change = "–"
        else:
            change = f"{(latest_val - first_val) / first_val * 100:+.1f}%"
        rows.append({"area": area, "listings": int(count),
                     "median": f"£{latest_val:,.0f}", "change": change,
                     "low_sample": count < MIN_LISTINGS})
    rows.sort(key=lambda r: r["listings"], reverse=True)

    # Line chart for the 6 areas with the most listings
    top_areas = [r["area"] for r in rows if not r["low_sample"]][:6]
    chart = {"labels": [str(d) for d in dates],
             "series": [{"area": a,
                         "values": [None if pd.isna(medians.loc[a].get(d))
                                    else round(float(medians.loc[a].get(d))) for d in dates]}
                        for a in top_areas]}

    return render_template("trends.html", rows=rows, chart=chart, first=first, latest=latest,
                           n_days=len(dates), n_listings=int((df["scraped_date"] == latest).sum()),
                           min_listings=MIN_LISTINGS)

if __name__ == "__main__":
    app.run(port=5000, debug=True)