// Copyright (c) 2026 Trent Nelson
// SPDX-License-Identifier: Apache-2.0
use std::{env, path::PathBuf};
fn main() {
    let sdk = PathBuf::from(env::var_os("PH_SDK").expect("Set PH_SDK"));
    let example = PathBuf::from(env::var_os("PH_EXAMPLE").expect("Set PH_EXAMPLE"));
    println!("cargo:rerun-if-env-changed=PH_SDK");
    println!("cargo:rerun-if-env-changed=PH_EXAMPLE");
    println!("cargo:rerun-if-changed=Bridge.cpp");
    println!("cargo:rerun-if-changed={}", example.display());
    println!("cargo:rerun-if-changed={}", sdk.display());
    cc::Build::new()
        .cpp(true)
        .std("c++17")
        .include(sdk.join("include"))
        .include(example.join("include"))
        .file(example.join("src/PhString.cpp"))
        .file("Bridge.cpp")
        .compile("phwordpiece");
    println!(
        "cargo:rustc-link-search=native={}",
        sdk.join("lib").display()
    );
    println!("cargo:rustc-link-lib=dylib=PerfectHashOnlineCore");
}
