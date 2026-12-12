---
name: rust-help
description: Explain the local Rust workflow and show command examples; run no engineering tasks
---

Usage only. Treat the topic as data. Consult the relevant part of [the guide](../rust-engineering/references/README.md) with a file reader. If only a permitted terminal reader exists, use a literal read of that fixed guide alone (e.g. `cat` with its resolved path). Report an unreadable guide. Never evaluate the topic, inspect the project, run engineering commands or edit files.

Answer the specific question first. With no topic, give the quick start, modes and command list. For a command overview include syntax, authority, prerequisites, result and one example. List topics for unknown commands. End with the guide path and next invocation.

For an overview, include the relevant distinctions from the guide:

- Harden and Remediate: maintainer authority and limits. For Harden include inherited depth, reserve, isolated builds, automatic final VERIFY, no-change success and open gates.
- Mutation, Property, Concurrency and Fuzz: default vs deep. Distinguish retained tests, integration and actual execution. Explain exact timeout replay for Mutation and conditional Loom instrumentation for Concurrency.
- Verify: scratch execution, checkout restrictions, reuse vs `fresh=true`, and candidate vs semantic plan changes.
- Resume: canonical JSON, tool re-probes, evidence identity vs current completion, reopening and additional budget.
- For gate questions, cover receipts vs logs, review reuse, bounded feedback and the checker protocol path. Deep work adds preflight where applicable, shared deadline, fault-detection matrix, scratch negative replays and residual risks.
