//! Chapter 11: differential test of the Rust engine against
//! the reference model, driven by proptest.
//! MODEL: command for the model (default: the Python stand-in;
//! in CI, the Lean binary `.lake/build/bin/store-model`).
//! ENGINE_BUGGY=1 switches on the planted off-by-one.
use proptest::prelude::*;
use std::io::Write;
use std::process::{Command, Stdio};
use store::Engine;

fn command() -> impl Strategy<Value = String> {
    // Small domains on purpose: collisions must be common.
    prop_oneof![
        (0..4u64, 0..3u64, 0..3u64)
            .prop_map(|(s, p, o)| format!("add {s} {p} {o}")),
        (0..5u64, 0..5u64)
            .prop_map(|(lo, hi)| format!("scan {lo} {hi}")),
    ]
}

fn run_model(cmds: &[String]) -> Vec<String> {
    let model = std::env::var("MODEL")
        .unwrap_or("python3 tests/model_store.py".into());
    let mut parts = model.split_whitespace();
    let mut child = Command::new(parts.next().unwrap())
        .args(parts)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()
        .expect("model starts");
    let input = cmds.join("\n") + "\n";
    let mut stdin = child.stdin.take().unwrap();
    stdin.write_all(input.as_bytes()).unwrap();
    drop(stdin);
    let out = child.wait_with_output().unwrap();
    let text = String::from_utf8(out.stdout).unwrap();
    text.lines().map(normalize).collect()
}

/// The spec says scan results are equal up to reordering,
/// so compare each line as a sorted bag of tokens.
fn normalize(line: &str) -> String {
    let mut toks: Vec<&str> = line.split_whitespace().collect();
    toks.sort_unstable();
    toks.join(" ")
}

proptest! {
    #![proptest_config(ProptestConfig::with_cases(200))]
    #[test]
    fn engine_agrees_with_model(
        cmds in prop::collection::vec(command(), 1..12)
    ) {
        let buggy = std::env::var("ENGINE_BUGGY").is_ok();
        let mut engine = Engine::new(buggy);
        let got: Vec<String> = cmds
            .iter()
            .map(|c| normalize(&engine.exec(c)))
            .collect();
        prop_assert_eq!(got, run_model(&cmds));
    }
}
