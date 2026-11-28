# D4 — Evidence Quality and Authorization Validity

A Technical Specification stating requirements for reporting evidence quality and
authorization validity as two axes that must be kept apart, so that "evidence absent"
and "evidence found wrong" are never confused, and a revoked authority is never read
as missing evidence.

**Status:** submitted to the FG-TIDA secretariat on 28 November 2026 as an input
document for the 1st in-person meeting (Paris, 30 November – 1 December 2026), in Word
form. First public draft; not a settled specification, not adopted, not an ITU-T
Recommendation.

**Position among public proposals:** the theme is raised in FG-TIDA `themes#42`; it is
also named as a candidate workstream in `themes#59` (agentic AI trust control plane,
ToR A.2.7). The charter at `themes#61` is an open pull request and has not been merged —
this document is not chartered by it, and nothing here should be read as a working
group decision.

## What is here

| File | What it is |
|---|---|
| `SPEC.md` | the specification (32 numbered requirements) |
| `D4_redteam_record.md` | the adversarial pass over it, with what was changed as a result |
| `d4conformance/conformance.py` | executable conformance suite, 11 tests |
| `d4conformance/chain_head.py` | annex experiment: a head commitment that detects tail truncation and whole-store rollback. **Not a D4 requirement** — D4's 32 requirements and 11 tests are unchanged |
| `d4conformance/error_codes.py` · `d4conformance/ERROR_CODES.md` | named error codes: one stable name per rejection, checked one-to-one against the suite. Informative — adds no requirement |
| `state-space.html` | the two-axis state space, 25 pairs, self-contained |
| `contribution/src/doc/index.rst` | the same document as a reStructuredText package in the FG-TIDA template layout (entry document; chapters under `chapters/`) |

## Run the conformance suite

```bash
python d4conformance/conformance.py
```

### Annex: what our receipts did not cover

```bash
python d4conformance/chain_head.py
```

Reads as an answer to `draft-bailey-scitt-agent-session-receipt-00` (2026-10-25), which states
the problem we had left open: an adversary with write access to the store but no signing key
cannot forge a record, yet can delete trailing records or restore an older genuine snapshot, and
every remaining signature and internal hash link still verifies. Four cases, four verdicts, exit
code 0 only if each case produces the verdict it must — including the limit: truncation with a
rewritten head and no off-store anchor is **not** detectable, and the suite says so instead of
claiming coverage.

### Named error codes (informative)

```bash
python d4conformance/error_codes.py
python d4conformance/error_codes.py --selftest
```

Prints `ERROR CODES: normative 11 (test coverage 11/11) + informative 3 · unique 14 · unmapped 0`.
The check goes red if a test has no code, a code names a test that does not exist, a requirement
id drifts, or a code is not SCREAMING-KEBAB; `--selftest` proves all three mutations are caught.
A code is either in the output or not — which is the point of having codes at all.

## Contact

Xinghua Zhao (Steven Zhao), independent researcher, ORCID iD 0009-0001-0512-1237,
individual capacity, no organisation represented — zhaoxinghua06@126.com
