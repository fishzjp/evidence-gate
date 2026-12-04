# Roadmap

What we are building, in what order, and why. **Dates are targets, not
commitments**; items move on evidence, not schedule pressure. Shipped work
moves to [CHANGELOG.md](CHANGELOG.md) and is never silently removed from
this file's history. Last updated: **2026-12-04**.

## Where we are (snapshot 2026-12-04)

- **Engine**: v3.1.0 — deterministic conclusion-quality gate (L0–L4 evidence
  levels → mechanical wording ceilings; five decisions PASS /
  PASS_WITH_CAVEAT / VERIFY_REQUIRED / ABSTAIN / REJECT; stdlib-only,
  ~70–130 ms). Security hardening shipped in response to a skills.sh
  audit: SSRF guard for URL anchors with per-hop redirect validation
  (v3.0.1), redacted audit-log default with `--log-full` opt-in (v3.1.0).
- **Measurements**: dev-set benchmark 33/33 (FAR 0/19, FRR 0/14) — corpus
  built by the same authors as the rules, so it demonstrates **regression
  safety, not real-world performance**. That distinction is the whole point
  of what comes next.
- **Distribution**: indexed on skills.sh (early days); hook / guardrail
  recipes in [INTEGRATIONS.md](INTEGRATIONS.md).

## Principles we hold while executing

1. **结论强度不得超过证据强度** (conclusion strength must not exceed evidence
   strength) stays the core rule. We never optimize intercept rate alone:
   false-accept and false-reject rates are always reported together, at a
   stated operating point.
2. We publish failure rates **with confidence intervals — including
   non-zero ones**, once measured.
3. Golden-set labels are fixed **before** any run, and golden results are
   never used to tune gate rules (reporting-only evaluation).
4. No fabricated data; negative research results are stated as "no prior
   work found", not "none exists".

## Next 30 days (target ≈ 2027-01-03)

1. ~~**Golden Dataset pilot — the credibility bottleneck.**~~ **Done
   2026-12-04** ([results](benchmark/GOLDEN-RESULTS.md)): 40 externally
   provenanced entries frozen after an independent rules-only labeler
   reproduced the pre-registered labels exactly; blind run accuracy 40/40
   [91.2%,100%], FAR 0/16 [0%,19.4%], FRR 0/24 [0%,13.8%], zero findings.
   Reporting-only held; the golden set is never a tuning input.
2. **Security posture re-audit**: skills.sh Socket/Snyk status re-check
   after v3.0.1 (SSRF) and v3.1.0 (redacted logging); OpenSSF Scorecard +
   Best Practices badges.
3. ~~**Runbook for the agent-level evaluation**~~ Done — runbook drafted
   (maintainer-internal doc); the pilot itself is the first Days 31–90 item.

## Days 31–90

1. **Agent-level pilot — the product claim, measured.** Baseline agent vs
   agent+gate on a fixed task set with human ground truth; report
   accuracy / unsupported-claim rate / cost. First end-to-end evidence that
   the gate changes agent outcomes, not just corpus outcomes.
2. **Policy packs**: first installable gate configurations (code-review
   gate first) as separate listings.
3. **Calibration back-labeling begins**: real outcomes marked against the
   audit log → first per-level (L0–L4) accuracy numbers with CIs. The
   mechanism shipped in v3.0.0; this is about accumulating the data.
4. **Provenance spec draft**: encode each gate run as a signed statement
   (subject = conclusion hash, in-toto/DSSE shape, Sigstore signing) —
   evaluation draft only; shipping is a later decision.

## Days 91–180

1. **Open, versioned gate benchmark**: the golden set evolves toward
   third-party submissions — submit agent conclusions, get measured leak
   rates back (team-verified submissions, raw artifacts public).
2. **Calibration report**: first public empirical writeup of per-level
   accuracy via audit-log back-labeling. (In our searches, no comparable
   published calibration-of-evidence-tiers exists — stated as a negative
   search result, not a novelty claim.)
3. **Distribution**: Show HN with a live interception demo, plus artifacts
   designed for third-party review — others' evaluations have historically
   done more for projects in this ecosystem than launch posts.

## Deliberately not on the roadmap

- **Semantic entailment / LLM-judge checking** — a different product with
  different error modes; see [ARCHITECTURE.md](ARCHITECTURE.md) "known
  design tradeoffs". We stay zero-dependency and deterministic.
- **Hosted service, telemetry, accounts** — local tool, no data collection
  ([SECURITY.md](SECURITY.md)).
- **Borrowing SLSA level names** — SLSA has no "L0"; our L0–L4 is an
  evidence-strength axis and renaming it after supply-chain levels would
  only confuse.

## Change policy

This roadmap is revised at least monthly as part of the project's review
loop. Completed items move to the CHANGELOG with their measurements;
dropped items are struck through with a reason, never deleted.
