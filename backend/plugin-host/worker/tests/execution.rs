use std::io::{Cursor, Read, Write};
use std::process::{Command, Output, Stdio};
use serde_json::Value;
use wasm_encoder::{
    BlockType, CodeSection, ConstExpr, EntityType, ExportKind, ExportSection, Function, FunctionSection,
    GlobalSection, GlobalType, ImportSection, Instruction, MemArg, MemorySection, MemoryType, Module, StartSection,
    TypeSection, ValType,
};

const CALLBACK: &[u8] = include_bytes!("../../../../contracts/fixtures/wasm-guest-v1/callback.wasm");
const GOLDEN: &str = include_str!("../../../../contracts/fixtures/wasm-guest-v1/golden.json");

fn frame(tag: u8, body: &[u8]) -> Vec<u8> {
    let mut data = vec![tag];
    data.extend_from_slice(&u32::try_from(body.len()).unwrap().to_be_bytes());
    data.extend_from_slice(body);
    data
}

fn run(frames: Vec<Vec<u8>>) -> Output {
    let mut worker = Command::new(env!("CARGO_BIN_EXE_wasm-worker"))
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn().unwrap();
    let mut input = worker.stdin.take().unwrap();
    for bytes in frames { input.write_all(&bytes).unwrap(); }
    drop(input);
    worker.wait_with_output().unwrap()
}

fn results(output: Output) -> Vec<(u8, Vec<u8>)> {
    assert!(output.status.success(), "{}", String::from_utf8_lossy(&output.stderr));
    let mut stream = Cursor::new(output.stdout.as_slice());
    let mut frames = Vec::new();
    while stream.position() < output.stdout.len() as u64 {
        let mut header = [0; 5];
        stream.read_exact(&mut header).unwrap();
        let length = u32::from_be_bytes(header[1..].try_into().unwrap()) as usize;
        assert!(length <= 65_536);
        let mut data = vec![0; length];
        stream.read_exact(&mut data).unwrap();
        frames.push((header[0], data));
    }
    frames
}

fn event() -> Vec<u8> {
    let golden: Value = serde_json::from_str(GOLDEN).unwrap();
    serde_json::to_vec(&golden["events"][0]).unwrap()
}

#[test]
fn registered_callback_uses_golden_query_and_action() {
    let golden: Value = serde_json::from_str(GOLDEN).unwrap();
    let exchanges = &golden["exchanges"];
    let input = vec![frame(b'M', CALLBACK), frame(b'E', &event()),
        frame(b'A', &serde_json::to_vec(&exchanges[0]["result"]).unwrap()),
        frame(b'A', &serde_json::to_vec(&exchanges[1]["result"]).unwrap())];
    let replies = results(run(input));
    assert_eq!(replies.len(), 4);
    assert_eq!(replies[0], (b'R', vec![]));
    for (index, (tag, bytes)) in replies[1..3].iter().enumerate() {
        assert_eq!(*tag, b'Q');
        assert_eq!(serde_json::from_slice::<Value>(bytes).unwrap(), exchanges[index]["request"]);
    }
    assert_eq!(replies[3], (b'S', vec![]));
}

fn guest(pages: u64, offset: i32, handler: &[Instruction], start: Option<&[Instruction]>) -> Vec<u8> {
    guest_with_import(pages, offset, handler, start, None)
}

fn guest_with_import(pages: u64, offset: i32, handler: &[Instruction], start: Option<&[Instruction]>,
                     import: Option<(&str, &str, EntityType)>) -> Vec<u8> {
    let mut module = Module::new();
    let mut types = TypeSection::new();
    types.ty().function([ValType::I32], []);
    types.ty().function([], []);
    types.ty().function([ValType::I32], [ValType::I32]);
    module.section(&types);

    if let Some((namespace, name, ty)) = import {
        module.section(ImportSection::new().import(namespace, name, ty));
    }
    let handler_index = u32::from(matches!(import, Some((_, _, EntityType::Function(_)))));
    let mut functions = FunctionSection::new();
    functions.function(0);
    if start.is_some() { functions.function(1); }
    module.section(&functions);
    if !matches!(import, Some((_, _, EntityType::Memory(_)))) {
        module.section(MemorySection::new().memory(MemoryType {
            minimum: pages, maximum: None, memory64: false, shared: false, page_size_log2: None
        }));
    }
    module.section(GlobalSection::new().global(
        GlobalType { val_type: ValType::I32, mutable: false, shared: false },
        &ConstExpr::i32_const(offset),
    ));
    module.section(ExportSection::new()
        .export("memory", ExportKind::Memory, 0)
        .export("im_v1_mailbox", ExportKind::Global, 0)
        .export("im_v1_event", ExportKind::Func, handler_index));
    if start.is_some() { module.section(&StartSection { function_index: handler_index + 1 }); }
    let mut code = CodeSection::new();
    for instructions in std::iter::once(handler).chain(start) {
        let mut function = Function::new([(1, ValType::I32)]);
        for instruction in instructions { function.instruction(instruction); }
        function.instruction(&Instruction::End);
        code.function(&function);
    }
    module.section(&code);
    module.finish()
}

fn outcome(module: Vec<u8>, expected: u8) {
    let output = run(vec![frame(b'M', &module), frame(b'E', &event())]);
    assert_eq!(results(output), [(b'R', vec![]), (expected, vec![])]);
}

