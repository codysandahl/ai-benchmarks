# Optimization notes: Gemma-4-E4B-it-MTP

## Final recommended settings

Based on the sweeps below, these are the ideal default settings for throughput on ROCm while keeping TTFT under 500 ms:

```bash
lemonade bench Gemma-4-E4B-it-MTP --json \
  --output Gemma-4-E4B-it-MTP-default.json \
  --backend rocm \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 6"
```

- **Use `--spec-draft-n-max 6`.** It is the best single default across prompt types and is near-peak in every scenario.
- **Keep `-b 4096 -ub 1024`.** Larger batch or micro-batch values cost VRAM without improving throughput, and `-b 8192 -ub 4096` is catastrophic.
- **Context size doesn't impact speed.** `--ctx-size 65536` is a good balance, but if you have high VRAM you can use `--ctx-size 0` for full context availability.
- **Keep the default KV cache.** Avoid `--cache-type-k q8_0` on Vulkan entirely; on ROCm it only trims a small amount of memory with no consistent speedup.

Benchmarks are from `Gemma-4-E4B-MTP-spec-draft-n-max.json` (2026-06-30). Each run had 3 measurement iterations and 0 warmup runs.

## `--spec-draft-n-max`

### What was tested

`--spec-draft-n-max` was swept from 2 to 12 on the `rocm` backend. Vulkan was not included in this expanded run. All other llama.cpp arguments were held constant (`--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off`).

### Findings

- **TPS is the main thing that moves; TTFT is flat.** First-token latency stays under 500 ms across the entire sweep and changes by only a few milliseconds, so the trade-off is purely generation throughput.
- **Per-scenario peaks differ.** Best `n` depends on prompt type: short chat peaks at `n=3`, code-debug peaks at `n=6`, and code-short / code-explain / chat-long-output plateau around `n=8–9`.
- **High `n` can regress.** Past the scenario peak, extra draft tokens lower throughput. The clearest regressions are chat-short after `n=3` and code-debug after `n=8`.
- **Memory stays stable on ROCm.** VRAM and system memory move only slightly (~0.05–0.1 GB) through `n=2..12`.

### Best `n` across the full sweep

| scenario | best n (overall) | peak tps | peak ttft ms | tps at n=4 | tps at n=5 | tps at n=6 | n=4 gap to peak | n=5 gap to peak | n=6 gap to peak |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| chat-short | 3 | 120.50 | 214.5 | 119.65 | 116.69 | 114.90 | -0.7% | -3.2% | -4.6% |
| chat-long-output | 9 | 115.41 | 284.6 | 107.57 | 112.26 | 111.73 | -6.8% | -2.7% | -3.2% |
| code-short | 9 | 170.47 | 288.7 | 159.89 | 152.52 | 153.04 | -6.2% | -10.5% | -10.2% |
| code-explain | 8 | 157.06 | 326.6 | 144.38 | 148.00 | 153.65 | -8.1% | -5.8% | -2.2% |
| code-debug | 6 | 121.35 | 391.7 | 121.32 | 116.41 | 121.35 | 0.0% | -4.1% | 0.0% |

### Default n comparison

Averaged across the five scenarios:

| n | mean tps | min tps | mean ttft ms |
|---:|---:|---:|---:|
| 4 | 130.56 | 107.57 | 302.5 |
| 5 | 129.18 | 112.26 | 302.4 |
| 6 | 130.94 | 111.73 | 303.4 |

`n=6` has the highest average TPS and stays closest to each scenario’s peak on average (-4.0% vs -4.4% for `n=4` and -5.3% for `n=5`).

### Recommendation

Use `--spec-draft-n-max 6` as the default. It is the best single setting across the expanded sweep and is already near-peak in most scenarios.

Use `--spec-draft-n-max 4` if the workload is dominated by short chat or short code prompts, where it edges out `n=6`. Avoid `--spec-draft-n-max 5` as a default; it is weaker than both `n=4` and `n=6` overall.

