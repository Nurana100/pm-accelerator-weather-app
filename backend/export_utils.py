"""
Turns a list of WeatherRecord dicts into downloadable bytes in 5 formats.
"""
import csv
import io
import json
from datetime import datetime

from dicttoxml import dicttoxml
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet


def to_json_bytes(records: list) -> bytes:
    return json.dumps(records, indent=2).encode("utf-8")


def to_xml_bytes(records: list) -> bytes:
    return dicttoxml(records, custom_root="weather_records", attr_type=False)


def to_csv_bytes(records: list) -> bytes:
    if not records:
        return b""
    buf = io.StringIO()
    fieldnames = list(records[0].keys())
    writer = csv.DictWriter(buf, fieldnames=fieldnames, delimiter=",")
    writer.writeheader()
    for r in records:
        row = dict(r)
        # flatten the nested forecast list so it fits in a CSV cell
        row["forecast"] = json.dumps(row.get("forecast", []))
        writer.writerow(row)
    return buf.getvalue().encode("utf-8")


def to_markdown_bytes(records: list) -> bytes:
    lines = [f"# Weather Records Export", "", f"_Generated {datetime.utcnow().isoformat()}Z_", ""]
    for r in records:
        lines.append(f"## {r.get('resolved_name', r.get('location_query'))}  (ID: {r.get('id')})")
        lines.append("")
        lines.append(f"- **Query:** {r.get('location_query')}")
        lines.append(f"- **Country:** {r.get('country')}")
        lines.append(f"- **Coordinates:** {r.get('latitude')}, {r.get('longitude')}")
        lines.append(f"- **Date range:** {r.get('start_date')} to {r.get('end_date')}")
        lines.append(f"- **Temperature:** {r.get('temperature_c')} °C (feels like {r.get('feels_like_c')} °C)")
        lines.append(f"- **Condition:** {r.get('condition')}")
        lines.append(f"- **Humidity:** {r.get('humidity_pct')}%")
        lines.append(f"- **Wind:** {r.get('wind_speed_ms')} m/s")
        if r.get("notes"):
            lines.append(f"- **Notes:** {r.get('notes')}")
        lines.append(f"- **Created:** {r.get('created_at')}")
        lines.append("")
    return "\n".join(lines).encode("utf-8")


def to_pdf_bytes(records: list) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, title="Weather Records Export")
    styles = getSampleStyleSheet()
    story = [Paragraph("Weather Records Export", styles["Title"]), Spacer(1, 12)]

    for r in records:
        title = f"{r.get('resolved_name', r.get('location_query'))} (ID: {r.get('id')})"
        story.append(Paragraph(title, styles["Heading3"]))

        data = [
            ["Field", "Value"],
            ["Query", str(r.get("location_query"))],
            ["Country", str(r.get("country"))],
            ["Coordinates", f"{r.get('latitude')}, {r.get('longitude')}"],
            ["Date range", f"{r.get('start_date')} to {r.get('end_date')}"],
            ["Temperature (C)", str(r.get("temperature_c"))],
            ["Condition", str(r.get("condition"))],
            ["Humidity (%)", str(r.get("humidity_pct"))],
            ["Wind (m/s)", str(r.get("wind_speed_ms"))],
            ["Notes", str(r.get("notes") or "")],
        ]
        table = Table(data, colWidths=[1.6 * inch, 4.2 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563eb")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(table)
        story.append(Spacer(1, 16))

    doc.build(story)
    return buf.getvalue()


EXPORTERS = {
    "json": (to_json_bytes, "application/json", "json"),
    "xml": (to_xml_bytes, "application/xml", "xml"),
    "csv": (to_csv_bytes, "text/csv", "csv"),
    "markdown": (to_markdown_bytes, "text/markdown", "md"),
    "pdf": (to_pdf_bytes, "application/pdf", "pdf"),
}
