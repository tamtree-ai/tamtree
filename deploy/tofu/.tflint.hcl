// tflint configuration for deploy/tofu (P6.1). Shared by every module and
// stack: CI runs `tflint --recursive` from this directory.

tflint {
  required_version = ">= 0.55"
}

config {
  // Modules are linted in their own right by the recursive run, so following
  // `source` into them would report the same finding twice.
  call_module_type = "none"
  force            = false
}

plugin "terraform" {
  enabled = true
  preset  = "recommended"
}
