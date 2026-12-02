resource "aws_eip" "mcp" {
  count  = var.enable_eip ? 1 : 0
  domain = "vpc"

  tags = {
    Name = "EIP-MCP-SERVER"
  }
}

resource "aws_eip_association" "mcp" {
  count         = var.enable_eip ? 1 : 0
  instance_id   = module.mcp_server.instance.id
  allocation_id = aws_eip.mcp[0].id
}