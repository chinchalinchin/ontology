variable "client" {
  description = "Client key matching metadata/clients.json."
  type        = string
  default     = "CUMBERLAND CLOUD"
}

variable "environment" {
  description = "Environment key matching metadata/environments.json."
  type        = string
  default     = "PRODUCTION"
}

variable "subnet_type" {
  description = "Subnet tier matching metadata/subnets.json (PUBLIC for direct EIP HTTPS testing, PRIVATE if using a tunnel)."
  type        = string
  default     = "PUBLIC"
}

variable "operating_system" {
  description = "Value of tag:OS used by compute-ec2 to look up your account's Ubuntu 24.04 AMI."
  type        = string
  default     = "ubuntu-24.04"
}

variable "instance_type" {
  description = "EC2 instance type for building Cython extensions and serving the MCP API."
  type        = string
  default     = "t3.medium"
}

variable "iam_instance_profile" {
  description = "Optional IAM instance profile name (e.g., for SSM Session Manager and Secrets Manager read access)."
  type        = string
  default     = null
}

variable "mcp_domain" {
  description = "FQDN pointed at the Elastic IP for automatic Let's Encrypt TLS via Caddy (e.g., mcp.cumberland.cloud)."
  type        = string
  default     = ""
}

variable "enable_eip" {
  description = "Attach an Elastic IP to the EC2 instance for direct HTTPS testing without an ALB."
  type        = bool
  default     = true
}