# Optimization notes: Gemma-4-12B-it-MTP-GGUF

## Combined recommended optimal settings

Best all-around default for Gemma-4-12B-it-MTP-GGUF on ROCm:

```bash
lemonade bench Gemma-4-12B-it-MTP-GGUF --json \
  --output Gemma-4-12B-it-MTP-GGUF-optimized.json \
  --backend rocm
```

The default run with no extra `llamacpp-args` already gives strong MTP throughput while keeping TTFT low (~200–730 ms). If you want to pin the fastest explicit sweep configuration and can accept higher TTFT:

```bash
lemonade bench Gemma-4-12B-it-MTP-GGUF --json \
  --output Gemma-4-12B-it-MTP-GGUF-throughput.json \
  --backend rocm \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 6"
```

Why:

- **Use `--spec-draft-n-max 6`.** It has the highest average throughput across the measured sweep and is at or near the per-scenario peak.
- **Keep `-b 4096 -ub 1024`.** Larger batch or micro-batch sizes only increase VRAM with no consistent TPS benefit.
- **Default KV cache is preferred.** `--cache-type-k q8_0` trims only ~0.35 GB VRAM with mixed/no throughput impact.
- **Default to `--ctx-size 65536`.** Context size barely affects speed; 128 k adds ~10% VRAM and 256 k adds ~30% VRAM.
- **MTP is worth it.** The MTP variant roughly doubles throughput versus the non-MTP GGUF baseline.

All sweeps below were run on the `rocm` backend with 3 measurement iterations and 0 warmup runs.

## `--spec-draft-n-max`

### What was tested

`--spec-draft-n-max` was swept from 1 to 6 on the `rocm` backend. The first five points come from `Gemma-4-12B-it-MTP-GGUF-spec-draft-n-max.json`; `n=6` is the `-b 4096 -ub 1024` entry from the batch/ub sweep. All other llama.cpp arguments were held constant (`--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off`).

### Findings

- **TPS is the main thing that moves; TTFT is flat.** First-token latency stays around 1.1–1.6 s across the sweep and changes by only a few milliseconds, so the trade-off is generation throughput.
- **Per-scenario peaks differ.** `chat-short`, `code-short`, and `code-explain` peak at `n=6`; `chat-long-output` and `code-debug` peak at `n=3`.
- **`n=5` is a local minimum for short chat.** `n=5` drops `chat-short` TPS by ~24% relative to the peak.
- **Memory is stable.** VRAM and system memory move only ~0.1 GB across `n=1..6`.

### Best `n` across the measured range

| scenario | best n | peak tps | peak ttft ms | tps at n=4 | n=4 gap | tps at n=5 | n=5 gap | tps at n=6 | n=6 gap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| chat-short | 6 | 55.53 | 1142.5 | 55.38 | -0.3% | 42.08 | -24.2% | 55.53 | 0.0% |
| chat-long-output | 3 | 39.25 | 1198.9 | 34.44 | -12.2% | 35.80 | -8.8% | 36.82 | -6.2% |
| code-short | 6 | 56.63 | 1198.0 | 52.10 | -8.0% | 54.28 | -4.1% | 56.63 | 0.0% |
| code-explain | 6 | 54.11 | 1404.0 | 51.10 | -5.6% | 50.28 | -7.1% | 54.11 | 0.0% |
| code-debug | 3 | 45.25 | 1611.0 | 44.52 | -1.6% | 43.53 | -3.8% | 41.67 | -7.9% |


### Default n comparison

Averaged across the five scenarios:

| n | mean tps | min tps | mean ttft ms |
|---:|---:|---:|---:|
| 1 | 35.45 | 32.80 | 1316.3 |
| 2 | 42.48 | 36.50 | 1315.8 |
| 3 | 47.14 | 39.25 | 1309.8 |
| 4 | 47.51 | 34.44 | 1310.2 |
| 5 | 45.19 | 35.80 | 1309.3 |
| 6 | 48.95 | 36.82 | 1312.7 |


