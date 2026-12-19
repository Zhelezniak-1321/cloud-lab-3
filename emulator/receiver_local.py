"""Локальний приймач для перевірки емулятора без хмари.

Перевіряє заголовок x-api-key і обов'язкові поля так само, як функція ingest, і відповідає
202 / 400 / 401. Нічого нікуди не пересилає, лише рахує повідомлення.
Запуск:  python receiver_local.py   (порт 8080, ключ dev-key)
"""
import json
import os
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

API_KEY = os.environ.get("API_KEY", "dev-key")
PORT = int(os.environ.get("PORT", "8080"))
TYPES = {"temperature", "humidity", "light"}
FIELDS = ("sensor_id", "sensor_type", "value", "unit", "location", "measured_at")
counter = {"accepted": 0, "rejected": 0}


def check(body):
    if not isinstance(body, dict):
        return "body must be a JSON object"
    missing = [f for f in FIELDS if f not in body]
    if missing:
        return "missing fields: " + ", ".join(missing)
    if body["sensor_type"] not in TYPES:
        return "unknown sensor_type"
    if not isinstance(body["value"], (int, float)) or isinstance(body["value"], bool):
        return "value must be a number"
    loc = body["location"]
    if not isinstance(loc, dict) or not all(isinstance(loc.get(k), (int, float)) for k in ("lat", "lon")):
        return "location must be {lat, lon}"
    return None


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, payload):
        data = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != "/ingest":
            return self.reply(404, {"error": "not found"})
        if self.headers.get("x-api-key") != API_KEY:
            counter["rejected"] += 1
            return self.reply(401, {"error": "invalid api key"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        except ValueError:
            body = None
        problem = check(body)
        if problem:
            counter["rejected"] += 1
            return self.reply(400, {"error": problem})
        counter["accepted"] += 1
        if counter["accepted"] % 200 == 0:
            print(f"прийнято {counter['accepted']}, відхилено {counter['rejected']}", flush=True)
        self.reply(202, {"message_id": str(uuid.uuid4())})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print(f"локальний приймач: http://localhost:{PORT}/ingest (ключ {API_KEY})", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
