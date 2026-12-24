# Optimization notes: Qwen4-35B-A3B-MTP

## Final recommended settings

Best measured default for Qwen4-35B-A3B-MTP: MTP model on the `vulkan` backend with a 65536 context.

```bash
lemonade bench Qwen4-35B-A3B-MTP --json \
  --output Qwen4-35B-A3B-MTP-optimized.json \
  --backend vulkan \
  --ctx-size 65536
```

Why:

- **Use the MTP model.** It is about 1.4x faster than the non-MTP model on Vulkan and about 1.5x on ROCm, in the context-size sweeps.
- **Use `--ctx-size 65536`.** Context size barely changes throughput; 256k adds about 6 GB of VRAM over 64k.
- **Use `vulkan` over `rocm` for MTP.** It averaged about 8% higher tps in the context-size sweep.

Not tested: `--cache-type-k q8_0` and `-b`/`-ub` batch sizes. The `--spec-draft-n-max` sweep does not match the MTP context-size runs (about 41 vs 60 tps on ROCm), so do not rely on its numbers until that is resolved.

Check the individual JSON files for exact iteration counts and warmup settings.


## `--spec-draft-n-max`

### What was tested

`--spec-draft-n-max` was swept over {1, 2, 3, 4} on the `rocm` backend. All other llama.cpp arguments were held constant.

### Findings

- **TPS is nearly flat across `n`.** Differences between values are within a few percent, except one chat-short outlier.
- **TTFT is stable.** First-token latency changes by only a few milliseconds across the sweep.
- **Memory is stable.** VRAM and system memory move only slightly across the sweep.

### Best `n` across the measured range

| scenario | best n | peak tps | peak ttft ms | tps at n=4 | n=4 gap | tps at n=5 | n=5 gap | tps at n=6 | n=6 gap |
|:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| chat-long-output | 3 | 41.87 | 326.58 | 41.47 | -0.95% | — | — | — | — |
| chat-short | 3 | 41.65 | 276.19 | 37.11 | -10.91% | — | — | — | — |
| code-debug | 2 | 41.73 | 597.26 | 41.33 | -0.97% | — | — | — | — |
| code-explain | 3 | 41.38 | 421.40 | 41.24 | -0.34% | — | — | — | — |
| code-short | 4 | 41.38 | 324.78 | 41.38 | +0.00% | — | — | — | — |

### Default `n` comparison

Averaged across the measured scenarios:

| n | mean tps | min tps | mean ttft ms |
|:|---:|---:|---:|
| 1 | 41.27 | 40.45 | 382.53 |
| 2 | 41.18 | 40.30 | 385.17 |
| 3 | 41.47 | 41.09 | 383.69 |
| 4 | 40.51 | 37.11 | 394.97 |

### Recommendation

Only the values actually swept are compared. Differences between n values are small, so pick the best measured `n` for your backend and do not extrapolate beyond the sweep range.

## Context-size sweep

Goal: test whether larger context sizes affect generation speed or memory.

### Findings

- **Context size has little impact on throughput.** TPS deltas are usually within a few percent.
- **TTFT is effectively unchanged.** First-token latency stays within a few milliseconds.
- **VRAM grows with context size.** Use the smallest context that fits the workload.

### Raw metrics per context size

| backend | ctx_size | scenario | TPS | TTFT ms | RAM GB | VRAM GB |
|:|---:|---:|---:|---:|---:|---:|
| vulkan | 65536 | chat-short | 60.23 | 256.96 | 17.8 | 26.64 |
| vulkan | 65536 | chat-long-output | 65.40 | 277.09 | 17.8 | 26.64 |
| vulkan | 65536 | code-short | 61.52 | 266.50 | 17.8 | 26.64 |
| vulkan | 65536 | code-explain | 67.52 | 448.80 | 17.8 | 26.66 |
| vulkan | 65536 | code-debug | 71.55 | 730.38 | 17.9 | 26.66 |
| vulkan | 131072 | chat-short | 67.24 | 248.78 | 17.8 | 28.71 |
| vulkan | 131072 | chat-long-output | 65.93 | 280.42 | 17.9 | 28.71 |
| vulkan | 131072 | code-short | 61.87 | 265.74 | 17.9 | 28.70 |
| vulkan | 131072 | code-explain | 68.26 | 440.64 | 17.9 | 28.76 |
| vulkan | 131072 | code-debug | 71.25 | 728.59 | 17.9 | 28.76 |
| vulkan | 262144 | chat-short | 66.91 | 250.03 | 18.0 | 32.72 |
| vulkan | 262144 | chat-long-output | 65.31 | 280.61 | 18.0 | 32.73 |
| vulkan | 262144 | code-short | 61.93 | 267.77 | 18.0 | 32.70 |
| vulkan | 262144 | code-explain | 67.69 | 444.08 | 18.0 | 32.72 |
| vulkan | 262144 | code-debug | 71.75 | 729.94 | 18.1 | 32.72 |

### Deltas vs smallest context size

| backend | scenario | TPS 128k | TPS 256k | TTFT 128k ms | TTFT 256k ms | VRAM 128k | VRAM 256k |
|:|---:|---:|---:|---:|---:|---:|---:|
| vulkan | chat-long-output | +0.81% | -0.13% | 3.33 | 3.52 | +7.78% | +22.87% |
| vulkan | chat-short | +11.63% | +11.09% | -8.19 | -6.93 | +7.78% | +22.83% |
| vulkan | code-debug | -0.41% | +0.28% | -1.79 | -0.44 | +7.87% | +22.74% |
| vulkan | code-explain | +1.10% | +0.25% | -8.17 | -4.73 | +7.87% | +22.74% |
| vulkan | code-short | +0.57% | +0.66% | -0.76 | 1.27 | +7.73% | +22.76% |

### Recommendation

Default to `--ctx-size 65536` for typical workloads. It typically gives the same throughput as larger sizes with lower VRAM. Use `--ctx-size 262144` only when the workload actually needs the context length.

---

Benchmark files used:
- `Qwen4-35B-A3B-MTP-spec-draft-n-max-rocm.json`
- `Qwen4-35B-A3B-MTP-ctx-size-vulkan.json`
- `Qwen4-35B-A3B-MTP-ctx-size-rocm.json`
- `Qwen4-35B-A3B-MTP-spec-draft-n-max-vulkan.json`
- `Qwen4-35B-A3B-ctx-size-rocm.json`
- `Qwen4-35B-A3B-ctx-size-vulkan.json`
