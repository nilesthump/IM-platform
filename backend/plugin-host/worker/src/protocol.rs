use std::io::{self, Read, Write};

pub const MODULE_MAX: usize = 1_048_576;
pub const MAILBOX: usize = 65_536;

pub struct Frame {
    pub tag: u8,
    pub bytes: Vec<u8>,
}

pub fn write_frame(tag: u8, bytes: &[u8]) -> io::Result<()> {
    let length = u32::try_from(bytes.len()).map_err(io::Error::other)?;
    let mut pipe = io::stdout().lock();
    pipe.write_all(&[tag])?;
    pipe.write_all(&length.to_be_bytes())?;
    pipe.write_all(bytes)?;
    pipe.flush()
}

pub fn read_frame(allowed: &[(u8, usize, usize)]) -> io::Result<Option<Frame>> {
    let mut pipe = io::stdin().lock();
    let mut tag = [0];
    if pipe.read(&mut tag)? == 0 {
        return Ok(None);
    }
    let mut size = [0; 4];
    pipe.read_exact(&mut size)?;
    let count = u32::from_be_bytes(size) as usize;
    if !allowed.iter().any(|&(kind, min, max)| kind == tag[0] && (min..=max).contains(&count)) {
        return Err(io::Error::new(io::ErrorKind::InvalidData, "unexpected worker frame"));
    }
    let mut bytes = vec![0; count];
    pipe.read_exact(&mut bytes)?;
    Ok(Some(Frame { tag: tag[0], bytes }))
}

pub fn required(allowed: &[(u8, usize, usize)]) -> io::Result<Frame> {
    read_frame(allowed)?.ok_or_else(|| io::Error::new(io::ErrorKind::UnexpectedEof, "supervisor disconnected"))
}
