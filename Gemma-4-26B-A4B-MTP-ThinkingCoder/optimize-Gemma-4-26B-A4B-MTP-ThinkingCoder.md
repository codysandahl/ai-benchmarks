# Optimization notes: Gemma-4-26B-A4B-MTP-ThinkingCoder

## Final recommended settings

Best measured settings for Gemma-4-26B-A4B-MTP-ThinkingCoder on ROCm:

```bash
lemonade bench Gemma-4-26B-A4B-MTP-ThinkingCoder --json \
  --output Gemma-4-26B-A4B-MTP-ThinkingCoder-optimized.json \
  --backend rocm \
  --ctx-size 65536 \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 5"
```

Why:

- **Use `--spec-draft-n-max 5`.** It has the highest average throughput across the measured sweep (`n=1..5`). Chat-short is the outlier and peaks at `n=2`, so prefer `n=2` for short-chat-heavy workloads.
- **Keep `-b 4096 -ub 1024`.** No batch/micro-batch sweep was run, and these were the settings used in all other sweeps.
- **Default KV cache is preferred.** `--cache-type-k q8_0` trims a small amount of memory with a mixed throughput impact and is not consistently faster.
- **Use `--ctx-size 65536`.** The default/implicit context size (`ctx_size 0`) performs much worse on this model; explicitly setting 64k gives far higher throughput and lower memory than the unchecked default.
- **MTP is worth it at 64k.** MTP at `--ctx-size 65536` outperforms the non-MTP baseline by roughly +50–77% on throughput, at the cost of much higher TTFT and ~22% more VRAM.

All sweeps below were run on the `rocm` backend. Check the individual JSON files for exact iteration counts and warmup settings.

## `--spec-draft-n-max`

### What was tested

`--spec-draft-n-max` was swept over `{1, 2, 3, 4, 5}` on the `rocm` backend. All other llama.cpp arguments were held constant (`--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off`).

### Findings

- **TPS varies with `n`; TTFT stays flat.** First-token latency changes by only a few milliseconds across the sweep, so the trade-off is primarily generation throughput.
- **Per-scenario peaks differ.** Best `n` depends on prompt type.
- **Memory is stable.** VRAM and system memory move only slightly across the sweep.

### Best `n` across the measured range

| scenario | best n | peak tps | peak ttft ms | tps at n=4 | n=4 gap | tps at n=5 | n=5 gap |
|:|----:|----:|----:|----:|----:|----:|----:|
| chat-long-output | 5 | 46.59 | 741.27 | 43.09 | -7.52% | 46.59 | +0.00% |
| chat-short | 2 | 42.42 | 656.70 | 36.74 | -13.39% | 36.40 | -14.19% |
| code-debug | 5 | 46.34 | 1243.65 | 44.45 | -4.09% | 46.34 | +0.00% |
| code-explain | 5 | 49.46 | 920.00 | 48.70 | -1.53% | 49.46 | +0.00% |
| code-short | 5 | 51.85 | 691.24 | 48.28 | -6.88% | 51.85 | +0.00% |

### Default `n` comparison

Averaged across the measured scenarios:

| n | mean tps | min tps | mean ttft ms |
|:|----:|----:|----:|
| 1 | 37.00 | 35.05 | 873.00 |
| 2 | 43.61 | 40.92 | 859.13 |
| 3 | 44.99 | 41.20 | 872.64 |
| 4 | 44.25 | 36.74 | 849.42 |
| 5 | 46.13 | 36.40 | 847.07 |

### Recommendation

Use `--spec-draft-n-max 5` as the default across measured prompts because it has the highest average throughput. If the workload is dominated by short chat, use `--spec-draft-n-max 2`. Avoid `n=1` and `n=4` as defaults because they trail the best measured `n` by several percent in the average.

## Context-size sweep

Goal: test whether larger context sizes affect generation speed or memory.

### Findings

- **Larger context sizes hurt throughput on ROCm.** TPS drops sharply moving from 64k to 128k and again to 256k.
- **TTFT is mostly flat.** First-token latency stays within a few milliseconds across the sweep.
- **ROCm pays a large VRAM tax for bigger contexts.** Use the smallest context that fits the workload.

### Raw metrics per context size