`n=6` has the highest average TPS and is the best single setting across the measured range.

### Recommendation

For maximum throughput, use `--spec-draft-n-max 6`. It is the clear default for coding/short-chat workloads and within a few percent of the peak for the scenarios that prefer `n=3`.

For short-chat-only workloads you could use `n=4`, which is within 1% of the `chat-short` peak and avoids the `n=5` regression. Avoid `n=5` as a general default.

## Context-size sweep

Goal: test 64 k, 128 k, and 256 k context sizes for any speed/VRAM difference with the default MTP run.

```bash
lemonade bench Gemma-4-12B-it-MTP-GGUF --json \
  --output Gemma-4-12B-it-MTP-GGUF-ctx-size.json \
  --ctx-size 65536 \
  --ctx-size 131072 \
  --ctx-size 262144
```

### Findings

- **Context size has almost no impact on throughput.** TPS deltas are within ±1.1%.
- **TTFT is effectively unchanged.** First-token latency stays within a few milliseconds across all sizes.
- **ROCm pays a noticeable VRAM tax for bigger contexts.** 128 k adds ~10% VRAM; 256 k adds ~29–30% VRAM.

### Raw metrics per context size

| ctx_size | scenario | TPS | TTFT ms | RAM GB | VRAM GB |
|---:|---|---:|---:|---:|---:|
| 65536 | chat-short | 53.21 | 201.1 | 10.2 | 11.42 |
| 65536 | chat-long-output | 35.07 | 217.9 | 10.1 | 11.42 |
| 65536 | code-short | 49.21 | 218.5 | 10.1 | 11.41 |
| 65536 | code-explain | 46.68 | 444.4 | 10.2 | 11.41 |
| 65536 | code-debug | 43.25 | 727.5 | 10.3 | 11.42 |
| 131072 | chat-short | 53.36 | 200.9 | 10.3 | 12.53 |
| 131072 | chat-long-output | 35.02 | 217.9 | 10.2 | 12.53 |
| 131072 | code-short | 49.31 | 216.6 | 10.2 | 12.53 |
| 131072 | code-explain | 46.83 | 444.4 | 10.2 | 12.53 |
| 131072 | code-debug | 43.35 | 728.1 | 10.3 | 12.55 |
| 262144 | chat-short | 53.49 | 203.5 | 10.4 | 14.78 |
| 262144 | chat-long-output | 35.13 | 216.9 | 10.3 | 14.78 |
| 262144 | code-short | 48.68 | 218.9 | 10.4 | 14.78 |
| 262144 | code-explain | 46.90 | 439.5 | 10.4 | 14.78 |
| 262144 | code-debug | 43.21 | 729.3 | 10.4 | 14.80 |


### Deltas vs 64 k context

| scenario | TPS 128k | TPS 256k | TTFT 128k ms | TTFT 256k ms | VRAM 128k | VRAM 256k |
|---|---:|---:|---:|---:|---:|---:|
| chat-short | +0.28% | +0.53% | -0.2 | +2.4 | +9.73% | +29.44% |
| chat-long-output | -0.13% | +0.18% | +0.0 | -1.0 | +9.73% | +29.44% |
| code-short | +0.20% | -1.07% | -1.9 | +0.4 | +9.86% | +29.59% |
| code-explain | +0.31% | +0.46% | +0.0 | -4.9 | +9.86% | +29.59% |
| code-debug | +0.22% | -0.10% | +0.5 | +1.8 | +9.85% | +29.55% |


### Recommendation

Default to `--ctx-size 65536` for typical workloads. It gives the same throughput as larger sizes with lower VRAM. Use `--ctx-size 262144` only when the workload actually needs the context length.

## Speculative draft count with `--cache-type-k q8_0`

`--cache-type-v q8_0` was not tested. This sweep applies `--cache-type-k q8_0` alone (V cache at default precision) for `n=1..5`.

