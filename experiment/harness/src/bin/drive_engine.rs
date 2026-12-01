//! Workflow C helper: drive `store::Engine` with protocol lines from stdin
//! and print each reply on its own line. The gate greps the replies for
//! `error: index integrity` (the snapshot check firing inside the engine).
use std::io::{self, BufRead};
use store::Engine;

fn main() {
    let mut engine = Engine::new(false);
    for line in io::stdin().lock().lines() {
        println!("{}", engine.exec(&line.unwrap()));
    }
}
