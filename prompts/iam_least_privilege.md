Write a least-privilege AWS IAM policy (JSON) for: <workload>, which needs to: <list exact operations and resources>.

Rules:
- No "*" in Action. Resource "*" only where the API does not support resource-level permissions; mark those lines.
- Exact ARNs with account/region placeholders: arn:aws:s3:::bucket/prefix/*
- Add Condition keys where useful (aws:SourceVpc, kms:ViaService, s3:prefix, aws:RequestedRegion).
- Separate statements per service with a descriptive Sid.
After the policy: a table Sid → why it is needed, and the CLI command to validate it:
`aws accessanalyzer validate-policy --policy-type IDENTITY_POLICY --policy-document file://policy.json`