### Best `n` comparison vs default cache

| scenario | base n | base tps | base ttft ms | q8 n | q8 tps | q8 ttft ms | tps delta | ttft delta | mem delta | vram delta |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| chat-short | 6 | 55.53 | 1142.5 | 4 | 54.24 | 1146.6 | -2.33% | +0.36% | +0.2 GB | -0.36 GB |
| chat-long-output | 3 | 39.25 | 1198.9 | 3 | 37.06 | 1201.0 | -5.56% | +0.17% | +0.1 GB | -0.37 GB |
| code-short | 6 | 56.63 | 1198.0 | 5 | 54.78 | 1196.7 | -3.28% | -0.11% | +0.2 GB | -0.35 GB |
| code-explain | 6 | 54.11 | 1404.0 | 4 | 51.57 | 1402.5 | -4.68% | -0.11% | +0.2 GB | -0.36 GB |
| code-debug | 3 | 45.25 | 1611.0 | 3 | 47.14 | 1607.2 | +4.17% | -0.23% | +0.1 GB | -0.37 GB |


### Findings

- **Throughput impact is mixed and small.** TPS changes range from −5.6% to +4.2% relative to the best default-cache run.
- **VRAM savings are small.** K-only quantization trims ~0.35 GB of VRAM across scenarios.
- **System memory occasionally rises slightly.** `memory_peak_gb` is within 0.2 GB, sometimes higher.

### Recommendation

Do not use `--cache-type-k q8_0` for performance. It does not consistently improve speed and only trims a few hundred megabytes of VRAM. Keep the default KV cache unless memory is extremely tight.

## Batch and micro-batch size sweep

### What was tested

Swept `-b` (prompt batch size) and `-ub` (micro-batch size) on the `rocm` backend while holding `--spec-draft-n-max 6` and the other generation settings constant (`--temp 1 --top-p 0.95 --top-k 64 -fa off`).

Tested combinations:
- `-b 4096 -ub 1024` (baseline)
- `-b 4096 -ub 2048`
- `-b 8192 -ub 1024`
- `-b 8192 -ub 2048`
- `-b 8192 -ub 4096`

### Findings

- **The baseline is competitive.** `-b 4096 -ub 1024` is within noise of the best throughput for every scenario.
- **Larger micro-batches increase VRAM with no TPS benefit.** `-b 4096 -ub 2048` and `-b 8192 -ub 2048/4096` use 1.1–2.3 GB more VRAM while TPS stays flat.
- **Larger `-b` does not recover the cost.** There is no scenario where `-b 8192` is meaningfully faster than `-b 4096`.

### Raw metrics per b/ub combination

