# Skyline Log — Weather Records App

A full-stack weather record keeper built for the PM Accelerator technical assessment.
Users can log a location + date range, the app validates and geocodes the location,
pulls current weather + a 5-day forecast, and stores it. From there any user can
read, edit, or delete **any** record (no row-level security / no accounts, by design —
see note below), enrich a record with YouTube videos / a map / country facts, and
export the whole table to JSON, XML, CSV, PDF, or Markdown.

**Author:** _(add your name here before submitting — also shown in the app header)_

---

## Stack

- **Backend:** Python 3 / Flask / SQLAlchemy / SQLite
- **Frontend:** Vanilla HTML/CSS/JS (no build step, no framework — served directly by Flask)
- **APIs used:**
  - [Nominatim (OpenStreetMap)](https://nominatim.org/) — geocoding + location validation (free, no key)
  - [OpenWeatherMap](https://openweathermap.org/) — current conditions + 5-day forecast (free key required)
  - [YouTube Data API v3](https://developers.google.com/youtube/v3) — location videos (free key, optional — app degrades gracefully without it)
  - [OpenStreetMap embed + Google Maps link](https://www.openstreetmap.org/) — map view (no key needed)
  - [REST Countries](https://restcountries.com/) — bonus "creative" API for country facts (free, no key)

## Project layout

```
weather-app/
├── backend/
│   ├── app.py              # Flask routes (CRUD + integrations + export)
│   ├── models.py           # SQLAlchemy WeatherRecord model
│   ├── database.py         # db instance / RLS note
│   ├── external_apis.py    # geocoding, weather, YouTube, country-facts calls
│   ├── export_utils.py     # JSON/XML/CSV/PDF/Markdown generators
│   ├── requirements.txt
│   └── .env.example        # copy to .env and fill in your API keys
└── frontend/
    ├── index.html
    ├── style.css
    └── app.js
```

## How to run it

1. **Clone the repo and install dependencies:**
   ```bash
   cd weather-app/backend
   python3 -m venv venv
   source venv/bin/activate        # Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Add your API keys:**
   ```bash
   cp .env.example .env
   ```
   Open `.env` and set at minimum `OPENWEATHER_API_KEY` (free, instant signup at
   https://home.openweathermap.org/users/sign_up). `YOUTUBE_API_KEY` is optional —
   if you skip it, the YouTube panel just shows a friendly "disabled" message
   instead of crashing anything else.

3. **Run the server:**
   ```bash
   python3 app.py
   ```
   Then open **http://127.0.0.1:5000** in your browser. Flask serves both the API
   and the frontend, so there's nothing else to start.

## What each requirement maps to

| Requirement | Where |
|---|---|
| **Create** | `POST /api/weather` — validates location via Nominatim, validates the date range, fetches weather, stores the record |
| **Read** (no RLS, any user can read any record) | `GET /api/weather`, `GET /api/weather/<id>` — no ownership column exists on the table at all, so there's nothing to filter by |
| **Update** (any user can update any record) | `PUT /api/weather/<id>` — user can edit `location`, `start_date`, `end_date`, `notes`. Weather/geo fields are always re-derived server-side from the (possibly new) location, never trusted from the client, so they can't be corrupted by bad input |
| **Delete** (any user can delete any record) | `DELETE /api/weather/<id>` |
| **Validation** | `app.py` → `parse_date`, `validate_date_range`, `validate_notes`; location correctness is enforced by `external_apis.geocode_location`, which rejects anything Nominatim can't resolve to a real place |
| **YouTube videos** | `GET /api/weather/<id>/youtube` |
| **Google Map data** | `GET /api/weather/<id>/map` (OpenStreetMap embed + a Google Maps deep link — swap in the Google Maps Embed API directly if you'd rather use your own `GOOGLE_MAPS_API_KEY`) |
| **Creative extra API** | `GET /api/weather/<id>/extra` — REST Countries (capital, population, region, flag) |
| **Export (JSON/XML/CSV/PDF/Markdown)** | `GET /api/export/<format>` — all five formats implemented in `export_utils.py` |

## Design notes

- **No Row-Level Security / no accounts.** Per the assessment spec, this app does not
  segment data by user — there is no `user_id` column and no auth layer. Every record
  is globally readable, editable, and deletable by anyone who has the app open. This
  is a deliberate simplification for the assessment, not an oversight — see the
  comment at the top of `backend/database.py`.
- **Validation lives in two layers:** structural validation (dates parse, range is
  sane, notes aren't absurdly long) happens in `app.py`; semantic validation (is this
  actually a real place?) happens by requiring a successful geocode from Nominatim
  before anything touches the database.
- **Weather API window:** OpenWeatherMap's free tier only supports current conditions
  + a 5-day/3-hour forecast, so date ranges are capped at 16 days out and a
  reasonable historical window for the request to still make sense.

## About PM Accelerator

The Product Manager Accelerator Program is designed to support PM professionals
through every stage of their careers. From students looking for entry-level jobs to
Directors looking to take on a leadership role, the program has helped hundreds of
students fulfill their career aspirations. Learn more on LinkedIn:
[Product Manager Accelerator](https://www.linkedin.com/school/pmaccelerator/).
(This is also shown in-app via the "About PM Accelerator" button in the header.)
