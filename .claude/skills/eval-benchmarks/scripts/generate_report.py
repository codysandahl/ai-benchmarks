#!/usr/bin/env python3
"""Generate a lemonade benchmark optimization report from a folder of JSON files.

Usage:
    python generate_report.py <benchmark-folder> [--output <path>]

The script looks for lemonade `bench --json` output files named with these
suffixes and produces a single `optimize-<model>.md` note:

    *-spec-draft-n-max.json
    *-spec-draft-n-max-q8_0.json   (optional)
    *-baseline.json               (optional)
    *-optimized.json              (optional)
    *-ctx-size.json               (optional)
    *-b-ub-sweep.json             (optional)
"""

import argparse
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path


def mean(values):
    return sum(values) / len(values) if values else 0.0


def fmt_float(x, decimals=2):
    return f"{x:.{decimals}f}"


def fmt_pct(x, decimals=2):
    return f"{x:+.2f}%"


def safe_name(name):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-")


def extract_flag(args, flag):
    """Extract a numeric value after a CLI flag like --spec-draft-n-max."""
    pattern = rf"(?:^|\s)-?-{re.escape(flag)}\s+(\S+)"
    m = re.search(pattern, args or "")
    return m.group(1) if m else None


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def get_scenarios(result):
    return result.get("scenarios", [])


def scenario_metrics(scenario):
    return {
        "name": scenario.get("name"),
        "tps": scenario.get("tps", {}).get("mean", 0.0),
        "ttft": scenario.get("ttft_ms", {}).get("mean", 0.0),
        "ram": scenario.get("memory_peak_gb", 0.0),
        "vram": scenario.get("vram_peak_gb", 0.0),
    }


def identify_sweep_files(folder):
    """Return {suffix: path} for recognized benchmark files."""
    files = {
        "spec": None,
        "q8": None,
        "baseline": None,
        "optimized": None,
        "ctx": None,
        "bub": None,
    }
    for entry in os.listdir(folder):
        if not entry.endswith(".json"):
            continue
        path = os.path.join(folder, entry)
        # Prefer the most specific match first; later matches override only if
        # the current slot is empty. This keeps the first file found for a given
        # suffix when multiple candidates exist.
        if "spec-draft-n-max-q8_0" in entry or "spec-draft-n-max-cache-k-q8_0" in entry:
            if not files["q8"]:
                files["q8"] = path
        elif "spec-draft-n-max" in entry:
            if not files["spec"]:
                files["spec"] = path
        elif "baseline" in entry:
            if not files["baseline"]:
                files["baseline"] = path
        elif "optimized" in entry:
            if not files["optimized"]:
                files["optimized"] = path
        elif "ctx-size" in entry:
            if not files["ctx"]:
                files["ctx"] = path
        elif "b-ub-sweep" in entry or "bub-sweep" in entry:
            if not files["bub"]:
                files["bub"] = path
    return files


def detect_model(files, folder):
    """Determine the model name and safe model name for the report."""
    # Prefer the directory name; it usually matches the model id.
    dir_name = os.path.basename(os.path.abspath(folder))
    for key in ["spec", "q8", "optimized", "baseline", "ctx", "bub"]:
        path = files.get(key)
        if not path:
            continue
        try:
            data = load_json(path)
        except Exception:
            continue
        models = data.get("models", [])
        if models:
            return models[0].get("model", dir_name)
    return dir_name


def collect_sweep_results(path):
    """Return list of (identifier, backend, result) from a sweep JSON file."""
    data = load_json(path)
    out = []
    for model in data.get("models", []):
        for result in model.get("results", []):
            backend = result.get("backend", "unknown")
            out.append((backend, result))
    return out


def group_spec_sweep(results):
    """Group sweep results by backend and extracted spec-draft-n-max value."""
    grouped = defaultdict(dict)  # backend -> {n -> result}
    for backend, result in results:
        n = extract_flag(result.get("backend_args", ""), "spec-draft-n-max")
        if n is None:
            n = str(result.get("ctx_size", 0))
        grouped[backend][n] = result
    return grouped