## Context-size sweep

Goal: test 64k, 128k, and 256k context sizes to see if that makes a speed difference.

```bash
lemonade bench Gemma-4-E4B-it-MTP --json \
  --output Gemma-4-E4B-MTP-ctx-size.json \
  --ctx-size 65536 \
  --ctx-size 131072 \
  --ctx-size 262144
```

### Findings

- **Context size has little impact on throughput.** Most TPS deltas are within ±5%; 256k often matches or slightly trails the 64k run.
- **ROCm pays a huge VRAM tax for bigger contexts.** VRAM roughly doubles at 128k and more than doubles again at 256k, while TPS stays flat or drops.
- **Vulkan scales VRAM better.** 128k adds ~8% VRAM and gives small gains on chat-short / code-short; 256k adds ~24% VRAM but TPS regresses in most scenarios relative to 128k.
- **TTFT is effectively unchanged.** First-token latency stays within a few milliseconds across all sizes.

### Raw metrics per context size

| backend | ctx_size | scenario | TPS | TTFT ms | RAM GB | VRAM GB |
|---|---:|---|---:|---:|---:|---:|
| rocm | 65536 | chat-short | 110.04 | 218.6 | 15.9 | 10.1 |
| rocm | 65536 | chat-long-output | 110.91 | 296.8 | 15.6 | 10.2 |
| rocm | 65536 | code-short | 150.77 | 289.6 | 15.4 | 10.2 |
| rocm | 65536 | code-explain | 151.37 | 332.1 | 15.4 | 10.2 |
| rocm | 65536 | code-debug | 117.18 | 401.7 | 15.4 | 10.2 |
| rocm | 131072 | chat-short | 112.29 | 218.4 | 16.0 | 14.6 |
| rocm | 131072 | chat-long-output | 109.42 | 291.5 | 16.2 | 14.7 |
| rocm | 131072 | code-short | 149.78 | 292.9 | 16.2 | 14.7 |
| rocm | 131072 | code-explain | 149.72 | 331.5 | 16.3 | 14.7 |
| rocm | 131072 | code-debug | 118.86 | 395.1 | 16.2 | 14.7 |
| rocm | 262144 | chat-short | 111.72 | 232.9 | 17.1 | 23.7 |
| rocm | 262144 | chat-long-output | 106.68 | 295.0 | 17.1 | 23.7 |
| rocm | 262144 | code-short | 149.22 | 297.8 | 17.1 | 23.7 |
| rocm | 262144 | code-explain | 151.13 | 333.6 | 17.2 | 23.7 |
| rocm | 262144 | code-debug | 113.06 | 395.4 | 17.1 | 23.7 |
| vulkan | 65536 | chat-short | 117.76 | 303.5 | 15.1 | 12.6 |
| vulkan | 65536 | chat-long-output | 117.21 | 299.5 | 14.5 | 12.6 |
| vulkan | 65536 | code-short | 171.17 | 295.9 | 14.3 | 12.6 |
| vulkan | 65536 | code-explain | 160.12 | 419.9 | 14.2 | 12.6 |
| vulkan | 65536 | code-debug | 135.05 | 581.7 | 14.0 | 12.6 |
| vulkan | 131072 | chat-short | 124.09 | 299.2 | 14.5 | 13.5 |
| vulkan | 131072 | chat-long-output | 114.85 | 298.9 | 14.0 | 13.5 |
| vulkan | 131072 | code-short | 174.53 | 288.9 | 13.8 | 13.5 |
| vulkan | 131072 | code-explain | 162.88 | 413.0 | 13.8 | 13.5 |
| vulkan | 131072 | code-debug | 135.01 | 575.1 | 13.8 | 13.5 |
| vulkan | 262144 | chat-short | 123.60 | 302.3 | 15.7 | 15.5 |
| vulkan | 262144 | chat-long-output | 116.59 | 295.8 | 15.7 | 15.6 |
| vulkan | 262144 | code-short | 167.97 | 306.9 | 15.3 | 15.6 |
| vulkan | 262144 | code-explain | 158.72 | 411.8 | 14.9 | 15.6 |
| vulkan | 262144 | code-debug | 133.25 | 577.9 | 14.7 | 15.6 |

