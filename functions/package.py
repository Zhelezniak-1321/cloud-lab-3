"""Пакує код функцій у ../functionapp.zip для az functionapp deployment source config-zip.

Права файлів у архіві виставляються явно (rw-r--r--), бо архів, зібраний на Windows,
інакше може прийти на Linux-хост без прав на читання.
Запуск з папки functions:  python package.py
"""
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = ("function_app.py", "processing.py", "db.py", "host.json", "requirements.txt")
TARGET = HERE.parent / "functionapp.zip"

with zipfile.ZipFile(TARGET, "w", zipfile.ZIP_DEFLATED) as zf:
    for name in FILES:
        entry = zipfile.ZipInfo(name, date_time=(2026, 12, 1, 0, 0, 0))
        entry.external_attr = 0o100644 << 16
        entry.compress_type = zipfile.ZIP_DEFLATED
        zf.writestr(entry, (HERE / name).read_bytes())

print(f"archive: {TARGET} ({TARGET.stat().st_size} bytes)")