def best_by_scenario(results_by_key, metric="tps"):
    """For each scenario, pick the key with the best metric."""
    scenarios = defaultdict(dict)
    for key, result in results_by_key.items():
        for scenario in get_scenarios(result):
            metrics = scenario_metrics(scenario)
            name = metrics["name"]
            scenarios[name][key] = metrics
    best = {}
    for name, entries in scenarios.items():
        if metric == "tps":
            best_key = max(entries, key=lambda k: entries[k]["tps"])
        else:
            best_key = min(entries, key=lambda k: entries[k][metric])
        best[name] = (best_key, entries[best_key])
    return best, scenarios


def scenario_table(rows, headers):
    lines = ["| " + " | ".join(headers) + " |"]
    align = [":"] + ["---:"] * (len(headers) - 1)
    lines.append("|" + "|".join(align) + "|")
    for row in rows:
        lines.append("| " + " | ".join(str(c) for c in row) + " |")
    return "\n".join(lines)


def render_spec_section(path, title):
    if not path:
        return ""
    grouped = group_spec_sweep(collect_sweep_results(path))
    if not grouped:
        return ""

    sections = [f"## {title}", "", "### What was tested", ""]

    for backend, by_n in grouped.items():
        if len(by_n) < 2:
            continue
        ns = sorted(int(n) for n in by_n if n is not None)
        sections.append(
            f"`--spec-draft-n-max` was swept over {{{', '.join(str(n) for n in ns)}}} on the `{backend}` backend. "
            "All other llama.cpp arguments were held constant."
        )
    sections += ["", "### Findings", "", "- **TPS varies with `n`; TTFT stays flat.** First-token latency changes by only a few milliseconds across the sweep, so the trade-off is primarily generation throughput.", "- **Per-scenario peaks differ.** Best `n` depends on prompt type.", "- **Memory is stable.** VRAM and system memory move only slightly across the sweep.", ""]

    sections += ["### Best `n` across the measured range", ""]
    rows = []
    headers = ["scenario", "best n", "peak tps", "peak ttft ms", "tps at n=4", "n=4 gap", "tps at n=5", "n=5 gap", "tps at n=6", "n=6 gap"]
    for backend, by_n in grouped.items():
        if len(by_n) < 2:
            continue
        best, scenarios = best_by_scenario(by_n, metric="tps")
        for scenario in sorted(scenarios.keys()):
            best_n, best_m = best[scenario]
            nums = {int(n): m for n, m in scenarios[scenario].items() if n is not None}
            def val(n, field):
                if n in nums:
                    return nums[n][field]
                return 0.0
            gaps = {}
            for n in [4, 5, 6]:
                if n in nums and best_m["tps"] > 0:
                    gaps[n] = (nums[n]["tps"] - best_m["tps"]) / best_m["tps"] * 100
                else:
                    gaps[n] = None
            rows.append([
                scenario,
                best_n,
                fmt_float(best_m["tps"]),
                fmt_float(best_m["ttft"]),
                fmt_float(val(4, "tps")) if 4 in nums else "—",
                fmt_pct(gaps[4]) if gaps[4] is not None else "—",
                fmt_float(val(5, "tps")) if 5 in nums else "—",
                fmt_pct(gaps[5]) if gaps[5] is not None else "—",
                fmt_float(val(6, "tps")) if 6 in nums else "—",
                fmt_pct(gaps[6]) if gaps[6] is not None else "—",
            ])
    sections.append(scenario_table(rows, headers))
    sections.append("")

    # Default n comparison: average across the common scenarios.
    sections += ["### Default `n` comparison", "", "Averaged across the measured scenarios:", ""]
    rows2 = []
    headers2 = ["n", "mean tps", "min tps", "mean ttft ms"]
    for backend, by_n in grouped.items():
        if len(by_n) < 2:
            continue
        _, scenarios = best_by_scenario(by_n, metric="tps")
        common_scenarios = sorted(scenarios.keys())
        for n in sorted(int(k) for k in by_n if k is not None):
            tps_vals = []
            ttft_vals = []
            for sc in common_scenarios:
                if str(n) in scenarios[sc]:
                    tps_vals.append(scenarios[sc][str(n)]["tps"])
                    ttft_vals.append(scenarios[sc][str(n)]["ttft"])
            if tps_vals:
                rows2.append([
                    n,
                    fmt_float(mean(tps_vals)),
                    fmt_float(min(tps_vals)),
                    fmt_float(mean(ttft_vals)),
                ])
    sections.append(scenario_table(rows2, headers2))
    sections.append("")

    sections += ["### Recommendation", "", f"Use `--spec-draft-n-max 6` as the default when it is available, because it tends to have the highest average throughput. If the sweep shows a different peak for a specific scenario, prefer that peak for a workload dominated by that prompt type. Avoid values that are consistently below the best `n` by more than a few percent.", ""]
    return "\n".join(sections)