### Deltas vs 64k context

| backend | scenario | TPS 128k | TPS 256k | TTFT 128k | TTFT 256k | VRAM 128k | VRAM 256k |
|---|---|---|---:|---:|---:|---:|---:|
| rocm | chat-long-output | -1.3% | -3.8% | -1.8% | -0.6% | +45.0% | +133.1% |
| rocm | chat-short | +2.0% | +1.5% | -0.1% | +6.5% | +44.5% | +133.3% |
| rocm | code-debug | +1.4% | -3.5% | -1.6% | -1.5% | +44.2% | +132.7% |
| rocm | code-explain | -1.1% | -0.2% | -0.2% | +0.5% | +44.2% | +132.4% |
| rocm | code-short | -0.7% | -1.0% | +1.1% | +2.8% | +44.6% | +132.9% |
| vulkan | chat-long-output | -2.0% | -0.5% | -0.2% | -1.2% | +7.7% | +24.0% |
| vulkan | chat-short | +5.4% | +5.0% | -1.4% | -0.4% | +7.9% | +23.6% |
| vulkan | code-debug | +0.0% | -1.3% | -1.1% | -0.7% | +7.5% | +23.6% |
| vulkan | code-explain | +1.7% | -0.9% | -1.7% | -1.9% | +7.6% | +23.7% |
| vulkan | code-short | +2.0% | -1.9% | -2.4% | +3.7% | +7.6% | +23.7% |

### Recommendation

With 96GB of VRAM, the VRAM deltas are not a constraint. Pick `--ctx-size` based on prompt length, not speed:

- Default to `--ctx-size 65536` for typical short/medium prompts — it gives the same throughput as larger sizes.
- Use `--ctx-size 262144` only when the actual workload needs it; it does not make anything faster, only prevents context truncation.

There is no performance reason to prefer 128k over 64k; 256k is also not faster than 128k.

## Speculative draft count with `--cache-type-k q8_0`

`--cache-type-v q8_0` caused the lemonade server to fail with a 500 error, so this sweep uses `--cache-type-k q8_0` alone (V cache at default precision). The run was produced with:

```bash
lemonade bench Gemma-4-E4B-it-MTP --json \
  --output Gemma-4-E4B-MTP-spec-draft-n-max-cache-k-q8_0.json \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 2 --cache-type-k q8_0" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 3 --cache-type-k q8_0" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 4 --cache-type-k q8_0" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 5 --cache-type-k q8_0" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 6 --cache-type-k q8_0"
```

### Best `n` comparison vs baseline

