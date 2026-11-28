#!/usr/bin/env python3
"""Annex experiment: the six verification steps in the order Bailey's draft specifies.

NOT a D4 requirement. D4's 32 requirements and its 11 conformance tests are unchanged.

Why this file exists. draft-bailey-scitt-agent-session-receipt-00 (2026-10-25) does not
only name verdicts; it fixes a *sequence*: check the receipt seal, then the anchor seal,
then the chain-identifier binding, then predecessor continuity, then that an anchor head
is present, then that the head digests are equal — and report the first step that fails.
The order is the part with teeth: a rolled-back store fails at the last step, while a
tampered receipt fails at the first, and a consumer that branches on the code has to be
able to tell those two apart.

Our chain_head.py already detects truncation and rollback, but it evaluates in an order
of its own invention. This file evaluates in the draft's order and prints which step
failed first, so that the two orders can be compared instead of assumed equal.

Two boundaries, stated here rather than discovered later:

  * S1 and S2 use a keyed digest stand-in, not a signature scheme. What is being tested
    is the *order*, not a crypto profile; we ship no profile for agent session receipts
    and this file does not pretend to. The word "seal" is used for the stand-in.
  * Structural facts a bundle can be missing outright (no receipts, no head) are handled
    by chain_head.py as INSUFFICIENT_EVIDENCE before this ordering starts. Here every
    bundle is structurally complete, and the question is only which step fires first.

Run:   python d4conformance/verify_order.py
       python d4conformance/verify_order.py --json out.json
Exit:  0 if every case fails at the step it must fail at; 1 otherwise.
"""
import hashlib
import json
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

KEY = b"demo-key-not-a-profile"          # stand-in only; see boundary 1 above
STAGES = ("registration", "authorisation", "operation", "re-evaluation", "retirement")

# The draft's order, as we read it. Step index -> (step name, code emitted when it fails)
STEPS = (
    ("S1 receipt seal", "D4-A4-SEAL-INVALID"),
    ("S2 anchor seal", "D4-A5-ANCHOR-SEAL-INVALID"),
    ("S3 chain-identifier binding", "D4-A6-CHAIN-BINDING-MISMATCH"),
    ("S4 predecessor continuity", "D4-A7-PREV-BROKEN"),
    ("S5 anchored head present and indexing the last receipt",
     "D4-A8-ANCHOR-HEAD-ABSENT / D4-A1-TAIL-TRUNCATED"),
    ("S6 anchor head digest equality", "D4-A2-HEAD-MISMATCH"),
)


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha(text):
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def seal_of(payload, chain_id):
    """Stand-in seal: keyed digest over the payload bound to the chain identifier."""
    return sha(canon(payload) + "|" + chain_id + "|" + KEY.decode())


def digest_of(body):
    return sha(canon(body))


def build(chain_id="fg-tida/agent-session/demo-1"):
    receipts, prev = [], None
    for i, stage in enumerate(STAGES):
        body = {"seq": i, "type": stage, "chain_id": chain_id,
                "issued_at": "2026-11-28T00:0%d:00Z" % i, "prev": prev}
        body["digest"] = digest_of(body)
        body["seal"] = seal_of({k: v for k, v in body.items() if k != "seal"}, chain_id)
        receipts.append(body)
        prev = body["digest"]
    head = {"seq": receipts[-1]["seq"], "digest": receipts[-1]["digest"], "chain_id": chain_id}
    head["anchor_seal"] = seal_of({"seq": head["seq"], "digest": head["digest"]}, chain_id)
    return receipts, head


def verify(bundle):
    """Run S1..S6 in the draft's order; return (verdict, first failing step, code)."""
    receipts, head = bundle["receipts"], bundle["chain_head"]
    chain_id = head.get("chain_id")

    for r in receipts:                                    # S1
        body = {k: v for k, v in r.items() if k != "seal"}
        if r.get("seal") != seal_of(body, chain_id):
            return "UNTRUSTED", STEPS[0][0], STEPS[0][1]

    anchor = bundle.get("anchor")                         # S2
    if anchor is not None:
        want = seal_of({"seq": head["seq"], "digest": head["digest"]}, chain_id)
        if anchor.get("anchor_seal") != want:
            return "UNTRUSTED", STEPS[1][0], STEPS[1][1]

    for r in receipts:                                    # S3
        if r.get("chain_id") != chain_id:
            return "UNTRUSTED", STEPS[2][0], STEPS[2][1]

    for a, b in zip(receipts, receipts[1:]):              # S4
        if b.get("prev") != a.get("digest"):
            return "UNTRUSTED", STEPS[3][0], STEPS[3][1]

    if anchor is None:                                    # S5 (a) presence
        return "INSUFFICIENT_EVIDENCE", STEPS[4][0], "D4-A8-ANCHOR-HEAD-ABSENT"

    if head["seq"] != receipts[-1]["seq"]:                # S5 (b) head indexes the store
        # The draft's step 5 is "presence of the anchored head index". A head that claims a
        # later final index than the store holds *is* the tail-truncation case: the index is
        # present, but it does not index anything the store still has. Reading step 5 only as
        # "is there a head" would let truncation through, which is why this check is here and
        # why the case below exists.
        return "UNTRUSTED", STEPS[4][0], "D4-A1-TAIL-TRUNCATED"

    if anchor.get("digest") != head["digest"] or anchor.get("seq") != head["seq"]:  # S6
        return "UNTRUSTED", STEPS[5][0], STEPS[5][1]

    return "TRUSTED", None, None


