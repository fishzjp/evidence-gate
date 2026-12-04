#!/usr/bin/env python3
"""Unit tests for gate_check.py internal functions (D5 debt item).

The end-to-end suite (tests/run_tests.py) exercises the engine through
subprocess at ~130 ms/entry; this layer imports the module directly and
locks the behavior of internal helpers (normalization, figure extraction,
unit conversion, domain/family heuristics, tokenization, Wilson CI).

These tests lock CURRENT behavior — including deliberate quirks:

* ``-30`` and ``30`` normalize to the same figure. This is a deliberate
  tolerance: real-world delta notation (source "−30%", conclusion
  "降低 30%") must not be falsely rejected (FRR-first philosophy). True
  sign-flip detection needs directional semantics and is tracked as an
  open problem (TECHNICAL_DEBT D6/D7), not fixed here.

Pure functions only — no CLI invocation, no audit-log side effects.

Usage: python3 tests/test_units.py   (exit 0 iff all checks pass)
"""
import importlib.util
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "gate_check", ROOT / "scripts" / "gate_check.py")
gc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gc)

CHECKS = []


def check(name, actual, expected):
    CHECKS.append((name, actual == expected, actual, expected))


# --- _norm_figure: normalization -------------------------------------------
check("norm strip leading zeros", gc._norm_figure("030"), "30")
check("norm trailing frac zeros", gc._norm_figure("60.0"), "60")
check("norm thousands separator", gc._norm_figure("10,000"), "10000")
check("norm mid frac zeros", gc._norm_figure("30.50"), "30.5")
check("norm zero", gc._norm_figure("0"), "0")
# Sign handling note: _norm_figure never sees signed tokens in the
# pipeline — the finder regex (\d+) excludes '-'. The tolerance lives
# in extract_figures/quantity_pairs, locked in the tests below.

# --- extract_figures ---------------------------------------------------------
check("figures full-width digits",
      gc.extract_figures("耗时３０秒"), {"30"})
check("figures thousands + plain",
      gc.extract_figures("共 1,200 行，重试 3 次"), {"1200", "3"})
check("figures version token",
      gc.extract_figures("foo-lib 3.2 存在"), {"3.2"})
check("figures negative token sign-agnostic (delta tolerance)",
      gc.extract_figures("延迟 -30%"), {"30"})

# --- quantity_pairs ----------------------------------------------------------
check("pairs cjk unit",
      gc.quantity_pairs("默认超时是 30 秒"), [("30", "秒")])
check("pairs ms before s (longest-first)",
      gc.quantity_pairs("耗时 120ms"), [("120", "ms")])
check("pairs percent",
      gc.quantity_pairs("命中率 95%"), [("95", "%")])
check("pairs fractional time unit",
      gc.quantity_pairs("等待 0.5 分钟"), [("0.5", "分钟")])
check("pairs version identifier exempt",
      gc.quantity_pairs("foo-lib 3.2 存在"), [])
check("pairs no unit exempt",
      gc.quantity_pairs("返回 42 条记录"), [("42", "条")])

# --- figure_carried ----------------------------------------------------------
check("carried exact value",
      gc.figure_carried(("30", "秒"), {"30"}, []), True)
check("carried unit conversion minute->seconds",
      gc.figure_carried(("1", "分钟"), set(), [("60", "seconds")]), True)
check("carried unit conversion mismatch",
      gc.figure_carried(("2", "分钟"), set(), [("60", "seconds")]), False)
check("carried non-time units never convert",
      gc.figure_carried(("1", "行"), set(), [("1", "条")]), False)
check("carried unknown value",
      gc.figure_carried(("45", "秒"), {"30", "60"}, []), False)

# --- token_set / jaccard -----------------------------------------------------
check("tokens latin + digits",
      gc.token_set("abc 123"), {"abc", "123"})
check("tokens cjk bigrams",
      gc.token_set("独立验证"), {"独立", "立验", "验证"})
check("tokens single cjk char kept",
      gc.token_set("好"), {"好"})
check("jaccard identical", gc.jaccard({"a", "b"}, {"a", "b"}), 1.0)
check("jaccard disjoint", gc.jaccard({"a"}, {"b"}), 0.0)

# --- family ------------------------------------------------------------------
check("family org path", gc.family("zai/GLM-5.3"), "glm")
check("family deep path", gc.family("openai/gpt-4o-mini"), "gpt")
check("family plain id", gc.family("claude-sonnet-4-5"), "claude")
check("family numeric unrecognized", gc.family("12345"), "")
check("family empty", gc.family(""), "")

# --- reg_domain ---------------------------------------------------------------
check("reg domain multi subdomain",
      gc.reg_domain("a.news.example.com"), "example.com")
check("reg domain cc 2ld kept", gc.reg_domain("x.co.uk"), "x.co.uk")
check("reg domain com.cn kept", gc.reg_domain("example.com.cn"),
      "example.com.cn")
check("reg domain plain", gc.reg_domain("example.com"), "example.com")
check("reg domain single label", gc.reg_domain("localhost"), "localhost")
check("reg domain empty", gc.reg_domain(""), None)

