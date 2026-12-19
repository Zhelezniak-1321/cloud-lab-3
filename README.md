# Лабораторна 3: serverless-конвеєр даних IoT-датчиків (Azure)

Три емульовані датчики шлють вимірювання на публічний HTTP-приймач. Приймач лише перевіряє
запит і ставить повідомлення в чергу Service Bus. Звідти їх забирає функція-обробник,
застосовує правила для свого типу датчика і зберігає результат у PostgreSQL. Ще одна функція
повертає історію вимірювань конкретного датчика. Постійно запущених серверів у хмарі немає.

## Архітектура

```
Емулятор ──POST /ingest──> ingest ──> Service Bus: measurements ──> process_measurement ──> PostgreSQL
                                                                                               ^
                                       GET /sensors/{id}/history ──> history ──────────────────┘
```

Детальна схема й роль кожного компонента: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Публічна адреса приймача

```
https://<function_app_name>.azurewebsites.net/ingest
```

Адреса працює, доки ресурси не видалені; поточну показує `terraform output ingest_url`.
Ключ для заголовка `x-api-key` видає `terraform output -raw api_key`, у репозиторії його немає.

## Структура проєкту

```
cloud-lab-3/
├── emulator/      емулятор трьох датчиків, локальний приймач, Dockerfile, README із запуском
├── functions/     function_app.py (ingest, process_measurement, history),
│                  processing.py (схема й правила), db.py (PostgreSQL), package.py (архів для деплою)
├── scripts/       check.py: перевірка записів через API історії
├── terraform/     уся інфраструктура: черга, функції, сховище коду, журнали, база даних
└── docs/          ARCHITECTURE.md, INGEST.md, PROCESSING.md, DATA.md
```

## Розгортання

```
az login
cd terraform
terraform init
terraform apply
cd ../functions
python package.py
cd ..
az functionapp deployment source config-zip --src functionapp.zip --name <function_app_name> --resource-group iotlab-rg --build-remote true
```

`terraform/terraform.tfvars` (у ньому `subscription_id`) до репозиторію не потрапляє.

## Запуск емулятора

```
$env:TARGET_URL = terraform -chdir=terraform output -raw ingest_url
$env:API_KEY    = terraform -chdir=terraform output -raw api_key
python emulator\emulator.py
```

Частоти датчиків (20–100 мс), локальна перевірка й запуск у Docker: [emulator/README.md](emulator/README.md).

## Перевірка історії

```
curl -H "x-api-key: <ключ>" "https://<function-app>.azurewebsites.net/sensors/temp-01/history?limit=5"
```

Зведення по всіх датчиках: `python scripts/check.py` (потрібні змінні `BASE_URL` і `API_KEY`).

## Видалення ресурсів

Після захисту: `terraform destroy` у папці `terraform/`. Найдорожчий компонент — PostgreSQL,
він тарифікується весь час, поки існує.
