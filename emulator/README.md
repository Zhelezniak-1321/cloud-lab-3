# Емулятор датчиків

Три датчики працюють у власних потоках, і кожне вимірювання йде окремим `POST`:

| Датчик | `sensor_type` | Одиниця | Змінна частоти | За замовчуванням |
|---|---|---|---|---|
| temp-01 | temperature | C | `TEMP_INTERVAL_MS` | 40 мс |
| hum-01 | humidity | % | `HUM_INTERVAL_MS` | 60 мс |
| light-01 | light | lux | `LIGHT_INTERVAL_MS` | 100 мс |

Дозволена частота — від 20 до 100 мс. Значення поза цим діапазоном зупиняє запуск з помилкою.

Значення будуються як плавна синусоїда з невеликим шумом. З імовірністю `SPIKE_RATE`
до значення додається різкий стрибок, щоб обробник мав що позначити як аномалію.

## Змінні середовища
- `TARGET_URL` — куди надсилати (за замовчуванням `http://localhost:8080/ingest`)
- `API_KEY` — значення заголовка `x-api-key` (за замовчуванням `dev-key`)
- `SPIKE_RATE` — частка навмисних стрибків (за замовчуванням `0.01`)
- `DURATION_S` — тривалість роботи в секундах, `0` = до Ctrl+C
- `TEMP_INTERVAL_MS`, `HUM_INTERVAL_MS`, `LIGHT_INTERVAL_MS` — частоти датчиків

## Повідомлення
```json
{
  "sensor_id": "hum-01",
  "sensor_type": "humidity",
  "value": 47.9,
  "unit": "%",
  "location": {"lat": 49.8397, "lon": 24.0297},
  "measured_at": "2026-12-19T18:20:05.412Z"
}
```

Раз на 5 секунд емулятор друкує, скільки повідомлень пішло і скільки завершилось помилкою
(загалом і по кожному датчику), а при зупинці — підсумок.

## Локальна перевірка
Потрібен тільки Python 3, сторонніх пакетів немає. У двох вікнах терміналу:
```
python receiver_local.py
python emulator.py
```
`receiver_local.py` перевіряє ключ і поля так само, як хмарний приймач, і відповідає 202/400/401.

Проти хмарного приймача (PowerShell):
```
$env:TARGET_URL = "https://<function-app>.azurewebsites.net/ingest"
$env:API_KEY = "<ключ>"
python emulator.py
```

## Docker
```
docker build -t iot-emulator .
docker run --rm -e TARGET_URL=https://<function-app>.azurewebsites.net/ingest -e API_KEY=<ключ> iot-emulator
```
Якщо приймач запущено на цьому ж комп'ютері: `-e TARGET_URL=http://host.docker.internal:8080/ingest`.
