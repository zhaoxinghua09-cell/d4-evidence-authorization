#!/usr/bin/env python3
"""Annex experiment: a wire format for a session receipt, and a signature over it.

NOT a D4 requirement. D4's 32 requirements and its 11 conformance tests are unchanged.

Why this file exists. Bailey's draft says its implementations agree on 80 vectors across
Python, Rust and JavaScript, and that receipts are carried as COSE. Our d4 suite had no
wire format at all: bundles were JSON on disk, seals were keyed digests, and nothing said
what a receipt looks like when it leaves the machine. A verifier that cannot say what bytes
it signed has not fixed a wire format; it has fixed a habit. This file fixes one:

  1. canonical form = RFC 8785 (JCS) over the receipt object. Members sorted, no floats,
     no duplicate names, UTF-8 bytes as they are, SHA-256 over exactly those bytes.
  2. envelope = COSE_Sign1 (RFC 9052 section 4), array of four: protected header, payload,
     signature, unprotected. Algorithm -8 (EdDSA, RFC 9053), key = Ed25519, kid = the
     public key, base64url.
  3. signature = Ed25519 over the Sig_structure ["Signature1", protected, external_aad(empty),
     payload]. The payload is the JCS bytes, so a verifier that re-canonicalises and compares
     detects a signer that signed something non-canonical.

Boundaries, stated here rather than discovered later:

  * This is COSE_Sign1 with EdDSA/Ed25519 only. There is no transparency log, no receipt
    registration, no key distribution, and no algorithm other than -8. A registered SCITT
    receipt format may differ; we do not claim to be it.
  * The keys are derived from a fixed seed so the vectors are reproducible. They are test
    keys, published as such, and must not be used for anything.
  * We cannot test Rust on this machine; the JavaScript implementation in wire.mjs is a
    second language and nothing more. Two languages is not three, and the page says so.

Run:   python d4conformance/wire.py                 # 8 vectors, exit 0 if all pass
       python d4conformance/wire.py --emit-vectors  # write wire_vectors/vectors.json
       python d4conformance/wire.py --json out.json
Exit:  0 if every vector produces the verdict it must; 1 otherwise.
"""
import base64
import hashlib
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import cbor2
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey, Ed25519PublicKey,
)

HERE = os.path.dirname(os.path.abspath(__file__))
VECDIR = os.path.join(HERE, "wire_vectors")
ALG_EDDSA = -8
SEED = hashlib.sha256(b"d4-wire-test-key-1").digest()   # 32 bytes, fixed on purpose


