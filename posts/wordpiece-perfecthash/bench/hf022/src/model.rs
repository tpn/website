// Copyright (c) 2026 Trent Nelson
// SPDX-License-Identifier: Apache-2.0
use crate::index::{Hash, Index, Ph};
use std::{
    collections::HashMap,
    path::{Path, PathBuf},
};
use tokenizers::{
    models::wordpiece::{WordPiece, WordPieceTrainer},
    Model, Result, Token,
};

pub struct Indexed<I> {
    words: Vec<String>,
    full: I,
    tails: I,
    original: Vec<u32>,
}
impl<I: Index> Indexed<I> {
    fn build(vocab: &str) -> Self {
        let words: Vec<_> = vocab.lines().map(|s| s.trim_end().to_owned()).collect();
        let all: Vec<_> = words.iter().map(String::as_str).collect();
        assert_eq!(all.len(), 30522);
        assert_eq!(&all[100..103], &["[UNK]", "[CLS]", "[SEP]"]);
        let (original, tails): (Vec<u32>, Vec<&str>) = all
            .iter()
            .enumerate()
            .filter_map(|(n, s)| s.strip_prefix("##").map(|tail| (n as u32, tail)))
            .collect();
        assert_eq!(tails.len(), 5828);
        assert!(tails.iter().all(|s| !s.is_empty()));
        let full = I::build(&all);
        let tails = I::build(&tails);
        Self {
            words,
            full,
            tails,
            original,
        }
    }

    fn tokenize(&self, word: &str) -> Vec<Token> {
        let unknown = || vec![Token::new(100, self.words[100].clone(), (0, word.len()))];
        if word.chars().count() > 100 {
            return unknown();
        }
        let mut output = Vec::new();
        if let Some(id) = self.full.find(word) {
            output.push(Token::new(id, word.to_string(), (0, word.len())));
            return output;
        }
        let mut start = 0;
        while start < word.len() {
            let id = if start == 0 {
                self.full.longest(word)
            } else {
                self.tails
                    .longest(&word[start..])
                    .map(|id| self.original[id as usize])
            };
            // A failed continuation invalidates the whole pretoken.
            let Some(id) = id else { return unknown() };
            let piece = &self.words[id as usize];
            let end = start + piece.len() - if start == 0 { 0 } else { 2 };
            output.push(Token::new(id, piece.clone(), (start, end)));
            start = end;
        }
        output
    }
}

// Keep the HF pipeline monomorphic. Only this dispatch varies between trials.
pub enum Backend {
    Stock(WordPiece),
    Perfect(Indexed<Ph>),
    Map(Indexed<Hash>),
}
impl Backend {
    pub fn load(which: &str, vocab: &str) -> Self {
        match which {
            "hf" | "hf_copy" => Self::Stock(
                WordPiece::builder()
                    .vocab(WordPiece::read_bytes(vocab.as_bytes()).unwrap())
                    .build()
                    .unwrap(),
            ),
            "ph" => Self::Perfect(Indexed::build(vocab)),
            "map" => Self::Map(Indexed::build(vocab)),
            _ => unreachable!(),
        }
    }
    pub fn report(&self) {
        if let Self::Perfect(model) = self {
            eprintln!(
                "CHM required, native bytes full={} continuation={} (excluding Rust containers)",
                model.full.bytes, model.tails.bytes
            );
        }
    }
}
impl Model for Backend {
    type Trainer = WordPieceTrainer;
    fn tokenize(&self, word: &str) -> Result<Vec<Token>> {
        match self {
            Self::Stock(stock) => stock.tokenize(word),
            Self::Perfect(m) => Ok(m.tokenize(word)),
            Self::Map(m) => Ok(m.tokenize(word)),
        }
    }
    fn token_to_id(&self, token: &str) -> Option<u32> {
        match self {
            Self::Stock(stock) => stock.token_to_id(token),
            Self::Perfect(m) => m.full.find(token),
            Self::Map(m) => m.full.find(token),
        }
    }
    fn id_to_token(&self, id: u32) -> Option<String> {
        match self {
            Self::Stock(stock) => stock.id_to_token(id),
            Self::Perfect(m) => m.words.get(id as usize).cloned(),
            Self::Map(m) => m.words.get(id as usize).cloned(),
        }
    }
    fn get_vocab_size(&self) -> usize {
        30522
    }
    fn get_vocab(&self) -> HashMap<String, u32> {
        (0..self.get_vocab_size() as u32)
            .map(|i| (self.id_to_token(i).unwrap(), i))
            .collect()
    }
    fn save(&self, _: &Path, _: Option<&str>) -> Result<Vec<PathBuf>> {
        Err("inference benchmark only".into())
    }
    fn get_trainer(&self) -> Self::Trainer {
        WordPieceTrainer::default()
    }
}
