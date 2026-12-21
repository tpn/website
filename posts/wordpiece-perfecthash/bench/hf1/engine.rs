// Copyright (c) 2026 Trent Nelson
// SPDX-License-Identifier: Apache-2.0
use super::index::{Hash, Index, Ph};
use super::{Lookup, Token, WordPieceScratch};
use std::cell::Cell;

// BERT-base-uncased, with its standard 100-character limit, ## and UNK.
// The switch is consulted during construction only.
thread_local! {static KIND: Cell<u8> = const {Cell::new(0)};}
pub fn select_backend(kind: u8) {
    KIND.with(|k| k.set(kind));
}
pub(super) fn use_trie() -> bool {
    KIND.with(Cell::get) == 0
}
type Words = [Option<Box<str>>];
pub(super) enum Engine {
    Trie,
    Ph(Pair<Ph>),
    Map(Pair<Hash>),
}
pub(super) struct Pair<I> {
    all: I,
    tails: I,
    ids: Vec<u32>,
}

impl<I: Index> Pair<I> {
    fn new(words: &Words) -> Self {
        let all: Vec<_> = words.iter().map(|w| w.as_deref().unwrap()).collect();
        assert_eq!(all.len(), 30522);
        assert_eq!(&all[100..103], &["[UNK]", "[CLS]", "[SEP]"]);
        let (ids, tails): (Vec<u32>, Vec<&str>) = all
            .iter()
            .enumerate()
            .filter_map(|(id, s)| s.strip_prefix("##").map(|tail| (id as u32, tail)))
            .collect();
        assert_eq!(tails.len(), 5828);
        assert!(tails.iter().all(|w| !w.is_empty()));
        Self {
            all: I::build(&all),
            tails: I::build(&tails),
            ids,
        }
    }
    pub(super) fn segment(&self, word: &str, words: &Words, output: &mut Vec<Token>) {
        if let Some(id) = self.all.find(word) {
            output.push(Token::from(id));
            return;
        }
        let checkpoint = output.len();
        let mut start = 0;
        while start < word.len() {
            let id = if start == 0 {
                self.all.longest(word)
            } else {
                self.tails
                    .longest(&word[start..])
                    .map(|id| self.ids[id as usize])
            };
            let Some(id) = id else {
                output.truncate(checkpoint);
                output.push(Token::from(100));
                return;
            };
            output.push(Token::from(id));
            start += words[id as usize].as_deref().unwrap().len() - if start == 0 { 0 } else { 2 };
        }
    }
}
impl Engine {
    pub(super) fn build(words: &Words) -> Self {
        match KIND.with(Cell::get) {
            0 => Self::Trie,
            1 => Self::Ph(Pair::new(words)),
            2 => Self::Map(Pair::new(words)),
            _ => unreachable!(),
        }
    }
    pub(super) fn find(&self, s: &str) -> Option<u32> {
        match self {
            Self::Trie => unreachable!(),
            Self::Ph(m) => m.all.find(s),
            Self::Map(m) => m.all.find(s),
        }
    }
}
impl WordPieceScratch {
    // Only called in the untimed replay.
    pub fn cached(&self, word: &str) -> bool {
        matches!(self.word_cache.lookup(word.as_bytes()), Lookup::Hit(_))
    }
}
