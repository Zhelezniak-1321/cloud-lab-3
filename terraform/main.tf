resource "random_string" "suffix" {
  length  = 5
  upper   = false
  special = false
}

# Ключ для заголовка x-api-key. Генерує Terraform, у репозиторії його немає (terraform output -raw api_key).
resource "random_password" "api_key" {
  length  = 40
  special = false
}

resource "azurerm_resource_group" "main" {
  name     = "${var.prefix}-rg"
  location = var.location
}

# ---------- черга: буфер між приймачем і обробником ----------
resource "azurerm_servicebus_namespace" "main" {
  name                = "${var.prefix}-bus-${random_string.suffix.result}"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  sku                 = "Basic"
}

resource "azurerm_servicebus_queue" "measurements" {
  name         = "measurements"
  namespace_id = azurerm_servicebus_namespace.main.id

  max_delivery_count                   = var.max_delivery_count
  lock_duration                        = "PT1M"
  default_message_ttl                  = "P1D"
  dead_lettering_on_message_expiration = true
}

# ---------- сховище, з якого Flex Consumption бере код функцій ----------
resource "azurerm_storage_account" "func" {
  name                     = "${var.prefix}st${random_string.suffix.result}"
  location                 = azurerm_resource_group.main.location
  resource_group_name      = azurerm_resource_group.main.name
  account_tier             = "Standard"
  account_replication_type = "LRS"
  min_tls_version          = "TLS1_2"
}

resource "azurerm_storage_container" "code" {
  name                  = "function-code"
  storage_account_id    = azurerm_storage_account.func.id
  container_access_type = "private"
}

# ---------- журнали ----------
resource "azurerm_log_analytics_workspace" "main" {
  name                = "${var.prefix}-logs"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  sku                 = "PerGB2018"
  retention_in_days   = 30
}

resource "azurerm_application_insights" "main" {
  name                = "${var.prefix}-insights"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  application_type    = "other"
  workspace_id        = azurerm_log_analytics_workspace.main.id
}

# ---------- функції: план Flex Consumption (оплата за виклики, масштабування від нуля) ----------
resource "azurerm_service_plan" "func" {
  name                = "${var.prefix}-plan"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  os_type             = "Linux"
  sku_name            = "FC1"
}

resource "azurerm_function_app_flex_consumption" "main" {
  name                = "${var.prefix}-func-${random_string.suffix.result}"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  service_plan_id     = azurerm_service_plan.func.id
  https_only          = true

  storage_container_type      = "blobContainer"
  storage_container_endpoint  = "${azurerm_storage_account.func.primary_blob_endpoint}${azurerm_storage_container.code.name}"
  storage_authentication_type = "StorageAccountConnectionString"
  storage_access_key          = azurerm_storage_account.func.primary_access_key

  runtime_name           = "python"
  runtime_version        = "3.12"
  instance_memory_in_mb  = 2048
  maximum_instance_count = var.max_instances

  site_config {
    application_insights_connection_string = azurerm_application_insights.main.connection_string
  }

  app_settings = {
    ServiceBusConnection = azurerm_servicebus_namespace.main.default_primary_connection_string
    QUEUE_NAME           = azurerm_servicebus_queue.measurements.name
    API_KEY              = random_password.api_key.result
    DB_HOST              = azurerm_postgresql_flexible_server.main.fqdn
    DB_NAME              = azurerm_postgresql_flexible_server_database.sensors.name
    DB_USER              = azurerm_postgresql_flexible_server.main.administrator_login
    DB_PASSWORD          = random_password.db.result
  }
}
