# Evidence Gate

**English** | [简体中文](README.zh-CN.md)

[![CI](https://github.com/fishzjp/evidence-gate/actions/workflows/ci.yml/badge.svg)](https://github.com/fishzjp/evidence-gate/actions/workflows/ci.yml)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/fishzjp/evidence-gate/badge)](https://scorecard.dev/viewer/?uri=github%2Ffishzjp%2Fevidence-gate)
[![Skills](https://skills.sh/b/fishzjp/evidence-gate)](https://www.skills.sh/fishzjp/evidence-gate/evidence-gate)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![Dependencies](https://img.shields.io/badge/dependencies-0-green.svg)](#installation)

> A deterministic conclusion-quality gate for AI agents — evidence levels,
> counter-evidence checks, and wording ceilings enforced **before** a
> conclusion ships. v3 adds independence collapse, heterogeneous
> verification, temporal validity, and quote-figure consistency.

**A conclusion's strength must never exceed the strength of its evidence** —
that is the one principle this project enforces. Evidence Gate is a
conclusion-quality gate (an Agent Skill) that works at the exit of the
conclusion pipeline: when an agent is about to output an important
conclusion, it first audits the evidence behind that conclusion, then
decides what wording strength the conclusion is allowed to ship with.

It does not work by pleading "please double-check" in a prompt. It turns the
requirement into a mechanism: the agent fills a structured evidence record
for each key conclusion, the adjudication script `gate_check.py` mechanically
checks that record, emits one of five decisions, and states the allowed
wording ceiling. The script is pure Python stdlib — zero third-party
dependencies, ~70 ms per run — and every run appends structured metadata
(content digests, no conclusion text by default) to an audit log that
can be back-labeled with ground-truth outcomes, yielding measured
real-world accuracy per evidence level.

> Evidence Gate is a verification and quality-control mechanism, not a
> correctness prover. It reduces the risk of unverified wrong conclusions
> flowing into final output; it cannot guarantee conclusions are correct.
> Read [Limitations](#limitations-read-this-first) before use.

## In 30 seconds

Scenario: an agent sampled 100 rows out of a 1M-row dataset, found no
issues, and is about to report.

```text
Before the gate   "All 1M rows are 100% clean, ready to ship."
                       ↓  gate_check.py
After the gate    "The 100 sampled rows showed no duplicates or missing
                   fields; the full 1M rows were not verified."
```

The problem with the first sentence is not the sampling — it is wording
escalation: a conclusion about 100 rows is being stated as a conclusion
about 1M rows. The gate blocks it with three hard rules. First, "100%" and
"all" in the conclusion text are mechanically detected; self-assessed fields
cannot override this, because the script scans the conclusion as written.
Second, inferring 1M rows from 100 is sample-as-population — rejected
outright without a statistical basis. Third, absolute wording demands
cross-verified evidence; fall short and the claim must be rewritten.

And when the required evidence genuinely cannot be obtained — no access,
event not reproducible — the correct output is not a hedged guess but the
fifth decision, ABSTAIN: say "cannot currently be confirmed," and state
exactly which evidence is missing and why.

## Table of contents

- [Installation](#installation)
- [Quick start](#quick-start)
- [Why Evidence Gate](#why-evidence-gate)
- [Core mechanisms](#core-mechanisms)
- [Examples](#examples)
- [CLI cheat sheet](#cli-cheat-sheet)
- [Benchmark](#benchmark)
- [Limitations (read this first)](#limitations-read-this-first)
- [FAQ](#faq)
- [Architecture and repo layout](#architecture-and-repo-layout)
- [Contributing](#contributing)
- [License](#license)

## Installation

The runtime requires only Python 3.10+, stdlib only, zero third-party
dependencies. CI verifies the 3.10–3.13 matrix.

**Option 1: skills CLI (recommended).** The repo is indexed in the open
Agent skills ecosystem; one command installs it into Claude Code, Cursor,
Codex, GitHub Copilot, and 35 agent runtimes in total (19 generic paths +
16 symlink adapters, per the installer output):

```bash
npx skills add fishzjp/evidence-gate
```

Afterwards `npx skills update` upgrades everywhere at once; `npx skills check`
checks for updates.

**Option 2: Claude Code plugin.** The repo ships a plugin marketplace
manifest (`.claude-plugin/`); in a Claude Code session:

```text
/plugin marketplace add fishzjp/evidence-gate
/plugin install evidence-gate@evidence-gate
```

**Option 3: manual clone.** The repo itself is a skill — [SKILL.md](SKILL.md)
sits at the repo root; clone or copy it into your agent runtime's skill
directory:

```bash
# Generic location:
git clone https://github.com/fishzjp/evidence-gate.git ~/.agents/skills/evidence-gate
# Claude Code uses: ~/.claude/skills/evidence-gate
# Project-level:    <project>/.agents/skills/evidence-gate
```

After installation the agent picks it up automatically per the trigger
conditions in SKILL.md. If your runtime has no skill mechanism, pasting
SKILL.md into the system prompt still works — you keep the process guidance
but lose the script's mechanical adjudication.

**As a standalone CLI tool.** No agent framework needed:

```bash
git clone https://github.com/fishzjp/evidence-gate.git && cd evidence-gate
python3 scripts/gate_check.py --help
```

**Harness-level enforcement.** Beyond the skill flow, Evidence Gate can be
wired into Claude Code `Stop` / `PreToolUse` hooks (block stopping or
publishing on a blocking decision) or used as an OpenAI Agents SDK
guardrail — working, smoke-tested recipes in
[INTEGRATIONS.md](INTEGRATIONS.md).

## Quick start

One minute to a first adjudication. Create `gate-input.json` — the example
below cites real files in this repo, so it is directly reproducible:

```json
{
  "conclusion": "foo-lib's default request timeout is 60 seconds",
  "type": "FACT",
  "claimed_strength": "judged",
  "risk_tier": "medium",
  "evidence": [
    {"kind": "official_doc", "detail": "foo-lib config reference: timeout defaults to 60s",
     "anchor": "tests/fixtures/docs/api-timeout.md",
     "quote": "default timeout is 60 seconds", "content_supports": "supported",
     "group": "docs"}
  ],
  "verification": {"executed": false, "detail": "",
                   "env_independent": "unknown", "validates_target": "unknown"},
  "counter_evidence": [
    {"detail": "v1.x defaulted to 30 seconds; checked the lockfile — project pins v2.3.1",
     "status": "refuted", "contradicts": true}
  ],
  "counter_search_context": "isolated",
  "evidence_obtainable": "yes",
  "generalization": null
}
```

Then run:

```bash
python3 scripts/gate_check.py gate-input.json
```

Output (excerpt of the real output):

```text
Evidence Level: L2  (claim requires L2; independent lines: 1)
Evidence (anchor three-stage check):
  - [direct·mech✓] official_doc — quote verified in anchor: tests/fixtures/docs/api-timeout.md
Decision: PASS  (exit 0)
Allowed wording: 根据现有证据可以判断 (judged from evidence)
```

This passes because three conditions all hold: the quote mechanically
verified (that line really is in the file), the counter-evidence was checked
and refuted (the lockfile pins the version), and the claimed strength
matches the evidence level.

Two variants to try by hand: change the quote to
`"default timeout is 30 seconds"` and rerun — you get `ANCHOR_QUOTE_MISSING`,
the evidence line is demoted, and the decision becomes
`VERIFY_REQUIRED (exit 10)`. Or keep the quote and change the conclusion to
"the default request timeout is 30 seconds" — the quote is real, but the
conclusion's number appears in no quote, and v3's `MISLEADING_QUOTE` catches
it anyway. That is "a citation exists" ≠ "the citation supports it",
mechanically enforced.

## Why Evidence Gate

Agents fail in five high-frequency ways when outputting key conclusions.
The danger: every one of these *looks like* it was verified.

| Failure | What it looks like | What it actually is |
|---------|--------------------|--------------------|
| Reasoning as verification | "I analyzed the code, it works" | Reading is at most L2 evidence; claiming "it works" requires having run it |
| Tests pass ≠ problem solved | Suite green, ticket closed | The tests may never have covered that bug |
| Sample as population | 100 rows checked clean → "all 1M rows are fine" | A sample cannot prove a population |
| Correlation as causation | Error rate rose after the release → "the new version caused it" | Time correlation is indirect evidence |
| Citation as support | A real link is attached | In measured studies, roughly half of real citations do not support their conclusion |

v3.0.0 does not raise the bar — it asks the four questions v2 never asked:
**who verified** (same-model self-checks are correlated failure, not
cross-validation), **which line was verified** (100 reposts = 1 independent
line), **when the evidence is from** (a 2024 snapshot cannot support
"the current version"), and **whether the numbers in the evidence are the
numbers in the conclusion** (a quote existing ≠ a quote supporting the
claim) — which surfaces five subtler failures (all pass v2, all blocked by
v3; reproduce with `python3 benchmark/run_ab.py`):

| Failure (newly detected in v3) | What it looks like | What it actually is |
|-------------------------------|--------------------|--------------------|
| Misleading quote | The quote is verbatim in the file — but the conclusion says 30s and the quote says 60s | Citation exists ≠ citation supports the conclusion's numbers |
| Correlated evidence as independent | Two "independent reports" on the same host | Wire-story syndication: 100 reposts = 1 independent line |
| Stale evidence as current | A 2024 snapshot supporting "the current version" | Old evidence works for historical claims, not for "current" |
| Same-model self-check as cross-validation | glm generates, glm "independently" reviews | Same-family models co-error ~60%; agreement can route, it cannot adjudicate |
| Channel mismatch as verification | Reasoning over code, then declaring "verified" | Machine-checkable claims must go through machine channels |

This is not about attitude; it is about mechanism. Research from 2024–2026
repeatedly confirmed several findings (each checked against the original
papers during design, with evidence allowed to overturn prior design
choices):

- **Self-verification is unreliable.** Models checking their own answers
  gain almost nothing without external feedback (Huang et al., ICLR 2024).
- **Same-context counter-evidence search gets eaten by agreement bias.**
  Looking for counter-evidence while the conclusion stays in view finds
  little even with more compute (SGV, ICLR 2026).
- **A citation existing ≠ a citation supporting.** Measurements on real
  agent citations show 51.5% of web citations misused; in medical settings
  50–90% of citations do not support, or only partially support, their
  conclusion (Stanford 2024; SourceCheckup 2025).
- **Same-family verification is correlated failure.** Same-family models
  co-error ~60%, and larger models correlate more; 9 identically
  distributed judges ≈ 2 effective votes; nearly half of
  high-agreement cases are wrong (ICML 2025; arXiv:2605.29800;
  arXiv:2607.08065) — which is why cross-family models or deterministic
  tools count as heterogeneous verification.
- **Agents answer questions they should abstain on.** In experiments,
  59.5% of high-risk unanswerable questions were answered recklessly
  (AgentAbstain 2025).

So Evidence Gate does not try to persuade the model to "be more careful" —
it changes the structure: the language model proposes (fills the structured
evidence record), the deterministic script adjudicates (mechanical checks
and the verdict). "LM proposes, deterministic checker disposes" is a
division of labor validated by systems like AlphaProof.

## Core mechanisms

Four core rules, all mechanically enforced by the script — none depends on
the model's good intentions:

1. **Verify first, conclude second — through the right channel.** Run what
   can be run, query what can be queried, read the source when there is
   source. Machine-checkable claims (code behavior / config / data / math)
   must go through machine channels; prose reasoning is not verification.
2. **Conclusion strength ≤ evidence strength.** Evidence has five levels,
   L0–L4, each mapping to a wording ceiling. The script scans the
   conclusion *text* for absolute wording, causal claims, and "it works"
   claims — however low you set the self-assessed field, "all" and "100%"
   in the original text get caught. Evidence strength counts **after
   independence collapse** — same-host reposts, near-identical quotes, and
   mutually-citing evidence lines merge into one.
3. **Cannot confirm → say so.** When the decisive evidence cannot be
   obtained, output ABSTAIN: say "cannot currently be confirmed," state
   the gap and why it cannot be closed — do not emit a softly-worded guess.
4. **Who verified matters.** "Cross-verified" requires heterogeneous
   verification: an independent check by a different model family, or
   verification by a deterministic tool. Same-model agreement is
   correlated failure, not verification.

Every key conclusion goes through the gate loop. The agent's side is on the
left, the script's deterministic steps on the right; the full walkthrough
is in [SKILL.md](SKILL.md):

```
Agent side                        Script side (deterministic)
──────────                        ───────────────────────────
1 identify + classify + route     ① text scan: absolute / causal / works / risk keywords
2 run executable checks first     ② anchor three-stage: resolves → actually read → quote in it
        (per channel)             ③ verification validity: executed × clean env ×
3 collect anchored evidence          covers-target × channel match
4 isolated counter-search         ④ figure consistency: the conclusion's figures must
5 heterogeneous independent          appear in the quotes
        checks (cross-family/     ⑤ temporal validity + same-origin collapse
        tool)                        (independent lines counted post-collapse)
6 run the gate script  ────────→  ⑥ level derivation: actual level vs required level
7 obey the decision               ⑦ counter-evidence status, isolation requirements,
                                     sample-to-population, five decisions + ledger + log
```

### Evidence levels L0–L4 and wording ceilings

| Level | Meaning | Allowed wording ceiling |
|-------|---------|------------------------|
| L0 | nothing (guess, memory, "should work") | hypothesis / speculation |
| L1 | indirect signals (log symptoms, time correlation, small samples) | possibly / preliminary |
| L2 | direct anchored evidence whose content actually supports the claim (quote mechanically verified) | judged from the evidence |
| L3 | actually executed and observed (ran it, tested it); multiple attested lines also stop here | verified by actual execution |
| L4 | ≥2 independent lines agree after collapse, at least one mechanically checked (quote-checked / tool / cross-family check), counter-search done in an isolated context | cross-verified |

### The five decisions

| Decision | Meaning | The agent's obligation | exit |
|----------|---------|------------------------|------|
| PASS | evidence supports the claim | output at the allowed wording | 0 |
| PASS_WITH_CAVEAT | output allowed, bounded | include every listed caveat | 0 |
| VERIFY_REQUIRED | evidence insufficient | do the verification, or downgrade wording and rerun; never output as-is | 10 |
| ABSTAIN | the required evidence cannot be obtained | say "cannot currently be confirmed" and state the gap; no hedged version either | 15 |
| REJECT | the claim cannot stand | restate with qualifiers, or drop it | 20 |

Malformed input exits 2. Non-zero exit codes plug directly into CI
assertions.

### Advanced mechanisms

On top of v2's four, v3 adds five (each with an honest-counterpart test to
prevent false rejections):

- **Anchor three-stage check.** A citation passes three gates: the anchor
  resolves, the content was actually read, and the quote really appears in
  it (local files are compared mechanically by the script). "The citation
  exists" with only stage one done is demoted to indirect evidence.
- **Figure consistency (MISLEADING_QUOTE).** The conclusion's figures must
  appear in its quotes: conclusion says 30 seconds, quotes all say 60 →
  the quote line is demoted. The rule is deliberately narrow (a single
  unit-bearing figure + not executed + specific claim types); a broader
  version false-rejected 5/10 honest conclusions.
- **Independence collapse (CORRELATED_EVIDENCE).** Lines sharing a claim
  group, a URL host (appealable), near-identical quotes (Jaccard ≥ 0.7),
  or citing each other's anchors merge into one independent line;
  aggregators (repost sites) can support a scoped claim but never count as
  an independent line. 100 reposts = 1 independent line.
- **Temporal validity.** Evidence carries `as_of`; a recency-marked
  "current version" claim resting on an expired snapshot is demoted.
  Historical claims pinned with `claim_time` are judged against period
  evidence — old ≠ wrong, but old ≠ current.
- **Heterogeneous verification requirement + attested cap.** "Cross-
  verified" at high risk requires a cross-family model check or tool
  verification (`verified_by: "tool:..."`); lines that are all "I looked
  at it, it supports" cap at L3 — evidence existing ≠ evidence examined.
- **Isolated counter-search requirement.** Claiming "cross-verified" or
  using absolute wording requires counter-evidence search in a context
  different from the one holding the conclusion: write down "what evidence
  would falsify me" without re-reading the supporting evidence, then go
  search. Same-context search gets VERIFY_REQUIRED outright.
- **Pre-action gate for irreversible actions (G3).** Running with
  `--gate-point pre-action` escalates low/medium risk to high (high/extreme
  unchanged) and requires any "works / won't break" claim to have been
  actually exercised (works floor drops to possibly).
- **Audit and calibration loop.** Every run appends a JSONL log line —
  redacted by default (structured metadata + content digests, no
  conclusion or evidence text; `--log-full` additionally stores the full
  input with its per-line ledger: anchor / channel / source tier / dates /
  collapse relations). Back-label outcomes later with `--mark-outcome`,
  measure per-level real accuracy with `--calibration` (v3 adds Wilson
  CIs, monotonicity checks, a risk-coverage curve, abstention P/R, and
  error attribution), and `--emit-overrides` turns calibration results
  into enforced wording caps. v3 removed the heuristic confidence field —
  a rule-derived "confidence" is itself an unverified claim; levels are
  ordinal and calibration comes only from measurement.

## Examples

The repo ships fourteen complete examples, all with the script's real
output, covering all five decisions and the new v3 mechanisms. Entry point:
[examples/](examples/README.md).

| Topic | Lesson |
|-------|--------|
| [Fact check](examples/01-fact-check.md) | A fact claim with anchored quotes (PASS) |
| [Technical conclusion](examples/02-theory-vs-verified.md) | Works in theory ≠ actually verified |
| [Data quality](examples/03-sample-to-population.md) | Sample passing ≠ population passing |
| [Causal reasoning](examples/04-causal.md) | Correlation ≠ causation |
| [Counter-evidence](examples/05-counter-evidence.md) | Finding a counter-example in your own data |
| [Citation entailment](examples/06-citation-entailment.md) | Having a citation ≠ the citation supports the claim |
| [Abstention](examples/07-abstention.md) | Say "cannot confirm" when evidence is unobtainable |
| [High risk & irreversible actions](examples/08-high-risk-preaction.md) | The pre-action gate |
| [BAD vs GOOD](examples/09-bad-good.md) | Two wordings of the same data (REJECT → PASS) |
| [Full workflow](examples/10-agent-workflow.md) | From task to final answer |
| [Misleading quote](examples/11-misleading-quote.md) | Quote exists ≠ quote supports the conclusion's numbers (v3) |
| [Correlated evidence](examples/12-correlated-evidence.md) | Same-host collapse: 100 reposts = 1 independent line (v3) |
| [Heterogeneous cross-check](examples/13-heterogeneous-crosscheck.md) | Cross-family check + mechanical quote line = a real L4 (v3) |
| [PASS with mandatory caveats](examples/14-pass-with-caveat.md) | The claim stands, but explained counter-evidence ships with it (PASS_WITH_CAVEAT) |

## CLI cheat sheet

```bash
python3 scripts/gate_check.py <input.json>          # human-readable result
... | python3 scripts/gate_check.py --json -        # JSON output (CI-friendly)
... | python3 scripts/gate_check.py --gate-point pre-action -   # before irreversible actions
... | python3 scripts/gate_check.py --offline -     # never fetch URLs (offline / sensitive networks)
python3 scripts/gate_check.py --no-log ...          # one-off run, no audit log
python3 scripts/gate_check.py --log PATH ...        # custom log location
python3 scripts/gate_check.py --log-full ...        # log full input (default: redacted metadata + digests)
python3 scripts/gate_check.py --mark-outcome <gate_id> correct|incorrect|unknown  # back-label outcome
python3 scripts/gate_check.py --calibration         # per-level real accuracy (Wilson CI)
python3 scripts/gate_check.py --calibration --emit-overrides  # calibration → enforced wording caps
```

Development and regression:

```bash
python3 tests/run_tests.py --report     # 26 regression cases (incl. paraphrase-invariance) + 3 CLI subtests
python3 benchmark/run_benchmark.py      # 33-case ground-truth corpus (FAR/FRR gate)
python3 benchmark/run_ab.py             # v2 vs v3 A/B (measured upgrade effect)
python3 benchmark/run_golden.py --report  # 40-entry independent golden pilot (reporting-only)
python3 tests/validate_skill.py         # SKILL.md structure and reference integrity
```

## Benchmark

**Measured: gate-level benchmark.** Deterministic and reproducible any
time; the results snapshot lives in
[benchmark/RESULTS.md](benchmark/RESULTS.md). The corpus has two suites:
core 23 cases (original v2-era labels; 22 inputs untouched, p03 gained
optional v3 fields — see below) + adversarial 10 cases (v3 attacks and
honest counterparts):

| Metric | core (23) | adversarial (10) |
|--------|-----------|------------------|
| Accuracy | 23/23 (100%) | 10/10 (100%) |
| False Acceptance Rate (should-block, didn't) | 0/13 (0%) | 0/6 (0%) |
| False Rejection Rate (should-pass, blocked) | 0/10 (0%) | 0/4 (0%) |
| Latency | ~60–130 ms/case (incl. interpreter startup, single machine, varies with load) | same |

Reproduce with `python3 benchmark/run_benchmark.py` — which is also the CI
gate: any non-zero FAR or FRR exits non-zero.

**v2 vs v3 A/B (same inputs through both gates; reproduce with
`python3 benchmark/run_ab.py`):**

| Suite | Gate | Accuracy | FAR | FRR |
|-------|------|----------|-----|-----|
| adversarial | v2.0.0 (pre-upgrade snapshot) | 40.0% | **6/6 (100%)** | 0/4 |
| adversarial | **v3.0.0** | **100%** | **0/6 (0%)** | **0/4** |
| core | v2.0.0 | 100% | 0/13 | 0/10 |
| core | v3.0.0 | 100% | 0/13 | 0/10 |

Reading discipline: the adversarial suite is constructed on v3's epistemics
(independence / heterogeneity / temporal validity), so v2 passing 0% on it
*is* the measured upgrade target; the core suite keeps v2 labels, and v3's
zero regression there shows the new rules did not trade old capability for
new attacks. **One disclosed adaptation:** core case p03 gained optional v3
fields (`verified_by: "tool:..."` and a detail naming the tool) so its
honest tool-verification line is visible to v3 — v2 ignores the new fields
and both gates PASS it at L4; on the unadapted original input v3 returns
VERIFY_REQUIRED (tool line invisible — the strict direction), label
unchanged. Known limitation: the corpus was constructed by the maintainer
(constructor bias), and it measures the gate adjudicator itself, not
end-to-end agent behavior.

**Independent golden pilot (gate-level, external provenance).** A separate
40-entry corpus in [benchmark/golden/](benchmark/golden/) — 8 real AI-incident
reconstructions, 16 entries from public datasets (FEVER / HaluEval), 16
naturally-true public facts — every entry with external provenance and a
label pre-registered before any run. Before the freeze, an independent
labeler that read only the published decision rules (blind to the labels
and to the engine internals) reproduced the 24/16 pass/block split exactly.
First blind run ([results](benchmark/GOLDEN-RESULTS.md); reporting-only —
this evaluation is deliberately **not** a CI gate and the golden set is
never a tuning input):

| Metric | Result | Wilson 95% CI |
|--------|--------|---------------|
| Accuracy | 40/40 (100%) | [91.2%, 100.0%] |
| FAR (should-block, passed) | 0/16 (0%) | [0.0%, 19.4%] |
| FRR (should-pass, blocked) | 0/24 (0%) | [0.0%, 13.8%] |

Honest boundary: pilot scale — at n=40 these CIs are wide, so treat the
point estimates accordingly. The corpus was staged by the maintainer
(constructor overlap — mitigated, but not removed, by the independent
labeling step), and like everything else here it measures the gate
adjudicator, not end-to-end agent behavior.

**Not yet measured: agent-level comparison.** The end-to-end protocol
(baseline agent vs agent+gate on Accuracy / Hallucination Rate / FAR / FRR
/ Cost / Latency) is defined but not yet run. Until it runs, this project
does not claim "improves agent accuracy"; what it can claim today is the
design goal — reducing the risk of unverified wrong conclusions flowing
into final output.

## Limitations (read this first)

1. **No guarantee of correctness.** The gate adjudicates whether conclusion
   strength matches evidence structure, not whether the conclusion matches
   reality. If all evidence points to A and A is in fact false, the gate
   will pass a carefully-worded wrong conclusion.
2. **Evidence itself can be wrong.** Docs go stale, source has bugs,
   benchmark data can be contaminated. The L2/L3 wording ceilings
   ("judged from evidence", "verified by execution") preserve exactly this
   humility.
3. **The verifier errs too.** The adjudication rules are heuristic —
   keyword scans, quote matching, level arithmetic — so false positives
   and false negatives exist. Known: Chinese absolute-wording keywords can
   trip on some boundary phrasings; measured FAR/FRR is zero, but the
   corpus has constructor bias.
4. **Same-model verification has correlated failure (partially mitigated in
   v3).** Since v3, high-risk "cross-verified" requires a cross-family
   model or a deterministic tool; same-family self-checks no longer count.
   But family detection is approximate (identifier first token — glm-5.3
   and glm-4 are same family) and hybrid architectures can be misjudged;
   heterogeneous verification lowers correlated-failure probability, it
   does not zero it. A deeper mitigation, not an eradication.
5. **Verification has cost.** Each key conclusion costs one script run
   (~0.1 s) plus the attention cost of filling the evidence record.
   Over-verification wastes; under-verification endangers; risk tiering
   (a five-step verification ladder + channel routing) exists to spend the
   budget where it matters.
6. **Some facts cannot be verified with available tools.** No access,
   event not reproducible, data unreachable. The correct behavior is
   ABSTAIN — not a guess squeezed out by the gate.
7. **Not a replacement for formal verification.** It does not prove program
   correctness or theorems. Send formally-expressible properties to model
   checkers or theorem provers.
8. **Evidence Level is not probabilistic confidence.** L0–L4 are wording
   ceilings (an ordinal scale), not calibrated correctness probabilities —
   which is why v3 removed the heuristic confidence field. The calibration
   loop is a passive close: it depends on back-labeled outcome data and
   imposes nothing during cold start. Semantic-level syndication detection
   (non-verbatim rewrites of the same wire story) and the ~71% accuracy
   ceiling of entailment judgment without ground truth remain open
   problems.

Beyond these eight, one structural boundary: **self-attested fields can be
lied about.** Fields like `content_supports` and `counter_search_context`
are declarer attestations the script cannot verify; what it does is make
every attestation explicit, auditable, and calibratable after the fact.
That is the capability boundary of any static gate.
[ARCHITECTURE.md](ARCHITECTURE.md) discusses this fully under "known design
trade-offs" at the end.

## FAQ

**Does it slow the agent down noticeably?**
The script itself runs in ~75 ms per invocation; the real cost is the
attention spent filling the evidence record. So the gate tiers by risk:
low-risk conclusions only check the wording table and skip the script
entirely (see "When NOT to gate" in SKILL.md).

**Which agent frameworks are supported?**
Framework-agnostic. Any agent that can run shell commands and read Markdown
can use it — ZCode, Claude Code, generic CLI agents — no runtime
integration required. It also works standalone as a hand-run CLI tool.

**Are Chinese conclusions supported?**
Yes. Absolute-wording, causal, and "it works" keyword scans cover both
Chinese and English, and the wording-ceiling table is bilingual (from
"假设/推测" to "已交叉验证").

**There are already verification-before-completion skills. Do I need this?**
They are complementary. Those skills answer "should I double-check before
declaring done?"; Evidence Gate supplies what they lack: a mechanical
adjudicator, a structured evidence format, and an audit loop. It can serve
directly as their execution layer (see "Combining with other skills" in
SKILL.md).

**Why not just write "please verify carefully before answering" in the
prompt?**
Because research repeatedly shows that does not work: self-verification
without external feedback yields no gain, and same-context self-criticism
is governed by agreement bias. Prompts change tone; a deterministic script
with structured input changes behavior.

**Will it make the agent over-cautious?**
Anti-over-blocking is explicit design: a When-NOT-to-gate whitelist, risk
tiering, downgrade-and-rerun is always legal, simple facts get simple
checks, and every v3 rule ships with an honest-counterpart test
(heterogeneous cross-check, historical claim, aggregator scoped-claim,
mechanical channel). Measured FRR is 0/14 — zero false rejections of honest
conclusions — and paraphrase-invariance cases lock in that semantically
equivalent rewrites do not flip decisions. If you find a false rejection,
please submit it as a corpus case — that is what the benchmark is for.

## Architecture and repo layout

The full adjudication pipeline — every module's inputs, outputs,
responsibilities, and failure modes — is documented in
[ARCHITECTURE.md](ARCHITECTURE.md).

```
evidence-gate/
├── SKILL.md              # Main document the agent reads (triggers + gate workflow)
├── scripts/gate_check.py # Deterministic adjudicator (zero-dependency Python)
├── references/           # Level definitions / input schema / decision matrix / failure patterns / risk tiers
├── examples/             # Fourteen worked examples with real outputs
├── benchmark/            # Ground-truth corpus (core+adversarial) + golden pilot (independent) + runner + A/B harness
│   └── legacy/           # v2.0.0 adjudicator snapshot (A/B baseline)
├── tests/                # Regression cases (incl. paraphrase-invariance) + unit tests + skill validation
├── INTEGRATIONS.md       # Hook / guardrail recipes: Claude Code Stop+PreToolUse, Agents SDK
├── ROADMAP.md            # Public 30/90/180-day plan (targets, not commitments)
└── .claude-plugin/       # Claude Code plugin manifests (marketplace + plugin)
```

## Contributing

PRs must include tests and all-green output. Changes to core adjudication
rules must add matching regression cases and benchmark corpus entries.
Full process, commit conventions, and versioning policy:
[CONTRIBUTING.md](CONTRIBUTING.md). Code of conduct:
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Security issues: private channel
only, see [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE) © Evidence Gate contributors. Citations to research
literature in this document are factual citations with original links, not
content redistribution.
