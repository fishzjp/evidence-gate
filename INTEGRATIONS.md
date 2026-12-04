# Integrating Evidence Gate

Evidence Gate is a standalone CLI, so any harness that can run a shell
command can gate an agent's conclusions. This document shows the three
integration shapes that exist today, with working recipes. All of them use
the same core call:

```bash
python3 /path/to/evidence-gate/scripts/gate_check.py --json --no-log - \
  < evidence.json
```

| Exit code | Decision(s) | Meaning |
|-----------|-------------|---------|
| 0 | `PASS`, `PASS_WITH_CAVEAT` | claim allowed (caveats listed in output) |
| 10 | `VERIFY_REQUIRED` | escalate — verification must run before claiming |
| 15 | `ABSTAIN` | evidence gap — the agent should say it cannot conclude |
| 20 | `REJECT` | the conclusion as stated is not supported by the evidence |
| 2 | — | input error (malformed evidence JSON) |

Read the JSON on stdout for the full decision record (reasons, level
binding, required actions). The skill-level workflow that produces the
evidence JSON is in [SKILL.md](SKILL.md); the input schema is
[references/gate-input-schema.md](references/gate-input-schema.md).

## Integration A — skill flow (primary)

The intended integration needs no hooks: the agent loads the Evidence Gate
skill, structures its evidence before claiming anything, runs the gate, and
honors the decision. This is what `npx skills add fishzjp/evidence-gate`
installs. Hooks (below) add *enforcement* of that flow at the harness
level.

## Integration B — Claude Code Stop hook

Claude Code's `Stop` hook supports blocking: exit code `2` feeds stderr
back to the agent and prevents it from stopping. That is exactly the shape
needed to enforce "no unverified conclusion ends the turn".

Conventions of this recipe:

- The agent writes the evidence JSON for its pending conclusion to
  `.evidence-gate/pending.json` (one line in the skill workflow).
- The hook runs the gate on that file **if it exists**; a blocking decision
  blocks the stop, `PASS`/`PASS_WITH_CAVEAT` allows it and clears the file.
