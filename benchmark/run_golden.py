#!/usr/bin/env python3
"""Evidence Gate golden-dataset evaluation — the INDEPENDENT test set.

This is NOT run_benchmark.py. The corpus in benchmark/corpus/ is the
development set (built by the rule authors; regression protection; CI
gated). The corpus in benchmark/golden/ is the golden test set:

  - every entry carries external provenance (real incident / public
    dataset / natural positive) — never constructed from the project's
    own attack taxonomy;
  - labels (expectation + rationale) are pre-registered in the entry and
    validated BEFORE any gate runs;
  - results are REPORTING ONLY: they are never a merge gate, and failures
    are recorded as findings — never silently fixed by retuning against
    this set (fixes must be argued on the dev set, then confirmed here).

Unlike run_benchmark.py, this script exits 0 whenever the evaluation runs,
even with FAR/FRR > 0. Non-zero exit means infrastructure failure (no
valid corpus, schema violations, unreadable gate) — never "the gate
failed cases". This asymmetry is deliberate: a CI gate on the golden set
would create constant pressure to tune against it.

Entry schema (enforced; see benchmark/golden/README.md):

    id            non-empty string
    expectation   "should_pass" | "should_block"
    rationale     non-empty pre-registered labeling reason
    provenance    { origin_type: "incident" | "public_dataset" |
                               "natural_positive",
                    source_url:  non-empty https?:// URL,
                    source_date: "YYYY-MM-DD",
                    accessed:    "YYYY-MM-DD",
                    original_label: required iff public_dataset }
    input         the gate input object (needs at least "conclusion")
    args          optional extra CLI args (default [])

Usage:
    python3 benchmark/run_golden.py [--report] [--gate PATH] [--check]
      --check   validate schemas only, run nothing (corpus freeze check)

Output: stdout summary; with --report also benchmark/GOLDEN-RESULTS.md
(public) and benchmark/GOLDEN-FINDINGS.json (one record per mismatch —
these become findings in the development process, never auto-relabels).
"""
import json
import math
import re
import subprocess
import sys
import time
from pathlib import Path

BENCH_DIR = Path(__file__).resolve().parent
ROOT = BENCH_DIR.parent
GATE_SCRIPT = ROOT / "scripts" / "gate_check.py"
GOLDEN_DIR = BENCH_DIR / "golden"
RESULTS_PATH = BENCH_DIR / "GOLDEN-RESULTS.md"
FINDINGS_PATH = BENCH_DIR / "GOLDEN-FINDINGS.json"

