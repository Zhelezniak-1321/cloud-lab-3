# Архітектура

```mermaid
flowchart LR
    subgraph PC[Комп'ютер]
      E[Емулятор<br/>temp-01, hum-01, light-01]
    end
    subgraph Azure[Azure, Spain Central]
      I[ingest<br/>HTTP POST]
      Q[(Service Bus Basic<br/>черга measurements)]
      D[(dead-letter<br/>measurements/$deadletterqueue)]
      P[process_measurement<br/>тригер черги]
      H[history<br/>HTTP GET]
      DB[(PostgreSQL Flexible Server<br/>таблиця measurements)]
      L[Application Insights<br/>+ Log Analytics]
    end
    E -->|x-api-key| I --> Q --> P --> DB
    Q -.->|5 невдалих спроб| D
    H --> DB
    I -.-> L
    P -.-> L
```

| Компонент | Сервіс Azure | Що робить |
|---|---|---|
| Емулятор | локально або в Docker | генерує вимірювання трьох датчиків |
| `ingest` | Azure Functions, план Flex Consumption, HTTP-тригер | перевіряє ключ і схему, ставить повідомлення в чергу, відповідає 202 / 400 / 401 |
| Черга | Service Bus (Basic), `measurements` | розв'язує приймання й обробку, повторює доставку, має dead-letter |
| `process_measurement` | Azure Functions, тригер Service Bus | діапазони, відхилення, додаткова дія за типом, ідемпотентний запис |
| `history` | Azure Functions, HTTP-тригер | `GET /sensors/{sensor_id}/history` |
| База даних | PostgreSQL Flexible Server 16 (`db_sku`: B1ms або D2ds_v4) | таблиця `measurements` і складений індекс |
| Журнали | Application Insights, Log Analytics | логи й метрики функцій |
| Код функцій | Storage Account (контейнер `function-code`) | звідси Flex Consumption завантажує пакет |

Чому Flex Consumption: план оплачується за виконання й масштабується від нуля, як і класичний
Consumption, але дозволяє обмежити кількість екземплярів (`maximum_instance_count`), а це
потрібно, щоб функції не вичерпали ліміт з'єднань до PostgreSQL.

Уся хмара описана в `terraform/`, код функцій лежить у `functions/` і завантажується окремою
командою `az functionapp deployment source config-zip`. Ключ API і пароль бази генерує
Terraform, у репозиторії їх немає.

Далі: [INGEST.md](INGEST.md), [PROCESSING.md](PROCESSING.md), [DATA.md](DATA.md).
