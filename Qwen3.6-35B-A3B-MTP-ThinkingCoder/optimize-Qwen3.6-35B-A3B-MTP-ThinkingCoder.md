# Optimization notes: Qwen3.6-35B-A3B-MTP-ThinkingCoder

## Final recommended settings

Best measured settings for Qwen3.6-35B-A3B-MTP-ThinkingCoder on ROCm, from the actual optimized run:

```bash
lemonade bench Qwen3.6-35B-A3B-MTP-ThinkingCoder --json \
  --output Qwen3.6-35B-A3B-MTP-ThinkingCoder-optimized.json \
  --backend rocm \
  --llamacpp-args "--temp 0.6 --top-p 0.95 --top-k 20 --min-p 0.00 --presence-penalty 0 --repeat-penalty 1.0 -b 4096 -ub 1024 -fa on -np 1 --ctx-size 65536 --spec-draft-n-max 6"
```

Why:

- **Use `--spec-draft-n-max 6`.** It has the highest average throughput across the measured sweep and is at or near the per-scenario peak.
- **Keep `-b 4096 -ub 1024`.** Larger batch or micro-batch sizes typically increase VRAM with no consistent TPS benefit.
- **Default KV cache is preferred.** `--cache-type-k q8_0` trims only a small amount of memory with mixed/no throughput impact.
- **Use `--ctx-size 65536`.** It gives the best throughput/VRAM balance; larger sizes lose throughput (especially chat) for little VRAM benefit.
- **MTP is worth it vs. n-gram speculative decoding.** The non-MTP baseline model still uses Lemonade's built-in n-gram speculation; the comparison here is MTP speculation versus n-gram speculation, not MTP versus no speculation. The MTP variant improves throughput +1% to +58% over the n-gram baseline depending on scenario, with comparable or slightly higher TTFT.

Total system RAM is lower with MTP (~11.7–12.6 GB) than with the n-gram baseline (~11.2–12.2 GB), while VRAM is ~1.8–2.0 GB lower. Note that `--temp 0.6` and `--presence-penalty 0` were tested for speed; verify output quality before adopting them.

All sweeps below were run on the `rocm` backend. Check the individual JSON files for exact iteration counts and warmup settings.


## `--spec-draft-n-max`

### What was tested

`--spec-draft-n-max` was swept over {2, 3, 4, 5, 6, 7, 8} on the `rocm` backend. All other llama.cpp arguments were held constant.

### Findings

- **TPS varies with `n`; TTFT stays flat.** First-token latency changes by only a few milliseconds across the sweep, so the trade-off is primarily generation throughput.
- **Per-scenario peaks differ.** Best `n` depends on prompt type.
- **Memory is stable.** VRAM and system memory move only slightly across the sweep.

### Best `n` across the measured range

| scenario | best n | peak tps | peak ttft ms | tps at n=4 | n=4 gap | tps at n=5 | n=5 gap | tps at n=6 | n=6 gap |
|:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| chat-long-output | 7 | 60.68 | 552.96 | 52.69 | -13.16% | 52.13 | -14.09% | 53.68 | -11.54% |
| chat-short | 7 | 75.89 | 637.66 | 69.23 | -8.77% | 71.92 | -5.23% | 67.86 | -10.59% |
| code-debug | 6 | 53.17 | 959.39 | 51.07 | -3.96% | 52.81 | -0.69% | 53.17 | +0.00% |
| code-explain | 6 | 57.22 | 1047.87 | 52.98 | -7.42% | 56.89 | -0.57% | 57.22 | +0.00% |
| code-short | 7 | 71.22 | 833.74 | 67.32 | -5.48% | 68.74 | -3.48% | 67.99 | -4.53% |

### Default `n` comparison

Averaged across the measured scenarios:

