variable "name" {
  description = "Name prefix for every resource, and the prefix of the PriorityClass names."
  type        = string
  default     = "tamtree-saas"
}

variable "domain" {
  description = "Public hostname for the hosted data plane."
  type        = string
  default     = "app.example.com"
}

variable "region" {
  description = "AWS region. One cell lives in one region — see the cell layout in docs/self-hosting/advanced/saas-reference.md."
  type        = string
  default     = "eu-central-1"
}

variable "node_ami_type" {
  description = "AMI family for the tenant node groups. Must match the architecture of the instance types below."
  type        = string
  default     = "AL2023_ARM_64_STANDARD"
}

# -- Pooled tier --------------------------------------------------------------

variable "pooled_instance_types" {
  description = "Instance types for the shared tenant worker pool."
  type        = list(string)
  default     = ["m7g.large"]
}

variable "pooled_min_size" {
  description = "Floor for the pooled worker nodes. Non-zero: there must always be capacity to accept work, or a tenant's first run of the day waits for a node."
  type        = number
  default     = 2
}

variable "pooled_max_size" {
  description = "Ceiling for the pooled worker nodes."
  type        = number
  default     = 10
}

# -- Dedicated tier -----------------------------------------------------------

variable "dedicated_instance_types" {
  description = "Instance types for dedicated-tier tenant pools."
  type        = list(string)
  default     = ["m7g.large"]
}

variable "dedicated_min_size" {
  description = <<-EOT
    Floor for the dedicated node group.

    ⚠️ This is where the dedicated tier's cost floor comes from, and it is not
    what KEDA's scale-to-zero implies. KEDA scales **pods**; nothing here scales
    **nodes** (no Karpenter, no cluster autoscaler). So a dedicated pool with no
    work releases its pod resources and keeps paying for these nodes —
    $59.86/month each on 2026-07-28 prices. Any tier pricing that assumes
    otherwise is wrong by the full node cost. docs/self-hosting/size-and-cost/costs.md has the bill.
  EOT
  type        = number
  default     = 1
}

variable "dedicated_max_size" {
  description = "Ceiling for the dedicated node group."
  type        = number
  default     = 6
}

# -- Temporal -----------------------------------------------------------------

variable "temporal_mode" {
  description = "Passed through to the base stack. `self_hosted` is the default and the only sensible choice here; `cloud` is refused at plan time because the application cannot authenticate to Temporal Cloud (D-DI11)."
  type        = string
  default     = "self_hosted"
}
