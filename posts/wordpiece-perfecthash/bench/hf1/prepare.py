# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Build a separate benchmark copy of the exact crates in Cargo.lock."""
import hashlib
import io
from pathlib import Path
import shutil
import tarfile
import tomllib
import urllib.request


def replace(path, old, new):
    s = path.read_text()
    assert s.count(old) == 1, old
    path.write_text(s.replace(old, new))


def crate(name):
    entry, = (p for p in lock["package"] if p['name'] == name and 'source' in p)
    code = name + '-' + entry['version']
    url = f"https://static.crates.io/crates/{name}/{code}.crate"
    data = urllib.request.urlopen(url, timeout=30).read()
    assert hashlib.sha256(data).hexdigest() == entry['checksum']
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        archive.extractall('vendor', filter='data')
    Path('vendor', code).rename(Path('vendor', name))


lock = tomllib.loads(Path("Cargo.lock").read_text())
for name in ('tokenizers','tk-serialize','tk-encode'):
    crate(name)
for module,dep in (('tokenizers','tk-encode'),('tokenizers','tk-serialize'),('tk-serialize','tk-encode')):
    stanza=f'[dependencies.{dep}]'
    replace(Path("vendor",module,"Cargo.toml"),stanza,stanza+f'\npath = "../{dep}"')
directory = Path('vendor/tk-encode/src/models/wordpiece')
for name in ['index.rs','engine.rs']:
    shutil.copyfile(name,directory/name)
p = directory / 'mod.rs'
replace(p,'pub struct WordPiece {','''mod index;
mod engine;
pub use engine::select_backend;
pub struct WordPiece {
    engine: engine::Engine,''')
replace(p,'vocab_trie: yada::DoubleArray<Vec<u8>>,','vocab_trie: Option<yada::DoubleArray<Vec<u8>>>,')
replace(p,'let (vocab_trie, max_token_len) = {','let (vocab_trie, max_token_len) = if engine::use_trie() {')
replace(p,'DoubleArray::new(DoubleArrayBuilder::build(&trie_keys)?)?,','Some(DoubleArray::new(DoubleArrayBuilder::build(&trie_keys)?)?),')
replace(p,'        };\n        let vocab_size = keyset.len();','''        } else {
            (None, keyset.iter().map(|(s,_)| s.len()).max().unwrap())
        };
        let vocab_size = keyset.len();''')
replace(p,'            vocab_trie,','''            engine: engine::Engine::build(&vocab_r),
            vocab_trie,''')
replace(p,'        let mut start = 0;','''        match &self.engine {
            engine::Engine::Trie => (),
            engine::Engine::Ph(m) => { m.segment(sequence,&self.vocab_r,output); return Ok(()) },
            engine::Engine::Map(m) => { m.segment(sequence,&self.vocab_r,output); return Ok(()) },
        }
        let mut start = 0;''')
replace(p,'.vocab_trie\n                .common_prefix_search', '.vocab_trie.as_ref().unwrap()\n                .common_prefix_search')
replace(p,'self.vocab_trie\n            .exact_match_search(trie_key(token.as_bytes()))','''match &self.vocab_trie {
            Some(t) => t.exact_match_search(trie_key(token.as_bytes())),
            None => self.engine.find(token),
        }''')