#[test]
fn distinguishes_initial_and_growth_limits_from_guest_traps_and_invalid_mailboxes() {
    outcome(guest(4, 0, &[], None), b'S');
    outcome(guest(5, 0, &[], None), b'V');
    let grow = [Instruction::I32Const(1), Instruction::MemoryGrow(0), Instruction::Drop];
    outcome(guest(4, 0, &grow, None), b'V');
    outcome(guest(4, 0, &[], Some(&grow)), b'V');
    outcome(guest(1, 0, &[Instruction::Unreachable], None), b'P');
    outcome(guest(1, -1, &[], None), b'B');
}

#[test]
fn start_and_handler_consume_one_fuel_budget() {
    use Instruction::*;
    // Each bounded phase fits on its own. Running both in one invocation
    // consumes more than the four million fuel assigned to its Store.
    let work = [I32Const(600_000), LocalSet(0), Loop(BlockType::Empty),
                LocalGet(0), I32Const(1), I32Sub, LocalTee(0), BrIf(0), End];
    outcome(guest(1, 0, &work, None), b'S');
    outcome(guest(1, 0, &[], Some(&work)), b'S');
    outcome(guest(1, 0, &work, Some(&work)), b'V');
}

#[test]
fn rejects_incompatible_modules_and_recovers_for_next_request() {
    let valid = guest(1, 0, &[], None);
    let output = run(vec![frame(b'M', b"invalid"), frame(b'M', &valid), frame(b'E', &event())]);
    assert_eq!(results(output), [(b'I', vec![]), (b'R', vec![]), (b'S', vec![])]);
}

#[test]
fn only_the_declared_bridge_can_be_imported() {
    let bridge_signature = EntityType::Function(2);
    let memory = EntityType::Memory(MemoryType {
        minimum: 1, maximum: None, memory64: false, shared: false, page_size_log2: None,
    });
    // These are import declarations only. The handler does not call any of them.
    for (namespace, name, ty) in [
        ("database", "query", bridge_signature),
        ("wasi_snapshot_preview1", "path_open", bridge_signature),
        ("wasi:sockets/tcp", "connect", bridge_signature),
        ("another_instance", "memory", memory),
    ] {
        let module = guest_with_import(1, 0, &[], None, Some((namespace, name, ty)));
        assert_eq!(results(run(vec![frame(b'M', &module)])), [(b'I', vec![])], "{namespace}.{name}");
    }
    outcome(guest_with_import(1, 0, &[], None, Some(("im_v1", "call", bridge_signature))), b'S');
}

#[test]
fn consecutive_instances_start_with_private_zeroed_memory() {
    use Instruction::*;
    let word = MemArg { offset: 0, align: 2, memory_index: 0 };
    let private_word = 65_536;
    let handler = [
        I32Const(private_word), I32Load(word), If(BlockType::Empty), Unreachable, End,
        I32Const(private_word), I32Const(37), I32Store(word),
        I32Const(private_word), I32Load(word), I32Const(37), I32Ne,
        If(BlockType::Empty), Unreachable, End,
    ];
    let module = guest(2, 0, &handler, None);
    let events = run(vec![frame(b'M', &module), frame(b'E', &event()),
                          frame(b'M', &module), frame(b'E', &event())]);
    assert_eq!(results(events), [(b'R', vec![]), (b'S', vec![]), (b'R', vec![]), (b'S', vec![])]);
}

#[test]
fn corrupt_bridge_reply_fails_the_worker() {
    let output = run(vec![frame(b'M', CALLBACK), frame(b'E', &event()), frame(b'?', &[])]);
    assert!(!output.status.success());
    assert!(String::from_utf8(output.stderr).unwrap().contains("unexpected worker frame"));
}

#[test]
fn late_bridge_reply_propagates_as_host_failure() {
    let mut worker = Command::new(env!("CARGO_BIN_EXE_wasm-worker"))
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .spawn().unwrap();
    let mut input = worker.stdin.take().unwrap();
    let mut output = worker.stdout.take().unwrap();
    input.write_all(&frame(b'M', CALLBACK)).unwrap();

    let mut header = [0; 5];
    output.read_exact(&mut header).unwrap();
    assert_eq!(&header, b"R\0\0\0\0");
    input.write_all(&frame(b'E', &event())).unwrap();
    output.read_exact(&mut header).unwrap();
    assert_eq!(header[0], b'Q');
    let length = u32::from_be_bytes(header[1..].try_into().unwrap()) as usize;
    assert!((1..=65_536).contains(&length));
    output.read_exact(&mut vec![0u8; length]).unwrap();

    // The guest is blocked in a trusted bridge operation past the wall limit.
    std::thread::sleep(std::time::Duration::from_millis(80));
    let golden: Value = serde_json::from_str(GOLDEN).unwrap();
    let reply = serde_json::to_vec(&golden["exchanges"][0]["result"]).unwrap();
    input.write_all(&frame(b'A', &reply)).unwrap();
    drop(input);
    let status = worker.wait_with_output().unwrap();
    assert!(!status.status.success());
    assert!(String::from_utf8(status.stderr).unwrap().contains("bridge reply exceeded invocation deadline"));
    let mut remaining = Vec::new();
    output.read_to_end(&mut remaining).unwrap();
    assert!(remaining.is_empty());
}
