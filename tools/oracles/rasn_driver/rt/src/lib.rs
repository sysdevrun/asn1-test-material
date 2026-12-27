//! Runtime of the per-module test binaries of the rasn oracle adapter.
//!
//! A test binary is `fn main() { rasn_oracle_rt::run(lookup) }` where `lookup` maps the
//! ASN.1 type names of one module to [`Ops`] for the generated Rust type.
//!
//! Work file (argv[1]), one operation per line:
//!     <key>\tE\t<type name>\t<value as JSON>          JSON -> Rust value -> rasn::uper::encode
//!     <key>\tD\t<type name>\t<hex of the encoding>    rasn::uper::decode -> Rust value -> JSON
//! Result file (argv[2]), one line per operation, flushed line by line:
//!     <key>\tok\t<hex | JSON>
//!     <key>\tvalue\t<message>      the value layer failed (not rasn's UPER codec)
//!     <key>\terror\t<message>      rasn's UPER codec returned an error or panicked
//!     <key>\tnotype\t              the type is not part of this binary
pub mod de;
pub mod enc;

use std::cell::RefCell;
use std::io::{BufRead, Write};
use std::panic::{catch_unwind, AssertUnwindSafe};

pub struct Outcome {
    pub status: &'static str,
    pub payload: String,
}

pub struct Ops {
    pub enc: fn(&str) -> Outcome,
    pub dec: fn(&[u8]) -> Outcome,
}

pub fn ops<T: rasn::Encode + rasn::Decode>() -> Ops {
    Ops { enc: enc_op::<T>, dec: dec_op::<T> }
}

thread_local! {
    static PANIC: RefCell<String> = const { RefCell::new(String::new()) };
}

fn guarded<R>(f: impl FnOnce() -> Result<R, String>) -> Result<R, String> {
    match catch_unwind(AssertUnwindSafe(f)) {
        Ok(r) => r,
        Err(p) => {
            let msg = if let Some(s) = p.downcast_ref::<String>() {
                s.clone()
            } else if let Some(s) = p.downcast_ref::<&str>() {
                s.to_string()
            } else {
                String::new()
            };
            let place = PANIC.with(|c| c.borrow().clone());
            Err(format!("panic: {} [{}]", msg, place))
        }
    }
}

fn out(status: &'static str, payload: String) -> Outcome {
    Outcome { status, payload }
}

fn enc_op<T: rasn::Encode + rasn::Decode>(json: &str) -> Outcome {
    let value = guarded(|| {
        let root: serde_json::Value = serde_json::from_str(json).map_err(|e| format!("JSON: {e}"))?;
        T::decode(&mut de::Decoder::new(root)).map_err(|e| e.to_string())
    });
    let value: T = match value {
        Ok(v) => v,
        Err(e) => return out("value", e),
    };
    match guarded(|| rasn::uper::encode(&value).map_err(|e| e.to_string())) {
        Ok(bytes) => out("ok", bytes.iter().map(|b| format!("{:02X}", b)).collect()),
        Err(e) => out("error", e),
    }
}

fn dec_op<T: rasn::Encode + rasn::Decode>(data: &[u8]) -> Outcome {
    let value: T = match guarded(|| rasn::uper::decode::<T>(data).map_err(|e| e.to_string())) {
        Ok(v) => v,
        Err(e) => return out("error", e),
    };
    let json = guarded(|| {
        let mut encoder = enc::Encoder::new();
        value.encode(&mut encoder).map_err(|e| e.to_string())?;
        encoder.to_json().map(|v| v.to_string()).map_err(|e| e.to_string())
    });
    match json {
        Ok(j) => out("ok", j),
        Err(e) => out("value", e),
    }
}

fn unhex(s: &str) -> Option<Vec<u8>> {
    if s.len() % 2 != 0 || !s.is_ascii() {
        return None;
    }
    (0..s.len() / 2).map(|i| u8::from_str_radix(&s[2 * i..2 * i + 2], 16).ok()).collect()
}

pub fn run(lookup: fn(&str) -> Option<Ops>) {
    std::panic::set_hook(Box::new(|info| {
        let place = info.location().map(|l| format!("{}:{}", l.file(), l.line())).unwrap_or_default();
        PANIC.with(|c| *c.borrow_mut() = place);
    }));
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 3 {
        eprintln!("usage: {} <work file> <result file>", args[0]);
        std::process::exit(2);
    }
    let input = std::io::BufReader::new(std::fs::File::open(&args[1]).expect("work file"));
    let mut output = std::fs::File::create(&args[2]).expect("result file");
    for line in input.lines() {
        let line = line.expect("work file line");
        let mut parts = line.splitn(4, '\t');
        let (key, dir, name, payload) = match (parts.next(), parts.next(), parts.next(), parts.next()) {
            (Some(a), Some(b), Some(c), Some(d)) => (a, b, c, d),
            _ => continue,
        };
        let res = match lookup(name) {
            None => out("notype", String::new()),
            Some(ops) => match dir {
                "E" => (ops.enc)(payload),
                _ => match unhex(payload) {
                    Some(bytes) => (ops.dec)(&bytes),
                    None => out("value", "bad hex in work file".to_string()),
                },
            },
        };
        let payload = res.payload.replace('\\', "\\\\").replace('\n', "\\n").replace('\r', "\\r").replace('\t', "\\t");
        writeln!(output, "{}\t{}\t{}", key, res.status, payload).expect("result file");
        output.flush().expect("result file");
    }
}
