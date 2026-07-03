# lemonade server benchmarks

This repository holds benchmark runs for `lemonade` server mode.

## Quickstart

### Option 1: Use the skill inside Claude Code

```
Use the eval-benchmarks skill to test Qwen3.6-35B-A3B-MTP against Qwen3.6-35B-A3B-GGUF. Test n-max of 1 to 8.
```

### Option 2: Run the script manually and then evaluate

```bash
./run-benchmarks.sh \
  --model Qwen3.6-35B-A3B-MTP \
  --baseline-model Qwen3.6-35B-A3B-GGUF \
  --n-min 1 --n-max 8
```

## Running lemonade server benchmarks

Each benchmark sweep should produce a JSON results file that can be checked in alongside a short optimization note. For example, the sweep for `Gemma-4-E4B-it-MTP` with `--spec-draft-n-max` set to `{2, 3, 4, 5}` was executed with:

```bash
lemonade bench Gemma-4-E4B-it-MTP --json \
  --output Gemma-4-E4B-MTP-spec-draft-n-max.json \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 2" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 3" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 4" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 5"
```

This command:

- targets the `Gemma-4-E4B-it-MTP` model
- emits machine-readable results with `--json`
- saves the JSON to `--output <filename>` instead of stdout
- runs the benchmark once per `--llamacpp-args` block, reusing common generation settings while sweeping one parameter

Check the resulting JSON file into the repository and summarize the findings in a new `optimize-<model>.md` note.

### Automating the sweeps with `run-benchmarks.sh`

Use `run-benchmarks.sh` to rerun these sweeps for other models. Pass the MTP model ID to `--model` and the plain non-MTP GGUF model ID to `--baseline-model`.

For example, to benchmark `Gemma-4-12B-it-MTP-GGUF` against its baseline `Gemma-4-12B-it-GGUF`:

```bash
./run-benchmarks.sh \
  --model Gemma-4-12B-it-MTP-GGUF \
  --baseline-model Gemma-4-12B-it-GGUF \
  --n-min 2 --n-max 5
```

This generates output files named after the supplied model IDs and loops `--spec-draft-n-max` from `--n-min` to `--n-max` (defaults 1–5). Run with `--dry-run` to preview the generated `lemonade bench` commands.

### Update: Finding the Breaking Point

Since n-max=5 only suggested a performance degradation rather than a clear fall-off, I'm pushing it further to ensure we know where the true failure point is. I'm focusing only on ROCm for this test.

```bash
lemonade bench Gemma-4-E4B-it-MTP --json \
  --output Gemma-4-E4B-MTP-spec-draft-n-max.json \
  --backend rocm \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 2" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 3" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 4" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 5" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 6" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 7" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 8" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 9" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 10" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 11" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 12"
```


## Non-MTP baseline comparison

Run the plain `Gemma-4-E4B-it-GGUF` model without the MTP draft model to establish a baseline for throughput and TTFT. This shows how much speculative decoding improves (or sometimes hurts) each scenario.

```bash
lemonade bench Gemma-4-E4B-it-GGUF --backend rocm --json --output Gemma-4-E4B-baseline.md
```

Compare the resulting metrics against the MTP sweep results in the model optimization note.

## Final optimized benchmark

After selecting the ideal settings, run a single benchmark with the optimized parameters to capture the final performance baseline.

```bash
lemonade bench Gemma-4-E4B-it-MTP --backend rocm --json --output Gemma-4-E4B-MTP-optimized.md
```

Use the model optimization note to record TPS, TTFT, and memory for this run and to compare it against the non-MTP baseline.

## Context-size sweep

Test whether 64k, 128k, or 256k context sizes affect generation speed. This sweep uses `--ctx-size` only and passes no `--llamacpp-args`.

```bash
lemonade bench Gemma-4-E4B-it-MTP --json \
  --output Gemma-4-E4B-MTP-ctx-size.json \
  --ctx-size 65536 \
  --ctx-size 131072 \
  --ctx-size 262144
```

Summarize the result in the model optimization note and compare throughput, TTFT, and memory usage across context sizes.

## Speculative draft count with quantized K cache

