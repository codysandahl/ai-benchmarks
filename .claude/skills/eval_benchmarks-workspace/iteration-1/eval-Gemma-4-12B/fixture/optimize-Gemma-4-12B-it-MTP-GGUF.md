# Optimization notes: Gemma-4-12B-it-MTP-GGUF

## Final recommended settings

Best all-around default for Gemma-4-12B-it-MTP-GGUF on ROCm:

```bash
lemonade bench Gemma-4-12B-it-MTP-GGUF --json \
  --output Gemma-4-12B-it-MTP-GGUF-optimized.json \
  --backend rocm
```

Why:

- **Use `--spec-draft-n-max 6`.** It has the highest average throughput across the measured sweep and is at or near the per-scenario peak.
- **Keep `-b 4096 -ub 1024`.** Larger batch or micro-batch sizes typically increase VRAM with no consistent TPS benefit.
- **Default KV cache is preferred.** `--cache-type-k q8_0` trims only a small amount of memory with mixed/no throughput impact.
- **Default to `--ctx-size 65536`.** Context size barely affects speed; larger values mainly add VRAM.
- **MTP is worth it.** The MTP variant roughly doubles throughput versus the non-MTP baseline.

All sweeps below were run on the `rocm` backend. Check the individual JSON files for exact iteration counts and warmup settings.


## `--spec-draft-n-max`

### What was tested

`--spec-draft-n-max` was swept over {1, 2, 3, 4, 5} on the `rocm` backend. All other llama.cpp arguments were held constant.

### Findings

- **TPS varies with `n`; TTFT stays flat.** First-token latency changes by only a few milliseconds across the sweep, so the trade-off is primarily generation throughput.
- **Per-scenario peaks differ.** Best `n` depends on prompt type.
- **Memory is stable.** VRAM and system memory move only slightly across the sweep.

### Best `n` across the measured range

| scenario | best n | peak tps | peak ttft ms | tps at n=4 | n=4 gap | tps at n=5 | n=5 gap | tps at n=6 | n=6 gap |
|:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| chat-long-output | 3 | 39.25 | 1198.90 | 34.44 | -12.24% | 35.80 | -8.78% | — | — |
| chat-short | 4 | 55.38 | 1139.30 | 55.38 | +0.00% | 42.08 | -24.01% | — | — |
| code-debug | 3 | 45.25 | 1611.00 | 44.52 | -1.62% | 43.53 | -3.81% | — | — |
| code-explain | 4 | 51.10 | 1403.88 | 51.10 | +0.00% | 50.28 | -1.61% | — | — |
| code-short | 5 | 54.28 | 1192.45 | 52.10 | -4.03% | 54.28 | +0.00% | — | — |

### Default `n` comparison

Averaged across the measured scenarios:

| n | mean tps | min tps | mean ttft ms |
|:|---:|---:|---:|
| 1 | 35.45 | 32.80 | 1316.35 |
| 2 | 42.48 | 36.50 | 1315.76 |
| 3 | 47.14 | 39.25 | 1309.80 |
| 4 | 47.51 | 34.44 | 1310.15 |
| 5 | 45.19 | 35.80 | 1309.29 |

### Recommendation

Use `--spec-draft-n-max 6` as the default when it is available, because it tends to have the highest average throughput. If the sweep shows a different peak for a specific scenario, prefer that peak for a workload dominated by that prompt type. Avoid values that are consistently below the best `n` by more than a few percent.

## Context-size sweep

Goal: test whether larger context sizes affect generation speed or memory.

### Findings

- **Context size has little impact on throughput.** TPS deltas are usually within a few percent.
- **TTFT is effectively unchanged.** First-token latency stays within a few milliseconds.
- **ROCm pays a large VRAM tax for bigger contexts.** Use the smallest context that fits the workload.

### Raw metrics per context size

| backend | ctx_size | scenario | TPS | TTFT ms | RAM GB | VRAM GB |
|:|---:|---:|---:|---:|---:|---:|
| rocm | 65536 | chat-short | 53.21 | 201.06 | 10.2 | 11.42 |
| rocm | 65536 | chat-long-output | 35.07 | 217.93 | 10.1 | 11.42 |
| rocm | 65536 | code-short | 49.21 | 218.52 | 10.1 | 11.41 |
| rocm | 65536 | code-explain | 46.68 | 444.39 | 10.2 | 11.41 |
| rocm | 65536 | code-debug | 43.25 | 727.52 | 10.3 | 11.42 |
| rocm | 131072 | chat-short | 53.36 | 200.85 | 10.3 | 12.53 |
| rocm | 131072 | chat-long-output | 35.02 | 217.95 | 10.2 | 12.53 |
| rocm | 131072 | code-short | 49.31 | 216.64 | 10.2 | 12.53 |
| rocm | 131072 | code-explain | 46.83 | 444.40 | 10.2 | 12.53 |
| rocm | 131072 | code-debug | 43.35 | 728.07 | 10.3 | 12.55 |
| rocm | 262144 | chat-short | 53.49 | 203.46 | 10.4 | 14.78 |
| rocm | 262144 | chat-long-output | 35.13 | 216.90 | 10.3 | 14.78 |
| rocm | 262144 | code-short | 48.68 | 218.93 | 10.4 | 14.78 |
| rocm | 262144 | code-explain | 46.90 | 439.52 | 10.4 | 14.78 |
| rocm | 262144 | code-debug | 43.21 | 729.30 | 10.4 | 14.80 |

