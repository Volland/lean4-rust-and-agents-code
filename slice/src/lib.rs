//! Chapter 6, "Slicing a real component": a pure `step` core and a thin
//! imperative shell (mutex + I/O). The Lean model is
//! `Examples/Ch06Slice.lean` in the examples repository.
use std::sync::Mutex;
pub type Triple = (u64, u64, u64);

// Functional core: no locks, no I/O, no clock.
pub enum Cmd { Put(Triple), Flush, Tick { now_ms: u64 } }
pub enum Effect { AppendWal(Triple), WriteSegment(Vec<Triple>) }

pub struct Buf { pending: Vec<Triple>, last_flush_ms: u64, max: usize }

impl Buf {
    pub fn step(&mut self, cmd: Cmd) -> Vec<Effect> {
        match cmd {
            Cmd::Put(t) => {
                self.pending.push(t);
                if self.pending.len() >= self.max {
                    let seg = std::mem::take(&mut self.pending);
                    vec![Effect::AppendWal(t), Effect::WriteSegment(seg)]
                } else {
                    vec![Effect::AppendWal(t)]
                }
            }
            Cmd::Flush => vec![Effect::WriteSegment(std::mem::take(&mut self.pending))],
            Cmd::Tick { now_ms } if now_ms.saturating_sub(self.last_flush_ms) >= 1000 => {
                self.last_flush_ms = now_ms;
                vec![Effect::WriteSegment(std::mem::take(&mut self.pending))]
            }
            Cmd::Tick { .. } => vec![],
        }
    }
}

pub trait Io { fn perform(&mut self, e: Effect) -> std::io::Result<()>; }

// Imperative shell: the only code that touches threads and disk.
pub fn handle(buf: &Mutex<Buf>, io: &mut impl Io, cmd: Cmd) -> std::io::Result<()> {
    let mut b = buf.lock().unwrap();
    for e in b.step(cmd) {
        io.perform(e)?; // under the lock, in the order step chose
    }
    Ok(())
}
