//! Runs rasn-compiler over ASN.1 modules.
//!
//! stdin: one job per line, `<asn1 file>\t<output prefix>\t<derive list>`
//! For each job writes `<prefix>.rs` (bindings) or `<prefix>.err` (compiler error), and
//! `<prefix>.warn` (warnings; rasn-compiler reports unsupported types as warnings and
//! leaves them out of the bindings).  stdout: `<prefix>\tok|err` per job.
use rasn_compiler::prelude::*;
use std::io::{BufRead, Write};

fn main() {
    std::panic::set_hook(Box::new(|_| {}));
    let stdin = std::io::stdin();
    for line in stdin.lock().lines() {
        let line = line.unwrap();
        let parts: Vec<&str> = line.split('\t').collect();
        if parts.len() < 3 {
            continue;
        }
        let prefix = parts[1].to_string();
        let derives = parts[2].to_string();
        let text = match std::fs::read_to_string(parts[0]) {
            Ok(t) => t,
            Err(e) => {
                std::fs::write(format!("{}.err", prefix), format!("cannot read input: {}", e)).unwrap();
                println!("{}\terr", prefix);
                continue;
            }
        };
        let res = std::panic::catch_unwind(move || {
            let mut cfg = RasnConfig::default();
            if !derives.is_empty() {
                cfg.type_annotations = vec![format!("#[derive({})]", derives)];
            }
            Compiler::<RasnBackend, _>::new_with_config(cfg)
                .add_asn_literal(text)
                .compile_to_string()
        });
        let (ok, body, warn) = match res {
            Ok(Ok(r)) => (
                true,
                r.generated,
                r.warnings.iter().map(|w| format!("{}\n", w)).collect::<String>(),
            ),
            Ok(Err(e)) => (false, format!("{}", e), String::new()),
            Err(p) => {
                let msg = if let Some(s) = p.downcast_ref::<String>() {
                    s.clone()
                } else if let Some(s) = p.downcast_ref::<&str>() {
                    s.to_string()
                } else {
                    "?".to_string()
                };
                (false, format!("rasn-compiler panicked: {}", msg), String::new())
            }
        };
        let _ = std::fs::remove_file(format!("{}.rs", prefix));
        let _ = std::fs::remove_file(format!("{}.err", prefix));
        std::fs::write(format!("{}.{}", prefix, if ok { "rs" } else { "err" }), body).unwrap();
        std::fs::write(format!("{}.warn", prefix), warn).unwrap();
        let mut o = std::io::stdout();
        writeln!(o, "{}\t{}", prefix, if ok { "ok" } else { "err" }).unwrap();
        o.flush().unwrap();
    }
}