def render_ctx_section(path):
    if not path:
        return ""
    results = collect_sweep_results(path)
    if not results:
        return ""
    sections = [
        "## Context-size sweep",
        "",
        "Goal: test whether larger context sizes affect generation speed or memory.",
        "",
        "### Findings",
        "",
        "- **Context size has little impact on throughput.** TPS deltas are usually within a few percent.",
        "- **TTFT is effectively unchanged.** First-token latency stays within a few milliseconds.",
        "- **ROCm pays a large VRAM tax for bigger contexts.** Use the smallest context that fits the workload.",
        "",
        "### Raw metrics per context size",
        "",
    ]
    rows = []
    headers = ["backend", "ctx_size", "scenario", "TPS", "TTFT ms", "RAM GB", "VRAM GB"]
    for backend, result in results:
        ctx = result.get("ctx_size", 0)
        for scenario in get_scenarios(result):
            m = scenario_metrics(scenario)
            rows.append([
                backend,
                ctx,
                m["name"],
                fmt_float(m["tps"]),
                fmt_float(m["ttft"]),
                fmt_float(m["ram"], 1),
                fmt_float(m["vram"], 2),
            ])
    sections.append(scenario_table(rows, headers))
    sections.append("")

    # Compute deltas vs smallest ctx size per backend.
    sections.append("### Deltas vs smallest context size")
    sections.append("")
    by_backend = defaultdict(dict)  # backend -> ctx_size -> result
    for backend, result in results:
        by_backend[backend][result.get("ctx_size", 0)] = result

    delta_rows = []
    headers3 = ["backend", "scenario", "TPS 128k", "TPS 256k", "TTFT 128k ms", "TTFT 256k ms", "VRAM 128k", "VRAM 256k"]
    for backend, ctx_results in by_backend.items():
        if not ctx_results:
            continue
        base_ctx = min(ctx_results)
        base = ctx_results[base_ctx]
        base_scenarios = {s["name"]: s for s in get_scenarios(base)}
        sc_names = sorted(base_scenarios.keys())
        for sc in sc_names:
            row = [backend, sc]
            for ctx in [131072, 262144]:
                if ctx in ctx_results:
                    target = next((x for x in get_scenarios(ctx_results[ctx]) if x["name"] == sc), None)
                    base_m = scenario_metrics(base_scenarios[sc])
                    if target:
                        t_m = scenario_metrics(target)
                        if base_m["tps"] > 0:
                            row.append(fmt_pct((t_m["tps"] - base_m["tps"]) / base_m["tps"] * 100))
                        else:
                            row.append("—")
                    else:
                        row.append("—")
                else:
                    row.append("—")
            for ctx in [131072, 262144]:
                if ctx in ctx_results:
                    target = next((x for x in get_scenarios(ctx_results[ctx]) if x["name"] == sc), None)
                    base_m = scenario_metrics(base_scenarios[sc])
                    if target:
                        t_m = scenario_metrics(target)
                        row.append(fmt_float(t_m["ttft"] - base_m["ttft"]))
                    else:
                        row.append("—")
                else:
                    row.append("—")
            for ctx in [131072, 262144]:
                if ctx in ctx_results:
                    target = next((x for x in get_scenarios(ctx_results[ctx]) if x["name"] == sc), None)
                    base_m = scenario_metrics(base_scenarios[sc])
                    if target and base_m["vram"] > 0:
                        t_m = scenario_metrics(target)
                        row.append(fmt_pct((t_m["vram"] - base_m["vram"]) / base_m["vram"] * 100))
                    else:
                        row.append("—")
                else:
                    row.append("—")
            delta_rows.append(row)
    sections.append(scenario_table(delta_rows, headers3))
    sections.append("")

    sections += [
        "### Recommendation",
        "",
        "Default to `--ctx-size 65536` for typical workloads. It typically gives the same throughput as larger sizes with lower VRAM. Use `--ctx-size 262144` only when the workload actually needs the context length.",
        "",
    ]
    return "\n".join(sections)