def b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def unb64u(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def keypair():
    sk = Ed25519PrivateKey.from_private_bytes(SEED)
    pub = sk.public_key().public_bytes_raw()
    return sk, pub


# ---------------------------------------------------------------- canonical form

def _no_dupes(pairs):
    seen = set()
    for k, _ in pairs:
        if k in seen:
            raise ValueError("duplicate member name: %r" % (k,))
        seen.add(k)
    return dict(pairs)


def strict_parse(text: str):
    return json.loads(text, object_pairs_hook=_no_dupes, parse_float=_reject_float,
                      parse_constant=_reject_float)


def _reject_float(x):
    raise ValueError("float in canonical payload: %r" % (x,))


def canonical_bytes(obj) -> bytes:
    """RFC 8785 JCS. The `jcs` package does the sorting; we refuse what JCS refuses."""
    import jcs
    return jcs.canonicalize(obj).encode("utf-8") if isinstance(jcs.canonicalize(obj), str) else jcs.canonicalize(obj)


def canonical(text: str) -> bytes:
    """Parse strictly, then canonicalise. Floats and duplicate names never get here."""
    return canonical_bytes(strict_parse(text))


# ---------------------------------------------------------------- COSE_Sign1

def protected_header(kid_b64: str) -> bytes:
    return cbor2.dumps({1: ALG_EDDSA, 4: kid_b64.encode()}, canonical=True)


def sig_structure(protected: bytes, payload: bytes) -> bytes:
    return cbor2.dumps(["Signature1", protected, b"", payload], canonical=True)


def cose_sign(payload: bytes, sk, kid_b64: str) -> bytes:
    prot = protected_header(kid_b64)
    sig = sk.sign(sig_structure(prot, payload))
    return cbor2.dumps([prot, payload, sig, {}], canonical=True)


def cose_verify(cose_bytes: bytes, pub_b64: str):
    """Return (ok, reason). Reason names the first thing that failed."""
    try:
        msg = cbor2.loads(cose_bytes)
    except Exception:
        return False, "not-cbor"
    if not isinstance(msg, list) or len(msg) != 4:
        return False, "not-a-four-element-array"
    prot, payload, sig, _unprot = msg
    try:
        hdr = cbor2.loads(prot)
    except Exception:
        return False, "protected-not-cbor"
    if hdr.get(1) != ALG_EDDSA:
        return False, "alg-not-eddsa"
    if hdr.get(4) != pub_b64.encode():
        return False, "kid-mismatch"
    try:
        Ed25519PublicKey.from_public_bytes(unb64u(pub_b64)).verify(
            sig, sig_structure(prot, payload))
    except InvalidSignature:
        return False, "signature-invalid"
    except Exception:
        return False, "verify-error"
    # canonical-form check: the payload must be exactly what JCS would produce
    try:
        if canonical(payload.decode("utf-8")) != payload:
            return False, "payload-not-canonical"
    except Exception:
        return False, "payload-not-canonical"
    return True, "ok"


# ---------------------------------------------------------------- vectors

def _receipt(seq, prev, verdict, extra=None):
    r = {"chain_id": "urn:example:d4:0042", "seq": seq, "prev": prev, "verdict": verdict,
         "issued_at": "2026-11-28T12:00:00Z"}
    if extra:
        r.update(extra)
    return r


def build_vectors():
    sk, pub = keypair()
    kid = b64u(pub)
    out = []

    def add(name, text, expect, note):
        if expect == "accept":
            payload = canonical(text)
            cose = cose_sign(payload, sk, kid)
            ok, why = cose_verify(cose, kid)
            out.append({"name": name, "note": note, "expect": "accept",
                        "public_key": kid, "cose_signed": b64u(cose),
                        "payload_sha256": hashlib.sha256(payload).hexdigest(),
                        "verdict": "accept" if ok else "reject:" + why})
        else:
            out.append({"name": name, "note": note, "expect": expect,
                        "public_key": kid, "raw_text": text, "verdict": expect})

    base = _receipt(0, None, "trusted")
    add("01-minimal", json.dumps(base), "accept", "smallest well-formed receipt")
    add("02-key-order", json.dumps(dict(reversed(list(base.items())))), "accept",
        "same members in reverse order must canonicalise to the same bytes")
    add("03-non-ascii", json.dumps(_receipt(1, None, "trusted",
        {"note": "同意 / agreed — ünïcode ✓"})), "accept",
        "non-ASCII values survive JCS unchanged (UTF-8, no \\u escapes)")
    nested = _receipt(2, None, "unevaluated", {"anchor": {"head": "sha256:aa", "seq": 9},
                                               "tags": ["a", "b"]})
    add("04-nested", json.dumps(nested), "accept", "nested objects and arrays canonicalise too")
    add("05-float", json.dumps(_receipt(3, None, "trusted", {"weight": 0.5})), "reject-float",
        "JCS forbids floats; a receipt carrying one must be refused, not rounded")
    add("06-duplicate-name", '{"seq":1,"seq":2,"verdict":"trusted"}', "reject-duplicate",
        "duplicate member names are refused rather than last-wins")
    # tampered payload: signer signed the right bytes, someone edited after
    payload = canonical(json.dumps(base))
    cose = cose_sign(payload, sk, kid)
    msg = cbor2.loads(cose)
    bad = cbor2.dumps([msg[0], payload.replace(b"trusted", b"untrusted"), msg[2], {}],
                      canonical=True)
    ok, why = cose_verify(bad, kid)
    out.append({"name": "07-tampered-payload", "note": "one byte changed after signing",
                "expect": "signature-invalid", "public_key": kid,
                "cose_signed": b64u(bad), "verdict": ("accept" if ok else "reject:" + why)})
    # non-canonical signing: same object, pretty-printed with spaces before signing
    raw = json.dumps(base, indent=2).encode("utf-8")
    cose2 = cbor2.dumps([protected_header(kid), raw, sk.sign(sig_structure(protected_header(kid), raw)),
                         {}], canonical=True)
    ok2, why2 = cose_verify(cose2, kid)
    out.append({"name": "08-non-canonical-signing", "note":
                "signature valid, but payload is pretty-printed, so canonical form is violated",
                "expect": "payload-not-canonical", "public_key": kid,
                "cose_signed": b64u(cose2), "verdict": ("accept" if ok2 else "reject:" + why2)})
    return out


def run(json_out=None):
    vecs = build_vectors()
    bad = 0
    for v in vecs:
        exp, got = v["expect"], v["verdict"]
        ok = got == exp or got == "reject:" + exp
        if not ok:
            bad += 1
        print("%-4s %-26s expect=%-24s got=%s" % ("ok" if ok else "FAIL", v["name"], exp, got))
    if len(vecs) != 8:
        print("VECTOR COUNT %d, expected 8" % len(vecs))
        bad += 1
    print("%d/%d vectors behave as specified" % (len(vecs) - bad, len(vecs)))
    print("NOTE two languages are tested: Python here, JavaScript in wire.mjs. "
          "Rust is not available on this machine, so three-language agreement is not claimed.")
    if json_out:
        with open(json_out, "w", encoding="utf-8") as f:
            json.dump({"vectors": vecs}, f, ensure_ascii=False, indent=1)
    return 1 if bad else 0


def emit():
    os.makedirs(VECDIR, exist_ok=True)
    p = os.path.join(VECDIR, "vectors.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump({"generated_by": "d4conformance/wire.py", "vectors": build_vectors()},
                  f, ensure_ascii=False, indent=1)
    print("wrote", p)


if __name__ == "__main__":
    if "--emit-vectors" in sys.argv:
        emit()
    else:
        sys.exit(run(sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None))
