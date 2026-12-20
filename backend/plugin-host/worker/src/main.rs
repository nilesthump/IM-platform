mod engine;
mod protocol;

use std::time::Duration;
use wasmtime::{Config, Engine, Module, Result};
use protocol::{MAILBOX, MODULE_MAX, read_frame, required, write_frame};

#[cfg(target_os = "linux")]
fn limit_native_memory() -> std::io::Result<()> {
    // An independent cap for the compiler, executable code and native mappings
    // in this single-slot worker. An allocation failure is a host failure.
    let bytes = 512 * 1024 * 1024;
    let limit = libc::rlimit { rlim_cur: bytes, rlim_max: bytes };
    // SAFETY: setrlimit reads this initialized structure during the call.
    if unsafe { libc::setrlimit(libc::RLIMIT_AS, &limit) } != 0 {
        return Err(std::io::Error::last_os_error());
    }
    Ok(())
}

fn main() -> Result<()> {
    #[cfg(target_os = "linux")]
    limit_native_memory()?;
    let mut config = Config::new();
    config.consume_fuel(true).epoch_interruption(true)
        .wasm_multi_memory(false).wasm_memory64(false)
        .max_wasm_stack(512 * 1024)
        .memory_reservation(4 * MAILBOX as u64)
        .memory_guard_size(MAILBOX as u64)
        .memory_reservation_for_growth(0);
    let engine = Engine::new(&config)?;
    let ticker = engine.clone();
    std::thread::spawn(move || loop {
        std::thread::sleep(Duration::from_millis(1));
        ticker.increment_epoch();
    });
    while let Some(artifact) = read_frame(&[(b'M', 1, MODULE_MAX)])? {
        if Module::validate(&engine, &artifact.bytes).is_err() {
            write_frame(b'I', &[])?;
            continue;
        }
        // After validation a compiler/internal failure must reach supervision.
        let module = Module::from_binary(&engine, &artifact.bytes)?;
        if !engine::compatible(&module) {
            write_frame(b'I', &[])?;
            continue;
        }
        write_frame(b'R', &[])?;
        let request = required(&[(b'E', 1, MAILBOX), (b'H', 0, 0)])?;
        let event = if request.tag == b'E' {
            std::str::from_utf8(&request.bytes)?;
            Some(request.bytes.as_slice())
        } else {
            None
        };
        let outcome = engine::invoke(&engine, &module, event)?;
        write_frame(outcome, &[])?;
    }
    Ok(())
}