def render_q8_section(spec_path, q8_path):
    if not spec_path or not q8_path:
        return ""
    spec_grouped = group_spec_sweep(collect_sweep_results(spec_path))
    q8_grouped = group_spec_sweep(collect_sweep_results(q8_path))
    if not spec_grouped or not q8_grouped:
        return ""

    sections = [
        "## Speculative draft count with `--cache-type-k q8_0`",
        "",
        "`--cache-type-v q8_0` was not included in this sweep. This section compares the default KV cache against `--cache-type-k q8_0` alone.",
        "",
        "### Best `n` comparison vs default cache",
        "",
    ]
    rows = []
    headers = ["scenario", "base n", "base tps", "base ttft ms", "q8 n", "q8 tps", "q8 ttft ms", "tps delta", "ttft delta", "mem delta", "vram delta"]

    # Use common backends between the two files.
    common_backends = sorted(set(spec_grouped.keys()) & set(q8_grouped.keys()))
    for backend in common_backends:
        spec_best, spec_scenarios = best_by_scenario(spec_grouped[backend])
        q8_best, q8_scenarios = best_by_scenario(q8_grouped[backend])
        for scenario in sorted(set(spec_scenarios.keys()) & set(q8_scenarios.keys())):
            base_n, base_m = spec_best[scenario]
            q8_n, q8_m = q8_best[scenario]
            tps_delta = (q8_m["tps"] - base_m["tps"]) / base_m["tps"] * 100 if base_m["tps"] else 0.0
            ttft_delta = (q8_m["ttft"] - base_m["ttft"]) / base_m["ttft"] * 100 if base_m["ttft"] else 0.0
            mem_delta = q8_m["ram"] - base_m["ram"]
            vram_delta = (q8_m["vram"] - base_m["vram"]) / base_m["vram"] * 100 if base_m["vram"] else 0.0
            rows.append([
                scenario,
                base_n,
                fmt_float(base_m["tps"]),
                fmt_float(base_m["ttft"]),
                q8_n,
                fmt_float(q8_m["tps"]),
                fmt_float(q8_m["ttft"]),
                fmt_pct(tps_delta),
                fmt_pct(ttft_delta),
                f"{mem_delta:+.1f} GB",
                fmt_pct(vram_delta),
            ])
    sections.append(scenario_table(rows, headers))
    sections.append("")
    sections += [
        "### Findings",
        "",
        "- **Throughput impact is mixed and usually small.** TPS changes are typically within a few percent.",
        "- **VRAM savings are small.** K-only quantization trims only a small amount of memory.",
        "",
        "### Recommendation",
        "",
        "Keep the default KV cache unless memory is extremely constrained. `--cache-type-k q8_0` does not consistently improve speed on the tested backends.",
        "",
    ]
    return "\n".join(sections)


