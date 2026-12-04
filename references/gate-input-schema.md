# Gate input schema — full field rules

Progressive-disclosure companion to `SKILL.md` ("Gate input" section holds
the digest; this file holds the per-field rules the script enforces). Fill
the input as a skeptical reviewer would, not as the claim's author: the
script mechanically verifies what it can (quote-in-file, absolute-wording
scan, works-claims, strength arithmetic) and turns the rest into explicit,
reviewable attestation. You can still fabricate a quote for a real file you
never opened, or write `content_supports: supported` without reading — the
gate's value is that the lie becomes explicit and auditable, and the
calibration loop catches systematically over-optimistic attestation later.

## CLI invocation

```bash
python3 scripts/gate_check.py gate-input.json     # human-readable
... | python3 scripts/gate_check.py --json -      # machine-readable
--gate-point pre-action                           # before irreversible actions
--offline                                         # never fetch URL anchors
                                                  # (unfetchable URLs take the
                                                  # attested/unresolved path;
                                                  # deterministic, CI-safe)
--no-log                                          # skip audit log (ephemeral)
--log <path>                                      # per-project log location
--log-full                                        # store full conclusion/input in the
                                                  # log (default: redacted metadata
                                                  # + digests only)
--mark-outcome <gate_id> correct|incorrect|unknown
--calibration                                     # per-level accuracy table
```

## Top-level fields

| Field | Values / rules |
|-------|----------------|
| `conclusion` | the exact text you are about to output. The script scans THIS text — absolute wording here escalates `claimed_strength` regardless of what the field claims. |
| `type` | `FACT` (needs a source) / `INFERENCE` (needs a logic chain) / `HYPOTHESIS` (must be labeled as such) / `RECOMMENDATION` (needs stated basis and conditions) / `EXPERIMENT_RESULT` (needs actual execution). Type sets a minimum strength floor (FACT ≥ L2, EXPERIMENT_RESULT ≥ L3). |
| `claimed_strength` | what your draft wording actually asserts: `hypothesis \| possibly \| likely \| judged \| verified \| cross_verified`. Auto-escalates to `absolute` if the conclusion text contains absolute wording — claim "judged" all you like, “全部/100%” will be caught. |
| `risk_tier` | `low \| medium \| high \| extreme` — drives required depth and the cross-family requirement (see `risk-tiers.md`). |
| `generator` | model identity that produced the conclusion (family = first alpha token, e.g. `zai/GLM-5.3` → `glm`). Compared against independent checks' families. |
| `claim_class` | `code_behavior \| config \| data \| math` = machine-checkable. At `verified`+ these REQUIRE a mechanical channel. Other values route to the generic channel. |
| `claim_time` | date the claim is about (historical claims). Historical claims are judged against period evidence — old ≠ wrong. |
| `counter_search_context` | `isolated` (falsifiers derived before re-examining support, searched in a fresh context) or `same` (searched where the conclusion was already in view). Strong claims (cross_verified, absolutes) or empty counters with high/extreme risk REQUIRE `isolated`; `same` → VERIFY_REQUIRED. |
| `evidence_obtainable` | `yes \| no \| unknown`. `no` → ABSTAIN (a hedge implies you could know). |
| `unobtainable_reason` | with `no`: `no_access \| nonexistent \| unreproducible \| undecidable` — refusals are auditable and classifiable, not a shrug. |
| `generalization` | set whenever you infer from a sample to a population (`sample_size`, `population_size`, `statistical_basis`). Without statistical basis, universal claims are REJECTed. |

## `evidence[]` items

| Field | Values / rules |
|-------|----------------|
| `kind` | direct: `official_doc, source_code, config, data, log, test_result, sample`; indirect: `observation, time_correlation, memory, assumption, anecdote`. `memory` and `assumption` are NOT evidence (L0). |
| `anchor` + `quote` | three-stage check for direct evidence: (a) anchor resolves, (b) content actually read, (c) quote found in it. Local file: the script opens it and verifies the quote appears in it; missing/contradicted quote downgrades direct→indirect. **The quote must also carry the conclusion's numbers** — a conclusion claiming "30 秒" whose quotes all say "60 seconds" trips MISLEADING_QUOTE. An anchor you never resolved is not an anchor. |
| `content_supports` | `supported \| unsupported \| partial` — your attestation that you read the content AND it supports the claim. `unsupported` auto-injects contradicting counter-evidence. |
| `group` | independence group: two items from the same tool/run/repo are one group. The script additionally collapses lines sharing a URL host, near-identical quotes (Jaccard ≥ 0.7), a declared group, or citing each other's anchors — syndicated reposts are one source, not N (CORRELATED_EVIDENCE). |
| `same_host_independent` | attestation pair flag for two genuinely independent lines on the same host. |
| `as_of` / `until` | provenance dates. Evidence expired `until` a date before the claim, or a recency-marked "当前/最新" claim resting on evidence older than `freshness_days` (default 365), is demoted to indirect (TEMPORAL_STALE / TEMPORAL_SUPERSEDED). |
| `source_tier` | `primary \| secondary \| aggregator \| unknown`. Aggregators/repost mills support a scoped "据转载报道" claim at L2 but never count as an independent verification line. |
| `verified_by` | `"self" \| "tool:NAME" \| "agent:ID"`: who mechanically verified this line. A `tool:` attribution counts as a heterogeneous hard channel (deterministic tools share no LLM prior). |

## `verification` object

| Field | Values / rules |
|-------|----------------|
| `executed` | true ONLY if you actually ran something and observed the result. `verified`+ strength without valid execution = FAKE_VERIFICATION → REJECT. |
| `channel` | `execution \| test \| assertion \| formal_proof \| statistical` are mechanical; `reasoning`/reading voids verification for machine-checkable `claim_class` (CHANNEL_MISMATCH → REJECT). |
| `env_independent` | `false` when the environment could be contaminated (golden patch baked in, cache shared with dev); contaminated results count as nothing. |
| `validates_target` | `false`/`unknown` when tests pass but you haven't confirmed they cover the claimed problem. |

## `independent_checks[]` and `counter_evidence[]`

- `independent_checks[]` — each: `by` (model/tool identity), `channel`,
  `agree`, `context` (`isolated` required for it to count on strong claims),
  `detail`. For high/extreme `verified`/`cross_verified` claims, at least one
  CROSS-FAMILY agreeing isolated check (or a `tool:`-verified line) is
  required; same-family checks are flagged SAME_MODEL_VERIFIER and do NOT
  count. An isolated check that DISAGREES blocks from any family
  (INDEPENDENT_DISAGREEMENT).
- `counter_evidence[]` — each: `detail`, `status` (`unaddressed \| explained
  \| refuted`), `contradicts` (true for direct contradictions: a
  counter-example, an official doc saying otherwise). The field must exist —
  an empty list because you didn't look is itself a failure mode.

## Example input

See `SKILL.md` for the complete annotated example, and `examples/` for 14
worked inputs with real outputs covering every decision class.