| backend | scenario | base_n | base_tps | base_ttft ms | q8_n | q8_tps | q8_ttft ms | tps_delta | ttft_delta | mem_delta | vram_delta |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| rocm | chat-long-output | 5 | 110.41 | 292.1 | 6 | 107.62 | 294.2 | −2.53% | +0.71% | −1.3 GB | −2.5% |
| rocm | chat-short | 3 | 118.93 | 217.0 | 3 | 115.60 | 220.5 | −2.80% | +1.64% | −1.4 GB | −3.3% |
| rocm | code-debug | 4 | 119.40 | 395.1 | 6 | 113.14 | 392.6 | −5.25% | −0.62% | −1.2 GB | −2.5% |
| rocm | code-explain | 5 | 146.48 | 332.2 | 4 | 151.33 | 331.0 | +3.31% | −0.36% | −1.4 GB | −3.1% |
| rocm | code-short | 4 | 155.94 | 284.1 | 6 | 160.54 | 290.4 | +2.95% | +2.23% | −1.3 GB | −2.6% |
| vulkan | chat-long-output | 5 | 115.74 | 294.4 | 6 | 33.56 | 493.6 | −71.01% | +67.65% | −0.1 GB | +9.7% |
| vulkan | chat-short | 4 | 142.82 | 290.7 | 4 | 44.81 | 440.8 | −68.62% | +51.64% | +0.1 GB | +11.8% |
| vulkan | code-debug | 5 | 138.25 | 563.8 | 5 | 29.40 | 1317.8 | −78.73% | +133.76% | +0.0 GB | +9.4% |
| vulkan | code-explain | 4 | 163.89 | 421.0 | 5 | 38.86 | 898.7 | −76.29% | +113.45% | +0.2 GB | +11.8% |
| vulkan | code-short | 4 | 168.26 | 286.7 | 6 | 53.18 | 467.1 | −68.39% | +62.92% | +0.2 GB | +10.6% |

### Findings

- **Vulkan is broken with `--cache-type-k q8_0` in this setup.** Throughput collapses by ~70–80% and TTFT rises by ~50–135% across all scenarios; no `n` recovers it. No runs failed, so the backend is using a slow fallback rather than erroring out.
- **ROCm is mostly neutral.** K-only quantization trims ~1.2–1.4 GB of system RAM and up to 3% VRAM, with TPS and TTFT changes within a few percent.
- **Best `n` shifts on ROCm.** With K cache quantized, two code scenarios prefer `n=6` and `code-explain` prefers `n=4`, while the baseline preferred lower or different `n`.
- **`--cache-type-v q8_0` remains unavailable.** Until that server error is resolved, a full KV `q8_0` comparison is not possible.

### Recommendation

Do not use `--cache-type-k q8_0` on Vulkan; it is far slower than the default cache. On ROCm, K-only `q8_0` is usable if you need the small memory reduction, but there is no consistent speedup. Keep the default KV cache unless memory is constrained; revisit a full `--cache-type-k q8_0 --cache-type-v q8_0` test once the V-cache server failure is fixed.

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

- **Baseline wins on every scenario.** `-b 4096 -ub 1024` gives the highest TPS for chat-short, chat-long-output, code-debug, code-explain, and code-short.
- **Increasing `-ub` to 2048 costs VRAM without a TPS benefit.** VRAM jumps from ~14.3 GB to ~21.5 GB while TTS drops slightly across the board.
- **Increasing `-b` to 8192 also loses TPS versus the baseline.** Both `-b 8192 -ub 1024` and `-b 8192 -ub 2048` are slower in every scenario.
- **`-b 8192 -ub 4096` is catastrophic.** TPS collapses from ~110–155 to ~32–45, TTFT exceeds 500 ms in multiple scenarios, and VRAM spikes to ~32 GB.

### Raw metrics per b/ub combination

