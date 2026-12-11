# D4 — Evidence Quality and Authorization Validity

> **复跑入口 / Rerun entry**: [SynomosAI/open-review-bench · START.md](https://github.com/SynomosAI/open-review-bench/blob/main/START.md) — 十分钟检查环境、跑出回执、三个环境下的 acceptance 数字（65/61/60），以及台子**不主张什么**。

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
| `d4conformance/verify_order.py` | annex experiment: the six verification steps in the order `draft-bailey-scitt-agent-session-receipt-00` fixes, first failure reported. **Not a D4 requirement** |
| `d4conformance/corpus.py` · `d4conformance/corpus/` | a fixed 14-case hostile-input corpus plus a stateless grader for someone else's answer. **Not a D4 requirement** |
| `d4conformance/wire.py` · `d4conformance/wire.mjs` · `d4conformance/WIRE_FORMAT.md` · `d4conformance/wire_vectors/` | annex experiment: a wire format for a receipt — JCS canonical bytes, COSE_Sign1 envelope, Ed25519 — 8 vectors, read by two independent implementations. **Not a D4 requirement** |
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

Prints `ERROR CODES: normative 11 (test coverage 11/11) + informative 8 · unique 19 · unmapped 0`.
The check goes red if a test has no code, a code names a test that does not exist, a requirement
id drifts, or a code is not SCREAMING-KEBAB; `--selftest` proves all three mutations are caught.
A code is either in the output or not — which is the point of having codes at all.

### The six steps, in the order the draft fixes (informative)

```bash
python d4conformance/verify_order.py
```

`chain_head.py` detects truncation and rollback but evaluates in an order of our own invention.
Bailey's draft does not only name verdicts — it fixes a sequence (record signature, anchor or
registration signature, chain/context identifier binding, predecessor continuity, presence of the
anchored head index, equality of the anchored head digest) and requires the first failure to be
reported, with a name per step. This annex runs that sequence and prints which step fired first,
one code per step, so that "body altered" (S1) and "store older than its anchor" (S6) can be told
apart by a consumer that branches on the code. Eight cases, one per step plus intact and the
truncation case, exit 0 only if every case fails exactly where it must.

Reading step 5 as "an anchored head index is present" alone lets tail truncation through: a store
with its last receipt deleted still carries a head object. So S5 here also requires the head's final
index to equal the store's last receipt index, and reports `D4-A1-TAIL-TRUNCATED` when it does not.
That reading is ours, stated as ours; the draft's wording ("presence of the anchored head index")
is ambiguous enough to be read either way, and we take the reading that closes the attack the draft
itself spends a section on.

## The corpus, and grading someone else's verifier (informative)

```bash
python d4conformance/corpus.py --build      # write 14 case directories: bundle.json + expected.json
python d4conformance/corpus.py --selfcheck  # our own verifier over the corpus, marked SELF
python d4conformance/corpus.py --grade yours.json
```

The corpus is data, not code: each case is a bundle on disk with its expectation written down
beside it, and the expectations are pinned in `corpus.py` and in `expected.json` — grading never
recomputes them from the submission. Fourteen classes: one intact, one per verification step
tampered, plus middle deletion, tail insertion, reordering, repeated sequence numbers, an empty
bundle and a missing head. `--grade` takes `{"C07": {"verdict": "UNTRUSTED", "code": "D4-A1-TAIL-TRUNCATED"}, …}`
and prints PASS/FAIL per case; a case that is missing is reported as missing, never as passed.

`--selfcheck` prints `SELF 14/14 — this line may not be quoted as independent verification`.
That is the whole point: a run by the author over the author's corpus is a consistency check,
not an outside result. One hostile input is deliberately absent — duplicate JSON member names,
which Python's reader silently collapses; a case we cannot grade is not a case we claim.

Two boundaries are printed by the tool itself rather than left to be discovered: S1/S2 are
keyed-digest stand-ins (we ship no signature profile for session receipts, and the annex says
so), and the S3 case re-seals deliberately, because in a stand-in where the seal covers the
chain id a plain rebind is caught at S1 and S3 would never fire — the steps are only separable
in a profile that keeps them separable.

## The wire format, and a second language reading it (informative)

```bash
python d4conformance/wire.py            # 8 vectors, 8/8
node   d4conformance/wire.mjs           # the same vectors, JS 8/8
python d4conformance/wire.py --emit-vectors
```

Everything above is JSON on disk; nothing said what a receipt looks like when it leaves the
machine. `WIRE_FORMAT.md` fixes it: canonical form is RFC 8785 (JCS) over the receipt object,
envelope is COSE_Sign1 (RFC 9052) with algorithm `-8` (EdDSA, RFC 9053) and Ed25519 keys, the
payload is the JCS bytes themselves, so a verifier that re-canonicalises and compares catches a
signer that signed something non-canonical. Eight vectors: minimal, key-order permutation,
non-ASCII, nested, float (refused), duplicate member name (refused), payload edited after signing,
and valid signature over pretty-printed bytes. The JavaScript reader is written independently
against the same vectors and agrees 8/8; Rust is not installed on this machine, so
three-language agreement is **not** claimed, and both programs print that sentence.

## Contact

Xinghua Zhao (Steven Zhao), independent researcher, ORCID iD 0009-0001-0512-1237,
individual capacity, no organisation represented — zhaoxinghua06@126.com

---

This item is part of the FG-TIDA Paris 2026 pack. One-page entry point (30 seconds, then whole to part): https://zhaoxinghua09-cell.github.io/fg-tida-paris-2026/pages/start.html · re-run in one command: https://github.com/zhaoxinghua09-cell/fg-tida-paris-2026/blob/main/RUNBOOK.md
