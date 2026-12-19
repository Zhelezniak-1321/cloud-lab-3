"""Схема повідомлення та правила обробки для кожного типу датчика."""
from datetime import datetime

REQUIRED = ("sensor_id", "sensor_type", "value", "unit", "location", "measured_at")

# тип -> (мінімум, максимум, максимальний стрибок від попереднього нормального значення)
LIMITS = {
    "temperature": (-40.0, 60.0, 8.0),
    "humidity": (0.0, 100.0, 20.0),
    "light": (0.0, 100000.0, 600.0),
}


class SchemaError(Exception):
    pass


def parse_time(text):
    try:
        t = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        raise SchemaError(f"bad ISO 8601 time: {text}")
    if t.tzinfo is None:
        raise SchemaError("time must contain a timezone (UTC)")
    return t


def validate(body):
    """Перевіряє тіло запиту приймача; повертає нормалізований словник або кидає SchemaError."""
    if not isinstance(body, dict):
        raise SchemaError("body must be a JSON object")
    missing = [f for f in REQUIRED if f not in body]
    if missing:
        raise SchemaError("missing fields: " + ", ".join(missing))
    if not isinstance(body["sensor_id"], str) or not body["sensor_id"].strip():
        raise SchemaError("sensor_id must be a non-empty string")
    if body["sensor_type"] not in LIMITS:
        raise SchemaError("sensor_type must be one of: " + ", ".join(LIMITS))
    value = body["value"]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SchemaError("value must be a number")
    if not isinstance(body["unit"], str):
        raise SchemaError("unit must be a string")
    loc = body["location"]
    if not isinstance(loc, dict):
        raise SchemaError("location must be an object {lat, lon}")
    lat, lon = loc.get("lat"), loc.get("lon")
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (lat, lon)):
        raise SchemaError("location.lat and location.lon must be numbers")
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise SchemaError("location is out of range")
    parse_time(body["measured_at"])
    return {
        "sensor_id": body["sensor_id"].strip(),
        "sensor_type": body["sensor_type"],
        "value": float(value),
        "unit": body["unit"],
        "location": {"lat": float(lat), "lon": float(lon)},
        "measured_at": body["measured_at"],
    }


# ---------- додаткова дія для кожного типу ----------
def _temperature(v):
    return {"converted_value": round(v * 9 / 5 + 32, 2), "converted_unit": "°F", "label": None}


def _humidity(v):
    label = "dry" if v < 30 else ("comfortable" if v <= 60 else "humid")
    return {"converted_value": None, "converted_unit": None, "label": label}


def _light(v):
    label = "dark" if v < 50 else ("dim" if v < 1000 else "bright")
    return {"converted_value": None, "converted_unit": None, "label": label}


HANDLERS = {"temperature": _temperature, "humidity": _humidity, "light": _light}


def process(data, prev_value):
    """Повертає результат обробки: статус, причину аномалії, відхилення і додаткові поля типу."""
    low, high, jump = LIMITS[data["sensor_type"]]
    v = data["value"]
    reasons = []
    if not low <= v <= high:
        reasons.append(f"out of range [{low:g}; {high:g}]")
    delta = None if prev_value is None else round(v - prev_value, 3)
    if delta is not None and abs(delta) > jump:
        reasons.append(f"jump {delta:+g} > {jump:g}")
    result = HANDLERS[data["sensor_type"]](v)
    result.update(
        status="anomaly" if reasons else "ok",
        anomaly_reason="; ".join(reasons) or None,
        delta_prev=delta,
    )
    return result