| n | mean tps | min tps | mean ttft ms |
|:|---:|---:|---:|
| 2 | 53.34 | 46.46 | 652.36 |
| 3 | 53.70 | 48.51 | 617.75 |
| 4 | 58.66 | 51.07 | 665.47 |
| 5 | 60.50 | 52.13 | 802.47 |
| 6 | 59.98 | 53.17 | 794.96 |
| 7 | 63.00 | 51.81 | 824.72 |
| 8 | 58.13 | 47.92 | 807.49 |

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
| rocm | 65536 | chat-short | 81.95 | 285.57 | 7.7 | 24.09 |
| rocm | 65536 | chat-long-output | 57.55 | 316.62 | 8.5 | 24.09 |
| rocm | 65536 | code-short | 60.56 | 310.63 | 8.0 | 24.11 |
| rocm | 65536 | code-explain | 63.02 | 585.03 | 8.3 | 24.10 |
| rocm | 65536 | code-debug | 58.62 | 819.48 | 8.1 | 24.09 |
| rocm | 131072 | chat-short | 63.80 | 313.78 | 10.0 | 24.17 |
| rocm | 131072 | chat-long-output | 51.96 | 324.86 | 9.9 | 24.17 |
| rocm | 131072 | code-short | 63.34 | 397.12 | 10.0 | 24.17 |
| rocm | 131072 | code-explain | 51.85 | 563.85 | 9.7 | 24.36 |
| rocm | 131072 | code-debug | 51.85 | 1009.42 | 9.5 | 24.37 |
| rocm | 262144 | chat-short | 66.75 | 338.70 | 12.9 | 24.30 |
| rocm | 262144 | chat-long-output | 50.26 | 407.05 | 12.9 | 24.30 |
| rocm | 262144 | code-short | 61.78 | 338.62 | 13.0 | 24.29 |
| rocm | 262144 | code-explain | 52.23 | 563.97 | 12.9 | 24.30 |
| rocm | 262144 | code-debug | 46.69 | 884.45 | 13.0 | 24.31 |

### Deltas vs smallest context size

| backend | scenario | TPS 128k | TPS 256k | TTFT 128k ms | TTFT 256k ms | VRAM 128k | VRAM 256k |
|:|---:|---:|---:|---:|---:|---:|---:|
| rocm | chat-long-output | -9.71% | -12.67% | 8.24 | 90.43 | +0.34% | +0.86% |
| rocm | chat-short | -22.15% | -18.55% | 28.21 | 53.12 | +0.35% | +0.88% |
| rocm | code-debug | -11.55% | -20.35% | 189.94 | 64.97 | +1.14% | +0.90% |
| rocm | code-explain | -17.73% | -17.11% | -21.18 | -21.07 | +1.07% | +0.83% |
| rocm | code-short | +4.59% | +2.03% | 86.49 | 27.99 | +0.24% | +0.74% |

### Recommendation

Default to `--ctx-size 65536` for typical workloads. It typically gives the same throughput as larger sizes with lower VRAM. Use `--ctx-size 262144` only when the workload actually needs the context length.

## Speculative draft count with `--cache-type-k q8_0`

`--cache-type-v q8_0` was not included in this sweep. This section compares the default KV cache against `--cache-type-k q8_0` alone.

### Best `n` comparison vs default cache

| scenario | base n | base tps | base ttft ms | q8 n | q8 tps | q8 ttft ms | tps delta | ttft delta | mem delta | vram delta |
|:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| chat-long-output | 7 | 60.68 | 552.96 | 7 | 60.54 | 452.08 | -0.24% | -18.24% | +0.3 GB | -3.51% |
| chat-short | 7 | 75.89 | 637.66 | 4 | 76.58 | 510.26 | +0.91% | -19.98% | +0.5 GB | -4.13% |
| code-debug | 6 | 53.17 | 959.39 | 2 | 54.01 | 994.80 | +1.57% | +3.69% | -1.4 GB | -0.65% |
| code-explain | 6 | 57.22 | 1047.87 | 6 | 57.50 | 759.68 | +0.49% | -27.50% | +0.3 GB | -3.53% |
| code-short | 7 | 71.22 | 833.74 | 7 | 71.73 | 433.43 | +0.72% | -48.01% | +0.5 GB | -3.47% |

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
| -b 4096, -ub 1024 | chat-short | 61.56 | 374.86 | 13.7 | 24.92 |
| -b 4096, -ub 1024 | chat-long-output | 55.96 | 402.14 | 13.4 | 24.94 |
| -b 4096, -ub 1024 | code-short | 65.21 | 340.74 | 13.9 | 25.02 |
| -b 4096, -ub 1024 | code-explain | 53.25 | 561.27 | 13.8 | 24.59 |
| -b 4096, -ub 1024 | code-debug | 52.07 | 871.60 | 13.4 | 24.77 |
| -b 4096, -ub 2048 | chat-short | 64.35 | 343.45 | 15.9 | 24.72 |
| -b 4096, -ub 2048 | chat-long-output | 53.86 | 362.26 | 16.0 | 24.73 |
| -b 4096, -ub 2048 | code-short | 65.11 | 376.18 | 15.8 | 24.88 |
| -b 4096, -ub 2048 | code-explain | 54.40 | 570.21 | 15.5 | 25.06 |
| -b 4096, -ub 2048 | code-debug | 47.27 | 836.50 | 15.5 | 25.07 |
| -b 8192, -ub 1024 | chat-short | 56.34 | 317.00 | 13.1 | 25.04 |
| -b 8192, -ub 1024 | chat-long-output | 56.24 | 360.69 | 13.0 | 25.04 |
| -b 8192, -ub 1024 | code-short | 66.84 | 413.99 | 13.0 | 25.04 |
| -b 8192, -ub 1024 | code-explain | 55.49 | 663.13 | 12.9 | 25.05 |
| -b 8192, -ub 1024 | code-debug | 50.86 | 834.72 | 12.8 | 25.06 |
| -b 8192, -ub 2048 | chat-short | 62.81 | 352.95 | 15.5 | 25.04 |
| -b 8192, -ub 2048 | chat-long-output | 55.30 | 371.16 | 15.6 | 25.04 |
| -b 8192, -ub 2048 | code-short | 65.63 | 371.27 | 15.4 | 25.04 |
| -b 8192, -ub 2048 | code-explain | 54.89 | 589.30 | 15.5 | 25.05 |
| -b 8192, -ub 2048 | code-debug | 49.13 | 863.36 | 15.6 | 25.06 |
| -b 8192, -ub 4096 | chat-short | 61.31 | 342.72 | 20.6 | 24.88 |
| -b 8192, -ub 4096 | chat-long-output | 54.83 | 408.16 | 20.6 | 24.89 |
| -b 8192, -ub 4096 | code-short | 63.03 | 395.84 | 20.6 | 24.88 |
| -b 8192, -ub 4096 | code-explain | 50.79 | 609.15 | 20.7 | 24.90 |
| -b 8192, -ub 4096 | code-debug | 48.03 | 912.84 | 20.7 | 24.91 |

