"""PostgreSQL: одне з'єднання на екземпляр функції, повторне використання між викликами."""
import os

import psycopg
from psycopg.rows import dict_row

SCHEMA = """
CREATE TABLE IF NOT EXISTS measurements (
    message_id      uuid PRIMARY KEY,
    sensor_id       text NOT NULL,
    sensor_type     text NOT NULL,
    value           double precision NOT NULL,
    unit            text NOT NULL,
    lat             double precision NOT NULL,
    lon             double precision NOT NULL,
    measured_at     timestamptz NOT NULL,
    received_at     timestamptz NOT NULL,
    processed_at    timestamptz NOT NULL DEFAULT now(),
    status          text NOT NULL,
    anomaly_reason  text,
    delta_prev      double precision,
    converted_value double precision,
    converted_unit  text,
    label           text
);
CREATE INDEX IF NOT EXISTS idx_measurements_sensor_time
    ON measurements (sensor_id, measured_at DESC);
"""

_conn = None


def _get():
    global _conn
    if _conn is None or _conn.closed:
        _conn = psycopg.connect(
            host=os.environ["DB_HOST"],
            dbname=os.environ["DB_NAME"],
            user=os.environ["DB_USER"],
            password=os.environ["DB_PASSWORD"],
            sslmode="require",
            connect_timeout=10,
            autocommit=True,
            row_factory=dict_row,
        )
        _conn.execute(SCHEMA)
    return _conn


def _run(sql, params):
    global _conn
    try:
        return _get().execute(sql, params)
    except psycopg.OperationalError:
        # з'єднання обірвалось: закриваємо, щоб наступний виклик відкрив нове
        if _conn is not None:
            _conn.close()
        _conn = None
        raise


def last_normal_value(sensor_id, measured_at):
    row = _run(
        "SELECT value FROM measurements WHERE sensor_id = %s AND status = 'ok' AND measured_at < %s "
        "ORDER BY measured_at DESC LIMIT 1",
        (sensor_id, measured_at),
    ).fetchone()
    return row["value"] if row else None


def save(data, r):
    cur = _run(
        """INSERT INTO measurements (message_id, sensor_id, sensor_type, value, unit, lat, lon,
                                     measured_at, received_at, status, anomaly_reason, delta_prev,
                                     converted_value, converted_unit, label)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
           ON CONFLICT (message_id) DO NOTHING""",
        (data["message_id"], data["sensor_id"], data["sensor_type"], data["value"], data["unit"],
         data["location"]["lat"], data["location"]["lon"], data["measured_at"], data["received_at"],
         r["status"], r["anomaly_reason"], r["delta_prev"],
         r["converted_value"], r["converted_unit"], r["label"]),
    )
    return cur.rowcount == 1


def history(sensor_id, start, end, limit):
    sql = ("SELECT message_id, sensor_id, sensor_type, value, unit, lat, lon, measured_at, status, "
           "anomaly_reason, delta_prev, converted_value, converted_unit, label "
           "FROM measurements WHERE sensor_id = %s")
    params = [sensor_id]
    if start is not None:
        sql += " AND measured_at >= %s"
        params.append(start)
    if end is not None:
        sql += " AND measured_at <= %s"
        params.append(end)
    sql += " ORDER BY measured_at DESC LIMIT %s"
    params.append(limit)
    rows = _run(sql, params).fetchall()
    for r in rows:
        r["message_id"] = str(r["message_id"])
        r["measured_at"] = r["measured_at"].isoformat(timespec="milliseconds").replace("+00:00", "Z")
    return rows
