use std::error::Error;
use std::fmt;
use std::time::{Duration, Instant};
use wasmtime::{
    Caller, Engine, ExternType, Linker, Module, Mutability, ResourceLimiter,
    Result, Store, Trap, UpdateDeadline, ValType,
};
use crate::protocol::{MAILBOX, required, write_frame};

const FUEL: u64 = 4_000_000;
const MAX_PAGES: usize = 4;
const MAX_MEMORY: usize = MAX_PAGES * MAILBOX;

pub fn compatible(module: &Module) -> bool {
    let resources = module.resources_required();
    if resources.num_memories != 1 || resources.num_tables != 0 {
        return false;
    }
    if !matches!(module.get_export("memory"), Some(ExternType::Memory(m))
        if !m.is_64() && !m.is_shared() && m.page_size() == MAILBOX as u64) {
        return false;
    }
    if !matches!(module.get_export("im_v1_mailbox"), Some(ExternType::Global(g))
        if g.mutability() == Mutability::Const && matches!(g.content(), ValType::I32)) {
        return false;
    }
    if !matches!(module.get_export("im_v1_event"), Some(ExternType::Func(f))
        if matches!(f.params().collect::<Vec<_>>().as_slice(), [ValType::I32]) && f.results().len() == 0) {
        return false;
    }
    let mut imports = module.imports();
    match imports.next() {
        None => true,
        Some(import) => import.module() == "im_v1" && import.name() == "call"
            && matches!(import.ty(), ExternType::Func(f)
                if matches!(f.params().collect::<Vec<_>>().as_slice(), [ValType::I32])
                && matches!(f.results().collect::<Vec<_>>().as_slice(), [ValType::I32]))
            && imports.next().is_none(),
    }
}

struct Invocation {
    offset: Option<usize>,
    deadline: Instant,
    denied: bool,
}

impl ResourceLimiter for Invocation {
    fn memory_growing(&mut self, _: usize, desired: usize, maximum: Option<usize>) -> Result<bool> {
        if desired > MAX_MEMORY {
            self.denied = true;
            return Ok(false);
        }
        Ok(maximum.is_none_or(|max| desired <= max))
    }
    fn memory_grow_failed(&mut self, error: wasmtime::Error) -> Result<()> {
        Err(error)
    }
    fn table_growing(&mut self, _: usize, _: usize, _: Option<usize>) -> Result<bool> {
        wasmtime::bail!("unexpected table after compatibility check")
    }
    fn instances(&self) -> usize { 1 }
    fn memories(&self) -> usize { 1 }
    fn tables(&self) -> usize { 0 }
}

#[derive(Debug)]
struct InvalidGuest;
impl fmt::Display for InvalidGuest {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { f.write_str("invalid guest invocation") }
}
impl Error for InvalidGuest {}

fn bridge(mut caller: Caller<'_, Invocation>, length: i32) -> Result<i32> {
    if caller.data().offset.is_none() || !(1..=MAILBOX as i32).contains(&length) {
        return Err(InvalidGuest.into());
    }
    if Instant::now() >= caller.data().deadline {
        return Err(Trap::Interrupt.into());
    }
    let offset = caller.data().offset.ok_or(InvalidGuest)?;
    let memory = caller.get_export("memory").and_then(|x| x.into_memory())
        .ok_or_else(|| wasmtime::Error::msg("validated memory missing"))?;
    let request = memory.data(&caller).get(offset..offset + length as usize).ok_or(InvalidGuest)?;
    if std::str::from_utf8(request).is_err() {
        return Err(InvalidGuest.into());
    }
    write_frame(b'Q', request)?;
    // Trusted supervisor checks JSON/schema, current authorization and any
    // committed result. A broken or late reply is an infrastructure error.
    let reply = required(&[(b'A', 1, MAILBOX), (b'L', 1, MAILBOX), (b'B', 0, 0)])?;
    if Instant::now() >= caller.data().deadline {
        wasmtime::bail!("bridge reply exceeded invocation deadline");
    }
    if reply.tag == b'B' { return Err(InvalidGuest.into()); }
    std::str::from_utf8(&reply.bytes)?;
    if reply.tag == b'L' { caller.data_mut().denied = true; }
    memory.write(&mut caller, offset, &reply.bytes)?;
    Ok(reply.bytes.len() as i32)
}

pub fn invoke(engine: &Engine, module: &Module, event: Option<&[u8]>) -> Result<u8> {
    // The compatible module defines exactly one standard-size memory32.
    // Wasmtime's instantiation error for its initial minimum is untyped.
    if module.resources_required().max_initial_memory_size > Some(MAX_PAGES as u64) {
        return Ok(b'V');
    }
    let mut linker = Linker::new(engine);
    linker.func_wrap("im_v1", "call", bridge)?;
    let mut store = Store::new(engine, Invocation {
        offset: None,
        deadline: Instant::now() + Duration::from_millis(50),
        denied: false,
    });
    store.limiter(|state| state);
    store.set_fuel(FUEL)?;
    store.epoch_deadline_callback(|ctx| {
        if Instant::now() >= ctx.data().deadline { return Err(Trap::Interrupt.into()); }
        Ok(UpdateDeadline::Continue(1))
    });
    store.set_epoch_deadline(1);
    store.data_mut().deadline = Instant::now() + Duration::from_millis(50);
    let result: Result<()> = (|| {
        let instance = linker.instantiate(&mut store, module)?;
        let memory = instance.get_memory(&mut store, "memory")
            .ok_or_else(|| wasmtime::Error::msg("validated memory missing"))?;
        let offset = instance.get_global(&mut store, "im_v1_mailbox")
            .and_then(|global| global.get(&mut store).i32())
            .ok_or_else(|| wasmtime::Error::msg("validated mailbox missing"))? as u32 as usize;
        if offset.checked_add(MAILBOX).is_none_or(|end| end > memory.data_size(&store)) {
            return Err(InvalidGuest.into());
        }
        // A health check stops before enabling the bridge or running the handler.
        let Some(event) = event else { return Ok(()); };
        store.data_mut().offset = Some(offset);
        memory.write(&mut store, offset, event)?;
        let handler = instance.get_typed_func::<i32, ()>(&mut store, "im_v1_event")?;
        handler.call(&mut store, event.len() as i32)?;
        Ok(())
    })();
    match result {
        Ok(()) if store.data().denied => Ok(b'V'),
        Ok(()) if Instant::now() >= store.data().deadline => Ok(b'T'),
        Ok(()) => Ok(b'S'),
        Err(error) if error.is::<InvalidGuest>() => Ok(if store.data().denied { b'V' } else { b'B' }),
        Err(error) => match error.downcast_ref::<Trap>() {
            Some(Trap::OutOfFuel) => Ok(b'V'),
            Some(Trap::Interrupt) => Ok(b'T'),
            Some(Trap::StackOverflow | Trap::MemoryOutOfBounds | Trap::IntegerOverflow
                 | Trap::IntegerDivisionByZero | Trap::BadConversionToInteger
                 | Trap::UnreachableCodeReached | Trap::BadSignature | Trap::NullReference
                 | Trap::ArrayOutOfBounds | Trap::CastFailure | Trap::AllocationTooLarge
                 | Trap::UnhandledTag) => Ok(b'P'),
            _ => Err(error),
        },
    }
}