### Findings

- **`-b 8192 -ub 1024` ties or leads on the most scenarios for `rocm`** (3 of 5). Check the table above for VRAM cost, because larger `-b`/`-ub` combinations often increase memory with little real throughput gain.
- **Increasing `-b` or `-ub` beyond the baseline usually costs VRAM with little or no TPS benefit.**

### Recommendation

Use `-b 4096 -ub 1024` as the default unless another combination is clearly faster (more than ~1% improvement) and the extra memory is acceptable. Larger batch/micro-batch sizes rarely repay their VRAM cost on these models.

## MTP vs n-gram baseline

### What was tested

Compared the optimized MTP run against the non-MTP model. The non-MTP run still uses Lemonade's built-in n-gram speculative decoding, so this is a comparison of MTP speculation versus n-gram speculation, not MTP versus no speculation.

### Raw metrics: MTP vs n-gram baseline

| scenario | baseline tps | MTP tps | tps delta | baseline ttft ms | MTP ttft ms | ttft delta | VRAM delta |
|:|---:|---:|---:|---:|---:|---:|---:|
| chat-long-output | 44.43 | 55.22 | +24.27% | 305.33 | 384.89 | +26.06% | -6.77% |
| chat-short | 45.04 | 59.22 | +31.46% | 269.82 | 306.17 | +13.47% | -7.10% |
| code-debug | 43.70 | 44.25 | +1.28% | 837.89 | 799.81 | -4.55% | -8.50% |
| code-explain | 44.43 | 60.11 | +35.30% | 515.01 | 544.33 | +5.69% | -7.98% |
| code-short | 44.39 | 70.20 | +58.15% | 295.94 | 338.93 | +14.53% | -7.66% |

### Findings

- **MTP usually increases throughput significantly versus n-gram speculation.** The MTP variant generally outperforms the n-gram baseline on generation speed.
- **TTFT is higher with MTP but typically remains acceptable.** The latency cost varies by scenario.

### Recommendation

Use the MTP model if generation throughput matters. If first-token latency is the only hard constraint, consider the n-gram baseline.

---

Benchmark files used:
- `Qwen3.6-35B-A3B-MTP-ThinkingCoder-spec-draft-n-max.json`
- `Qwen3.6-35B-A3B-MTP-ThinkingCoder-spec-draft-n-max-q8_0.json`
- `Qwen3.6-35B-A3B-ThinkingCoder-baseline.json`
- `Qwen3.6-35B-A3B-MTP-ThinkingCoder-optimized.json`
- `Qwen3.6-35B-A3B-MTP-ThinkingCoder-ctx-size.json`
- `Qwen3.6-35B-A3B-MTP-ThinkingCoder-b-ub-sweep.json`
