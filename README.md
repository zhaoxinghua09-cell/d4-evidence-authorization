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
| `state-space.html` | the two-axis state space, 25 pairs, self-contained |
| `contribution/src/doc/index.rst` | the same document as a reStructuredText package in the FG-TIDA template layout (entry document; chapters under `chapters/`) |

## Run the conformance suite

```bash
python d4conformance/conformance.py
```

## Contact

Xinghua Zhao (Steven Zhao), independent researcher, ORCID iD 0009-0001-0512-1237,
individual capacity, no organisation represented — zhaoxinghua06@126.com
