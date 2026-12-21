// Copyright (c) 2026 Trent Nelson
// SPDX-License-Identifier: Apache-2.0
use ahash::AHashMap;
use std::ffi::c_void;
use std::ptr::NonNull;

#[repr(C)]
struct View {
    data: *const u8,
    len: usize,
}
fn view(word: &str) -> View {
    View {
        data: word.as_ptr(),
        len: word.len(),
    }
}

unsafe extern "C" {
    fn MakeTable(words: *const View, count: usize, bytes: &mut usize) -> *mut c_void;
    fn FreeTable(table: *mut c_void);
    fn Exact(table: *const c_void, word: View) -> u32;
    fn Longest(table: *const c_void, word: View) -> u32;
}

pub struct Ph {
    handle: NonNull<c_void>,
    pub _bytes: usize,
}
impl Drop for Ph {
    fn drop(&mut self) {
        // Unique ownership of a table returned by MakeTable.
        unsafe { FreeTable(self.handle.as_ptr()) }
    }
}
pub trait Index {
    fn build(keys: &[&str]) -> Self;
    fn find(&self, word: &str) -> Option<u32>;
    fn longest(&self, word: &str) -> Option<u32>;
}
impl Index for Ph {
    fn build(keys: &[&str]) -> Self {
        let words: Vec<_> = keys.iter().map(|s| view(s)).collect();
        let mut bytes = 0;
        // Construction copies all spans before this call returns.
        let ptr = unsafe { MakeTable(words.as_ptr(), words.len(), &mut bytes) };
        Self {
            handle: NonNull::new(ptr).expect("CHM index required"),
            _bytes: bytes,
        }
    }
    fn find(&self, word: &str) -> Option<u32> {
        // The table and the borrowed bytes both live through the call.
        let id = unsafe { Exact(self.handle.as_ptr(), view(word)) };
        (id != u32::MAX).then_some(id)
    }
    fn longest(&self, word: &str) -> Option<u32> {
        let id = unsafe { Longest(self.handle.as_ptr(), view(word)) };
        (id != u32::MAX).then_some(id)
    }
}

// An allocation-free candidate loop using the same hasher family as HF.
pub type Hash = AHashMap<String, u32>;
impl Index for Hash {
    fn build(keys: &[&str]) -> Self {
        keys.iter()
            .enumerate()
            .map(|(i, k)| (k.to_string(), i as u32))
            .collect()
    }
    fn find(&self, word: &str) -> Option<u32> {
        self.get(word).copied()
    }
    fn longest(&self, mut word: &str) -> Option<u32> {
        while !word.is_empty() {
            if let Some(id) = self.find(word) {
                return Some(id);
            }
            word = &word[..word.len() - word.chars().next_back().unwrap().len_utf8()];
        }
        None
    }
}

// Immutable PhString tables support concurrent queries. Rust owns the
// handle, and Drop cannot run while any query holds a live reference.
unsafe impl Send for Ph {}
unsafe impl Sync for Ph {}
