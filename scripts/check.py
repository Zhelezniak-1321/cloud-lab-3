"""Перевірка даних через API історії: кількість записів, аномалії, унікальність message_id
і зворотний хронологічний порядок для кожного датчика.

Запуск (PowerShell):
  $env:BASE_URL = terraform -chdir=terraform output -raw base_url
  $env:API_KEY  = terraform -chdir=terraform output -raw api_key
  python scripts/check.py
"""
import json
import os
import urllib.request
from datetime import datetime

base = os.environ["BASE_URL"].rstrip("/")
key = os.environ["API_KEY"]

for sensor in ("temp-01", "hum-01", "light-01"):
    req = urllib.request.Request(f"{base}/sensors/{sensor}/history?limit=1000", headers={"x-api-key": key})
    with urllib.request.urlopen(req, timeout=60) as resp:
        rows = json.load(resp)
    stamps = [datetime.fromisoformat(r["measured_at"].replace("Z", "+00:00")) for r in rows]
    anomalies = [r for r in rows if r["status"] == "anomaly"]
    unique = len({r["message_id"] for r in rows})
    print(f"{sensor}: {len(rows)} записів, {len(anomalies)} аномалій, унікальних message_id {unique}, "
          f"від нових до старих: {stamps == sorted(stamps, reverse=True)}")
    for r in anomalies[:3]:
        print(f"    аномалія: {r['value']} {r['unit']} ({r['anomaly_reason']})")
