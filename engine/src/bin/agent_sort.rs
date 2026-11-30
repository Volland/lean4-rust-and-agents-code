// engine/src/bin/agent_sort.rs
use std::io::{self, BufRead};

/// "Fast" sort as an agent might write it: sorts, then
/// removes adjacent duplicates "to keep the output tidy".
/// Sorted? Yes. A permutation of the input? No.
fn agent_sort(mut xs: Vec<u64>) -> Vec<u64> {
    xs.sort_unstable();
    xs.dedup();
    xs
}

fn main() {
    let line =
        io::stdin().lock().lines().next().unwrap().unwrap();
    let xs: Vec<u64> = line
        .split_whitespace()
        .map(|t| t.parse().unwrap())
        .collect();
    let out: Vec<String> =
        agent_sort(xs).iter().map(|x| x.to_string()).collect();
    println!("{}", out.join(" "));
}
