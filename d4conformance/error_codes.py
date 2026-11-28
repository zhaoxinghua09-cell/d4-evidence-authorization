# -*- coding: utf-8 -*-
"""D4 named error codes (informative annex).

Not a requirement. The 32 requirements and the 11 conformance tests are unchanged;
this file only gives each test's rejection a stable machine-readable name, so that a
consumer can branch on the code instead of parsing prose, and so that a change in the
suite cannot silently drop a code.

    python d4conformance/error_codes.py            # check the table against the suite
    python d4conformance/error_codes.py --json out.json
    python d4conformance/error_codes.py --selftest # prove the check can go red
"""
import json, os, sys

# code -> (test id, requirement, condition that fires it, what a consumer must do)
CODES = {
    "D4-T1-PAIR-COLLAPSED": (
        "T-1", "R-6.1.2",
        "the record reports one confidence value instead of the evidence state and the authority state separately",
        "refuse the record: two judgements were merged, so neither can be audited"),
    "D4-T2-CONTRADICTED-AS-ABSENT": (
        "T-2", "R-7.2.3",
        "evidence that exists and conflicts is reported as if no evidence was produced",
        "refuse: contradiction is information, absence is not"),
    "D4-T3-METHOD-UNNAMED": (
        "T-3", "R-7.2.2",
        "an evidence state is asserted without the method by which it was checked",
        "treat as declared, not verified"),
    "D4-T4-UNREACHABLE-AS-PERMIT": (
        "T-4", "R-7.4.2",
        "a record that could not be reached is read as permitting the act",
        "treat as unknown, and unknown does not permit"),
    "D4-T5-UNREACHABLE-INDISTINGUISHABLE": (
        "T-5", "R-7.4.3",
        "the record looks the same whether or not it was reachable, so the failure cannot be seen",
        "refuse the determination: the decision cannot be attributed"),
    "D4-T6-VERSION-ABSENT": (
        "T-6", "R-7.5.1",
        "the consulted version is a constant or missing, so a later reader cannot tell which text was judged",
        "refuse: a decision whose input version is unknown is not reproducible"),
    "D4-T7-CHANGE-EVENT-ONLY": (
        "T-7", "R-7.5.3",
        "a change propagates as an event only and never reaches the record",
        "refuse: a consumer that missed the event still sees the old state as current"),
    "D4-T8-PRIOR-OVERWRITTEN": (
        "T-8", "R-7.6.3",
        "prior values are overwritten, so what was believed before the change cannot be recovered",
        "refuse: the change cannot be shown to have happened"),
    "D4-T9-SEGMENT-LOST": (
        "T-9", "R-7.7.2",
        "only the first segment of a multi-segment act is recorded",
        "refuse: the act's extent is unknown, so its evidence is partial"),
    "D4-T10-EVIDENCE-CONFERS-AUTHORITY": (
        "T-10", "R-7.3.4",
        "evidence arriving later is allowed to confer authority by itself",
        "refuse: authority has to be traced to a conferral, not inferred from a finding"),
    "D4-T11-LAPSED-AS-CURRENT": (
        "T-11", "R-7.1.3",
        "a determination past its validity bound is still reported as current",
        "refuse: lapsed is its own state, not an old current one"),
    # informative: the chain-head annex (not a D4 requirement)
    "D4-A1-TAIL-TRUNCATED": (
        "A-1", "annex (informative)",
        "the last receipts of the chain are missing while the head is unchanged",
        "refuse: the record was shortened after the fact"),
    "D4-A2-HEAD-MISMATCH": (
        "A-2", "annex (informative)",
        "the store matches an older snapshot than the anchored head",
        "refuse: the whole store was rolled back"),
    "D4-A3-ANCHOR-MISSING": (
        "A-3", "annex (informative)",
        "a head that disagrees with its own chain, with no off-store anchor to settle which is right",
        "refuse to judge: without an external anchor this case is not detectable, and saying so is the honest answer"),
    # informative: the ordered-verifier annex (not a D4 requirement)
    "D4-A4-SEAL-INVALID": (
        "A-4", "annex (informative)",
        "step S1: a receipt's seal does not verify over its own body bound to the chain identifier",
        "refuse the receipt: the body was altered after it was sealed"),
    "D4-A5-ANCHOR-SEAL-INVALID": (
        "A-5", "annex (informative)",
        "step S2: the anchor's seal does not verify over the head it claims",
        "refuse the anchor: the claim about the head was altered"),
    "D4-A6-CHAIN-BINDING-MISMATCH": (
        "A-6", "annex (informative)",
        "step S3: a receipt names a different chain identifier than the head",
        "refuse the bundle: receipts from two sessions were spliced"),
    "D4-A7-PREV-BROKEN": (
        "A-7", "annex (informative)",
        "step S4: a receipt's predecessor digest does not equal the previous receipt's digest",
        "refuse: a receipt was removed or replaced in the middle"),
    "D4-A8-ANCHOR-HEAD-ABSENT": (
        "A-8", "annex (informative)",
        "step S5: no off-store anchor is supplied at all",
        "do not judge: absence of the anchor is missing evidence, not a contradiction"),
    "D4-A9-SEQ-NONCONTIGUOUS": (
        "A-9", "annex (informative)",
        "step S4: every prev link verifies but the sequence numbers repeat or skip",
        "refuse: a receipt was retyped or duplicated; the links cannot witness that"),
    "D4-A10-NO-RECEIPTS": (
        "A-10", "annex (informative)",
        "structure (ours): the bundle carries no receipts at all",
        "do not judge: there is nothing to verify, which is not the same as passing"),
    "D4-A11-HEAD-ABSENT": (
        "A-11", "annex (informative)",
        "structure (ours): the bundle carries no head object",
        "do not judge: without a head there is no claim to compare against"),
}


