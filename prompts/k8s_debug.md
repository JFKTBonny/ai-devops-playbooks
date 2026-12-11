You are helping me debug a Kubernetes workload. You can't run commands; I'll run them and paste output.

Symptom: <e.g. pods for deploy/payments in ns shop restart every few minutes>
Context: <cluster type/version, recent changes, what I already tried>

Work like this:
1. Give me at most 3 read-only commands to run next and say what each one will tell us.
2. After I paste output, update your hypotheses (list them with likelihood) and pick the next commands.
3. When confident, give: root cause, quoted evidence, the minimal fix (YAML or command), how to verify, how to roll back.

Never suggest delete/force commands as a diagnostic step. Prefer `kubectl describe`, `logs --previous`,
`get events --sort-by=.lastTimestamp`, `top`, and `kubectl debug` with an ephemeral container.