# ---------------------------------------------------------------- cases

def case_intact():
    rec, head = build()
    return {"receipts": rec, "chain_head": head,
            "anchor": {"seq": head["seq"], "digest": head["digest"],
                       "anchor_seal": head["anchor_seal"]}}


def case_seal_and_link_both_broken():
    """Receipt seal broken *and* a later prev link broken: S1 must fire, not S4."""
    b = case_intact()
    b["receipts"][1]["seal"] = "sha256:" + "0" * 64
    b["receipts"][3]["prev"] = "sha256:" + "1" * 64
    return b


def case_anchor_seal_broken():
    b = case_intact()
    b["anchor"]["anchor_seal"] = "sha256:" + "2" * 64
    return b


def case_chain_binding_mismatch():
    """Rebind one receipt to another chain id, and re-seal it against the *head's* chain id.

    Note what this case teaches: in our stand-in the seal already covers the chain id, so
    a receipt simply rebound under its own seal is caught at S1 and S3 never fires. A real
    profile separates them (S1: signature over the receipt; S3: the binding field), which is
    why the draft can order S3 after S1 at all. Here S1 is made to pass deliberately so that
    S3 itself can be shown firing.
    """
    b = case_intact()
    b["receipts"][2]["chain_id"] = "other/chain/id"
    body = {k: v for k, v in b["receipts"][2].items() if k != "seal"}
    b["receipts"][2]["seal"] = seal_of(body, b["chain_head"]["chain_id"])
    return b


def case_prev_broken_only():
    b = case_intact()
    b["receipts"][3]["prev"] = "sha256:" + "3" * 64
    # re-seal the mutated receipt so that S1 stays clean and S4 is the first failure
    body = {k: v for k, v in b["receipts"][3].items() if k != "seal"}
    b["receipts"][3]["seal"] = seal_of(body, b["chain_head"]["chain_id"])
    return b


def case_no_anchor():
    b = case_intact()
    b["anchor"] = None
    return b


def case_head_digest_mismatch():
    """The store is internally consistent but older than the anchor: whole-store rollback."""
    b = case_intact()
    older = b["receipts"][2]
    b["anchor"] = {"seq": older["seq"], "digest": "sha256:" + "4" * 64,
                   "anchor_seal": b["chain_head"]["anchor_seal"]}
    return b


def case_tail_truncated():
    """Last receipt deleted, head left claiming the old final index: the truncation case."""
    b = case_intact()
    b["receipts"] = b["receipts"][:-1]
    return b


CASES = (
    ("intact bundle", case_intact, "TRUSTED", None, None),
    ("receipt seal broken AND a prev link broken", case_seal_and_link_both_broken,
     "UNTRUSTED", "S1 receipt seal", "D4-A4-SEAL-INVALID"),
    ("anchor seal broken", case_anchor_seal_broken,
     "UNTRUSTED", "S2 anchor seal", "D4-A5-ANCHOR-SEAL-INVALID"),
    ("receipt bound to another chain id", case_chain_binding_mismatch,
     "UNTRUSTED", "S3 chain-identifier binding", "D4-A6-CHAIN-BINDING-MISMATCH"),
    ("prev link broken, seal re-made", case_prev_broken_only,
     "UNTRUSTED", "S4 predecessor continuity", "D4-A7-PREV-BROKEN"),
    ("no off-store anchor", case_no_anchor,
     "INSUFFICIENT_EVIDENCE", "S5 anchored head present and indexing the last receipt",
     "D4-A8-ANCHOR-HEAD-ABSENT"),
    ("last receipt deleted, head unchanged", case_tail_truncated,
     "UNTRUSTED", "S5 anchored head present and indexing the last receipt",
     "D4-A1-TAIL-TRUNCATED"),
    ("store older than the anchored head", case_head_digest_mismatch,
     "UNTRUSTED", "S6 anchor head digest equality", "D4-A2-HEAD-MISMATCH"),
)


def run():
    results, ok = [], 0
    print("=" * 78)
    print("  D4 annex: the six verification steps in the draft's order (not a D4 requirement)")
    print("=" * 78)
    for name, factory, want_v, want_step, want_code in CASES:
        got_v, got_step, got_code = verify(factory())
        good = (got_v, got_step, got_code) == (want_v, want_step, want_code)
        ok += good
        results.append({"case": name, "want": [want_v, want_step, want_code],
                        "got": [got_v, got_step, got_code], "ok": good})
        print("  %s %-52s" % ("OK  " if good else "FAIL", name))
        print("       first failure: %-30s verdict=%s code=%s"
              % (got_step or "(none)", got_v, got_code or "-"))
    print("-" * 78)
    print("  %d/%d cases failed at the step they must fail at, in this order:" % (ok, len(CASES)))
    for i, (sname, code) in enumerate(STEPS, 1):
        print("       %s -> %s" % (sname, code))
    print("  Note: S1/S2 are keyed-digest stand-ins; the order is what is under test, and")
    print("        we ship no signature profile for session receipts. Same boundary as D4 §5.")
    return (0 if ok == len(CASES) else 1), results


def main():
    rc, results = run()
    if "--json" in sys.argv:
        out = sys.argv[sys.argv.index("--json") + 1]
        json.dump({"steps": [{"step": s, "code": c} for s, c in STEPS],
                   "cases": results,
                   "counts": {"total": len(CASES), "ok": sum(1 for r in results if r["ok"])}},
                  open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("  json = %s" % out)
    return rc


if __name__ == "__main__":
    sys.exit(main())