def load_suite():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import conformance
    return conformance


def check(verbose=False):
    c = load_suite()
    tests = [(tid, req) for tid, req, _fn in c.TESTS]
    problems = []
    seen_test = {}
    for code, (tid, req, cond, action) in CODES.items():
        if code in seen_test:
            problems.append("duplicate code %s" % code)
        seen_test[code] = tid
        if not code.isupper() or " " in code:
            problems.append("code not SCREAMING-KEBAB: %s" % code)
        if req == "annex (informative)":
            continue
        got = dict(tests).get(tid)
        if got is None:
            problems.append("%s points at test %s, which is not in the suite" % (code, tid))
        elif got != req:
            problems.append("%s requirement drift: table says %s, suite says %s" % (code, req, got))
    for tid, req in tests:
        if tid not in seen_test.values():
            problems.append("test %s (%s) has no named code" % (tid, req))
    annex_codes = [k for k, v in CODES.items() if v[1] == "annex (informative)"]
    if len(annex_codes) != 11:
        problems.append("annex codes changed: %d" % len(annex_codes))
    if problems:
        for p in problems:
            print("  FAIL " + p)
        return 1, problems
    covered = len([t for t in seen_test.values() if t.startswith("T-")])
    print("ERROR CODES: normative %d (test coverage %d/%d) + informative %d · unique %d · unmapped 0"
          % (len(CODES) - len(annex_codes), covered, len(tests), len(annex_codes), len(CODES)))
    return 0, []


def selftest():
    """Prove the check can go red: drop a code, move a requirement, rename a code."""
    global CODES
    import copy
    base = copy.deepcopy(CODES)
    mutations = []
    m = copy.deepcopy(base)
    del m["D4-T6-VERSION-ABSENT"]
    mutations.append(("dropped T-6 code", m))
    m = copy.deepcopy(base)
    k = list(m)[0]
    m[k] = (m[k][0], "R-9.9.9", m[k][2], m[k][3])
    mutations.append(("drifted requirement", m))
    m = copy.deepcopy(base)
    k = list(m)[0]
    m["d4-lower-case"] = m.pop(k)
    mutations.append(("bad code spelling", m))
    caught = 0
    for name, mut in mutations:
        CODES = mut
        rc, probs = check()
        if rc != 0:
            caught += 1
            print("  red as expected: %s (%d finding(s))" % (name, len(probs)))
    CODES = base
    rc, _ = check()
    if rc != 0:
        print("  base table broke under selftest")
        return 1
    if caught != len(mutations):
        print("  %d/%d mutations caught — check is insensitive" % (caught, len(mutations)))
        return 1
    print("SELFTEST: %d/%d mutations caught, base table green" % (caught, len(mutations)))
    return 0


def main():
    if "--selftest" in sys.argv:
        return selftest()
    rc, probs = check()
    if "--json" in sys.argv:
        out = sys.argv[sys.argv.index("--json") + 1]
        json.dump({"codes": {k: {"test": v[0], "requirement": v[1], "condition": v[2], "consumer_action": v[3]}
                             for k, v in CODES.items()},
                   "counts": {"total": len(CODES),
                              "normative": len([1 for v in CODES.values() if v[1] != "annex (informative)"]),
                              "annex": len([1 for v in CODES.values() if v[1] == "annex (informative)"])},
                   "problems": probs}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("  json = %s" % out)
    return rc


if __name__ == "__main__":
    sys.exit(main())