Run the same `--spec-draft-n-max` sweep as above but with `--cache-type-k q8_0` added to every llama.cpp backend invocation. `--cache-type-v q8_0` causes the server to fail with a 500 error in this setup, so V cache is left at default precision. Sweep `{2, 3, 4, 5, 6}` and compare against the earlier non-quantized run.

```bash
lemonade bench Gemma-4-E4B-it-MTP --json \
  --output Gemma-4-E4B-MTP-spec-draft-n-max-cache-k-q8_0.json \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 2 --cache-type-k q8_0" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 3 --cache-type-k q8_0" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 4 --cache-type-k q8_0" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 5 --cache-type-k q8_0" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 6 --cache-type-k q8_0"
```

Compare `Gemma-4-E4B-MTP-spec-draft-n-max-cache-k-q8_0.json` against `Gemma-4-E4B-MTP-spec-draft-n-max.json` to see whether quantizing the K cache changes the best speculative draft count or overall throughput. Note that this is not a full KV-cache quantization test because V remains unquantized.

## Batch and micro-batch size sweep

Test how `-b` (prompt batch size) and `-ub` (micro-batch size) affect throughput while keeping `--spec-draft-n-max 6` and the other generation settings fixed.

```bash
lemonade bench Gemma-4-E4B-it-MTP --json \
  --output Gemma-4-E4B-MTP-b-ub-sweep.json \
  --backend rocm \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 6" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 2048 -fa off --spec-draft-n-max 6" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 8192 -ub 1024 -fa off --spec-draft-n-max 6" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 8192 -ub 2048 -fa off --spec-draft-n-max 6" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 8192 -ub 4096 -fa off --spec-draft-n-max 6"
```

Summarize the result in the model optimization note and compare TPS, TTFT, and memory usage across the batch/micro-batch combinations.

## Recommended parameters

According to [Agentic Inference Parameters Website](https://www.glukhov.org/llm-performance/benchmarks/agentic-inference-parameters-reference/) these are the optimal parameters from real-world testing.

### Explanation of parameters

- **top-p (nucleus sampling):** limits choices to the smallest set of tokens whose cumulative probability is `p`. Lower `top-p` makes output more focused, higher allows more variety.
- **top-k:** limits choices to the `k` most likely tokens at each step. Smaller `k` = more conservative, larger `k` = more diversity.
- **presence penalty:** penalizes tokens that have already appeared in the generated text, encouraging the model to introduce new tokens instead of repeating. `0.0` means no anti-repetition push; higher values push more against repetition (useful especially with MoE to avoid loops).
- **`-b 4096`**: **prompt batch size** (how many tokens/items the server batches together while processing the prompt/prefill). Higher can improve throughput, but may increase VRAM usage and can hurt latency.
- **`-ub 1024`**: **“ubatch”** (the **micro-batch** size used inside that larger batch). It’s a way to split the big batch into smaller chunks to control peak memory. Lower `-ub` reduces memory spikes, but can reduce throughput.

### Qwen 3.6 (dense)

- **Coding / tool calling (agent loops):** `temp=0.6`, `top_p=0.95`, `top_k=20`, `presence_penalty=0.0`
- **Thinking / general reasoning:** `temp=1.0`, `top_p=0.95`, `top_k=20`, `presence_penalty=0.0`

### Qwen 3.6 (MoE)

- **Coding / tool calling:** `temp=0.6`, `top_p=0.95`, `top_k=20`, `presence_penalty=0.0`
- **Thinking / general reasoning:** `temp=1.0`, `top_p=0.95`, `top_k=20`, `presence_penalty=1.5`

### Gemma 4 (dense)

- **Coding:** `temp=1.2`, `top_p=0.95`, `top_k=64-65`, `presence_penalty=0.0` (use `top_k=65` if your config/table expects it)

### Gemma 4 (MoE)

- **Coding:** `temp=1.2`, `top_p=0.95`, `top_k=65`, `presence_penalty=0.0`
- **Thinking / general reasoning:** `temp=1.0`, `top_p=0.95`, `top_k=64`, `presence_penalty=0.0`

---

## My Local Setup

These benchmarks were performed on the following system:
- AMD Strix Halo machine
- 128GB unified memory, with 96GB dedicated to VRAM
- AMD Ryzen AI Max+ 395 processor
- Ubuntu 24.04
