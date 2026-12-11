# Conftest / OPA policy for Terraform plans (Rego v1 syntax, OPA >= 1.0 / conftest >= 0.56).
#   terraform show -json tf.plan > plan.json
#   conftest test plan.json -p policy/
# Hard rules = deny (never acceptable, from humans or AI). Risk scoring lives in plan_risk.py.
package main

import rego.v1

changes contains rc if {
	some rc in input.resource_changes
	not rc.change.actions == ["no-op"]
}

deny contains msg if {
	some rc in changes
	rc.change.after.publicly_accessible == true
	msg := sprintf("%s: databases must not be publicly accessible", [rc.address])
}

deny contains msg if {
	some rc in changes
	startswith(rc.type, "aws_security_group")
	some cidr in rc.change.after.cidr_blocks
	cidr == "0.0.0.0/0"
	rc.change.after.from_port <= 22
	rc.change.after.to_port >= 22
	msg := sprintf("%s: SSH open to the internet", [rc.address])
}

deny contains msg if {
	some rc in changes
	startswith(rc.type, "aws_iam_")
	policy := json.unmarshal(rc.change.after.policy)
	some stmt in statements(policy)
	stmt.Effect == "Allow"
	wildcard_action(stmt.Action)
	msg := sprintf("%s: wildcard IAM Action", [rc.address])
}

# IAM allows Statement as a list or a single object, and Action as a string or a list.
statements(policy) := policy.Statement if is_array(policy.Statement)

statements(policy) := [policy.Statement] if is_object(policy.Statement)

wildcard_action(action) if action == "*"

wildcard_action(action) if {
	is_array(action)
	"*" in action
}

deny contains msg if {
	some rc in changes
	"delete" in rc.change.actions
	rc.type in {"aws_db_instance", "aws_rds_cluster", "aws_dynamodb_table", "aws_s3_bucket"}
	msg := sprintf("%s: destroying/replacing stateful resource requires a manual break-glass apply", [rc.address])
}

warn contains msg if {
	some rc in changes
	rc.change.after
	not rc.change.after.tags.team
	rc.type in {"aws_instance", "aws_db_instance", "aws_s3_bucket", "aws_cloudwatch_log_group"}
	msg := sprintf("%s: missing 'team' tag (cost attribution)", [rc.address])
}