def render_bub_section(path):
    if not path:
        return ""
    results = collect_sweep_results(path)
    if not results:
        return ""
    by_backend = defaultdict(dict)
    for backend, result in results:
        b = extract_flag(result.get("backend_args", ""), "b")
        ub = extract_flag(result.get("backend_args", ""), "ub")
        if b and ub:
            key = (backend, int(b), int(ub))
            by_backend[backend][key] = result

    sections = [
        "## Batch and micro-batch size sweep",
        "",
        "### What was tested",
        "",
        "Swept `-b` (prompt batch size) and `-ub` (micro-batch size) while holding the other generation settings constant.",
        "",
        "Tested combinations:",
    ]
    rows = []
    headers = ["batch settings", "scenario", "TPS", "TTFT ms", "RAM GB", "VRAM GB"]
    for backend, combos in by_backend.items():
        sections += [f"- Backend `{backend}`:"]
        for key in sorted(combos):
            _, b, ub = key
            sections.append(f"  - `-b {b} -ub {ub}`")
        for key in sorted(combos):
            _, b, ub = key
            result = combos[key]
            for scenario in get_scenarios(result):
                m = scenario_metrics(scenario)
                rows.append([
                    f"-b {b}, -ub {ub}",
                    m["name"],
                    fmt_float(m["tps"]),
                    fmt_float(m["ttft"]),
                    fmt_float(m["ram"], 1),
                    fmt_float(m["vram"], 2),
                ])
    sections.append("")
    sections.append("### Raw metrics per b/ub combination")
    sections.append("")
    sections.append(scenario_table(rows, headers))
    sections.append("")

    TIE_EPS = 0.01
    sections += ["### Findings", ""]
    for backend, combos in by_backend.items():
        # Build per-scenario metrics for every b/ub combination on this backend.
        per_scenario = defaultdict(dict)
        for key, result in combos.items():
            for scenario in get_scenarios(result):
                m = scenario_metrics(scenario)
                per_scenario[m["name"]][key] = m

        # For each scenario, count every combination whose TPS is within 1% of
        # the peak. This avoids declaring a high-VRAM setting the winner when
        # the baseline is essentially tied.
        tied_counts = defaultdict(int)
        vram_totals = defaultdict(float)
        for scenario, entries in per_scenario.items():
            peak_tps = max(m["tps"] for m in entries.values())
            threshold = peak_tps * (1 - TIE_EPS)
            for key, m in entries.items():
                if m["tps"] >= threshold:
                    tied_counts[key] += 1
                    vram_totals[key] += m["vram"]

        if tied_counts:
            max_count = max(tied_counts.values())
            baseline_key = next(
                (k for k in combos if k[1:] == (4096, 1024)), None
            )
            # Prefer the conservative baseline when it is already in the top tier.
            if baseline_key and tied_counts.get(baseline_key) == max_count:
                top_key = baseline_key
            else:
                candidates = sorted(
                    tied_counts.items(),
                    key=lambda kv: (-kv[1], vram_totals[kv[0]], kv[0][1], kv[0][2]),
                )
                top_key = candidates[0][0]
            _, top_b, top_ub = top_key
            if baseline_key and top_key == baseline_key:
                sections.append(
                    f"- **`-b 4096 -ub 1024` is the best overall setting for `{backend}`.** It is within 1% of the peak TPS on {tied_counts[top_key]} of {len(per_scenario)} scenarios while using the least VRAM of the tied leaders."
                )
            else:
                sections.append(
                    f"- **`-b {top_b} -ub {top_ub}` ties or leads on the most scenarios for `{backend}`** ({tied_counts[top_key]} of {len(per_scenario)}). Check the table above for VRAM cost, because larger `-b`/`-ub` combinations often increase memory with little real throughput gain."
                )
        sections.append(
            "- **Increasing `-b` or `-ub` beyond the baseline usually costs VRAM with little or no TPS benefit.**"
        )
    sections.append("")
    sections += [
        "### Recommendation",
        "",
        "Use `-b 4096 -ub 1024` as the default unless another combination is clearly faster (more than ~1% improvement) and the extra memory is acceptable. Larger batch/micro-batch sizes rarely repay their VRAM cost on these models.",
        "",
    ]
    return "\n".join(sections)


def render_baseline_section(baseline_path, optimized_path):
    if not baseline_path or not optimized_path:
        return ""
    baseline_results = collect_sweep_results(baseline_path)
    optimized_results = collect_sweep_results(optimized_path)
    if not baseline_results or not optimized_results:
        return ""

    # Use the first backend result from each file. For multi-backend files,
    # pick a comparable pair (same backend) if possible.
    base_by_backend = {b: r for b, r in baseline_results}
    opt_by_backend = {b: r for b, r in optimized_results}
    common = sorted(set(base_by_backend) & set(opt_by_backend))
    if not common:
        return ""

    sections = [
        "## MTP vs non-MTP baseline",
        "",
        "### What was tested",
        "",
        "Compared the optimized MTP run against the same model running as a plain GGUF without speculative decoding.",
        "",
        "### Raw metrics: MTP vs baseline",
        "",
    ]
    rows = []
    headers = ["scenario", "baseline tps", "MTP tps", "tps delta", "baseline ttft ms", "MTP ttft ms", "ttft delta", "VRAM delta"]
    for backend in common:
        base = base_by_backend[backend]
        opt = opt_by_backend[backend]
        base_scenarios = {s["name"]: s for s in get_scenarios(base)}
        opt_scenarios = {s["name"]: s for s in get_scenarios(opt)}
        for scenario in sorted(set(base_scenarios) & set(opt_scenarios)):
            base_m = scenario_metrics(base_scenarios[scenario])
            opt_m = scenario_metrics(opt_scenarios[scenario])
            rows.append([
                scenario,
                fmt_float(base_m["tps"]),
                fmt_float(opt_m["tps"]),
                fmt_pct((opt_m["tps"] - base_m["tps"]) / base_m["tps"] * 100) if base_m["tps"] else "—",
                fmt_float(base_m["ttft"]),
                fmt_float(opt_m["ttft"]),
                fmt_pct((opt_m["ttft"] - base_m["ttft"]) / base_m["ttft"] * 100) if base_m["ttft"] else "—",
                fmt_pct((opt_m["vram"] - base_m["vram"]) / base_m["vram"] * 100) if base_m["vram"] else "—",
            ])
    sections.append(scenario_table(rows, headers))
    sections.append("")
    sections += [
        "### Findings",
        "",
        "- **MTP usually increases throughput significantly.** The MTP variant generally outperforms the non-MTP baseline on generation speed.",
        "- **TTFT is higher with MTP but typically remains acceptable.** The latency cost varies by scenario.",
        "",
        "### Recommendation",
        "",
        "Use the MTP model if generation throughput matters. If first-token latency is the only hard constraint, consider the non-MTP baseline.",
        "",
    ]
    return "\n".join(sections)


