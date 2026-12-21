# Reproduce the BERT WordPiece comparison

The two Rust executables run the 11,873 SQuAD 2.0 development questions
in source order. The reference in each is the crates.io release of
Hugging Face tokenizers. The model substitutions are for this vocabulary
and configuration only. No question text, vocabulary or third-party code
archives are bundled.

## Run on Linux x86-64

Install Git, curl, GNU tar, CMake, Ninja, NASM, GCC/G++, Clang, llvm-objcopy,
pkg-config, Python 3.12 with pip, and Rust with Cargo. The runs used GCC
13.3, Clang/LLVM 18 for the PerfectHash SDK, and rustc 1.99.1. Build for
the processor that will run the test. From a fresh copy of this directory
with network access, run

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install 'tokenizers==0.22.2'
bash build.sh
CPU=19 bash run.sh  # substitute an idle CPU in your affinity mask
```

Python prepares the 1.0.0 configuration and pretoken fixture. All timed
calls are native Rust or C++. Both Rust builds use release mode and native
CPU tuning. Both compile the same C++17 PhString example and link to
PerfectHashOnlineCore. The SDK source is pinned to
[bd1e52d1](https://github.com/tpn/perfecthash/tree/bd1e52d1237eb69709997641b830953a6a067a8d).
The [example](https://github.com/tpn/perfecthash/tree/ca03b8ccd5edf35497c3cecf240fe3545202e1de/examples/string-prefix-perfecthash)
is from ca03b8cc. The bridge rejects a table that did not solve its CHM
graph. Cargo.lock pins each Rust dependency graph. The inputs are
[the uncased BERT vocabulary](https://huggingface.co/google-bert/bert-base-uncased/blob/86b5e0934494bd15c9632b12f734a8a67f723594/vocab.txt)
and [the SQuAD development file](https://rajpurkar.github.io/SQuAD-explorer/dataset/dev-v2.0.json).
The scripts check their SHA-256 digests and the three example source files.

The published raw passes and verification logs are under `results/`.
The charts use `hf1` and `hf022`. The two additional 1.0.0 trials in
`hf1-check` used the same binary and procedure on the same shared CPU.
Within each version, the downloadable CSV concatenates the two trial
files with one header. Run `python3 ../replay.py` after the build to
recount candidate strings in 0.22.2.
To check just the published medians without downloading or building anything,
run

```sh
for version in hf1 hf1-check hf022; do
    python3 summarize.py results/$version/trial*.csv | diff - results/$version/summary.csv
done
```

## What is measured

Each executable runs in two fresh processes. Both use one CPU, one
question per encode call, BERT normalization, BERT pretokenization,
and BERT post-processing with [CLS] and [SEP]. They exclude disk I/O,
fixture preparation, padding, truncation, decoding and model inference.
For each case, each method sees two warm-up passes and eight measured
passes. Each method appears twice in each position across the measured
rounds. Trial 2 reverses both case order and method order within each round.
No samples are dropped. Each row reports elapsed wall-clock nanoseconds,
input count, output token count and time per input. The summary divides
the median of HF by each method's median within the same case and trial.

- `hf` is the unmodified Rust library.
- `ph` uses one PhString index for all 30,522 tokens and another for
  5,828 suffixes with the leading ## removed. A direct hit returns the
  whole token. Otherwise the first longest-prefix search uses the full
  index. Later searches use the suffix index and remap their hits to
  vocabulary IDs. A failed suffix discards all earlier pieces of that
  word. Native calls include the Rust/C++ boundary.
- `map` applies the same two-index algorithm in Rust using AHashMap,
  shortening candidate slices by one Unicode scalar at a time. It creates
  no temporary ## strings during lookup.
- `hf_copy` checks the size of a difference one can observe even with
  the baseline algorithm on both sides. The exact control differs by release.

### tokenizers 1.0.0

The crate uses a closed model enum. `hf1/prepare.py` makes a second,
local copy of the pinned tokenizers, tk-serialize and tk-encode crates
after checking each Cargo.lock digest. It connects those copies with Cargo
path dependencies. Only the WordPiece module in tk-encode gains code.
The local copy can select the original trie (`hf_copy`), PH, or the map
control when constructing the tokenizer. Its WordPiece scratch and cache
policy are unchanged. An extra read of cache membership is used only during
an untimed replay. The primary `hf` path uses the published, unmodified
crates from the registry in the same process.

- `encode_fresh` times the first pass over all raw questions on a
  newly loaded tokenizer. Model loading is outside the timer. First-call
  scratch allocation is inside. `encode_warm` repeatedly reuses a tokenizer.
  Both use `Tokenizer::encode(...).wait()`.
- `model_fresh` and `model_warm` call `Tokenize::tokenize` directly
  on the 135,770 prepared words and punctuation marks. Fresh means a new
  empty word cache before the pass, allocated outside the timer. Warm
  means the scratch and cache persist between passes.
- `unique`, `unique_whole` and `unique_split` keep only the first
  occurrence of each distinct pretoken, preserving encounter order.
  Each pass starts with empty scratch and includes the normal cache lookup
  and insertion. These are diagnostics with a changed query distribution.
- `setup` loads from canonical in-memory JSON with `from_json`.
  Conversion of the older configuration format and destruction are excluded.

The model-only fixture comes from 0.22.2. Its per-question ID stream,
including special tokens, must match the raw-input Rust 1.0.0 encoder.
Checks compare IDs, type IDs and attention masks for every encoding and
token IDs for every pretoken. The word-cache replay operates on the prepared
pretokens in the local copy. It is separate from timed encode calls.

### tokenizers 0.22.2

The HF pipeline uses one common Rust Model adapter for all variants.
Both `hf` and `hf_copy` call the original WordPiece model on independent
instances. The adapter returns owned tokens including strings and byte
offsets. The test compares full Token and Encoding values. The `model`
case processes every pretoken. `whole` and `split` retain every occurrence
of their respective subsets. The `encode` case starts from raw questions.
Setup builds each model from an in-memory vocabulary text. The two releases
have different output contracts, model implementations, and setup inputs.
Compare alternatives within a release.

Both versions check all 30,522 vocabulary rows and 13 extra word cases.
The corpus has 146,112 WordPiece IDs before special tokens, 169,858 after.
Model tests include output construction and consumption. No Python
interpreter is inside a timed region.

Original harness code copyright 2026 Trent Nelson, Apache-2.0.
