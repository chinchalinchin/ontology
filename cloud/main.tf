terraform {
    required_version                    = ">= 1.5.0"

    backend "s3" {
        bucket                          = "cumberland-cloud-terraform-state"
        key                             = "web/elara/terraform.tfstate"
        region                          = "us-east-1"
    }
}

provider "aws" {
    region                              = "us-east-1"
}

locals {
    platform                            = {
        client                          = "CUMBERLAND CLOUD"
        environment                     = "PRODUCTION"
    }
    kms                                 = {
        aws_managed                     = true
    }
}