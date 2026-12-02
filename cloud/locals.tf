locals {
  platform_base = {
    client      = var.client
    environment = var.environment
  }

  platform_compute = {
    client      = var.client
    environment = var.environment
    subnet_type = var.subnet_type
  }

  sg = {
    suffix      = "MCP"
    description = "Inbound HTTP/HTTPS access for Ontology MCP test server"
    inbound_rules = [
      {
        from_port   = 443
        to_port     = 443
        protocol    = "tcp"
        cidr_blocks = ["0.0.0.0/0"]
        description = "HTTPS MCP Streamable HTTP endpoint"
      },
      {
        from_port   = 80
        to_port     = 80
        protocol    = "tcp"
        cidr_blocks = ["0.0.0.0/0"]
        description = "HTTP ACME TLS challenge and HTTPS redirect"
      }
    ]
  }
}