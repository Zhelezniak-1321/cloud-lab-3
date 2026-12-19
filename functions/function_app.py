"""Azure Functions (Python, модель програмування v2) для конвеєра даних датчиків.

  ingest               POST /ingest                     перевірка ключа і схеми -> черга Service Bus
  process_measurement  тригер черги measurements        правила за типом датчика -> PostgreSQL
  history              GET /sensors/{sensor_id}/history історія вимірювань датчика
"""
import hmac
import json
import logging
import os
import uuid
from datetime import datetime, timezone

import azure.functions as func

import db
from processing import SchemaError, parse_time, process, validate

app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)
log = logging.getLogger("sensors")

QUEUE = "%QUEUE_NAME%"


def _json(body, status=200):
    return func.HttpResponse(
        json.dumps(body, ensure_ascii=False, default=str),
        status_code=status,
        mimetype="application/json",
    )


def _key_ok(req: func.HttpRequest) -> bool:
    expected = os.environ.get("API_KEY", "")
    given = req.headers.get("x-api-key", "")
    return bool(expected) and hmac.compare_digest(given, expected)


@app.route(route="ingest", methods=["POST"])
@app.service_bus_queue_output(arg_name="msg", queue_name=QUEUE, connection="ServiceBusConnection")
def ingest(req: func.HttpRequest, msg: func.Out[str]) -> func.HttpResponse:
    if not _key_ok(req):
        return _json({"error": "invalid api key"}, 401)
    try:
        data = validate(req.get_json())
    except ValueError:
        return _json({"error": "body must be valid JSON"}, 400)
    except SchemaError as e:
        return _json({"error": str(e)}, 400)

    data["message_id"] = str(uuid.uuid4())
    data["received_at"] = datetime.now(timezone.utc).isoformat()
    msg.set(json.dumps(data))
    return _json({"message_id": data["message_id"]}, 202)


@app.service_bus_queue_trigger(arg_name="sbmsg", queue_name=QUEUE, connection="ServiceBusConnection")
def process_measurement(sbmsg: func.ServiceBusMessage) -> None:
    data = json.loads(sbmsg.get_body().decode("utf-8"))
    prev = db.last_normal_value(data["sensor_id"], data["measured_at"])
    result = process(data, prev)
    inserted = db.save(data, result)
    log.info(
        "%s %s %s=%s status=%s %s",
        "SAVED" if inserted else "DUPLICATE(skipped)",
        data["message_id"], data["sensor_id"], data["value"],
        result["status"], result["anomaly_reason"] or "",
    )


@app.route(route="sensors/{sensor_id}/history", methods=["GET"])
def history(req: func.HttpRequest) -> func.HttpResponse:
    if not _key_ok(req):
        return _json({"error": "invalid api key"}, 401)
    try:
        start = parse_time(req.params["from"]) if req.params.get("from") else None
        end = parse_time(req.params["to"]) if req.params.get("to") else None
        limit = int(req.params.get("limit", "100"))
        if not 1 <= limit <= 1000:
            raise SchemaError("limit must be between 1 and 1000")
    except (SchemaError, ValueError) as e:
        return _json({"error": str(e)}, 400)
    rows = db.history(req.route_params["sensor_id"], start, end, limit)
    return _json(rows)
