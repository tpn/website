// Copyright (c) 2026 Trent Nelson
// SPDX-License-Identifier: Apache-2.0
use changed::pipeline::Tokenize as _;
use std::{collections::HashSet, fs, hint::black_box, time::Instant};
use tokenizers::pipeline::Tokenize as _;

const NAMES: [&str; 4] = ["hf", "ph", "map", "hf_copy"];
const ORDERS: [[usize; 4]; 4] = [[0, 1, 3, 2], [1, 2, 0, 3], [2, 3, 1, 0], [3, 0, 2, 1]];

fn questions() -> Vec<String> {
    let source = fs::read("dev-v2.0.json").unwrap();
    let root: serde_json::Value = serde_json::from_slice(&source).unwrap();
    let mut questions = Vec::new();
    for article in root["data"].as_array().unwrap() {
        for para in article["paragraphs"].as_array().unwrap() {
            for qa in para["qas"].as_array().unwrap() {
                questions.push(qa["question"].as_str().unwrap().to_owned())
            }
        }
    }
    assert_eq!(questions.len(), 11873);
    questions
}

enum System {
    Stock(tokenizers::Tokenizer, tokenizers::pipeline::ModelScratch),
    Variant(changed::Tokenizer, changed::pipeline::ModelScratch),
}
fn load(name: &str, json: &str) -> System {
    match name {
        "hf" => {
            let p = tokenizers::from_json(json).unwrap();
            let scratch = Default::default();
            System::Stock(p, scratch)
        }
        "ph" | "map" | "hf_copy" => {
            changed::models::wordpiece::select_backend(match name {
                "ph" => 1,
                "map" => 2,
                _ => 0,
            });
            let p = changed::from_json(json).unwrap();
            let scratch = Default::default();
            System::Variant(p, scratch)
        }
        _ => unreachable!(),
    }
}

// Compile the same calls against the published and local crates. Select once
// per pass so the timing loop includes no per-item harness dispatch.
macro_rules! invoke {
    ($system:expr, $pipe:ident, $scratch:ident, $body:block) => {
        match $system {
            System::Stock($pipe, $scratch) => $body,
            System::Variant($pipe, $scratch) => $body,
        }
    };
}

impl System {
    fn reset(&mut self) {
        invoke!(self, p, s, { *s = p.get_model().init_scratch() })
    }
    fn word(&mut self, w: &str) -> Vec<u32> {
        invoke!(self, p, s, {
            let mut out = Vec::new();
            p.get_model().tokenize(w, s, &mut out).unwrap();
            out.iter().map(|t| t.id()).collect()
        })
    }
    fn encode(&self, q: &str) -> (Vec<u32>, Option<Vec<u8>>, Option<Vec<u8>>) {
        invoke!(self, p, _scratch, {
            let enc = p.encode(q, &Default::default()).wait().unwrap();
            assert_eq!(enc.len(), 1);
            (
                enc[0].ids().to_vec(),
                enc[0].type_ids().map(|v| v.to_vec()),
                enc[0].attention_mask().map(|v| v.to_vec()),
            )
        })
    }
    fn measure(&mut self, mode: &str, inputs: &[&str]) -> (usize, u128) {
        invoke!(self, p, s, {
            let mut count = 0;
            if mode.starts_with("encode") {
                let opts = Default::default();
                let now = Instant::now();
                for &q in inputs {
                    let out = p.encode(q, &opts).wait().unwrap();
                    count += black_box(out)[0].ids().len();
                }
                (count, now.elapsed().as_nanos())
            } else {
                let mut out = Vec::with_capacity(100);
                let model = p.get_model();
                let now = Instant::now();
                for &w in inputs {
                    out.clear();
                    model.tokenize(w, s, &mut out).unwrap();
                    count += black_box(&out).len();
                }
                (count, now.elapsed().as_nanos())
            }
        })
    }
}

fn check_word(pipes: &mut [System], w: &str) -> Vec<u32> {
    let expected = pipes[0].word(w);
    for p in &mut pipes[1..] {
        assert_eq!(expected, p.word(w), "{w:?}");
    }
    expected
}

