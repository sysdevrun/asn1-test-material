#!/usr/bin/env node
// Node side of the asn1-per-ts oracle adapter (see asn1_per_ts_oracle.py).
//
//     node asn1_per_ts_driver.mjs <work.json> <results.jsonl>
//
// work.json:
//     { "lib":    directory that holds node_modules/asn1-per-ts,
//       "asn":    path of the ASN.1 module text,
//       "schema": where to write the SchemaNode registry the library derives (optional),
//       "items":  [ { "i": 0, "type": "T", "op": "encode", "value": <transport> },
//                   { "i": 1, "type": "T", "op": "decode", "hex": "..." } ] }
//
// results.jsonl, one JSON document per line, flushed as it is produced so that a crash
// or an endless loop of the library can be attributed to one item:
//     { "compile": "ok", "types": [...] }  |  { "compile": "error", "stage": ..., "message": ... }
//     { "i": 0, "ok": true, "hex": "..." } |  { "i": 1, "ok": true, "value": <transport> }
//     { "i": 2, "ok": false, "error": "Error: ..." }
//     { "done": true }
//
// Transport encoding of values (JSON cannot carry these natively):
//     { "$bytes": "0a0b" }    Uint8Array
//     { "$bigint": "123" }    BigInt
//     { "$number": "NaN" }    a number JSON cannot write (NaN, Infinity, -Infinity, -0)
//     { "$undefined": true }  undefined           (results only)
//     { "$other": "..." }     anything unexpected (results only)
// Everything else is plain JSON and is handed to / taken from the library unchanged; the
// library's own shapes ({key, value} for CHOICE, {data, bitLength} for BIT STRING, ...)
// are produced and interpreted by the Python side.
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';

const [workPath, resultPath] = process.argv.slice(2);
if (!workPath || !resultPath) {
  process.stderr.write('usage: asn1_per_ts_driver.mjs <work.json> <results.jsonl>\n');
  process.exit(2);
}
const work = JSON.parse(fs.readFileSync(workPath, 'utf8'));
const out = fs.openSync(resultPath, 'w');
const emit = obj => fs.writeSync(out, JSON.stringify(obj) + '\n');

function describe(e) {
  if (e instanceof Error) {
    return `${e.name}: ${e.message}`;
  }
  return `thrown ${typeof e}: ${String(e)}`;
}

function hexToBytes(hex) {
  return Uint8Array.from(Buffer.from(hex, 'hex'));
}

function toNative(v) {
  if (v === null || typeof v !== 'object') return v;
  if (Array.isArray(v)) return v.map(toNative);
  if (typeof v.$bytes === 'string') return hexToBytes(v.$bytes);
  if (typeof v.$bigint === 'string') return BigInt(v.$bigint);
  if (typeof v.$number === 'string') return v.$number === '-0' ? -0 : Number(v.$number);
  const o = {};
  for (const [k, x] of Object.entries(v)) o[k] = toNative(x);
  return o;
}

function fromNative(v) {
  if (v === undefined) return { $undefined: true };
  if (v === null || typeof v === 'boolean' || typeof v === 'string') return v;
  if (typeof v === 'number') {
    if (!Number.isFinite(v) || Object.is(v, -0)) return { $number: Object.is(v, -0) ? '-0' : String(v) };
    return v;
  }
  if (typeof v === 'bigint') return { $bigint: v.toString() };
  if (ArrayBuffer.isView(v)) {
    return { $bytes: Buffer.from(v.buffer, v.byteOffset, v.byteLength).toString('hex') };
  }
  if (Array.isArray(v)) return v.map(fromNative);
  if (typeof v === 'object') {
    const proto = Object.getPrototypeOf(v);
    if (proto !== Object.prototype && proto !== null) return { $other: `${proto?.constructor?.name}: ${String(v)}` };
    const o = {};
    // a property that holds undefined is an absent component, as for JSON.stringify
    for (const [k, x] of Object.entries(v)) if (x !== undefined) o[k] = fromNative(x);
    return o;
  }
  return { $other: `${typeof v}: ${String(v)}` };
}

// ------------------------------------------------------------------ schema
// The same code path as `npx asn1-per-ts schema <file.asn>` (dist/cli/cli.js, load()):
// parseAsn1Module() then convertModuleToSchemaNodes(); then createCodecs() so that
// `$ref` nodes resolve.
let lib;
let codecs;
let stage = 'load';
let source = '';
try {
  const require = createRequire(path.join(work.lib, 'package.json'));
  lib = await import(pathToFileURL(require.resolve('asn1-per-ts')).href);
  stage = 'parse';
  source = fs.readFileSync(work.asn, 'utf8');
  const module = lib.parseAsn1Module(source);
  stage = 'convert';
  const schemas = lib.convertModuleToSchemaNodes(module);
  if (work.schema) {
    fs.writeFileSync(work.schema, JSON.stringify(schemas, null, 2) + '\n');
  }
  stage = 'codecs';
  codecs = lib.createCodecs(schemas);
  emit({ compile: 'ok', types: Object.keys(codecs) });
} catch (e) {
  let message = describe(e);
  const loc = e && e.location && e.location.start;
  if (loc) {
    // peggy syntax error: say where, and show the text the parser stopped at
    const near = source.slice(loc.offset, loc.offset + 40).split('\n')[0];
    message = `line ${loc.line}, column ${loc.column}, at ${JSON.stringify(near)}: ${message}`;
  }
  emit({ compile: 'error', stage, message });
  emit({ done: true });
  process.exit(0);
}

// ------------------------------------------------------------------ vectors
for (const item of work.items) {
  let res;
  try {
    const codec = Object.prototype.hasOwnProperty.call(codecs, item.type) ? codecs[item.type] : undefined;
    if (!codec) {
      throw new Error(`adapter: type ${item.type} is missing from the schema registry of the library`);
    }
    if (item.op === 'encode') {
      const hex = codec.encodeToHex(toNative(item.value));
      if (typeof hex !== 'string') throw new Error(`adapter: encodeToHex returned ${typeof hex}`);
      res = { i: item.i, ok: true, hex };
    } else {
      res = { i: item.i, ok: true, value: fromNative(codec.decodeFromHex(item.hex)) };
    }
  } catch (e) {
    res = { i: item.i, ok: false, error: describe(e) };
  }
  emit(res);
}
emit({ done: true });
fs.closeSync(out);
