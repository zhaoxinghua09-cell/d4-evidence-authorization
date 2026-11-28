#!/usr/bin/env python3
"""A 14-case hostile-input corpus over the session-receipt bundle, plus a stateless grader.

NOT a D4 requirement. D4's 32 requirements and its 11 conformance tests are unchanged.
This exists so that someone who is not us can run *their own* verifier over a fixed set of
mutations and have the result graded against verdicts written down in advance.

Design, stated so it can be argued with:

  * The corpus is data. `--build` writes one directory per case with `bundle.json` and
    `expected.json`. Nothing in the corpus depends on our code at grading time; a verifier
    in any language can read the JSON and answer.
  * The expected verdicts are pinned before grading and are never recomputed from the
    submission. A case's expectation lives in this file and in the built `expected.json`.
  * Grading is stateless: `--grade my.json` takes a mapping of case id to {verdict, code}
    and prints PASS/FAIL per case. It refuses to grade a partial answer set — silence
    scores nothing, and a case that is missing is reported as missing, not as passed.
  * `--selfcheck` runs *our* verifier over the corpus. It is marked SELF, because a run
    by the author is not an outside run. It proves the corpus is consistent with our code,
    and nothing more.

Known blind spot, kept in the file rather than papered over: duplicate JSON member names
are invisible to Python's parser (the last value wins), so `C15 duplicate member names`
does not exist as a case — we cannot grade something our own reader cannot see. A profile
that requires rejection of duplicate names would need a stricter reader; saying so here
is better than claiming a case we do not have.

Run:
    python d4conformance/corpus.py --build
    python d4conformance/corpus.py --selfcheck
    python d4conformance/corpus.py --grade path/to/your-verdicts.json
Exit: 0 on success, 1 if any case fails or a submission is incomplete.
"""
import json, os, sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "corpus")
sys.path.insert(0, HERE)


def load():
    import verify_order
    return verify_order


def build():
    v = load()
    os.makedirs(OUT, exist_ok=True)
    index = []
    for i, (name, factory, want_v, want_step, want_code, why) in enumerate(v.CASES, 1):
        cid = name.split()[0]
        d = os.path.join(OUT, cid)
        os.makedirs(d, exist_ok=True)
        bundle = factory()
        json.dump(bundle, open(os.path.join(d, "bundle.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, sort_keys=True)
        exp = {"case": cid, "title": name[len(cid):].strip(), "class": why,
               "expected_verdict": want_v, "expected_first_failure_step": want_step,
               "expected_code": want_code,
               "note": "expected values are pinned in corpus.py and in this file; grading "
                       "never recomputes them from a submission"}
        json.dump(exp, open(os.path.join(d, "expected.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, sort_keys=True)
        index.append(exp)
    json.dump({"cases": index,
               "count": len(index),
               "policy": "fixed bundles, pinned expectations, stateless grading; "
                         "S1/S2 of our verifier are keyed-digest stand-ins, so this corpus "
                         "tests ordering and branching, not a signature profile."},
              open(os.path.join(OUT, "INDEX.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1, sort_keys=True)
    print("built %d cases into %s" % (len(index), OUT))
    for e in index:
        print("  %-4s %-58s %-20s %s" % (e["case"], e["title"], e["expected_verdict"],
                                          e["expected_code"] or "-"))
    return 0


def selfcheck():
    v = load()
    ok = 0
    print("SELF RUN — author's own verifier over the corpus (does not count as an outside run)")
    for i, (name, factory, want_v, want_step, want_code, _why) in enumerate(v.CASES, 1):
        got_v, got_step, got_code = v.verify(factory())
        good = (got_v, got_step, got_code) == (want_v, want_step, want_code)
        ok += good
        print("  %s %-4s %-50s %s" % ("PASS" if good else "FAIL", name.split()[0],
                                      name[len(name.split()[0]):].strip(),
                                      got_code or got_v))
    print("SELF %d/%d — this line may not be quoted as independent verification" % (ok, len(v.CASES)))
    return 0 if ok == len(v.CASES) else 1


def grade(path):
    v = load()
    sub = json.load(open(path, encoding="utf-8"))
    if isinstance(sub, dict) and "verdicts" in sub:
        sub = sub["verdicts"]
    ids = [name.split()[0] for name, *_ in v.CASES]
    missing = [c for c in ids if c not in sub]
    extra = [c for c in sub if c not in ids]
    ok = 0
    rows = []
    for i, (name, _f, want_v, want_step, want_code, _why) in enumerate(v.CASES, 1):
        cid = name.split()[0]
        got = sub.get(cid) or {}
        gv = str(got.get("verdict", "")).strip().upper()
        gc = str(got.get("code") or "-").strip().upper()
        good = (gv == want_v) and (gc == (want_code or "-").upper())
        ok += good
        rows.append((cid, good, gv or "(missing)", gc, want_v, want_code or "-"))
    print("GRADE %s" % os.path.basename(path))
    for cid, good, gv, gc, wv, wc in rows:
        print("  %s %-4s you=%-20s/%-32s want=%s/%s"
              % ("PASS" if good else "FAIL", cid, gv, gc, wv, wc))
    if missing:
        print("  INCOMPLETE: %d case(s) missing (%s) — missing is not passed" % (len(missing), ",".join(missing)))
    if extra:
        print("  NOTE: %d unknown case id(s) ignored (%s)" % (len(extra), ",".join(sorted(extra))))
    print("GRADE %d/%d%s" % (ok, len(ids), "" if not missing else " (answer set incomplete)"))
    return 0 if ok == len(ids) and not missing else 1


def main():
    if "--build" in sys.argv:
        return build()
    if "--selfcheck" in sys.argv:
        return selfcheck()
    if "--grade" in sys.argv:
        return grade(sys.argv[sys.argv.index("--grade") + 1])
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
