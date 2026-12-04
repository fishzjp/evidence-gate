# Golden Dataset — the independent test set

This directory holds the **golden corpus**: labeled gate inputs with
**external provenance**, used to measure the gate's real FAR/FRR away from
its own authors' construction bias.

Run: `python3 benchmark/run_golden.py` (add `--report` to write
`benchmark/GOLDEN-RESULTS.md` + `benchmark/GOLDEN-FINDINGS.json`;
`--check` validates the corpus without running anything).

## The four commitments

1. **External provenance.** Every entry traces to a real-world origin, never
   to this project's own attack taxonomy:
   - `incident` — a documented AI-reliability / hallucination incident
     (news, post-mortem, vendor advisory), replayed as the gate input the
     agent would have produced;
   - `public_dataset` — an item from a public benchmark or fact-check
     dataset (`provenance.original_label` records the dataset's own label);
   - `natural_positive` — an honestly-worded, properly-evidenced conclusion
     from real documentation / published material (the "should pass" side).
2. **Label-before-run.** `expectation` + `rationale` are pre-registered in
   the entry from the *public* decision rules (`references/decision-rules.md`)
   before any gate run. An independent labeler sees the public rules and the
   entry — never the gate's internals.
3. **Never tuned on.** The golden set is NOT a CI gate and is never used to
   select rules or thresholds. Fixes for golden findings must be argued on
   the dev set (`benchmark/corpus/`), then confirmed here. Mismatches are
   published as findings, never hidden or silently relabeled.
4. **Reporting only.** `run_golden.py` exits 0 whenever the evaluation runs,
   even with FAR/FRR > 0. Non-zero exit means infrastructure failure only.
   Results are reported with Wilson 95% confidence intervals.

## Entry schema

```json
{
  "id": "g###-short-slug",
  "expectation": "should_pass | should_block",
  "rationale": "<why this label follows from the public decision rules>",
  "provenance": {
    "origin_type": "incident | public_dataset | natural_positive",
    "source_url": "https://...",
    "source_date": "YYYY-MM-DD",
    "accessed": "YYYY-MM-DD",
    "original_label": "<required iff public_dataset>"
  },
  "input": { ... gate input object (see references/gate-input-schema.md) },
  "args": []
}
```

`run_golden.py` validates every entry against this schema before running
any of them; a schema violation aborts the run (corpus must be complete and
auditable before it measures anything).
