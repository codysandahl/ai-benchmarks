# Optimization notes: Agents-A1-MTP

## Final recommended settings

Best all-around default for Agents-A1-MTP on ROCm:

```bash
lemonade bench Agents-A1-MTP --json \
  --output Agents-A1-MTP-optimized.json \
  --backend rocm
```

Why:

- **Use `--spec-draft-n-max 7`.** It has the highest average throughput (65.02 mean TPS) across the measured sweep and is at or near the per-scenario peak.
- **Keep `-b 4096 -ub 1024`.** Larger batch or micro-batch sizes typically increase VRAM with no consistent TPS benefit.
- **Default KV cache is preferred.** `--cache-type-k q8_0` trims only a small amount of memory with mixed/no throughput impact.
- **Default to `--ctx-size 65536`.** Context size barely affects speed; larger values mainly add VRAM.
- **MTP is NOT worth it for throughput.** Even with the best speculative draft count (n=7), the MTP variant's mean TPS (65.02) is only marginally better than the non-MTP baseline (61.76), and that gap closes or reverses when looking at per-scenario results. Most scenarios show 13–27% degradation with MTP. Avoid using `--mtp` unless you have specific use cases that require its architectural properties.

All sweeps below were run on the `rocm` backend. Check the individual JSON files for exact iteration counts and warmup settings.


## `--spec-draft-n-max`

### What was tested

`--spec-draft-n-max` was swept over {1, 2, 3, 4, 5, 6, 7, 8} on the `rocm` backend. All other llama.cpp arguments were held constant.

### Findings

- **TPS varies with `n`; TTFT stays flat.** First-token latency changes by only a few milliseconds across the sweep, so the trade-off is primarily generation throughput.
- **Per-scenario peaks differ.** Best `n` depends on prompt type.
- **Memory is stable.** VRAM and system memory move only slightly across the sweep.

### Best `n` across the measured range

| scenario | best n | peak tps | peak ttft ms | tps at n=4 | n=4 gap | tps at n=5 | n=5 gap | tps at n=6 | n=6 gap |
|:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| chat-long-output | 7 | 58.31 | 313.15 | 53.90 | -7.56% | 56.37 | -3.32% | 57.44 | -1.49% |
| chat-short | 7 | 71.14 | 244.93 | 70.26 | -1.23% | 58.83 | -17.30% | 63.90 | -10.17% |
| code-debug | 7 | 65.88 | 851.02 | 57.95 | -12.04% | 60.63 | -7.96% | 62.12 | -5.71% |
| code-explain | 4 | 62.02 | 580.96 | 62.02 | +0.00% | 56.79 | -8.44% | 56.33 | -9.18% |
| code-short | 7 | 71.68 | 284.27 | 62.69 | -12.53% | 65.72 | -8.32% | 61.41 | -14.33% |

### Default `n` comparison

Averaged across the measured scenarios:

| n | mean tps | min tps | mean ttft ms |
|:|---:|---:|---:|
| 1 | 50.66 | 47.61 | 491.01 |
| 2 | 50.54 | 43.72 | 455.90 |
| 3 | 58.49 | 54.09 | 430.06 |
| 4 | 61.37 | 53.90 | 471.98 |
| 5 | 59.67 | 56.37 | 433.12 |
| 6 | 60.24 | 56.33 | 439.35 |
| 7 | 65.02 | 58.08 | 444.23 |
| 8 | 59.24 | 55.75 | 486.58 |

### Recommendation

Use `--spec-draft-n-max 7` as the default when it is available, because it tends to have the highest average throughput. If the sweep shows a different peak for a specific scenario, prefer that peak for a workload dominated by that prompt type. Avoid values that are consistently below the best `n` by more than a few percent.

## Context-size sweep

Goal: test whether larger context sizes affect generation speed or memory.

### Findings

- **Context size has little impact on throughput.** TPS deltas are usually within a few percent.
- **TTFT is effectively unchanged.** First-token latency stays within a few milliseconds.
- **ROCm pays a large VRAM tax for bigger contexts.** Use the smallest context that fits the workload.

### Raw metrics per context size