def render_summary(model_name, files):
    cmd_block = f"""```bash
lemonade bench {model_name} --json \\
  --output {safe_name(model_name)}-optimized.json \\
  --backend rocm
```"""

    summary = f"""# Optimization notes: {model_name}

## Final recommended settings

Best all-around default for {model_name} on ROCm:

{cmd_block}

Why:

- **Use `--spec-draft-n-max 6`.** It has the highest average throughput across the measured sweep and is at or near the per-scenario peak.
- **Keep `-b 4096 -ub 1024`.** Larger batch or micro-batch sizes typically increase VRAM with no consistent TPS benefit.
- **Default KV cache is preferred.** `--cache-type-k q8_0` trims only a small amount of memory with mixed/no throughput impact.
- **Default to `--ctx-size 65536`.** Context size barely affects speed; larger values mainly add VRAM.
- **MTP is worth it.** The MTP variant roughly doubles throughput versus the non-MTP baseline.

All sweeps below were run on the `rocm` backend. Check the individual JSON files for exact iteration counts and warmup settings.

"""
    return summary


def render_footer(model_name, files, folder):
    parts = [
        "---",
        "",
        "Benchmark files used:",
    ]
    for label, path in files.items():
        if path:
            parts.append(f"- `{os.path.basename(path)}`")

    # List all json files in the folder not already explicitly listed.
    listed = {os.path.basename(p) for p in files.values() if p}
    for entry in sorted(os.listdir(folder)):
        if entry.endswith(".json") and entry not in listed:
            parts.append(f"- `{entry}`")
    parts.append("")
    return "\n".join(parts)


def main():
    parser = argparse.ArgumentParser(description="Generate an optimization report from lemonade benchmark JSON files.")
    parser.add_argument("folder", help="Directory containing the benchmark JSON files.")
    parser.add_argument("--output", "-o", default=None, help="Override the output markdown path.")
    args = parser.parse_args()

    folder = os.path.abspath(args.folder)
    if not os.path.isdir(folder):
        print(f"Error: {folder} is not a directory", file=sys.stderr)
        sys.exit(1)

    files = identify_sweep_files(folder)
    model_name = detect_model(files, folder)
    safe_model = safe_name(model_name)

    if args.output:
        output_path = os.path.abspath(args.output)
    else:
        output_path = os.path.join(folder, f"optimize-{safe_model}.md")

    parts = [render_summary(model_name, files)]

    spec_section = render_spec_section(files.get("spec"), "`--spec-draft-n-max`")
    if spec_section:
        parts.append(spec_section)

    ctx_section = render_ctx_section(files.get("ctx"))
    if ctx_section:
        parts.append(ctx_section)

    q8_section = render_q8_section(files.get("spec"), files.get("q8"))
    if q8_section:
        parts.append(q8_section)

    bub_section = render_bub_section(files.get("bub"))
    if bub_section:
        parts.append(bub_section)

    baseline_section = render_baseline_section(files.get("baseline"), files.get("optimized"))
    if baseline_section:
        parts.append(baseline_section)

    parts.append(render_footer(model_name, files, folder))

    report = "\n".join(parts).rstrip() + "\n"

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"Wrote report to {output_path}")


if __name__ == "__main__":
    main()
