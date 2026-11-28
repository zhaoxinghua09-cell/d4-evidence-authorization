#!/usr/bin/env python3
"""Annex experiment: a head commitment that detects tail truncation and whole-store rollback.

NOT a D4 requirement. D4's 32 requirements and its 11 conformance tests are unchanged.
This exists because draft-bailey-scitt-agent-session-receipt-00 (2026-10-25) points out
something we did not cover: an adversary who can write to the store but holds no signing
key cannot forge a record, yet can delete trailing records or restore an older snapshot,
and every remaining signature and internal hash link still verifies.

Run:  python d4conformance/chain_head.py
Exit: 0 if all three cases produce their expected verdict; 1 otherwise.
"""
import hashlib
import json
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

STAGES = ("registration", "authorisation", "operation", "re-evaluation", "retirement")


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha(obj):
    return "sha256:" + hashlib.sha256(canon(obj).encode("utf-8")).hexdigest()


def build_chain():
    """Five lifecycle receipts, each carrying the digest of its predecessor."""
    receipts, prev = [], None
    for i, stage in enumerate(STAGES):
        r = {"seq": i, "type": stage, "issued_at": "2026-11-28T00:0%d:00Z" % i,
             "subject": "skill:none/demo", "prev": prev}
        r["digest"] = sha(r)
        receipts.append(r)
        prev = r["digest"]
    head = {"seq": receipts[-1]["seq"], "digest": receipts[-1]["digest"]}
    return receipts, head


def anchor_for(head):
    """A stand-in for an off-store anchor (OTS calendar, witness log, transparency service)."""
    return {"type": "opentimestamps", "head_digest": head["digest"], "seq": head["seq"]}


def verify(bundle, anchor):
    """Closed verdict plus the first failing check, in the order Bailey specifies."""
    receipts, head = bundle["receipts"], bundle.get("chain_head")
    if not receipts:
        return "INSUFFICIENT_EVIDENCE", "no_receipts"
    if head is None:
        return "INSUFFICIENT_EVIDENCE", "anchored_head_missing"
    if head["seq"] != receipts[-1]["seq"]:
        # head claims more receipts than the store holds: tail truncation
        return "UNTRUSTED", "tail_truncated"
    if anchor is None:
        return "INSUFFICIENT_EVIDENCE", "anchor_missing"
    if head["digest"] != receipts[-1]["digest"]:
        return "UNTRUSTED", "anchored_head_mismatch"
    if anchor["head_digest"] != head["digest"] or anchor["seq"] != head["seq"]:
        # the store's head is internally consistent but differs from the anchor:
        # whole-store rollback to an earlier genuine snapshot
        return "UNTRUSTED", "anchored_head_mismatch"
    for a, b in zip(receipts, receipts[1:]):
        if b["prev"] != a["digest"]:
            return "UNTRUSTED", "chain_link_broken"
    for r in receipts:
        body = {k: v for k, v in r.items() if k != "digest"}
        if sha(body) != r["digest"]:
            return "UNTRUSTED", "signature_invalid"
    return "TRUSTED", None


def case_intact():
    rec, head = build_chain()
    return {"receipts": rec, "chain_head": head}, anchor_for(head)


def case_tail_truncated():
    rec, head = build_chain()
    return {"receipts": rec[:-1], "chain_head": head}, anchor_for(head)


def case_rollback():
    rec, head = build_chain()
    old_rec, old_head = rec[:3], {"seq": rec[2]["seq"], "digest": rec[2]["digest"]}
    # restore the whole store to an earlier genuine snapshot: every link and digest verifies
    return {"receipts": old_rec, "chain_head": old_head}, anchor_for(head)


def case_truncated_with_rewritten_head():
    """Adversary deletes trailing receipts AND rewrites the head to match, and there is
    no off-store anchor. Everything internal verifies: this is the limit, stated as a case."""
    rec, _ = build_chain()
    head = {"seq": rec[2]["seq"], "digest": rec[2]["digest"]}
    return {"receipts": rec[:3], "chain_head": head}, None


CASES = (
    ("intact chain", case_intact, "TRUSTED", None),
    ("tail truncation (last receipt deleted, head unchanged)", case_tail_truncated,
     "UNTRUSTED", "tail_truncated"),
    ("whole-store rollback (older snapshot restored)", case_rollback,
     "UNTRUSTED", "anchored_head_mismatch"),
    ("truncation + rewritten head + NO anchor (the limit)", case_truncated_with_rewritten_head,
     "INSUFFICIENT_EVIDENCE", "anchor_missing"),
)


def main():
    print("=" * 78)
    print("  D4 annex: head commitment vs store-level attacks (not a D4 requirement)")
    print("=" * 78)
    ok = 0
    for name, factory, want, want_code in CASES:
        bundle, anchor = factory()
        got, code = verify(bundle, anchor)
        good = (got == want) and (code == want_code)
        ok += good
        print("  %s %-56s" % ("OK  " if good else "FAIL", name))
        print("       verdict=%-20s code=%s" % (got, code))
    print("-" * 78)
    print("  %d/%d cases produced the verdict they must produce" % (ok, len(CASES)))
    print("  Note: a signature only proves the key-holder signed; it never proves")
    print("        that the computation was uncompromised. Same boundary as D4 §5.")
    return 0 if ok == len(CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