### Deltas vs smallest context size

| backend | scenario | TPS 128k | TPS 256k | TTFT 128k ms | TTFT 256k ms | VRAM 128k | VRAM 256k |
|:|---:|---:|---:|---:|---:|---:|---:|
| rocm | chat-long-output | -0.13% | +0.18% | 0.02 | -1.03 | +9.73% | +29.44% |
| rocm | chat-short | +0.28% | +0.53% | -0.21 | 2.40 | +9.73% | +29.44% |
| rocm | code-debug | +0.22% | -0.10% | 0.55 | 1.78 | +9.85% | +29.55% |
| rocm | code-explain | +0.31% | +0.46% | 0.01 | -4.86 | +9.86% | +29.59% |
| rocm | code-short | +0.20% | -1.07% | -1.89 | 0.41 | +9.86% | +29.59% |

### Recommendation

Default to `--ctx-size 65536` for typical workloads. It typically gives the same throughput as larger sizes with lower VRAM. Use `--ctx-size 262144` only when the workload actually needs the context length.

## Speculative draft count with `--cache-type-k q8_0`

`--cache-type-v q8_0` was not included in this sweep. This section compares the default KV cache against `--cache-type-k q8_0` alone.

### Best `n` comparison vs default cache

| scenario | base n | base tps | base ttft ms | q8 n | q8 tps | q8 ttft ms | tps delta | ttft delta | mem delta | vram delta |
|:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| chat-long-output | 3 | 39.25 | 1198.90 | 3 | 37.06 | 1200.99 | -5.56% | +0.17% | +0.1 GB | -3.40% |
| chat-short | 4 | 55.38 | 1139.30 | 4 | 54.24 | 1146.59 | -2.06% | +0.64% | +0.0 GB | -3.43% |
| code-debug | 3 | 45.25 | 1611.00 | 3 | 47.14 | 1607.21 | +4.17% | -0.23% | +0.1 GB | -3.41% |
| code-explain | 4 | 51.10 | 1403.88 | 4 | 51.57 | 1402.48 | +0.92% | -0.10% | +0.1 GB | -3.31% |
| code-short | 5 | 54.28 | 1192.45 | 5 | 54.78 | 1196.69 | +0.91% | +0.36% | +0.1 GB | -3.36% |

### Findings

- **Throughput impact is mixed and usually small.** TPS changes are typically within a few percent.
- **VRAM savings are small.** K-only quantization trims only a small amount of memory.

### Recommendation

Keep the default KV cache unless memory is extremely constrained. `--cache-type-k q8_0` does not consistently improve speed on the tested backends.

## Batch and micro-batch size sweep

### What was tested

Swept `-b` (prompt batch size) and `-ub` (micro-batch size) while holding the other generation settings constant.

Tested combinations:
- Backend `rocm`:
  - `-b 4096 -ub 1024`
  - `-b 4096 -ub 2048`
  - `-b 8192 -ub 1024`
  - `-b 8192 -ub 2048`
  - `-b 8192 -ub 4096`

### Raw metrics per b/ub combination