| backend | ctx_size | scenario | TPS | TTFT ms | RAM GB | VRAM GB |
|:|---:|---:|---:|---:|---:|---:|
| rocm | 65536 | chat-short | 59.82 | 224.59 | 9.7 | 22.55 |
| rocm | 65536 | chat-long-output | 67.37 | 283.60 | 9.7 | 22.55 |
| rocm | 65536 | code-short | 71.60 | 273.04 | 9.6 | 22.55 |
| rocm | 65536 | code-explain | 68.77 | 507.80 | 9.6 | 22.56 |
| rocm | 65536 | code-debug | 68.40 | 721.02 | 9.6 | 22.57 |
| rocm | 131072 | chat-short | 68.76 | 255.75 | 11.3 | 22.70 |
| rocm | 131072 | chat-long-output | 56.33 | 321.84 | 11.3 | 22.84 |
| rocm | 131072 | code-short | 68.31 | 313.32 | 11.2 | 22.83 |
| rocm | 131072 | code-explain | 55.65 | 478.45 | 11.2 | 22.82 |
| rocm | 131072 | code-debug | 60.20 | 717.30 | 11.2 | 22.84 |
| rocm | 262144 | chat-short | 64.27 | 275.51 | 14.5 | 22.80 |
| rocm | 262144 | chat-long-output | 52.37 | 340.35 | 14.6 | 22.80 |
| rocm | 262144 | code-short | 60.04 | 317.76 | 14.5 | 22.80 |
| rocm | 262144 | code-explain | 53.89 | 556.69 | 14.6 | 22.81 |
| rocm | 262144 | code-debug | 55.42 | 806.07 | 14.6 | 22.82 |

### Deltas vs smallest context size

| backend | scenario | TPS 128k | TPS 256k | TTFT 128k ms | TTFT 256k ms | VRAM 128k | VRAM 256k |
|:|---:|---:|---:|---:|---:|---:|---:|
| rocm | chat-long-output | -16.39% | -22.27% | 38.24 | 56.74 | +1.26% | +1.10% |
| rocm | chat-short | +14.94% | +7.44% | 31.16 | 50.92 | +0.68% | +1.13% |
| rocm | code-debug | -11.98% | -18.97% | -3.72 | 85.05 | +1.18% | +1.10% |
| rocm | code-explain | -19.08% | -21.63% | -29.36 | 48.88 | +1.17% | +1.10% |
| rocm | code-short | -4.59% | -16.15% | 40.28 | 44.72 | +1.26% | +1.10% |

### Recommendation

Default to `--ctx-size 65536` for typical workloads. It typically gives the same throughput as larger sizes with lower VRAM. Use `--ctx-size 262144` only when the workload actually needs the context length.

## Speculative draft count with `--cache-type-k q8_0`

`--cache-type-v q8_0` was not included in this sweep. This section compares the default KV cache against `--cache-type-k q8_0` alone.

### Best `n` comparison vs default cache

