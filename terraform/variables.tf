variable "subscription_id" {
  type        = string
  description = "ID підписки Azure (задається в terraform.tfvars, у репозиторії його немає)"
}

variable "location" {
  type        = string
  default     = "spaincentral"
  description = "Регіон для всіх ресурсів"
}

variable "prefix" {
  type        = string
  default     = "iotlab"
  description = "Префікс імен ресурсів"
}

variable "max_instances" {
  type        = number
  default     = 4
  description = "Скільки екземплярів Function App може працювати одночасно (обмежує кількість з'єднань до БД)"
}

variable "max_delivery_count" {
  type        = number
  default     = 5
  description = "Після скількох невдалих спроб повідомлення переходить у dead-letter чергу"
}

variable "my_ip" {
  type        = string
  default     = ""
  description = "Твоя публічна IP-адреса для прямого доступу до БД з комп'ютера (необов'язково)"
}

variable "db_location" {
  type        = string
  default     = "spaincentral"
  description = "Регіон для PostgreSQL (у Spain Central бракувало потужностей для B1ms; підписка дозволяє лише кілька регіонів; підписка дозволяє лише кілька регіонів; підписка дозволяє лише кілька регіонів)"
}

variable "db_sku" {
  type        = string
  default     = "B_Standard_B1ms"
  description = "Клас сервера PostgreSQL; B1ms найдешевший, GP_Standard_D2ds_v4 - якщо в регіоні бракує потужностей для B1ms"
}