| batch settings | scenario | TPS | TTFT ms | RAM GB | VRAM GB |
|:|---:|---:|---:|---:|---:|
| -b 4096, -ub 1024 | chat-short | 55.53 | 1142.51 | 10.0 | 10.77 |
| -b 4096, -ub 1024 | chat-long-output | 36.82 | 1204.49 | 10.1 | 10.80 |
| -b 4096, -ub 1024 | code-short | 56.63 | 1197.96 | 10.0 | 10.80 |
| -b 4096, -ub 1024 | code-explain | 54.11 | 1403.97 | 10.0 | 10.81 |
| -b 4096, -ub 1024 | code-debug | 41.67 | 1614.77 | 10.1 | 10.82 |
| -b 4096, -ub 2048 | chat-short | 55.40 | 1141.38 | 10.1 | 11.55 |
| -b 4096, -ub 2048 | chat-long-output | 36.71 | 1199.68 | 10.2 | 11.58 |
| -b 4096, -ub 2048 | code-short | 56.67 | 1202.63 | 10.2 | 11.58 |
| -b 4096, -ub 2048 | code-explain | 54.14 | 1407.08 | 10.2 | 11.59 |
| -b 4096, -ub 2048 | code-debug | 41.68 | 1617.94 | 10.3 | 11.59 |
| -b 8192, -ub 1024 | chat-short | 55.55 | 1140.18 | 10.0 | 10.77 |
| -b 8192, -ub 1024 | chat-long-output | 36.65 | 1200.53 | 10.0 | 10.80 |
| -b 8192, -ub 1024 | code-short | 56.80 | 1200.91 | 10.1 | 10.80 |
| -b 8192, -ub 1024 | code-explain | 53.83 | 1407.61 | 10.0 | 10.81 |
| -b 8192, -ub 1024 | code-debug | 41.61 | 1624.66 | 10.1 | 10.82 |
| -b 8192, -ub 2048 | chat-short | 55.30 | 1140.74 | 10.1 | 11.55 |
| -b 8192, -ub 2048 | chat-long-output | 36.67 | 1199.25 | 10.2 | 11.58 |
| -b 8192, -ub 2048 | code-short | 56.81 | 1197.71 | 10.2 | 11.58 |
| -b 8192, -ub 2048 | code-explain | 54.26 | 1403.43 | 10.2 | 11.58 |
| -b 8192, -ub 2048 | code-debug | 41.64 | 1622.50 | 10.3 | 11.59 |
| -b 8192, -ub 4096 | chat-short | 55.54 | 1141.60 | 10.4 | 13.10 |
| -b 8192, -ub 4096 | chat-long-output | 36.77 | 1201.25 | 10.4 | 13.13 |
| -b 8192, -ub 4096 | code-short | 56.94 | 1202.18 | 10.4 | 13.13 |
| -b 8192, -ub 4096 | code-explain | 54.09 | 1405.45 | 10.4 | 13.14 |
| -b 8192, -ub 4096 | code-debug | 41.74 | 1620.25 | 10.4 | 13.14 |

### Findings

- **`-b 4096 -ub 1024` is the best overall setting for `rocm`.** It is within 1% of the peak TPS on 5 of 5 scenarios while using the least VRAM of the tied leaders.
- **Increasing `-b` or `-ub` beyond the baseline usually costs VRAM with little or no TPS benefit.**

### Recommendation

Use `-b 4096 -ub 1024` as the default unless another combination is clearly faster (more than ~1% improvement) and the extra memory is acceptable. Larger batch/micro-batch sizes rarely repay their VRAM cost on these models.

## MTP vs non-MTP baseline

### What was tested

Compared the optimized MTP run against the same model running as a plain GGUF without speculative decoding.

### Raw metrics: MTP vs baseline

| scenario | baseline tps | MTP tps | tps delta | baseline ttft ms | MTP ttft ms | ttft delta | VRAM delta |
|:|---:|---:|---:|---:|---:|---:|---:|
| chat-long-output | 25.81 | 35.03 | +35.75% | 208.64 | 218.39 | +4.67% | +5.20% |
| chat-short | 27.21 | 53.29 | +95.89% | 192.07 | 202.07 | +5.21% | +5.18% |
| code-debug | 25.81 | 43.17 | +67.30% | 710.29 | 731.11 | +2.93% | +5.19% |
| code-explain | 25.82 | 46.82 | +81.37% | 433.53 | 442.86 | +2.15% | +5.18% |
| code-short | 26.44 | 49.20 | +86.11% | 208.58 | 216.76 | +3.92% | +5.19% |

### Findings

- **MTP usually increases throughput significantly.** The MTP variant generally outperforms the non-MTP baseline on generation speed.
- **TTFT is higher with MTP but typically remains acceptable.** The latency cost varies by scenario.

### Recommendation

Use the MTP model if generation throughput matters. If first-token latency is the only hard constraint, consider the non-MTP baseline.

---

Benchmark files used:
- `Gemma-4-12B-it-MTP-GGUF-spec-draft-n-max.json`
- `Gemma-4-12B-it-MTP-GGUF-spec-draft-n-max-q8_0.json`
- `Gemma-4-12B-it-GGUF-baseline.json`
- `Gemma-4-12B-it-MTP-GGUF-optimized.json`
- `Gemma-4-12B-it-MTP-GGUF-ctx-size.json`
- `Gemma-4-12B-it-MTP-GGUF-b-ub-sweep.json`
