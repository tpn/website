# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Generate the BERT config and a common list of SQuAD pretokens outside timing."""
import json
from pathlib import Path
import tokenizers as tk

assert tk.__version__ == '0.22.2'
vocab = Path('vocab.txt').read_text().splitlines()
model = tk.models.WordPiece({s:i for i,s in enumerate(vocab)},unk_token="[UNK]",max_input_chars_per_word=100)
pipe = tk.Tokenizer(model)
pipe.normalizer = tk.normalizers.BertNormalizer(lowercase=True)
pipe.pre_tokenizer = tk.pre_tokenizers.BertPreTokenizer()
pipe.post_processor = tk.processors.BertProcessing(("[SEP]",102),("[CLS]",101))
pipe.save("tokenizer.json")
corpus = json.loads(Path('dev-v2.0.json').read_bytes())
with open('input.tsv','w',encoding='utf-8') as output:
    for doc in corpus['data']:
        for paragraph in doc['paragraphs']:
            for qa in paragraph['qas']:
                s = pipe.normalizer.normalize_str(qa['question'])
                words = [w for w,_ in pipe.pre_tokenizer.pre_tokenize_str(s)]
                assert words and not any(c in w for w in words for c in '\t\n\r')
                print(*words,sep='\t',file=output)