- **No pending file → no gate run → stop allowed.** This is deliberate:
  a Stop hook cannot know whether a conclusion was made, only whether one
  is pending. Enforcing that *every* claim goes through the gate is the
  skill flow's job (Integration A); the hook enforces that a *pending*
  claim cannot be abandoned by stopping. This boundary is the same
  self-attestation boundary documented in [README](README.md#limitations-read-this-first)
  — the gate adjudicates what is submitted, the workflow ensures submission.

`hook_gate.py` (put it next to your settings or in the skill directory):

```python
#!/usr/bin/env python3
"""Evidence Gate -> Claude Code hook adapter.

Reads .evidence-gate/pending.json if present, runs the gate on it:
  decision PASS / PASS_WITH_CAVEAT -> exit 0 (stop allowed, file cleared)
  decision VERIFY_REQUIRED / ABSTAIN / REJECT -> exit 2 (stop blocked,
      stderr carries the decision + reasons back to the agent)
  no pending file -> exit 0 (nothing to adjudicate)
"""
import json, sys
from pathlib import Path

GATE = Path.home() / ".agents/skills/evidence-gate/scripts/gate_check.py"
PENDING = Path(".evidence-gate/pending.json")

if not PENDING.exists():
    sys.exit(0)

proc = __import__("subprocess").run(
    [sys.executable, str(GATE), "--json", "--no-log", "--offline", "-"],
    input=PENDING.read_text(encoding="utf-8"),
    capture_output=True, text=True)

try:
    record = json.loads(proc.stdout)
    decision = record.get("decision", "PARSE_ERROR")
    reason = record.get("reason", "")
    codes = [f.get("code") for f in record.get("findings", [])
             if isinstance(f, dict) and f.get("code")]
except json.JSONDecodeError:
    decision, reason, codes = "PARSE_ERROR", proc.stdout[-500:], []

if decision in ("PASS", "PASS_WITH_CAVEAT"):
    PENDING.unlink(missing_ok=True)
    print(f"[evidence-gate] {decision} — stop allowed", file=sys.stderr)
    sys.exit(0)

print(f"[evidence-gate] {decision}: {reason}"
      + (f" [codes: {', '.join(codes)}]" if codes else "") + "\n"
      f"Resolve the pending conclusion in {PENDING} (verify, restate at the "
      "bound level, or abstain) before stopping.", file=sys.stderr)
sys.exit(2)
```

Register it (project `.claude/settings.json`):

```json
{
  "hooks": {
    "Stop": [
      { "hooks": [ { "type": "command", "command": "python3 hook_gate.py" } ] }
    ]
  }
}
```

Two operational notes: hooks run in the project working directory, so a
relative `GATE` path works there but `Path.home()`-based paths (as above)
are more robust; and local-path evidence anchors are resolved relative to
the gate's working directory — evidence that anchors repo files should use
paths valid from the project root (see the trust-boundary section of
[ARCHITECTURE.md](ARCHITECTURE.md)).

## Integration C — Claude Code PreToolUse hook (pre-action gate)

The skill's G3 rule ("gate before consequential actions") can be enforced
on tool calls. Example: block `git commit` / `git push` while a blocking
decision is unresolved — same adapter, different event and scope:

```json
{
  "hooks": {
    "PreToolUse": [
      { "matcher": "Bash",
        "hooks": [ { "type": "command",
                     "command": "python3 hook_gate.py --scope publish" } ] }
    ]
  }
}
```

with a scope check at the top of `hook_gate.py`:

```python
hook_input = json.loads(sys.stdin.read() or "{}")
cmd = hook_input.get("tool_input", {}).get("command", "")
if "--scope publish" in sys.argv and not any(
        k in cmd for k in ("git commit", "git push", "gh pr create")):
    sys.exit(0)  # not a publishing action — not this hook's business
```

The publish-gate variant keeps the pending file after blocking, so the
agent must resolve the decision before the commit goes out.

## Integration D — OpenAI Agents SDK guardrail

The Agents SDK guardrails API is a Python function returning
`tripwire_triggered`. Map the gate's five decisions onto it:

```python
import json, subprocess
from pathlib import Path

GATE = Path.home() / ".agents/skills/evidence-gate/scripts/gate_check.py"
BLOCKING = {"VERIFY_REQUIRED", "ABSTAIN", "REJECT"}

def evidence_gate_guardrail(ctx, agent, output):
    """Blocking guardrail: gate the agent's final output.

    build_gate_input() converts the agent output into the structured
    evidence JSON (see references/gate-input-schema.md). This is the same
    responsibility the skill workflow carries in Integration A: the gate
    adjudicates the evidence *as submitted*.
    """
    proc = subprocess.run(
        [sys.executable, str(GATE), "--json", "--no-log", "--offline", "-"],
        input=json.dumps(build_gate_input(output)),
        capture_output=True, text=True)
    decision = json.loads(proc.stdout).get("decision")
    return {
        "tripwire_triggered": decision in BLOCKING,
        "outputInfo": f"Evidence Gate: {decision}",
    }
```

Note the SDK guardrail is binary (tripwire / pass) — the gate's ordinal
levels and `PASS_WITH_CAVEAT` actions survive only in `outputInfo`. If you
need the full decision semantics, use the skill flow (Integration A) or a
Claude Code hook (B/C).

## What these integrations do and do not measure

The published FAR/FRR numbers in [benchmark/RESULTS.md](benchmark/RESULTS.md)
measure the gate adjudicating labeled inputs — they do not include any hook
layer, and no published number should be read as "agents with this hook
hallucinate X% less". Agent-level measurement (baseline agent vs agent+gate
on a fixed task set with human ground truth) is a separate, planned
evaluation; until it has run, integration claims stop at the mechanism
described here.