# --- parse_date / wilson_ci ---------------------------------------------------
check("parse date ok", gc.parse_date("2026-01-15"), date(2026, 1, 15))
check("parse date slash rejected", gc.parse_date("2026/01/15"), None)
check("parse date none", gc.parse_date(None), None)

lo0, hi0 = gc.wilson_ci(0, 10)
lo1, hi1 = gc.wilson_ci(10, 10)
check("wilson n=0", gc.wilson_ci(3, 0), (0.0, 1.0))
check("wilson all-fail lower bound", lo0, 0.0)
check("wilson all-fail upper sane", hi0 < 0.35, True)
check("wilson all-pass upper bound", hi1, 1.0)
check("wilson all-pass lower sane", lo1 > 0.65, True)

# --- line_label ----------------------------------------------------------------
check("line label with url host",
      gc.line_label({"kind": "doc", "detail": "", "anchor":
                     "https://docs.example.com/guide"}),
      "doc@docs.example.com")

# --- SSRF guard (D15): host_is_public / fetch_url -------------------------------
# Literal IPs and localhost only — no DNS-dependent positives in the suite.
check("guard loopback v4 blocked", gc.host_is_public("127.0.0.1"), False)
check("guard private v4 blocked", gc.host_is_public("10.0.0.1"), False)
check("guard rfc1918 blocked", gc.host_is_public("192.168.1.1"), False)
check("guard link-local metadata blocked",
      gc.host_is_public("169.254.169.254"), False)
check("guard localhost blocked", gc.host_is_public("localhost"), False)
check("guard invalid literal blocked", gc.host_is_public("999.999.999.999"),
      False)
check("guard empty host blocked", gc.host_is_public(""), False)
check("guard public literal allowed", gc.host_is_public("8.8.8.8"), True)
# fetch_url rejects before any connection is attempted (deterministic, no
# network): non-public hosts, bad schemes, offline short-circuit.
check("fetch blocks loopback", gc.fetch_url("http://127.0.0.1:9/x", False),
      None)
check("fetch blocks metadata ip",
      gc.fetch_url("http://169.254.169.254/latest/meta-data/", False), None)
check("fetch blocks file scheme", gc.fetch_url("file:///etc/passwd", False),
      None)
check("fetch blocks ftp scheme", gc.fetch_url("ftp://8.8.8.8/x", False),
      None)
check("fetch offline short-circuit", gc.fetch_url("https://8.8.8.8/x", True),
      None)

# --- audit-log payload (D16): redacted default + --log-full ---------------------
# build_log_entry is pure; the calibration loop's minimal record set is locked
# here: structured fields + digests present, conclusion/input text absent
# unless log_full.
_MIN_RESULT = {
    "ts": "2026-12-04T00:00:00", "gate_id": "deadbeef",
    "script_version": "test", "gate_point": "conclusion",
    "decision": "PASS", "evidence_level": "L2", "evidence_level_num": 2,
    "independent_lines": 1, "claimed_strength": "judged", "type": "FACT",
    "risk_tier": "low", "verifier": {"id": "t", "protocol": "test"},
    "findings": [{"severity": "info", "code": "X", "message": "m"}],
    "allowed_strength": "judged", "unobtainable_reason": None,
    "conclusion": "秘密结论文本",
}
_MIN_INPUT = {"conclusion": "秘密结论文本", "type": "FACT",
              "evidence": [{"kind": "official_doc", "detail": "d"}]}
_red = gc.build_log_entry(_MIN_RESULT, _MIN_INPUT, log_full=False)
_full = gc.build_log_entry(_MIN_RESULT, _MIN_INPUT, log_full=True)
check("redacted mode has no conclusion text", "conclusion" in _red, False)
check("redacted mode has no input object", "input" in _red, False)
check("full mode stores conclusion",
      _full.get("conclusion"), "秘密结论文本")
check("full mode stores input object", _full.get("input"), _MIN_INPUT)
check("redacted mode flag", _red.get("log_mode"), "redacted")
check("full mode flag", _full.get("log_mode"), "full")
check("conclusion digest is sha256[:16] of text",
      _red.get("conclusion_digest"), gc.content_digest("秘密结论文本"))
check("input digest is sha256[:16] of canonical json",
      _red.get("input_digest"),
      gc.content_digest(json.dumps(_MIN_INPUT, sort_keys=True,
                                   ensure_ascii=False)))
check("digests identical across modes",
      _red.get("conclusion_digest"), _full.get("conclusion_digest"))
check("calibration fields survive redaction",
      all(k in _red for k in ("gate_id", "decision", "evidence_level",
                              "evidence_level_num", "findings", "outcome")),
      True)

# --- runner --------------------------------------------------------------------
def main() -> int:
    failed = [c for c in CHECKS if not c[1]]
    for name, ok, actual, expected in CHECKS:
        if not ok:
            print(f"✗ {name}\n    expected {expected!r}\n    actual   {actual!r}")
    print(f"unit tests: {len(CHECKS) - len(failed)}/{len(CHECKS)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