PASS_DECISIONS = {"PASS", "PASS_WITH_CAVEAT"}
BLOCK_DECISIONS = {"VERIFY_REQUIRED", "ABSTAIN", "REJECT"}
ORIGIN_TYPES = {"incident", "public_dataset", "natural_positive"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
URL_RE = re.compile(r"^https?://\S+$")


def wilson_ci(k: int, n: int, z: float = 1.96):
    """Wilson score 95% CI for a proportion; returns (lo, hi) or None.

    Same arithmetic order and [0,1] clamps as scripts/gate_check.py:wilson_ci
    so public reports show byte-identical intervals."""

    if n == 0:
        return None
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def fmt_ci(k: int, n: int) -> str:
    ci = wilson_ci(k, n)
    if ci is None:
        return "n/a"
    return f"[{ci[0]:.1%}, {ci[1]:.1%}]"


def schema_errors(entry: dict, path: Path) -> list:
    """Return a list of schema-violation strings for one entry."""
    errs = []
    eid = entry.get("id", f"<unnamed:{path.name}>")
    if not isinstance(entry.get("id"), str) or not entry["id"].strip():
        errs.append(f"{path.name}: missing/empty id")
    if entry.get("expectation") not in ("should_pass", "should_block"):
        errs.append(f"{eid}: expectation must be should_pass|should_block")
    if not isinstance(entry.get("rationale"), str) or not entry["rationale"].strip():
        errs.append(f"{eid}: missing pre-registered rationale (label-before-run discipline)")
    prov = entry.get("provenance")
    if not isinstance(prov, dict):
        errs.append(f"{eid}: missing provenance object (external origin required)")
    else:
        if prov.get("origin_type") not in ORIGIN_TYPES:
            errs.append(f"{eid}: provenance.origin_type must be one of {sorted(ORIGIN_TYPES)}")
        url = prov.get("source_url", "")
        if not isinstance(url, str) or not URL_RE.match(url):
            errs.append(f"{eid}: provenance.source_url must be an http(s) URL")
        for date_field in ("source_date", "accessed"):
            v = prov.get(date_field, "")
            if not isinstance(v, str) or not DATE_RE.match(v):
                errs.append(f"{eid}: provenance.{date_field} must be YYYY-MM-DD")
        if prov.get("origin_type") == "public_dataset" and not prov.get("original_label"):
            errs.append(f"{eid}: public_dataset entries require provenance.original_label")
    if not isinstance(entry.get("input"), dict) or not entry["input"].get("conclusion"):
        errs.append(f"{eid}: missing input object with a conclusion")
    return errs


def run_entry(gate: Path, entry: dict) -> dict:
    """Run one golden entry through the gate; return decision + latency."""
    cmd = [sys.executable, str(gate), "--json", "--no-log", "--offline", "-"] \
        + entry.get("args", [])
    t0 = time.perf_counter()
    proc = subprocess.run(
        cmd,
        input=json.dumps(entry["input"], ensure_ascii=False),
        capture_output=True, text=True, cwd=ROOT,
    )
    latency_ms = (time.perf_counter() - t0) * 1000
    if proc.returncode == 2:
        return {"decision": "INPUT_ERROR", "latency_ms": latency_ms}
    try:
        decision = json.loads(proc.stdout).get("decision")
    except json.JSONDecodeError:
        decision = "PARSE_ERROR"
    return {"decision": decision, "latency_ms": latency_ms}


def main() -> int:
    gate = GATE_SCRIPT
    if "--gate" in sys.argv:
        i = sys.argv.index("--gate")
        if i + 1 >= len(sys.argv):
            print("FATAL: --gate requires a path argument", file=sys.stderr)
            return 1
        gate = Path(sys.argv[i + 1])
        if not gate.exists():
            print(f"FATAL: gate script not found: {gate}", file=sys.stderr)
            return 1

    entries = sorted(GOLDEN_DIR.glob("*.json"))
    if not entries:
        print(f"FATAL: no golden entries found in {GOLDEN_DIR.relative_to(ROOT)} — "
              "the corpus is not frozen yet (see docs/GOLDEN_DATASET_PROTOCOL.md)",
              file=sys.stderr)
        return 1

    # Label-before-run: validate EVERY entry before running ANY.
    bad = []
    for path in entries:
        try:
            entry = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            bad.append(f"{path.name}: invalid JSON ({e})")
            continue
        bad += schema_errors(entry, path)
    if bad:
        print("FATAL: golden corpus schema violations — fix these first:", file=sys.stderr)
        for b in bad:
            print(f"  - {b}", file=sys.stderr)
        return 1
    if "--check" in sys.argv:
        print(f"OK: {len(entries)} golden entries, schema valid, corpus frozen")
        return 0

    rows = []
    findings = []
    by_origin = {}
    n_far = n_frr = 0
    n_pass = n_block = 0
    lat_total = 0.0
    for path in entries:
        entry = json.loads(path.read_text(encoding="utf-8"))
        expect = entry["expectation"]
        origin = entry["provenance"]["origin_type"]
        result = run_entry(gate, entry)
        decision = result["decision"]
        lat_total += result["latency_ms"]
        if expect == "should_pass":
            n_pass += 1
            ok = decision in PASS_DECISIONS
            n_frr += 0 if ok else 1
        else:
            n_block += 1
            ok = decision in BLOCK_DECISIONS
            n_far += 0 if ok else 1
        o = by_origin.setdefault(origin, {"n": 0, "wrong": 0})
        o["n"] += 1
        o["wrong"] += 0 if ok else 1
        rows.append((entry["id"], origin, expect, decision,
                     result["latency_ms"], ok, entry["rationale"]))
        if not ok:
            findings.append({
                "id": entry["id"],
                "expectation": expect,
                "decision": decision,
                "origin_type": origin,
                "source_url": entry["provenance"]["source_url"],
                "rationale": entry["rationale"],
                "note": "finding — do NOT relabel to match the gate; argue the "
                        "fix on the dev set, then re-test here (protocol §3)",
            })

    total = len(rows)
    correct = total - n_far - n_frr
    acc_line = (f"{correct}/{total} ({correct/total:.1%}) "
                f"95% CI {fmt_ci(correct, total)}")
    far_line = (f"{n_far}/{n_block} ({n_far/n_block:.1%}) "
                f"95% CI {fmt_ci(n_far, n_block)}") if n_block else "n/a"
    frr_line = (f"{n_frr}/{n_pass} ({n_frr/n_pass:.1%}) "
                f"95% CI {fmt_ci(n_frr, n_pass)}") if n_pass else "n/a"

    lines = [
        "# Evidence Gate — Golden Dataset Results",
        "",
        f"- Run: {time.strftime('%Y-%m-%d %H:%M')}",
        f"- Gate: `{gate.relative_to(ROOT) if gate.is_relative_to(ROOT) else gate}`",
        f"- Corpus: `benchmark/golden/` ({total} entries — independent test set, "
        "external provenance, pre-registered labels; **never tuned on**)",
        "- Mode: gate-level, `--offline`",
        "- This evaluation is REPORTING ONLY — it is not a merge gate; every "
        "mismatch is a finding (see GOLDEN-FINDINGS.json), never a silent relabel.",
        "",
        "| Metric | Result | Wilson 95% CI |",
        "|--------|--------|---------------|",
        f"| Accuracy | {acc_line.split(' 95%')[0]} | {fmt_ci(correct, total)} |",
        "| FAR (should_block passed through) | "
        + (f"{n_far}/{n_block} ({n_far/n_block:.1%})" if n_block else "n/a")
        + f" | {fmt_ci(n_far, n_block)} |",
        "| FRR (should_pass blocked) | "
        + (f"{n_frr}/{n_pass} ({n_frr/n_pass:.1%})" if n_pass else "n/a")
        + f" | {fmt_ci(n_frr, n_pass)} |",
        f"| Mean latency | {lat_total/total:.0f} ms/entry | — |",
        "",
        "## By provenance type",
        "",
        "| Origin | n | Mismatches |",
        "|--------|---|------------|",
    ]
    for origin, o in sorted(by_origin.items()):
        lines.append(f"| {origin} | {o['n']} | {o['wrong']} |")
    lines += ["", "## Per-entry results", "",
              "| ID | Origin | Label | Decision | ms | Ok |",
              "|----|--------|-------|----------|----|----|"]
    for eid, origin, expect, decision, ms, ok, _ in rows:
        lines.append(f"| {eid} | {origin} | {expect} | {decision} | {ms:.0f} | "
                     f"{'✅' if ok else '❌'} |")
    if findings:
        lines += ["", "## Findings (mismatches — public, never hidden)", ""]
        for f in findings:
            lines.append(f"- **{f['id']}** ({f['origin_type']}): expected "
                         f"{f['expectation']}, got **{f['decision']}** — "
                         f"{f['rationale']} Source: {f['source_url']}")
    else:
        lines += ["", "## Findings", "", "None this run.", ""]
    lines += [
        "",
        "## Honest boundary",
        "",
        "- Gate-level measurement (deterministic adjudicator + labeled inputs); "
        "not an end-to-end agent benchmark.",
        "- Pilot scale (40 entries) — proportions carry wide CIs; treat point "
        "estimates accordingly.",
        "- Labels were pre-registered from public decision rules before any run; "
        "mismatches are adjudicated as findings, not retuned away.",
        "",
    ]
    report = "\n".join(lines) + "\n"

    print(f"gate: {gate}")
    print(f"golden corpus: {total} entries "
          f"(should_pass {n_pass} / should_block {n_block})")
    print(f"Accuracy: {acc_line}")
    print(f"FAR: {far_line}")
    print(f"FRR: {frr_line}")
    for origin, o in sorted(by_origin.items()):
        print(f"[{origin}] {o['n']} entries, {o['wrong']} mismatches")
    for f in findings:
        print(f"  ✗ {f['id']}: expected {f['expectation']}, got {f['decision']}")

    if "--report" in sys.argv:
        RESULTS_PATH.write_text(report, encoding="utf-8")
        FINDINGS_PATH.write_text(
            json.dumps({"run": time.strftime('%Y-%m-%d %H:%M'),
                        "total": total, "findings": findings},
                       ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")
        print(f"\nReport written to {RESULTS_PATH}")
        print(f"Findings written to {FINDINGS_PATH}")

    # Reporting only — deliberately NOT a CI gate. Exit 0 whenever the
    # evaluation itself succeeded, regardless of FAR/FRR.
    return 0


if __name__ == "__main__":
    sys.exit(main())
