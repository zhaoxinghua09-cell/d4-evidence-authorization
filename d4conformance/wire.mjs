// Second-language check for d4conformance/wire.py. NOT a D4 requirement.
//
// Why this file exists: Python agreeing with itself proves nothing about a wire format.
// This reader is written independently against the same published vectors: it decodes the
// COSE_Sign1 envelope, recomputes the Sig_structure, verifies Ed25519 with node:crypto, and
// re-canonicalises the payload with its own JCS implementation (member order, no floats,
// no duplicate names). If it disagrees with wire.py on any vector, the vector is wrong or
// the format is underspecified, and either way it must be said out loud.
//
// Boundary: Rust is not installed on this machine. Two languages is not three, and the
// page that cites this file says so.
//
// Run:  node d4conformance/wire.mjs        -> "JS 8/8", exit 0 if all vectors agree
// Exit: 0 if every vector gets the verdict the vector pins; 1 otherwise.

import { readFileSync } from 'node:fs';
import { verify as cryptoVerify, createPublicKey } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const HERE = dirname(fileURLToPath(import.meta.url));
const VEC = join(HERE, 'wire_vectors', 'vectors.json');
const vectors = JSON.parse(readFileSync(VEC, 'utf8')).vectors;

const b64uDecode = (s) => Buffer.from(s.replace(/-/g, '+').replace(/_/g, '/'), 'base64');
const SPKI_ED25519 = Buffer.from('302a300506032b6570032100', 'hex');

// ---------------------------------------------------------------- strict JSON
// JSON.parse keeps the last of duplicate names and accepts floats; both are refused here
// by a small parser that is deliberately not JSON.parse.
function strictParse(text) {
  let i = 0;
  const fail = (m) => { throw new Error(m); };
  const ws = () => { while (text[i] === ' ' || text[i] === '\n' || text[i] === '\r' || text[i] === '\t') i++; };
  function str() {
    const start = i; i++;
    while (i < text.length) {
      const c = text[i];
      if (c === '\\') { i += 2; continue; }
      if (c === '"') { i++; return JSON.parse(text.slice(start, i)); }
      i++;
    }
    return fail('unterminated string');
  }
  function value() {
    ws();
    const c = text[i];
    if (c === '{') {
      i++; ws();
      const obj = Object.create(null);
      const keys = new Set();
      if (text[i] === '}') { i++; return obj; }
      while (true) {
        ws(); const k = str();
        if (keys.has(k)) fail('duplicate-name:' + k);
        keys.add(k);
        ws(); if (text[i] !== ':') fail('expected colon'); i++;
        obj[k] = value(); ws();
        if (text[i] === ',') { i++; continue; }
        if (text[i] === '}') { i++; return obj; }
        fail('expected , or }');
      }
    }
    if (c === '[') {
      i++; ws(); const arr = [];
      if (text[i] === ']') { i++; return arr; }
      while (true) {
        arr.push(value()); ws();
        if (text[i] === ',') { i++; continue; }
        if (text[i] === ']') { i++; return arr; }
        fail('expected , or ]');
      }
    }
    if (c === '"') return str();
    if (c === '-' || (c >= '0' && c <= '9')) {
      let s = ''; while (i < text.length && /[-+0-9.eE]/.test(text[i])) { s += text[i]; i++; }
      if (s.includes('.') || s.includes('e') || s.includes('E')) fail('reject-float:' + s);
      if (/^-?0[0-9]/.test(s)) fail('reject-leading-zero:' + s);
      const bi = BigInt(s); if (bi > 9007199254740991n || bi < -9007199254740991n) fail('reject-unsafe-integer:' + s);
      return Number(s);
    }
    if (text.startsWith('null', i)) { i += 4; return null; }
    if (text.startsWith('true', i)) { i += 4; return true; }
    if (text.startsWith('false', i)) { i += 5; return false; }
    return fail('unexpected character ' + c);
  }
  const v = value(); ws();
  if (i !== text.length) fail('trailing bytes');
  return v;
}

// ---------------------------------------------------------------- JCS (RFC 8785 subset)
function jcs(value) {
  if (value === null) return 'null';
  if (typeof value === 'boolean') return value ? 'true' : 'false';
  if (typeof value === 'number') {
    if (!Number.isSafeInteger(value)) throw new Error('unsafe integer in payload');
    return String(value);
  }
  if (typeof value === 'string') return JSON.stringify(value);
  if (Array.isArray(value)) return '[' + value.map(jcs).join(',') + ']';
  const keys = Object.keys(value).sort(); // UTF-16 code units, as JCS requires
  return '{' + keys.map((k) => JSON.stringify(k) + ':' + jcs(value[k])).join(',') + '}';
}

