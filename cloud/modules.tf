module "kms" {
  source   = "github.com/cumberland-terraform/security-kms"
  platform = local.platform_base

  kms = {
    alias_suffix = "MCP"
    description  = "KMS key for Ontology MCP server EBS volumes and OAuth secrets"
  }
}

module "sg" {
  source   = "github.com/cumberland-terraform/security-sg"
  platform = local.platform_base
  sg       = local.sg
}

module "oauth_secret" {
  source   = "github.com/cumberland-terraform/security-sm.git"
  platform = local.platform_base

  kms = {
    aws_managed = false
    id          = module.kms.key.id
    arn         = module.kms.key.arn
    alias_arn   = module.kms.key.alias_arn
  }

  secret = {
    suffix = "mcp-oauth-secret"
    random = {
      enabled = true
      length  = 32
    }
  }
}

module "mcp_server" {
  source   = "github.com/cumberland-terraform/compute-ec2"
  platform = local.platform_compute
  suffix   = "MCP"

  kms = {
    aws_managed = false
    id          = module.kms.key.id
    arn         = module.kms.key.arn
    alias_arn   = module.kms.key.alias_arn
  }

  ec2 = {
    operating_system       = var.operating_system
    type                   = var.instance_type
    iam_instance_profile   = var.iam_instance_profile
    vpc_security_group_ids = [module.sg.security_group.id]

    root_block_device = {
      volume_type = "gp3"
      volume_size = 20
    }

    user_data = templatefile("${path.module}/user-data/mcp-bootstrap.sh", {
      mcp_domain       = var.mcp_domain
      oauth_secret_arn = module.oauth_secret.secret.secret.arn
    })
  }
}