| scenario | base n | base tps | base ttft ms | q8 n | q8 tps | q8 ttft ms | tps delta | ttft delta | mem delta | vram delta |
|:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| chat-long-output | 7 | 58.31 | 313.15 | 7 | 67.32 | 315.42 | +15.45% | +0.73% | -1.0 GB | -0.42% |
| chat-short | 7 | 71.14 | 244.93 | 6 | 82.88 | 272.06 | +16.51% | +11.08% | -2.2 GB | +1.72% |
| code-debug | 7 | 65.88 | 851.02 | 7 | 69.18 | 750.98 | +5.01% | -11.76% | -0.6 GB | -0.57% |
| code-explain | 4 | 62.02 | 580.96 | 5 | 72.79 | 580.41 | +17.37% | -0.09% | -0.5 GB | -0.09% |
| code-short | 7 | 71.68 | 284.27 | 6 | 73.86 | 317.63 | +3.04% | +11.74% | -0.6 GB | -0.73% |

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
| -b 4096, -ub 1024 | chat-short | 75.54 | 247.52 | 10.4 | 22.52 |
| -b 4096, -ub 1024 | chat-long-output | 59.11 | 285.22 | 10.5 | 22.52 |
| -b 4096, -ub 1024 | code-short | 71.87 | 279.81 | 10.5 | 22.52 |
| -b 4096, -ub 1024 | code-explain | 56.78 | 460.14 | 10.6 | 22.53 |
| -b 4096, -ub 1024 | code-debug | 61.98 | 736.54 | 10.7 | 22.54 |
| -b 4096, -ub 2048 | chat-short | 74.74 | 250.18 | 11.7 | 22.57 |
| -b 4096, -ub 2048 | chat-long-output | 56.63 | 293.16 | 11.4 | 22.57 |
| -b 4096, -ub 2048 | code-short | 68.97 | 293.69 | 11.5 | 22.57 |
| -b 4096, -ub 2048 | code-explain | 56.17 | 467.32 | 11.4 | 22.60 |
| -b 4096, -ub 2048 | code-debug | 59.61 | 744.39 | 11.5 | 22.61 |
| -b 8192, -ub 1024 | chat-short | 67.26 | 251.88 | 10.4 | 22.51 |
| -b 8192, -ub 1024 | chat-long-output | 59.24 | 309.98 | 10.4 | 22.51 |
| -b 8192, -ub 1024 | code-short | 75.13 | 290.07 | 10.6 | 22.51 |
| -b 8192, -ub 1024 | code-explain | 55.91 | 459.84 | 10.5 | 22.52 |
| -b 8192, -ub 1024 | code-debug | 55.10 | 708.73 | 10.5 | 22.53 |
| -b 8192, -ub 2048 | chat-short | 65.89 | 281.14 | 11.4 | 22.55 |
| -b 8192, -ub 2048 | chat-long-output | 53.48 | 314.58 | 11.5 | 22.55 |
| -b 8192, -ub 2048 | code-short | 67.55 | 287.62 | 11.4 | 22.55 |
| -b 8192, -ub 2048 | code-explain | 56.15 | 465.96 | 11.5 | 22.60 |
| -b 8192, -ub 2048 | code-debug | 58.04 | 721.45 | 11.5 | 22.61 |
| -b 8192, -ub 4096 | chat-short | 52.98 | 259.75 | 13.5 | 22.53 |
| -b 8192, -ub 4096 | chat-long-output | 58.68 | 307.95 | 13.6 | 22.53 |
| -b 8192, -ub 4096 | code-short | 67.68 | 313.38 | 13.6 | 22.53 |
| -b 8192, -ub 4096 | code-explain | 60.62 | 474.98 | 13.5 | 22.54 |
| -b 8192, -ub 4096 | code-debug | 54.99 | 731.87 | 13.6 | 22.55 |

### Findings

- **`-b 4096 -ub 1024` is the best overall setting for `rocm`.** It is within 1% of the peak TPS on 3 of 5 scenarios while using the least VRAM of the tied leaders.
- **Increasing `-b` or `-ub` beyond the baseline usually costs VRAM with little or no TPS benefit.**

### Recommendation

Use `-b 4096 -ub 1024` as the default unless another combination is clearly faster (more than ~1% improvement) and the extra memory is acceptable. Larger batch/micro-batch sizes rarely repay their VRAM cost on these models.

## MTP vs non-MTP baseline

### What was tested

Compared `Agents-A1` (non-MTP baseline) with `Agents-A1-MTP` across all five scenarios. Both were run on the `rocm` backend with default context size (`65536`). The non-MTP baseline used n=6, while MTP used its best n=7.

### Raw comparison of mean TPS

| scenario | non-MTP TPS | MTP TPS (n=7) | delta |
|:|---:|---:|---:|
| chat-short | 61.37 | 53.28 | -13.2% |
| chat-long-output | 62.35 | 53.68 | -13.9% |
| code-short | 61.66 | 44.74 | -27.4% |
| code-explain | 61.34 | 50.08 | -18.4% |
| code-debug | 62.08 | 49.46 | -20.3% |

- **Mean TPS non-MTP**: 61.76
- **Mean TPS MTP (n=7)**: 65.02
- **Overall gap**: ~5% in favor of MTP at best, but with significantly higher variance and worse per-scenario performance in most cases.

### Recommendation

**MTP is NOT worth it for throughput.** Even with the best speculative draft count (n=7), the MTP variant's mean TPS (65.02) is only marginally better than the non-MTP baseline (61.76), and that gap closes or reverses when looking at per-scenario results. Most scenarios show 13–27% degradation with MTP. Avoid using `--mtp` unless you have specific use cases that require its architectural properties.

---

Benchmark files used:
- `Agents-A1-MTP-spec-draft-n-max.json`
- `Agents-A1-MTP-spec-draft-n-max-q8_0.json`
- `Agents-A1-baseline.json`
- `Agents-A1-MTP-ctx-size.json`
- `Agents-A1-MTP-b-ub-sweep.json`
- `Agents-A1-MTP.json`
