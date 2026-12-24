---
name: moca-make-test-checks
description: Verify changes in coding-agent-bench with make test 2>&1 | tail -80 — plain make test floods the output with ~508 lines.
auto: true
---
# Verify with make test 2>&1 | tail -80

- **when verifying a change in coding-agent-bench**: run make test 2>&1 | tail -80 — plain make test prints 508 lines and floods output; the pipe hides make's status, so confirm trailing PASS. (×1, 2026-12-21)
