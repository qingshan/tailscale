//! Stamps the git branch, commit, and build time into `tsctl`'s `info` property.

use std::process::Command;

fn run(cmd: &str, args: &[&str]) -> String {
    Command::new(cmd)
        .args(args)
        .output()
        .ok()
        .filter(|o| o.status.success())
        .map(|o| String::from_utf8_lossy(&o.stdout).trim().to_string())
        .unwrap_or_else(|| "unknown".into())
}

fn main() {
    let branch = run("git", &["rev-parse", "--abbrev-ref", "HEAD"]);
    let commit = run("git", &["rev-parse", "--short", "HEAD"]);
    let built_on = run("date", &["+%Y-%m-%d %H:%M:%S"]);
    println!("cargo:rustc-env=GIT_BRANCH={branch}");
    println!("cargo:rustc-env=GIT_COMMIT={commit}");
    println!("cargo:rustc-env=BUILD_TIME={built_on}");
    // Restamp on a source edit, a branch switch, or a commit. Paths are
    // relative to this crate; logs/HEAD gains a line on every commit.
    println!("cargo:rerun-if-changed=build.rs");
    println!("cargo:rerun-if-changed=src");
    println!("cargo:rerun-if-changed=../../.git/HEAD");
    println!("cargo:rerun-if-changed=../../.git/logs/HEAD");
}
