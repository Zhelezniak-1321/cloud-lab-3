# ---------- PostgreSQL Flexible Server, найдешевший клас Burstable B1ms ----------
resource "random_password" "db" {
  length  = 28
  special = false
}

resource "azurerm_postgresql_flexible_server" "main" {
  name                = "${var.prefix}-db-${random_string.suffix.result}-${substr(var.db_location, 0, 4)}"
  location            = var.db_location
  resource_group_name = azurerm_resource_group.main.name

  version                = "16"
  sku_name               = "B_Standard_B1ms"
  storage_mb             = 32768
  backup_retention_days  = 7
  administrator_login    = "iotadmin"
  administrator_password = random_password.db.result

  public_network_access_enabled = true

  lifecycle {
    ignore_changes = [zone]
  }
}

resource "azurerm_postgresql_flexible_server_database" "sensors" {
  name      = "sensors"
  server_id = azurerm_postgresql_flexible_server.main.id
  charset   = "UTF8"
  collation = "en_US.utf8"
}

# Правило 0.0.0.0 у Flexible Server означає «лише сервіси всередині Azure» (зокрема функції),
# а не весь інтернет.
resource "azurerm_postgresql_flexible_server_firewall_rule" "azure" {
  name             = "allow-azure-services"
  server_id        = azurerm_postgresql_flexible_server.main.id
  start_ip_address = "0.0.0.0"
  end_ip_address   = "0.0.0.0"
}

resource "azurerm_postgresql_flexible_server_firewall_rule" "me" {
  count            = var.my_ip == "" ? 0 : 1
  name             = "allow-my-ip"
  server_id        = azurerm_postgresql_flexible_server.main.id
  start_ip_address = var.my_ip
  end_ip_address   = var.my_ip
}