// ---------------------------------------------------------------- minimal CBOR
function cborDecode(buf) {
  let p = 0;
  function head() {
    const ib = buf[p++];
    const major = ib >> 5, ai = ib & 0x1f;
    if (ai < 24) return [major, ai];
    if (ai === 24) return [major, buf[p++]];
    if (ai === 25) { const v = buf.readUInt16BE(p); p += 2; return [major, v]; }
    if (ai === 26) { const v = buf.readUInt32BE(p); p += 4; return [major, v]; }
    throw new Error('indefinite or 64-bit length unsupported');
  }
  function item() {
    const [major, n] = head();
    if (major === 0) return n;
    if (major === 1) return -1 - n;
    if (major === 2) { const b = buf.subarray(p, p + n); p += n; return Buffer.from(b); }
    if (major === 3) { const s = buf.subarray(p, p + n).toString('utf8'); p += n; return s; }
    if (major === 4) { const a = []; for (let k = 0; k < n; k++) a.push(item()); return a; }
    if (major === 5) {
      const m = new Map(); for (let k = 0; k < n; k++) { const key = item(); m.set(key, item()); } return m;
    }
    if (major === 7 && n === 20) return false;
    if (major === 7 && n === 21) return true;
    if (major === 7 && n === 22) return null;
    throw new Error('unsupported major ' + major);
  }
  return item();
}

function cborBytes(items) {
  // canonical CBOR for the Sig_structure: array(4) [text, bytes, bytes, bytes]
  const parts = [];
  parts.push(Buffer.from([0x84]));
  for (const it of items) {
    if (typeof it === 'string') {
      const b = Buffer.from(it, 'utf8');
      parts.push(encodeLen(3, b.length), b);
    } else {
      parts.push(encodeLen(2, it.length), it);
    }
  }
  return Buffer.concat(parts);
}

function encodeLen(major, n) {
  if (n < 24) return Buffer.from([(major << 5) | n]);
  if (n < 256) return Buffer.from([(major << 5) | 24, n]);
  if (n < 65536) { const b = Buffer.alloc(3); b[0] = (major << 5) | 25; b.writeUInt16BE(n, 1); return b; }
  const b = Buffer.alloc(5); b[0] = (major << 5) | 26; b.writeUInt32BE(n, 1); return b;
}

// ---------------------------------------------------------------- per-vector verdict
function verdict(v) {
  if (v.expect === 'reject-float' || v.expect === 'reject-duplicate') {
    try { strictParse(v.raw_text); return 'accept'; } catch (e) { return e.message.split(':')[0]; }
  }
  const cose = b64uDecode(v.cose_signed);
  let msg;
  try { msg = cborDecode(cose); } catch { return 'reject:not-cbor'; }
  if (!Array.isArray(msg) || msg.length !== 4) return 'reject:not-a-four-element-array';
  const [prot, payload, sig] = msg;
  let hdr;
  try { hdr = cborDecode(prot); } catch { return 'reject:protected-not-cbor'; }
  if (hdr.get(1) !== -8) return 'reject:alg-not-eddsa';
  if (!Buffer.from(hdr.get(4)).equals(Buffer.from(v.public_key))) return 'reject:kid-mismatch';
  const pub = createPublicKey({
    key: Buffer.concat([SPKI_ED25519, b64uDecode(v.public_key)]), format: 'der', type: 'spki' });
  const ok = cryptoVerify(null, cborBytes(['Signature1', Buffer.from(prot), Buffer.alloc(0), Buffer.from(payload)]),
    pub, Buffer.from(sig));
  if (!ok) return 'reject:signature-invalid';
  let canon;
  try { canon = Buffer.from(jcs(strictParse(payload.toString('utf8'))), 'utf8'); }
  catch { return 'reject:payload-not-canonical'; }
  if (!canon.equals(Buffer.from(payload))) return 'reject:payload-not-canonical';
  return 'accept';
}

let bad = 0;
for (const v of vectors) {
  const got = verdict(v);
  const ok = got === v.expect || got === 'reject:' + v.expect
    || (v.expect === 'reject-duplicate' && got === 'duplicate-name');
  if (!ok) bad++;
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${v.name.padEnd(26)} expect=${v.expect.padEnd(24)} got=${got}`);
}
console.log(`JS ${vectors.length - bad}/${vectors.length} vectors agree with the pinned verdicts`);
console.log('NOTE this is a second language, not a third: Rust is not installed here.');
process.exit(bad ? 1 : 0);
