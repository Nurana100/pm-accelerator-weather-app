import os
from datetime import datetime, date

from flask import Flask, request, jsonify, send_file, send_from_directory
from flask_cors import CORS
from dotenv import load_dotenv
import io

from database import db
from models import WeatherRecord
import external_apis as ext
from export_utils import EXPORTERS

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(BASE_DIR, "..", "frontend")

app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path="")
CORS(app)  # No auth / no RLS by design - open API for this assessment

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(BASE_DIR, "weather_app.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db.init_app(app)

with app.app_context():
    db.create_all()


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

def parse_date(value, field_name):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        raise ValueError(f"'{field_name}' must be a date in YYYY-MM-DD format.")


def validate_date_range(start: date, end: date):
    if start > end:
        raise ValueError("start_date cannot be after end_date.")
    span_days = (end - start).days
    if span_days > 16:
        raise ValueError("Date range is too long (max 16 days) for this weather API.")
    today = date.today()
    if (start - today).days > 16 or (today - end).days > 3650:
        raise ValueError("Date range is outside a reasonable forecast/history window.")


def validate_notes(notes):
    if notes is not None and len(notes) > 500:
        raise ValueError("Notes must be 500 characters or fewer.")
    return notes


# ---------------------------------------------------------------------------
# CREATE
# ---------------------------------------------------------------------------

@app.route("/api/weather", methods=["POST"])
def create_weather_record():
    payload = request.get_json(silent=True) or {}
    location_query = (payload.get("location") or "").strip()
    start_date_raw = payload.get("start_date")
    end_date_raw = payload.get("end_date")
    notes = payload.get("notes")

    try:
        if not location_query:
            raise ValueError("'location' is required.")
        start_d = parse_date(start_date_raw, "start_date")
        end_d = parse_date(end_date_raw, "end_date")
        validate_date_range(start_d, end_d)
        validate_notes(notes)

        geo = ext.geocode_location(location_query)
        weather = ext.get_weather(geo["latitude"], geo["longitude"])
    except ext.LocationNotFoundError as e:
        return jsonify({"error": str(e)}), 400
    except ext.WeatherAPIError as e:
        return jsonify({"error": str(e)}), 502
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    record = WeatherRecord(
        location_query=location_query,
        resolved_name=geo["resolved_name"],
        country=geo["country"],
        latitude=geo["latitude"],
        longitude=geo["longitude"],
        start_date=start_d,
        end_date=end_d,
        temperature_c=weather["temperature_c"],
        feels_like_c=weather["feels_like_c"],
        humidity_pct=weather["humidity_pct"],
        wind_speed_ms=weather["wind_speed_ms"],
        condition=weather["condition"],
        forecast_json=weather["forecast_json"],
        notes=notes,
    )
    db.session.add(record)
    db.session.commit()
    return jsonify(record.to_dict()), 201


# ---------------------------------------------------------------------------
# READ - any user can read any record. No RLS / ownership filtering.
# ---------------------------------------------------------------------------

@app.route("/api/weather", methods=["GET"])
def list_weather_records():
    records = WeatherRecord.query.order_by(WeatherRecord.created_at.desc()).all()
    return jsonify([r.to_dict() for r in records])


@app.route("/api/weather/<int:record_id>", methods=["GET"])
def get_weather_record(record_id):
    record = WeatherRecord.query.get_or_404(record_id)
    return jsonify(record.to_dict())


# ---------------------------------------------------------------------------
# UPDATE - any user can update any record.
# Editable fields: location, start_date, end_date, notes.
# Non-editable (system-derived, so they can't be forged): resolved_name,
# country, latitude, longitude, temperature, condition, etc - these are
# always re-derived from the (possibly new) location, never taken from
# the client directly.
# ---------------------------------------------------------------------------

@app.route("/api/weather/<int:record_id>", methods=["PUT", "PATCH"])
def update_weather_record(record_id):
    record = WeatherRecord.query.get_or_404(record_id)
    payload = request.get_json(silent=True) or {}

    new_location = payload.get("location", record.location_query)
    new_start_raw = payload.get("start_date", record.start_date.isoformat())
    new_end_raw = payload.get("end_date", record.end_date.isoformat())
    new_notes = payload.get("notes", record.notes)

    try:
        if not new_location or not new_location.strip():
            raise ValueError("'location' cannot be empty.")
        start_d = parse_date(new_start_raw, "start_date")
        end_d = parse_date(new_end_raw, "end_date")
        validate_date_range(start_d, end_d)
        validate_notes(new_notes)

        location_changed = new_location.strip() != record.location_query
        geo = ext.geocode_location(new_location) if location_changed else None
        lat = geo["latitude"] if geo else record.latitude
        lon = geo["longitude"] if geo else record.longitude
        weather = ext.get_weather(lat, lon)
    except ext.LocationNotFoundError as e:
        return jsonify({"error": str(e)}), 400
    except ext.WeatherAPIError as e:
        return jsonify({"error": str(e)}), 502
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    record.location_query = new_location.strip()
    if geo:
        record.resolved_name = geo["resolved_name"]
        record.country = geo["country"]
        record.latitude = geo["latitude"]
        record.longitude = geo["longitude"]
    record.start_date = start_d
    record.end_date = end_d
    record.notes = new_notes
    record.temperature_c = weather["temperature_c"]
    record.feels_like_c = weather["feels_like_c"]
    record.humidity_pct = weather["humidity_pct"]
    record.wind_speed_ms = weather["wind_speed_ms"]
    record.condition = weather["condition"]
    record.forecast_json = weather["forecast_json"]

    db.session.commit()
    return jsonify(record.to_dict())


# ---------------------------------------------------------------------------
# DELETE - any user can delete any record.
# ---------------------------------------------------------------------------

@app.route("/api/weather/<int:record_id>", methods=["DELETE"])
def delete_weather_record(record_id):
    record = WeatherRecord.query.get_or_404(record_id)
    db.session.delete(record)
    db.session.commit()
    return jsonify({"deleted": record_id})


# ---------------------------------------------------------------------------
# 2.2 API Integration - per-record enrichment endpoints
# ---------------------------------------------------------------------------

@app.route("/api/weather/<int:record_id>/youtube", methods=["GET"])
def youtube_for_record(record_id):
    record = WeatherRecord.query.get_or_404(record_id)
    return jsonify(ext.get_youtube_videos(record.resolved_name))


@app.route("/api/weather/<int:record_id>/map", methods=["GET"])
def map_for_record(record_id):
    record = WeatherRecord.query.get_or_404(record_id)
    return jsonify(
        {
            "latitude": record.latitude,
            "longitude": record.longitude,
            "resolved_name": record.resolved_name,
            "osm_embed_url": (
                f"https://www.openstreetmap.org/export/embed.html?"
                f"bbox={record.longitude-0.05}%2C{record.latitude-0.05}%2C"
                f"{record.longitude+0.05}%2C{record.latitude+0.05}&layer=mapnik"
                f"&marker={record.latitude}%2C{record.longitude}"
            ),
            "google_maps_link": f"https://www.google.com/maps/search/?api=1&query={record.latitude},{record.longitude}",
        }
    )


@app.route("/api/weather/<int:record_id>/extra", methods=["GET"])
def extra_for_record(record_id):
    record = WeatherRecord.query.get_or_404(record_id)
    geo = ext.geocode_location(record.location_query)
    facts = ext.get_country_fun_facts(geo.get("country_code"))
    return jsonify(facts or {"message": "No extra info available for this location."})


# ---------------------------------------------------------------------------
# 2.3 Data export
# ---------------------------------------------------------------------------

@app.route("/api/export/<fmt>", methods=["GET"])
def export_records(fmt):
    fmt = fmt.lower()
    if fmt not in EXPORTERS:
        return jsonify({"error": f"Unsupported format '{fmt}'. Choose one of: {list(EXPORTERS.keys())}"}), 400

    records = [r.to_dict() for r in WeatherRecord.query.order_by(WeatherRecord.id).all()]
    exporter_fn, mimetype, ext_suffix = EXPORTERS[fmt]
    data = exporter_fn(records)

    return send_file(
        io.BytesIO(data),
        mimetype=mimetype,
        as_attachment=True,
        download_name=f"weather_export.{ext_suffix}",
    )


# ---------------------------------------------------------------------------
# Serve frontend
# ---------------------------------------------------------------------------

@app.route("/")
def serve_index():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/<path:path>")
def serve_static(path):
    return send_from_directory(FRONTEND_DIR, path)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=True, port=port)
