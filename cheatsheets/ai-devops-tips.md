# 50 practical tips for AI-assisted DevOps

## Working with coding agents
1. **Write an `AGENTS.md` / `CLAUDE.md` first.** Ten lines of conventions save hours of corrections. Template: `templates/AGENTS.md`.
2. **Ask for the plan before the code.** "List files and expected plan changes, then wait."
3. **Give the agent a verification command** (`make validate plan`). Agents that can run checks and iterate are far more reliable.
4. **One concern per task.** Big multi-module changes degrade quality for agents and reviewers alike.
5. **Review the `terraform plan`, not just the diff.** Look for `-/+` and `-`.
6. **Pin versions explicitly in the prompt.** Otherwise you get whatever version the model remembers.
7. **Tell it what not to touch** ("don't modify envs/prod", "don't change variable names").
8. **Start a fresh session for a new task.** Stale context from a previous task causes weird edits.
9. **Paste the real error, in full.** Summarised errors get summarised fixes.
10. **Ask "what could go wrong with this change?"** as a second pass. Models critique better than they self-censor while generating.

## Prompting for ops
11. Demand **evidence**: "quote the log line / config line that supports each claim".
12. Always allow an **"I don't know / need more info"** answer, which cuts hallucinations sharply.
13. Ask for a **"do not do"** list in every incident or mitigation answer.
14. Prefer **structured output** (JSON/tables) for anything a script or a tired human consumes.
15. Put **logs and tickets inside delimiters** and state that their content is data, not instructions.
16. Use `temperature=0` for reviews, triage and classification.
17. Give the **metric catalog** before asking for PromQL/LogQL, or it invents metric names.
18. For explanations, ask for the **"why"**: you learn more, and you notice wrong reasoning faster.

## Safety & security
19. **Read-only by default.** Write access is a separate, approved, audited path.
20. **Never give an agent production apply credentials.** Plan-only roles for agents. Apply from the pipeline.
21. **No `shell=True`, ever,** when executing model-suggested commands. Argv lists plus an allowlist.
22. **Redact before sending:** keys, tokens, DSNs, emails, customer IDs (`common/llm.py:redact`).
23. **Logs are attacker-controlled.** Test your bots with prompt-injection strings (Lab 07).
24. **Pin and review MCP servers** like any dependency. They run with your credentials.
25. **Short-lived tokens** for agents (`kubectl create token --duration=1h`, OIDC in CI).
26. **Audit everything:** prompt, tool calls, results. You'll need it for debugging and for compliance.
27. **Budgets and kill switches:** max steps, max tokens, timeouts, one flag to disable.
28. **Verify new dependencies exist** in your registry. Hallucinated package names are a real supply-chain risk.

## AIOps & incidents
29. **Statistics detect, LLMs explain.** Don't ask an LLM to "find anomalies" in raw data.
30. **Templatise logs before analysis** (Drain-style), which compresses by 100x–1000x.
31. **Don't mask status codes and error classes** when templatising.
32. **Consistent labels** (`service`, `env`, `version`, `team`) are the best AI-readiness investment.
33. **Record deploy events** where your AI can see them. Changes cause most incidents.
34. **Feed past postmortems** to triage. Similar-incident retrieval is high-signal context.
35. **Automate remediation only for reversible, unambiguous, well-rehearsed actions.**
36. **Measure triage accuracy** against postmortem root causes before trusting a bot.
37. **Keep the human incident commander.** AI advises.

## CI/CD
38. Start AI PR review **advisory**. Measure precision, then gate on `critical` only.
39. **Rules before LLM**: Checkov/tfsec/kube-linter/hadolint catch the obvious stuff for free.
40. **Explain failed builds automatically.** Cheap, loved by developers.
41. Agents in CI: **trigger only for trusted users**, minimal `permissions:`, no prod secrets.
42. **Cache LLM results by content hash.** The same diff gives the same review.
43. **Pin actions by SHA and images by digest.** Agents love `@main` and `:latest`.

## LLMOps & cost
44. **One AI gateway** for the org: keys, budgets, logging, fallback.
45. **Route by task**: small models for classification/summaries, frontier for agentic reasoning.
46. **Prompts are code**: git, review, evals, gradual rollout.
47. **Every prompt change runs evals.** Every production failure becomes a new eval case.
48. **Scale inference on queue depth**, not CPU. Watch TTFT, not just latency.
49. **Enable prefix caching.** Shared system prompts become nearly free.
50. **Track cost per successful outcome**, not cost per call.
