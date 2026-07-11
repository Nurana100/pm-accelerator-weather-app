from datetime import datetime, timezone
from database import db


class WeatherRecord(db.Model):
    """
    A single 'weather lookup' entry.
    Every field the user can edit (location, start_date, end_date, notes)
    is validated in app.py before it ever gets here.
    """
    __tablename__ = "weather_records"

    id = db.Column(db.Integer, primary_key=True)

    # What the user typed in (kept as-is for transparency/audit)
    location_query = db.Column(db.String(255), nullable=False)

    # Resolved / canonical location data (comes from geocoding, not user-editable directly)
    resolved_name = db.Column(db.String(255), nullable=False)
    country = db.Column(db.String(120))
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)

    # Date range the user is asking about
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)

    # Weather snapshot (fetched at create/update time)
    temperature_c = db.Column(db.Float)
    feels_like_c = db.Column(db.Float)
    humidity_pct = db.Column(db.Integer)
    wind_speed_ms = db.Column(db.Float)
    condition = db.Column(db.String(120))
    forecast_json = db.Column(db.Text)  # short multi-day forecast, stored as JSON string

    # Free-text user note - editable
    notes = db.Column(db.String(500))

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def to_dict(self):
        import json
        return {
            "id": self.id,
            "location_query": self.location_query,
            "resolved_name": self.resolved_name,
            "country": self.country,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "end_date": self.end_date.isoformat() if self.end_date else None,
            "temperature_c": self.temperature_c,
            "feels_like_c": self.feels_like_c,
            "humidity_pct": self.humidity_pct,
            "wind_speed_ms": self.wind_speed_ms,
            "condition": self.condition,
            "forecast": json.loads(self.forecast_json) if self.forecast_json else [],
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