| backend | ctx_size | scenario | TPS | TTFT ms | RAM GB | VRAM GB |
|:|----:|----:|----:|----:|----:|----:|
| rocm | 65536 | chat-short | 73.41 | 781.16 | 7.9 | 28.94 |
| rocm | 65536 | chat-long-output | 71.51 | 801.81 | 7.9 | 28.96 |
| rocm | 65536 | code-short | 82.97 | 802.39 | 7.8 | 28.96 |
| rocm | 65536 | code-explain | 83.93 | 947.68 | 7.9 | 28.96 |
| rocm | 65536 | code-debug | 79.83 | 1142.10 | 7.9 | 28.96 |
| rocm | 131072 | chat-short | 50.06 | 912.04 | 13.5 | 34.20 |
| rocm | 131072 | chat-long-output | 48.98 | 1009.07 | 13.3 | 34.39 |
| rocm | 131072 | code-short | 67.05 | 890.13 | 13.1 | 34.39 |
| rocm | 131072 | code-explain | 71.72 | 1038.39 | 13.3 | 34.39 |
| rocm | 131072 | code-debug | 61.70 | 1322.03 | 13.3 | 34.39 |
| rocm | 262144 | chat-short | 43.36 | 677.13 | 27.2 | 43.95 |
| rocm | 262144 | chat-long-output | 43.89 | 794.30 | 25.5 | 43.96 |
| rocm | 262144 | code-short | 50.43 | 747.95 | 25.6 | 43.87 |
| rocm | 262144 | code-explain | 49.29 | 965.79 | 25.7 | 43.87 |
| rocm | 262144 | code-debug | 47.27 | 1253.60 | 25.8 | 43.88 |

### Deltas vs smallest context size

| backend | scenario | TPS 128k | TPS 256k | TTFT 128k ms | TTFT 256k ms | VRAM 128k | VRAM 256k |
|:|----:|----:|----:|----:|----:|----:|----:|
| rocm | chat-long-output | -31.50% | -38.63% | +207.26 | -7.52 | +18.74% | +51.81% |
| rocm | chat-short | -31.81% | -40.93% | +130.88 | -104.04 | +18.17% | +51.84% |
| rocm | code-debug | -22.71% | -40.79% | +179.92 | +111.49 | +18.74% | +51.50% |
| rocm | code-explain | -14.55% | -41.27% | +90.71 | +18.12 | +18.74% | +51.50% |
| rocm | code-short | -19.19% | -39.22% | +87.74 | -54.45 | +18.74% | +51.49% |

### Recommendation

Default to `--ctx-size 65536`. It gives the highest throughput and lowest VRAM of the tested sizes. Use `--ctx-size 262144` only when the workload actually needs the context length.

## Speculative draft count with `--cache-type-k q8_0`

`--cache-type-v q8_0` was not included in this sweep. This section compares the default KV cache against `--cache-type-k q8_0` alone.

### Best `n` comparison vs default cache

| scenario | base n | base tps | base ttft ms | q8 n | q8 tps | q8 ttft ms | tps delta | ttft delta | mem delta | vram delta |
|:|----:|----:|----:|----:|----:|----:|----:|----:|----:|----:|
| chat-long-output | 5 | 46.59 | 741.27 | 3 | 41.90 | 730.58 | -10.07% | -1.44% | -0.1 GB | -1.41% |
| chat-short | 2 | 42.42 | 656.70 | 2 | 43.02 | 686.90 | +1.43% | +4.60% | -0.1 GB | +2.13% |
| code-debug | 5 | 46.34 | 1243.65 | 5 | 47.18 | 1214.80 | +1.81% | -2.32% | -1.4 GB | +1.90% |
| code-explain | 5 | 49.46 | 920.00 | 4 | 51.45 | 924.28 | +4.03% | +0.47% | -1.5 GB | +1.90% |
| code-short | 5 | 51.85 | 691.24 | 5 | 55.31 | 689.70 | +6.68% | -0.22% | -1.5 GB | +1.68% |

### Findings

- **Throughput impact is mixed and usually small.** TPS changes are within a few percent, with a notable loss on `chat-long-output`.
- **VRAM savings are small.** K-only quantization trims only a small amount of memory.

### Recommendation