| batch settings | scenario | TPS | TTFT ms | RAM GB | VRAM GB |
|---|---|---:|---:|---:|---:|
| -b 4096, -ub 1024 | chat-short | 55.53 | 1142.5 | 10.0 | 10.77 |
| -b 4096, -ub 1024 | chat-long-output | 36.82 | 1204.5 | 10.1 | 10.80 |
| -b 4096, -ub 1024 | code-short | 56.63 | 1198.0 | 10.0 | 10.80 |
| -b 4096, -ub 1024 | code-explain | 54.11 | 1404.0 | 10.0 | 10.81 |
| -b 4096, -ub 1024 | code-debug | 41.67 | 1614.8 | 10.1 | 10.82 |
| -b 4096, -ub 2048 | chat-short | 55.40 | 1141.4 | 10.1 | 11.55 |
| -b 4096, -ub 2048 | chat-long-output | 36.71 | 1199.7 | 10.2 | 11.58 |
| -b 4096, -ub 2048 | code-short | 56.67 | 1202.6 | 10.2 | 11.58 |
| -b 4096, -ub 2048 | code-explain | 54.14 | 1407.1 | 10.2 | 11.59 |
| -b 4096, -ub 2048 | code-debug | 41.68 | 1617.9 | 10.3 | 11.59 |
| -b 8192, -ub 1024 | chat-short | 55.55 | 1140.2 | 10.0 | 10.77 |
| -b 8192, -ub 1024 | chat-long-output | 36.65 | 1200.5 | 10.0 | 10.80 |
| -b 8192, -ub 1024 | code-short | 56.80 | 1200.9 | 10.1 | 10.80 |
| -b 8192, -ub 1024 | code-explain | 53.83 | 1407.6 | 10.0 | 10.81 |
| -b 8192, -ub 1024 | code-debug | 41.61 | 1624.7 | 10.1 | 10.82 |
| -b 8192, -ub 2048 | chat-short | 55.30 | 1140.7 | 10.1 | 11.55 |
| -b 8192, -ub 2048 | chat-long-output | 36.67 | 1199.3 | 10.2 | 11.58 |
| -b 8192, -ub 2048 | code-short | 56.81 | 1197.7 | 10.2 | 11.58 |
| -b 8192, -ub 2048 | code-explain | 54.26 | 1403.4 | 10.2 | 11.58 |
| -b 8192, -ub 2048 | code-debug | 41.64 | 1622.5 | 10.3 | 11.59 |
| -b 8192, -ub 4096 | chat-short | 55.54 | 1141.6 | 10.4 | 13.10 |
| -b 8192, -ub 4096 | chat-long-output | 36.77 | 1201.3 | 10.4 | 13.13 |
| -b 8192, -ub 4096 | code-short | 56.94 | 1202.2 | 10.4 | 13.13 |
| -b 8192, -ub 4096 | code-explain | 54.09 | 1405.4 | 10.4 | 13.14 |
| -b 8192, -ub 4096 | code-debug | 41.74 | 1620.2 | 10.4 | 13.14 |


### Recommendation

Keep `-b 4096 -ub 1024`. It gives the best balance of throughput and memory for this model.

## MTP vs non-MTP baseline

The baseline uses the non-MTP `Gemma-4-12B-it-GGUF` model with no extra llama.cpp arguments; the default-MTP column comes from `Gemma-4-12B-it-MTP-GGUF-optimized.md` (also no extra arguments).

| scenario | baseline tps | default MTP tps | tps delta | baseline ttft ms | default ttft ms | VRAM delta |
|---|---:|---:|---:|---:|---:|---:|
| chat-short | 27.21 | 53.29 | +95.9% | 192.1 | 202.1 | +0.50 GB |
| chat-long-output | 25.81 | 35.03 | +35.7% | 208.6 | 218.4 | +0.50 GB |
| code-short | 26.44 | 49.20 | +86.1% | 208.6 | 216.8 | +0.50 GB |
| code-explain | 25.82 | 46.82 | +81.4% | 433.5 | 442.9 | +0.50 GB |
| code-debug | 25.81 | 43.17 | +67.3% | 710.3 | 731.1 | +0.50 GB |


### Findings

- **MTP roughly doubles throughput.** Uplift is ~35–96% across scenarios, with the biggest gains on short outputs.
- **Latency and memory costs are small.** TTFT rises by ~5–20 ms and VRAM by ~0.5 GB on average.

### Recommendation

If you need generation speed, use the MTP GGUF variant (`Gemma-4-12B-it-MTP-GGUF`) instead of the plain GGUF.

---

Benchmark files used:
- `Gemma-4-12B-it-GGUF-baseline.md`
- `Gemma-4-12B-it-MTP-GGUF-optimized.md`
- `Gemma-4-12B-it-MTP-GGUF-spec-draft-n-max.json`
- `Gemma-4-12B-it-MTP-GGUF-spec-draft-n-max-q8_0.json`
- `Gemma-4-12B-it-MTP-GGUF-b-ub-sweep.json`
- `Gemma-4-12B-it-MTP-GGUF-ctx-size.json`

Each run used 3 measurement iterations and 0 warmup runs.
