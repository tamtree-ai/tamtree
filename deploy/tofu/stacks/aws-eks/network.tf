# VPC and subnets.
#
# Why the community module rather than raw resources, when the single-VM stacks
# are hand-rolled: a private-subnet EKS VPC is not a VPC plus subnets. It is
# route tables per AZ, NAT gateways and their EIPs, the two `kubernetes.io/role`
# subnet tags without which a LoadBalancer Service silently never provisions,
# and DNS attributes the CNI depends on. Hand-rolling that is ~200 lines whose
# first real test would be an operator's account. The module is Apache-2.0
# (§18.3 allowlist) and pinned.

data "aws_availability_zones" "available" {
  state = "available"

  filter {
    name   = "opt-in-status"
    values = ["opt-in-not-required"]
  }
}

locals {
  azs = slice(data.aws_availability_zones.available.names, 0, var.az_count)

  # /20 per subnet out of the /16: 4 091 usable addresses each, which matters
  # because the VPC CNI hands every pod a real VPC address. A /24 per AZ — the
  # reflex choice — caps you at ~250 pods per AZ and fails by refusing to
  # schedule long before the nodes are full.
  private_subnets = [for i, _ in local.azs : cidrsubnet(var.vpc_cidr, 4, i)]
  public_subnets  = [for i, _ in local.azs : cidrsubnet(var.vpc_cidr, 4, i + 8)]
}

module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.21"

  name = "${var.name}-vpc"
  cidr = var.vpc_cidr

  azs             = local.azs
  private_subnets = local.private_subnets
  public_subnets  = local.public_subnets

  # Nodes, RDS and ElastiCache all live in the private subnets and reach the
  # internet through NAT. Only the load balancer sits in public.
  enable_nat_gateway     = true
  single_nat_gateway     = !var.ha_nat
  one_nat_gateway_per_az = var.ha_nat

  # The VPC CNI resolves the cluster endpoint by name; without both of these,
  # nodes join and then fail every DNS lookup.
  enable_dns_hostnames = true
  enable_dns_support   = true

  # Load-balancer subnet discovery. An Ingress with no `elb` tag on a public
  # subnet provisions nothing and reports nothing — the controller simply finds
  # no eligible subnet.
  public_subnet_tags = {
    "kubernetes.io/role/elb" = "1"
  }
  private_subnet_tags = {
    "kubernetes.io/role/internal-elb" = "1"
  }
}

# S3 through a gateway endpoint rather than the NAT gateway. Every run that
# writes an artefact goes this way, and NAT data processing is charged per GB
# while the gateway endpoint is free — this is the rare toggle that is both
# cheaper and faster, so there is no variable for it.
resource "aws_vpc_endpoint" "s3" {
  vpc_id            = module.vpc.vpc_id
  service_name      = "com.amazonaws.${var.region}.s3"
  vpc_endpoint_type = "Gateway"
  route_table_ids   = module.vpc.private_route_table_ids

  tags = { Name = "${var.name}-s3" }
}