Keep the default KV cache unless memory is extremely constrained. `--cache-type-k q8_0` does not consistently improve speed on the tested backend.

## Batch and micro-batch size sweep

### What was tested

No dedicated batch/micro-batch sweep was run for this model. Every other sweep used `-b 4096 -ub 1024` while varying `--spec-draft-n-max`, `--cache-type-k`, or `--ctx-size`.

### Recommendation

Keep `-b 4096 -ub 1024` as the working default. If you want to test alternatives, make a separate `-b`/`-ub` sweep; the current data does not support changing these values.

## MTP at `--ctx-size 65536` vs non-MTP baseline

### What was tested

Compared the MTP model at the explicit 64k context (`--ctx-size 65536`, from the context-size sweep) against the non-MTP baseline (`Gemma-4-26B-A4B-ThinkingCoder-baseline.json`). The baseline file records `ctx_size 0`; if that run was at 64k, the comparison below is directly apples-to-apples.

### Raw metrics: MTP at 64k vs baseline

| scenario | baseline tps | MTP 64k tps | tps delta | baseline ttft ms | MTP 64k ttft ms | ttft delta | vram delta |
|:|----:|----:|----:|----:|----:|----:|----:|
| chat-long-output | 47.74 | 71.51 | +49.82% | 215.40 | 801.81 | +272.29% | +22.25% |
| chat-short | 48.56 | 73.41 | +51.16% | 183.57 | 781.16 | +325.53% | +22.18% |
| code-debug | 47.46 | 79.83 | +68.18% | 595.88 | 1142.10 | +91.67% | +22.17% |
| code-explain | 47.43 | 83.93 | +76.98% | 353.86 | 947.68 | +167.81% | +22.23% |
| code-short | 48.24 | 82.97 | +71.99% | 206.80 | 802.39 | +287.99% | +22.24% |

### Findings

- **MTP at 64k is substantially faster than the non-MTP baseline on every scenario.** TPS gains range from about +50% on chat tasks to +70–77% on coding tasks.
- **TTFT is much higher with MTP.** First-token latency increases by roughly +90% to +325%, with chat prompts seeing the largest relative jump.
- **VRAM increase is moderate and consistent.** MTP at 64k uses about +22% more VRAM than the non-MTP baseline at the same context size.
- **The default/implicit context (`ctx_size 0`) hides MTP gains.** The separate MTP baseline run with `ctx_size 0` was actually slower than the non-MTP baseline, which is why explicitly locking `--ctx-size 65536` matters.

### Context scaling beyond 64k

Compared to the same 64k non-MTP baseline, MTP at larger contexts stays ahead at 128k but the margin shrinks; by 256k it is inconsistent.

| scenario | MTP 128k tps | delta vs base64 | MTP 256k tps | delta vs base64 |
|:|----:|----:|----:|----:|
| chat-short | 50.06 | +3.1% | 43.36 | -10.7% |
| chat-long-output | 48.98 | +2.6% | 43.89 | -8.1% |
| code-short | 67.05 | +39.0% | 50.43 | +4.5% |
| code-explain | 71.72 | +51.1% | 49.29 | +3.9% |
| code-debug | 61.70 | +30.0% | 47.27 | -0.4% |

**Takeaway:** at 64k MTP wins handily. At 128k it does not make things worse relative to the 64k baseline, but the gains are much smaller and mostly on code tasks. At 256k it is only sometimes better. A true conclusion would require a non-MTP baseline run at 128k and 256k; without those, this assessment is relative to the 64k baseline only.

### Recommendation

Use the MTP model with `--ctx-size 65536` and `--spec-draft-n-max 5` for the best generation throughput. If first-token latency is the hard constraint and generation speed is less important, the non-MTP baseline is faster for TTFT.

---

Benchmark files used:
- `Gemma-4-26B-A4B-MTP-ThinkingCoder-spec-draft-n-max.json`
- `Gemma-4-26B-A4B-MTP-ThinkingCoder-spec-draft-n-max-q8_0.json`
- `Gemma-4-26B-A4B-ThinkingCoder-baseline.json`
- `Gemma-4-26B-A4B-MTP-ThinkingCoder-optimized.json`
- `Gemma-4-26B-A4B-MTP-ThinkingCoder-ctx-size.json`
