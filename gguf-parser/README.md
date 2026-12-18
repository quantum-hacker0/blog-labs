# gguf-parser

Lab files for [Inside a GGUF file: 24 bytes, 33 keys, 272 tensors](https://ahmedmemon.io/posts/inside-a-gguf-file/), [Q4_0 vs Q8_0](https://ahmedmemon.io/posts/gguf-quantization-q4-0-vs-q8-0/), and [A GGUF parser in Python is 63 lines of struct.unpack](https://ahmedmemon.io/posts/parse-gguf-python/).

A standard-library GGUF reader and the scripts used to produce the numbers in the post.

## Parsers

There are two versions, matching the two roles in the post:

- `gguf_read.py` — the 63-line `parse()` reader from the parser post, with a `--tensors` CLI.
- `ggufdump_short.py` — the 84-line reader printed inline in the format post. Standalone; run it directly on a file.
- `ggufdump.py` — the extended 150-line reader with a larger type table, argparse, and a `parse()` function returning a dict. `blocks.py`, `embeddings.py`, `layout.py`, and `stats.py` import `parse()` from this file.

Both support `--tensors`; the short one reads it from `sys.argv[2:]` and the extended one via argparse.

## Models

The post uses four files, all with the same 134,515,008 parameters and 272 tensors:

| Variant | Source | File size |
| --- | --- | ---: |
| `f16` | Hugging Face `bartowski/SmolLM2-135M-Instruct-GGUF` | 270,885,952 B |
| `Q4_K_M` | Hugging Face `bartowski/SmolLM2-135M-Instruct-GGUF` | 105,454,432 B |
| `Q8_0` | produced locally with `llama-quantize` | 144,811,072 B |
| `Q4_0` | produced locally with `llama-quantize` | 77,571,136 B |

```bash
mkdir -p models
curl -L -o models/SmolLM2-135M-Instruct-f16.gguf \
  https://huggingface.co/bartowski/SmolLM2-135M-Instruct-GGUF/resolve/main/SmolLM2-135M-Instruct-f16.gguf
curl -L -o models/SmolLM2-135M-Instruct-Q4_K_M.gguf \
  https://huggingface.co/bartowski/SmolLM2-135M-Instruct-GGUF/resolve/main/SmolLM2-135M-Instruct-Q4_K_M.gguf

# If you have llama.cpp built:
llama-quantize models/SmolLM2-135M-Instruct-f16.gguf models/SmolLM2-135M-Instruct-Q8_0.gguf Q8_0
llama-quantize models/SmolLM2-135M-Instruct-f16.gguf models/SmolLM2-135M-Instruct-Q4_0.gguf Q4_0
```

The scripts read the model directory from `MODELS_DIR` (default: `models`). The original lab stored the locally quantized files as `SmolLM2-135M-Instruct-Q8_0-pure.gguf` and `...-Q4_0-pure.gguf`; the scripts use the canonical names above, so rename or symlink those two if you kept the `-pure` suffix. The four model files are ~570 MB total and are not checked in.

## Run

```bash
python3 -m pip install -r requirements.txt   # numpy, for blocks.py / embeddings.py

python3 gguf_read.py models/SmolLM2-135M-Instruct-f16.gguf --tensors | head -12
python3 ggufdump_short.py models/SmolLM2-135M-Instruct-f16.gguf --tensors | head -12
python3 ggufdump.py models/SmolLM2-135M-Instruct-f16.gguf --tensors | head -20

python3 layout.py        # metadata/tensor-table layout
python3 stats.py         # tensor type counts, byte totals, gaps/trailing bytes
python3 blocks.py        # Q8_0/Q4_0 block decode + error stats
python3 embeddings.py    # token-embedding neighbor sanity check

# compare all Q4_0 / Q8_0 tensors against the f16 reference
python3 quant_check.py models/SmolLM2-135M-Instruct-Q4_0.gguf --ref models/SmolLM2-135M-Instruct-f16.gguf --roles
python3 quant_check.py models/SmolLM2-135M-Instruct-Q8_0.gguf --ref models/SmolLM2-135M-Instruct-f16.gguf
```

`examples/` contains the captured `ggufdump.py` output for the `f16`, `Q8_0`, and `Q4_0` files.

## Files

| File | What it is |
| --- | --- |
| `gguf_read.py` | The 63-line parser from the parser post (`parse()` plus CLI) |
| `ggufdump.py` | Extended reader (`parse()`, full type table, argparse) |
| `ggufdump_short.py` | The 84-line reader shown in the post |
| `blocks.py` | Hand-decodes Q8_0/Q4_0 blocks and compares to `f16` |
| `quant_check.py` | Dequantizes all Q4_0/Q8_0 tensors and reports error vs `f16` |
| `embeddings.py` | Cosine-similarity neighbor check on `token_embd.weight` |
| `layout.py` | Header, metadata, and tensor-directory byte accounting |
| `stats.py` | Per-type tensor counts and byte totals |
| `requirements.txt` | Python dependency for the analysis scripts |
| `examples/` | Captured parser output |