fn main() {
    let trial: usize = std::env::args()
        .nth(1)
        .expect("Trial 1 or 2")
        .parse()
        .unwrap();
    assert!((1..=2).contains(&trial));
    let input = fs::read_to_string("tokenizer.json").unwrap();
    let json = tokenizers::canonicalize_str(&input).unwrap();
    let vocab = fs::read_to_string("vocab.txt").unwrap();
    let questions = questions();
    let input = fs::read_to_string("input.tsv").unwrap();
    let qs: Vec<&str> = questions.iter().map(String::as_str).collect();
    assert_eq!(qs.len(), input.lines().count());
    let mut pipes = NAMES.map(|name| load(name, &json));
    for pipe in &mut pipes {
        pipe.reset();
    }
    for (i, word) in vocab.lines().enumerate() {
        for pipe in &pipes {
            invoke!(pipe, p, _s, {
                assert_eq!(p.token_to_id(word), Some(i as u32));
                assert_eq!(p.id_to_token(i as u32).as_deref(), Some(word));
            })
        }
        check_word(&mut pipes, word);
    }
    for edge in [
        "",
        "fealty",
        "##s",
        "herons",
        &"a".repeat(100),
        &"a".repeat(101),
        &"α".repeat(99),
        "中",
        "a🫠",
        "boulter🫠",
        &"é".repeat(101),
        "a\0",
        "👩‍💻",
    ] {
        check_word(&mut pipes, edge);
    }
    eprintln!("All 30,522 vocabulary rows and 13 extra inputs matched");
    for pipe in &mut pipes {
        pipe.reset();
    }
    let mut words = Vec::new();
    let mut unique = Vec::new();
    let mut whole = Vec::new();
    let mut split = Vec::new();
    let mut seen = HashSet::new();
    let mut whole_count = 0;
    let mut n_ids = 0;
    let mut distinct_ids = 0;
    for (&q, row) in qs.iter().zip(input.lines()) {
        let expected = pipes[0].encode(q);
        for p in &pipes[1..] {
            assert_eq!(expected, p.encode(q), "{q:?}")
        }
        let mut ids = vec![101];
        for w in row.split('\t') {
            let tokens = check_word(&mut pipes, w);
            assert!(!tokens.contains(&100));
            if tokens.len() == 1 {
                whole_count += 1
            }
            n_ids += tokens.len();
            if seen.insert(w) {
                unique.push(w);
                distinct_ids += tokens.len();
                if tokens.len() == 1 {
                    whole.push(w)
                } else {
                    split.push(w)
                }
            }
            words.push(w);
            ids.extend(tokens);
        }
        ids.push(102);
        assert_eq!(expected.0, ids, "pretoken replay at {q:?}");
    }
    assert_eq!((words.len(), whole_count, n_ids), (135770, 129567, 146112));
    eprintln!("All 11,873 encodings and 135,770 pretokens matched. 146,112 IDs before [CLS] and [SEP], 169,858 after.");
    eprintln!(
        "Unique words={} whole={} split={} distinct output count={}",
        unique.len(),
        whole.len(),
        split.len(),
        distinct_ids
    );
    // Independent untimed replay of the shared word-cache policy.
    for pipe in &mut pipes[1..] {
        pipe.reset();
        for pass in 1..=3 {
            let mut hits = 0;
            for &w in &words {
                if let System::Variant(_, changed::pipeline::ModelScratch::WordPiece(s)) = pipe {
                    hits += s.cached(w) as usize;
                } else {
                    unreachable!()
                }
                pipe.word(w);
            }
            eprintln!(
                "WordCache pass={pass} hits={hits} misses={}",
                words.len() - hits
            );
        }
    }
    if std::env::var_os("CHECK_ONLY").is_some() {
        return;
    }
    let one = vec![json.as_str()];
    let mut cases = [
        ("setup", &one, 0),
        ("unique", &unique, distinct_ids),
        ("unique_whole", &whole, whole.len()),
        ("unique_split", &split, distinct_ids - whole.len()),
        ("model_fresh", &words, n_ids),
        ("model_warm", &words, n_ids),
        ("encode_fresh", &qs, n_ids + 2 * qs.len()),
        ("encode_warm", &qs, n_ids + 2 * qs.len()),
    ];
    if trial == 2 {
        cases.reverse()
    }
    println!("trial,mode,round,position,method,records,tokens,elapsed_ns,ns_per_record");
    for (mode, inputs, expected) in cases {
        for round in 0..10 {
            let mut order = ORDERS[(round + 2) % 4];
            if trial == 2 {
                order.reverse()
            }
            for (position, &index) in order.iter().enumerate() {
                let name = NAMES[index];
                let (count, ns) = match mode {
                    "setup" => {
                        let now = Instant::now();
                        let obj = black_box(load(name, &json));
                        let ns = now.elapsed().as_nanos();
                        drop(obj);
                        (0, ns)
                    }
                    "encode_fresh" => load(name, &json).measure(mode, inputs),
                    _ => {
                        if mode == "model_fresh" || mode.starts_with("unique") {
                            pipes[index].reset()
                        }
                        pipes[index].measure(mode, inputs)
                    }
                };
                assert_eq!(count, expected);
                if round >= 2 {
                    println!(
                        "{trial},{mode},{},{},{name},{},{count},{ns},{:.6}",
                        round - 1,
                        position + 1,
                        inputs.len(),
                        ns as f64 / inputs.len() as f64
                    );
                }
            }
        }
    }
}