| -b | -ub | scenario | tps | ttft ms | RAM GB | VRAM GB |
|---:|----:|----------|----:|--------:|-------:|--------:|
| 4096 | 1024 | chat-long-output | 111.53 | 288.6 | 13.5 | 14.34 |
| 4096 | 1024 | chat-short | 114.42 | 214.9 | 13.5 | 14.30 |
| 4096 | 1024 | code-debug | 120.55 | 391.3 | 13.6 | 14.34 |
| 4096 | 1024 | code-explain | 153.53 | 333.5 | 13.6 | 14.34 |
| 4096 | 1024 | code-short | 152.27 | 287.1 | 13.5 | 14.34 |
| 4096 | 2048 | chat-long-output | 110.10 | 285.8 | 14.7 | 21.58 |
| 4096 | 2048 | chat-short | 113.20 | 218.3 | 14.7 | 21.53 |
| 4096 | 2048 | code-debug | 119.37 | 394.4 | 14.7 | 21.58 |
| 4096 | 2048 | code-explain | 151.81 | 332.1 | 14.9 | 21.58 |
| 4096 | 2048 | code-short | 150.14 | 288.5 | 14.7 | 21.58 |
| 8192 | 1024 | chat-long-output | 110.80 | 297.2 | 13.6 | 14.35 |
| 8192 | 1024 | chat-short | 105.42 | 222.1 | 13.6 | 14.31 |
| 8192 | 1024 | code-debug | 119.87 | 402.2 | 13.6 | 14.35 |
| 8192 | 1024 | code-explain | 151.59 | 339.6 | 13.6 | 14.35 |
| 8192 | 1024 | code-short | 150.28 | 293.8 | 13.6 | 14.35 |
| 8192 | 2048 | chat-long-output | 110.05 | 298.6 | 14.7 | 21.58 |
| 8192 | 2048 | chat-short | 104.84 | 223.4 | 14.7 | 21.54 |
| 8192 | 2048 | code-debug | 118.26 | 404.5 | 14.8 | 21.59 |
| 8192 | 2048 | code-explain | 150.79 | 339.1 | 14.8 | 21.58 |
| 8192 | 2048 | code-short | 147.69 | 290.9 | 14.7 | 21.58 |
| 8192 | 4096 | chat-long-output | 34.02 | 492.6 | 21.8 | 32.35 |
| 8192 | 4096 | chat-short | 32.58 | 378.4 | 21.8 | 32.31 |
| 8192 | 4096 | code-debug | 37.00 | 581.9 | 21.9 | 32.39 |
| 8192 | 4096 | code-explain | 41.58 | 524.8 | 21.8 | 32.38 |
| 8192 | 4096 | code-short | 44.81 | 460.8 | 21.8 | 32.38 |

### Recommendation

Keep `-b 4096 -ub 1024` as the default. It delivers the best throughput, the lowest TTFT, and the lowest memory footprint of the tested combinations. Avoid `-b 8192 -ub 4096` entirely; it destroys both throughput and latency.

## MTP vs non-MTP baseline

### What was tested

Compare the optimized `Gemma-4-E4B-it-MTP` run against the same model running as a plain `Gemma-4-E4B-it-GGUF` without speculative decoding. Both were benchmarked with `--backend rocm`.

### Findings

- **MTP roughly doubles to triples throughput.** Every scenario sees a TPS gain of +104% to +186%.
- **TTFT is higher with MTP, but stays under 500 ms.** The non-MTP baseline is faster on first token by ~14–67%, depending on scenario.
- **VRAM cost for MTP is large but consistent.** MTP uses ~14.4 GB VRAM vs ~5.5 GB for the non-MTP baseline, an increase of about +159%.

### Raw metrics: MTP vs baseline

| scenario | base tps | mtp tps | tps delta | base ttft ms | mtp ttft ms | ttft delta | base vram gb | mtp vram gb | vram delta |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| chat-long-output | 53.95 | 111.18 | +106.1% | 181.0 | 292.3 | +61.5% | 5.55 | 14.39 | +159.4% |
| chat-short | 55.63 | 113.81 | +104.6% | 177.9 | 217.8 | +22.4% | 5.54 | 14.34 | +158.9% |
| code-debug | 53.75 | 120.64 | +124.4% | 345.6 | 394.8 | +14.3% | 5.55 | 14.38 | +159.0% |
| code-explain | 53.74 | 153.57 | +185.8% | 256.1 | 330.6 | +29.1% | 5.56 | 14.38 | +158.6% |
| code-short | 54.53 | 152.12 | +179.0% | 171.4 | 286.3 | +67.0% | 5.54 | 14.38 | +159.4% |

### Recommendation

Use the MTP model with the optimized settings. The throughput gains far outweigh the higher TTFT and memory use. If first-token latency under ~180–260 ms is critical and generation throughput is less important, the non-MTP baseline is faster for TTFT.
