variable "aws_region" {
  description = "AWS region used for the Pure Nutrition web server."
  type        = string
  default     = "us-east-1"
}

variable "gemini_parameter_name" {
  description = "Name of the encrypted Gemini API key in Systems Manager Parameter Store."
  type        = string
  default     = "/pure-nutrition/gemini-api-key"
}

variable "openrouter_parameter_name" {
  description = "Name of the encrypted OpenRouter fallback API key in Systems Manager Parameter Store."
  type        = string
  default     = "/pure-nutrition/openrouter-api-key"
}

variable "usda_parameter_name" {
  description = "Name of the optional encrypted USDA FoodData Central API key in Systems Manager Parameter Store."
  type        = string
  default     = "/pure-nutrition/usda-api-key"
}
