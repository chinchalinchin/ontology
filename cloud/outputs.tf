output "instance_id" {
  description = "EC2 instance ID hosting the Ontology MCP server."
  value       = module.mcp_server.instance.id
}

output "private_ip" {
  description = "Private IP address of the MCP EC2 instance."
  value       = module.mcp_server.instance.private_ip
}

output "public_ip" {
  description = "Elastic IP address for DNS A-record mapping."
  value       = try(aws_eip.mcp[0].public_ip, null)
}

output "security_group_id" {
  description = "Security group ID attached to the MCP EC2 instance."
  value       = module.sg.security_group.id
}

output "oauth_secret_arn" {
  description = "Secrets Manager ARN storing the generated OAuth signing/client secret."
  value       = module.oauth_secret.secret.secret.arn
}

output "mcp_endpoint" {
  description = "Streamable HTTP MCP endpoint URL for Gemini Developer Mode."
  value       = var.mcp_domain != "" ? "https://${var.mcp_domain}/mcp" : "https://${try(aws_eip.mcp[0].public_ip, module.mcp_server.instance.private_ip)}/mcp"
}