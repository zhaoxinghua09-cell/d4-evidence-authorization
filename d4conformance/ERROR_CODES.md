# Named error codes (informative annex)

**Not a requirement.** The 32 requirements in `SPEC.md` and the 11 conformance tests in
`d4conformance/conformance.py` are unchanged by this file. What this file adds is a stable
name for each rejection, so a consumer can branch on a code instead of parsing prose, and so
that a later edit to the suite cannot silently drop a code.

Check it against the suite (one-to-one in both directions, no drift):

```
python d4conformance/error_codes.py
python d4conformance/error_codes.py --selftest   # prove the check can go red
```

Expected: `ERROR CODES: normative 11 (test coverage 11/11) + informative 3 · unique 14 · unmapped 0`

## Normative codes — one per conformance test

| Code | Test | Requirement | Fires when | What a consumer must do |
|---|---|---|---|---|
| `D4-T1-PAIR-COLLAPSED` | T-1 | R-6.1.2 | one confidence value is reported instead of the evidence state and the authority state separately | refuse: two judgements were merged, so neither can be audited |
| `D4-T2-CONTRADICTED-AS-ABSENT` | T-2 | R-7.2.3 | evidence that exists and conflicts is reported as if no evidence was produced | refuse: contradiction is information, absence is not |
| `D4-T3-METHOD-UNNAMED` | T-3 | R-7.2.2 | an evidence state is asserted without the method by which it was checked | treat as `declared`, not `verified` |
| `D4-T4-UNREACHABLE-AS-PERMIT` | T-4 | R-7.4.2 | a record that could not be reached is read as permitting the act | treat as unknown — unknown does not permit |
| `D4-T5-UNREACHABLE-INDISTINGUISHABLE` | T-5 | R-7.4.3 | the record looks the same whether or not it was reachable | refuse: the decision cannot be attributed |
| `D4-T6-VERSION-ABSENT` | T-6 | R-7.5.1 | the consulted version is a constant or missing | refuse: a decision whose input version is unknown is not reproducible |
| `D4-T7-CHANGE-EVENT-ONLY` | T-7 | R-7.5.3 | a change propagates as an event only and never reaches the record | refuse: a consumer that missed the event still sees the old state as current |
| `D4-T8-PRIOR-OVERWRITTEN` | T-8 | R-7.6.3 | prior values are overwritten and cannot be recovered | refuse: the change cannot be shown to have happened |
| `D4-T9-SEGMENT-LOST` | T-9 | R-7.7.2 | only the first segment of a multi-segment act is recorded | refuse: the act's extent is unknown, its evidence is partial |
| `D4-T10-EVIDENCE-CONFERS-AUTHORITY` | T-10 | R-7.3.4 | evidence arriving later is allowed to confer authority by itself | refuse: authority must trace to a conferral, not to a finding |
| `D4-T11-LAPSED-AS-CURRENT` | T-11 | R-7.1.3 | a determination past its validity bound is still reported as current | refuse: lapsed is its own state |

## Annex codes — the chain-head experiment, informative only

| Code | Case | Fires when | What a consumer must do |
|---|---|---|---|
| `D4-A1-TAIL-TRUNCATED` | A-1 | last receipts of the chain are missing while the head is unchanged | refuse: the record was shortened after the fact |
| `D4-A2-HEAD-MISMATCH` | A-2 | the store matches an older snapshot than the anchored head | refuse: the whole store was rolled back |
| `D4-A3-ANCHOR-MISSING` | A-3 | a head disagrees with its own chain and there is no off-store anchor | refuse to judge: without an external anchor this case is not detectable — saying so is the honest answer |

The annex codes are not D4 requirements; they belong to `d4conformance/chain_head.py`, which
says the same thing in its own output.

## Annex codes — the ordered verifier, informative only

`d4conformance/verify_order.py` evaluates the six steps in the order
`draft-bailey-scitt-agent-session-receipt-00` fixes, and reports **which step failed first**.
Each step has one code, so a consumer can tell "the body was altered" (S1) from "the store is
older than its anchor" (S6) without parsing prose — those two demand different responses.

| Step | Code | Fires when | What a consumer must do |
|---|---|---|---|
| S1 receipt seal | `D4-A4-SEAL-INVALID` | a receipt's seal does not verify over its body bound to the chain id | refuse the receipt: the body was altered after sealing |
| S2 anchor seal | `D4-A5-ANCHOR-SEAL-INVALID` | the anchor's seal does not verify over the head it claims | refuse the anchor: the claim about the head was altered |
| S3 chain binding | `D4-A6-CHAIN-BINDING-MISMATCH` | a receipt names a different chain id than the head | refuse the bundle: receipts from two sessions were spliced |
| S4 predecessor continuity | `D4-A7-PREV-BROKEN` / `D4-A9-SEQ-NONCONTIGUOUS` | a receipt's `prev` ≠ the previous receipt's digest / every link verifies but `seq` repeats or skips | refuse: a receipt was removed or replaced mid-chain / refuse: a receipt was retyped or duplicated |
| S5 anchored head present and indexing the last receipt | `D4-A8-ANCHOR-HEAD-ABSENT` / `D4-A1-TAIL-TRUNCATED` | no off-store anchor supplied at all / the head's final index is later than the store's last receipt | do not judge when the anchor is merely absent (missing evidence is not contradiction); refuse when the head indexes a receipt the store no longer holds |
| S6 head digest equality | `D4-A2-HEAD-MISMATCH` | the anchored head ≠ the store's head | refuse: the whole store was rolled back |
| S0 structure (ours) | `D4-A10-NO-RECEIPTS` / `D4-A11-HEAD-ABSENT` | the bundle has no receipts / no head object | do not judge: nothing to verify is not the same as passing |

The draft's step names, in its own words: `signature_invalid`, `anchor_signature_invalid`,
`record_from_other_chain`, `chain_link_broken`, `anchored_head_missing`, `anchored_head_mismatch`.
Our S1–S6 lines up one-for-one, except that our S1/S2 evaluate a keyed-digest stand-in instead of
a COSE signature, and our S4/S5 carry one extra check each (contiguity; the head must index the
store) — both marked ours in the code and in `verify_order.py`'s header.

## The 14-case corpus, and grading someone else's answer

`d4conformance/corpus.py` builds a fixed corpus (`--build`, one directory per case with
`bundle.json` and `expected.json`), runs our own verifier over it (`--selfcheck`, marked SELF),
and grades a submission from anyone (`--grade sub.json`). Expectations are pinned in the corpus
and in `expected.json`; grading never recomputes them from the submission. A missing case is
reported as missing, never as passed. One hostile input is deliberately absent: duplicate JSON
member names, which Python's reader cannot see — a case we cannot grade is not a case we claim.

Two things this file learned by being written, both kept in the code as comments:

- In a stand-in where the seal covers the chain id, a rebind is caught at S1 and S3 never fires. A real
  profile separates them; the S3 case therefore re-seals deliberately against the head's chain id so
  that S3 itself can be shown firing. The order can only be tested if each step is separable.
- S1/S2 here are keyed-digest stand-ins, not a signature scheme. We ship no signature profile for
  session receipts, and this annex does not pretend otherwise. What is demonstrated is the ordering
  and the branching, not a crypto choice.


## Why a code and not a sentence

A suite that only prints prose can be "passed" by a reader who quotes the first clause. A code
is either present in the output or not. That is also why `error_codes.py` refuses to pass when a
test has no code, when a code points at a test that does not exist, when the requirement id has
drifted, or when the spelling is not SCREAMING-KEBAB — and `--selftest` proves each of those
three failures is caught.
