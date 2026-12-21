// Copyright (c) 2026 Trent Nelson
// SPDX-License-Identifier: Apache-2.0
mod index;
mod model;

use model::Backend;
use std::{fs, hint::black_box, time::Instant};
use tokenizers::{
    normalizers::bert::BertNormalizer, pre_tokenizers::bert::BertPreTokenizer,
    processors::bert::BertProcessing, DecoderWrapper, Model, NormalizedString, Normalizer,
    OffsetReferential, OffsetType, PreTokenizedString, PreTokenizer, TokenizerImpl,
};

type Pipeline =
    TokenizerImpl<Backend, BertNormalizer, BertPreTokenizer, BertProcessing, DecoderWrapper>;
const NAMES: [&str; 4] = ["hf", "ph", "map", "hf_copy"];
// All ordered adjacent pairs occur exactly once over four rounds.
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

fn prepare(q: &str) -> Vec<String> {
    let mut normalized = NormalizedString::from(q);
    BertNormalizer::default()
        .normalize(&mut normalized)
        .unwrap();
    let mut p = PreTokenizedString::from(normalized);
    BertPreTokenizer.pre_tokenize(&mut p).unwrap();
    p.get_splits(OffsetReferential::Normalized, OffsetType::Byte)
        .into_iter()
        .map(|(s, _, _)| s.to_owned())
        .collect()
}

fn test_word(word: &str, models: &[Pipeline]) -> Vec<tokenizers::Token> {
    let expected = models[0].get_model().tokenize(word).unwrap();
    for m in &models[1..] {
        assert_eq!(expected, m.get_model().tokenize(word).unwrap(), "{word:?}");
    }
    expected
}

fn test(models: &[Pipeline], vocab: &str) {
    for (i, word) in vocab.lines().enumerate() {
        for m in models {
            assert_eq!(m.get_model().token_to_id(word), Some(i as u32));
            assert_eq!(m.get_model().id_to_token(i as u32).as_deref(), Some(word));
        }
        test_word(word, models);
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
        test_word(edge, models);
    }
    eprintln!("All 30,522 vocabulary rows and 13 extra inputs matched");
}

fn pass(mode: &str, inputs: &[&str], pipe: &Pipeline) -> usize {
    let mut count = 0;
    if mode == "encode" {
        for &q in inputs {
            let result = pipe.encode(q, true).unwrap();
            count += black_box(result).len();
        }
    } else {
        let model = pipe.get_model();
        for &word in inputs {
            let result = model.tokenize(word).unwrap();
            count += black_box(result).len();
        }
    }
    count
}

fn main() {
    let trial: usize = std::env::args()
        .nth(1)
        .expect("Trial 1 or 2")
        .parse()
        .unwrap();
    assert!((1..=2).contains(&trial));
    let vocab = fs::read_to_string("vocab.txt").unwrap();
    let questions = questions();
    let mut models = Vec::new();
    for name in NAMES {
        let now = Instant::now();
        let model = Backend::load(name, &vocab);
        let elapsed = now.elapsed();
        model.report();
        eprintln!(
            "Loaded {} from in-memory vocab in {} ns",
            name,
            elapsed.as_nanos()
        );
        let mut pipe = Pipeline::new(model);
        pipe.with_normalizer(Some(BertNormalizer::default()))
            .with_pre_tokenizer(Some(BertPreTokenizer))
            .with_post_processor(Some(BertProcessing::default()));
        models.push(pipe);
    }
    test(&models, &vocab);
    let mut words = Vec::new();
    let mut whole_mask = Vec::new();
    let mut raw_ids = 0;
    let mut examples = 0;
    for q in &questions {
        let reference = models[0].encode(q.as_str(), true).unwrap();
        for other in &models[1..] {
            assert_eq!(reference, other.encode(q.as_str(), true).unwrap(), "{q:?}");
        }
        let mut ids = vec![101];
        for word in prepare(q) {
            let tokens = test_word(&word, &models);
            assert!(tokens.iter().all(|t| t.id != 100));
            let whole = models[0].get_model().token_to_id(&word).is_some();
            assert_eq!(whole, tokens.len() == 1);
            if !whole && examples < 8 {
                eprintln!("Example {word} -> {tokens:?}");
                examples += 1;
            }
            ids.extend(tokens.iter().map(|t| t.id));
            raw_ids += tokens.len();
            whole_mask.push(whole);
            words.push(word);
        }
        ids.push(102);
        assert_eq!(ids, reference.get_ids());
    }
    let qs: Vec<&str> = questions.iter().map(String::as_str).collect();
    let all: Vec<&str> = words.iter().map(String::as_str).collect();
    let (mut whole, mut split) = (Vec::new(), Vec::new());
    for (&w, hit) in all.iter().zip(whole_mask) {
        if hit {
            whole.push(w)
        } else {
            split.push(w)
        }
    }
    assert_eq!(
        (all.len(), whole.len(), split.len(), raw_ids),
        (135770, 129567, 6203, 146112)
    );
    eprintln!("All 11,873 encodings and 135,770 pretokens matched. 146,112 IDs before [CLS] and [SEP], 169,858 after.");
    if std::env::var_os("CHECK_ONLY").is_some() {
        return;
    }
    let one = vec![vocab.as_str()];
    let mut cases = [
        ("setup", &one, 0),
        ("model", &all, raw_ids),
        ("whole", &whole, whole.len()),
        ("split", &split, raw_ids - whole.len()),
        ("encode", &qs, raw_ids + 2 * qs.len()),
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
                let now = Instant::now();
                let (count, ns) = if mode == "setup" {
                    let model = black_box(Backend::load(NAMES[index], &vocab));
                    let result = (0, now.elapsed().as_nanos());
                    drop(model);
                    result
                } else {
                    let count = pass(mode, inputs, &models[index]);
                    (count, now.elapsed().as_nanos())
                };
                assert_eq!(count, expected);
                if round >= 2 {
                    println!(
                        "{trial},{mode},{},{},{},{},{count},{ns},{:.6}",
                        round - 1,
                        position + 1,
                        NAMES[index],
                        inputs.len(),
                        ns as f64 / inputs.len() as f64
                    );
                }
            }
        }
    }
}
