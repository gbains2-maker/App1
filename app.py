from flask import Flask, render_template, request, redirect, url_for, flash
import json
import os
from datetime import datetime
from uuid import uuid4

app = Flask(__name__)
app.secret_key = "dev-secret-key"

# Paths
BASE_DIR = os.path.dirname(__file__)
DATA_DIR = os.path.join(BASE_DIR, "data")
CONVERSIONS_PATH = os.path.join(DATA_DIR, "conversions.json")
SETTINGS_PATH = os.path.join(DATA_DIR, "settings.json")

PER_PAGE = 3


# ---------- Helpers ----------

def ensure_data_files():
    os.makedirs(DATA_DIR, exist_ok=True)

    if not os.path.exists(CONVERSIONS_PATH):
        with open(CONVERSIONS_PATH, "w", encoding="utf-8") as f:
            json.dump([], f, indent=2)

    if not os.path.exists(SETTINGS_PATH):
        with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump({"default_usd_to_inr_rate": 83.0}, f, indent=2)


def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def get_default_rate():
    settings = load_json(SETTINGS_PATH, {"default_usd_to_inr_rate": 83.0})
    try:
        return float(settings.get("default_usd_to_inr_rate", 83.0))
    except (TypeError, ValueError):
        return 83.0


# ---------- Routes ----------

@app.route("/")
def index():
    ensure_data_files()

    conversions = load_json(CONVERSIONS_PATH, [])
    conversions = sorted(conversions, key=lambda x: x.get("timestamp", ""), reverse=True)

    page = request.args.get("page", 1, type=int)
    total = len(conversions)

    start = (page - 1) * PER_PAGE
    end = start + PER_PAGE

    return render_template(
        "index.html",
        conversions=conversions[start:end],
        page=page,
        has_prev=page > 1,
        has_next=end < total,
        total=total,
        per_page=PER_PAGE,
    )


# ---------- USD -> INR ----------

@app.route("/convert", methods=["GET", "POST"])
def convert():
    ensure_data_files()
    default_rate = get_default_rate()

    if request.method == "POST":
        usd_raw = request.form.get("usd_amount", "").strip()
        rate_mode = request.form.get("rate_mode", "default")
        custom_rate_raw = request.form.get("custom_rate", "").strip()

        try:
            usd_amount = float(usd_raw)
            if usd_amount < 0:
                raise ValueError()
        except ValueError:
            flash("Please enter a valid non-negative USD amount.", "danger")
            return render_template("convert.html", default_rate=default_rate)

        rate_used = default_rate
        if rate_mode == "custom":
            try:
                rate_used = float(custom_rate_raw)
                if rate_used <= 0:
                    raise ValueError()
            except ValueError:
                flash("Please enter a valid custom exchange rate.", "danger")
                return render_template("convert.html", default_rate=default_rate)

        inr_amount = round(usd_amount * rate_used, 2)
        now = datetime.now()

        record = {
            "id": str(uuid4()),
            "direction": "USD_TO_INR",
            "usd_amount": usd_amount,
            "inr_amount": inr_amount,
            "rate_used": rate_used,
            "timestamp": now.isoformat(timespec="seconds"),
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M:%S"),
        }

        conversions = load_json(CONVERSIONS_PATH, [])
        conversions.append(record)
        save_json(CONVERSIONS_PATH, conversions)

        flash(f"Converted ${usd_amount:.2f} → ₹{inr_amount:.2f}", "success")
        return redirect(url_for("conversion_detail", conversion_id=record["id"]))

    return render_template("convert.html", default_rate=default_rate)


# ---------- INR -> USD ----------

@app.route("/convert-inr", methods=["GET", "POST"])
def convert_inr():
    ensure_data_files()
    default_rate = get_default_rate()

    if request.method == "POST":
        inr_raw = request.form.get("inr_amount", "").strip()
        rate_mode = request.form.get("rate_mode", "default")
        custom_rate_raw = request.form.get("custom_rate", "").strip()

        try:
            inr_amount = float(inr_raw)
            if inr_amount < 0:
                raise ValueError()
        except ValueError:
            flash("Please enter a valid non-negative INR amount.", "danger")
            return render_template("convert_inr.html", default_rate=default_rate)

        rate_used = default_rate
        if rate_mode == "custom":
            try:
                rate_used = float(custom_rate_raw)
                if rate_used <= 0:
                    raise ValueError()
            except ValueError:
                flash("Please enter a valid custom exchange rate.", "danger")
                return render_template("convert_inr.html", default_rate=default_rate)

        usd_amount = round(inr_amount / rate_used, 2)
        now = datetime.now()

        record = {
            "id": str(uuid4()),
            "direction": "INR_TO_USD",
            "inr_amount": inr_amount,
            "usd_amount": usd_amount,
            "rate_used": rate_used,
            "timestamp": now.isoformat(timespec="seconds"),
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M:%S"),
        }

        conversions = load_json(CONVERSIONS_PATH, [])
        conversions.append(record)
        save_json(CONVERSIONS_PATH, conversions)

        flash(f"Converted ₹{inr_amount:.2f} → ${usd_amount:.2f}", "success")
        return redirect(url_for("conversion_detail", conversion_id=record["id"]))

    return render_template("convert_inr.html", default_rate=default_rate)


# ---------- Detail ----------

@app.route("/conversion/<conversion_id>")
def conversion_detail(conversion_id):
    ensure_data_files()
    conversions = load_json(CONVERSIONS_PATH, [])

    record = next((c for c in conversions if c["id"] == conversion_id), None)
    if not record:
        flash("Conversion not found.", "warning")
        return redirect(url_for("index"))

    return render_template("detail.html", conversion=record)


# ---------- Run ----------

if __name__ == "__main__":
    ensure_data_files()
    app.run(debug=True)
