"""Емулятор трьох IoT-датчиків. Кожен датчик працює у своєму потоці й надсилає кожне
вимірювання окремим HTTP POST. Потрібен лише Python 3, сторонні бібліотеки не використовуються.

Змінні середовища:
  TARGET_URL         адреса приймача (за замовчуванням http://localhost:8080/ingest)
  API_KEY            ключ для заголовка x-api-key (за замовчуванням dev-key)
  TEMP_INTERVAL_MS   частота датчика температури, 20-100 мс (за замовчуванням 40)
  HUM_INTERVAL_MS    частота датчика вологості, 20-100 мс (за замовчуванням 60)
  LIGHT_INTERVAL_MS  частота датчика освітленості, 20-100 мс (за замовчуванням 100)
  SPIKE_RATE         частка навмисних різких стрибків (за замовчуванням 0.01)
  DURATION_S         скільки секунд працювати; 0 = до Ctrl+C (за замовчуванням 0)
"""
import json
import math
import os
import random
import sys
import threading
import time
import http.client
import urllib.parse

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

TARGET_URL = os.environ.get("TARGET_URL", "http://localhost:8080/ingest")
API_KEY = os.environ.get("API_KEY", "dev-key")
SPIKE_RATE = float(os.environ.get("SPIKE_RATE", "0.01"))
DURATION_S = float(os.environ.get("DURATION_S", "0"))
LVIV = {"lat": 49.8397, "lon": 24.0297}

# id, тип, одиниця, змінна частоти, частота за замовчуванням, базове значення, амплітуда, шум, стрибок
SENSORS = [
    ("temp-01", "temperature", "C", "TEMP_INTERVAL_MS", 40, 21.0, 3.0, 0.15, 15.0),
    ("hum-01", "humidity", "%", "HUM_INTERVAL_MS", 60, 48.0, 8.0, 0.4, 35.0),
    ("light-01", "light", "lux", "LIGHT_INTERVAL_MS", 100, 650.0, 200.0, 10.0, 1500.0),
]

stats_lock = threading.Lock()
stats = {s[0]: {"sent": 0, "errors": 0} for s in SENSORS}
stop = threading.Event()
pool = ThreadPoolExecutor(max_workers=64)  # запити не блокують цикл датчика


def interval_ms(env, default):
    value = int(os.environ.get(env, default))
    if not 20 <= value <= 100:
        sys.exit(f"{env}={value}: частота має бути в діапазоні 20-100 мс")
    return value


TARGET = urllib.parse.urlsplit(TARGET_URL)
local = threading.local()


def _connection():
    # кожен робочий потік тримає одне постійне з'єднання (keep-alive), а не відкриває TLS на кожен запит
    if getattr(local, "conn", None) is None:
        cls = http.client.HTTPSConnection if TARGET.scheme == "https" else http.client.HTTPConnection
        local.conn = cls(TARGET.netloc, timeout=15)
    return local.conn


def send(sensor_id, body):
    ok = False
    payload = json.dumps(body).encode()
    headers = {"Content-Type": "application/json", "x-api-key": API_KEY}
    for attempt in (1, 2):  # один повтор, якщо сервер закрив keep-alive з'єднання
        conn = _connection()
        try:
            conn.request("POST", TARGET.path or "/", body=payload, headers=headers)
            resp = conn.getresponse()
            text = resp.read()
            ok = resp.status == 202
            if not ok:
                print(f"[{sensor_id}] HTTP {resp.status}: {text[:120]!r}", flush=True)
            break
        except (http.client.HTTPException, OSError) as e:
            conn.close()
            local.conn = None
            if attempt == 2:
                print(f"[{sensor_id}] {type(e).__name__}: {e}", flush=True)
    with stats_lock:
        stats[sensor_id]["sent" if ok else "errors"] += 1


def run_sensor(sensor_id, sensor_type, unit, period_ms, base, amp, noise, spike):
    t0 = time.time()
    while not stop.is_set():
        phase = (time.time() - t0) / 60.0
        value = base + amp * math.sin(phase) + random.gauss(0, noise)
        if random.random() < SPIKE_RATE:
            value += random.choice((-1, 1)) * spike
        if sensor_type != "temperature":
            value = max(value, 0.0)
        body = {
            "sensor_id": sensor_id,
            "sensor_type": sensor_type,
            "value": round(value, 2),
            "unit": unit,
            "location": LVIV,
            "measured_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        }
        pool.submit(send, sensor_id, body)
        stop.wait(period_ms / 1000)


def report(final=False):
    with stats_lock:
        parts = [f"{k}: {v['sent']} ok / {v['errors']} err" for k, v in stats.items()]
        total = sum(v["sent"] for v in stats.values())
        errors = sum(v["errors"] for v in stats.values())
    label = "ПІДСУМОК" if final else time.strftime("%H:%M:%S")
    print(f"[{label}] надіслано {total}, помилок {errors} | " + "; ".join(parts), flush=True)


def main():
    threads = []
    for sid, stype, unit, env, default, base, amp, noise, spike in SENSORS:
        period = interval_ms(env, default)
        print(f"{sid} ({stype}) кожні {period} мс", flush=True)
        t = threading.Thread(target=run_sensor, args=(sid, stype, unit, period, base, amp, noise, spike), daemon=True)
        threads.append(t)
    print(f"приймач: {TARGET_URL}", flush=True)
    for t in threads:
        t.start()
    started = time.time()
    try:
        while not stop.is_set():
            time.sleep(5)
            report()
            if DURATION_S and time.time() - started >= DURATION_S:
                stop.set()
    except KeyboardInterrupt:
        stop.set()
    pool.shutdown(wait=True, cancel_futures=True)  # не досилати хвіст черги після зупинки
    report(final=True)


if __name__ == "__main__":
    main()
