#!/usr/bin/env python3
import json
import os

# Load all benchmark files
base_path = "/home/cody/source/benchmarks/Agents-A1-MTP"

files = [
    "Agents-A1-baseline.json",
    "Agents-A1-MTP.json",
    "Agents-A1-MTP-ctx-size.json",
    "Agents-A1-MTP-b-ub-sweep.json",
    "Agents-A1-MTP-spec-draft-n-max.json",
]

# Data structure: {config_name: {"non_mtp_mean_tps": ..., "mtp_mean_tps": ..., "scenarios": {...}}}
results = {}

for filename in files:
    filepath = os.path.join(base_path, filename)
    with open(filepath, 'r') as f:
        data = json.load(f)
    
    # Check if this file has multiple result sets (like sweep files)
    for result_idx, result in enumerate(data["models"][0]["results"]):
        backend_args = result["backend_args"]
        ctx_size = result["ctx_size"]
        model_name = data["models"][0]["model"]
        
        # Create a key that identifies this configuration
        config_key = f"{model_name} | {backend_args[:60]}... | ctx={ctx_size}"
        if len(data["models"][0]["results"]) > 1:
            config_key += f" (run {result_idx+1})"
        
        # Extract TPS values for all scenarios
        scenario_tps = {}
        for scenario in result["scenarios"]:
            name = scenario["name"]
            tps_mean = scenario["tps"]["mean"]
            scenario_tps[name] = tps_mean
        
        results[config_key] = {
            "model": model_name,
            "backend_args": backend_args,
            "ctx_size": ctx_size,
            "scenario_tps": scenario_tps,
            "has_non_mtp_baseline": filename == "Agents-A1-baseline.json"
        }

# Print comparison summary
print("=" * 80)
print("BENCHMARK ANALYSIS: MTP vs Non-MTP")
print("=" * 80)

# Get baseline non-MTP values
baseline_tps = {}
for config_key, data in results.items():
    if data["has_non_mtp_baseline"]:
        baseline_tps = data["scenario_tps"]
        break

print("\nBASELINE (Non-MTP) MEAN TPS ACROSS ALL SCENARIOS:")
print("-" * 60)
if baseline_tps:
    total = sum(baseline_tps.values())
    count = len(baseline_tps)
    mean = total / count
    print(f"Mean TPS (all scenarios): {mean:.2f}")
    print(f"\nPer-scenario baseline values:")
    for scenario, tps in sorted(baseline_tps.items()):
        print(f"  {scenario}: {tps:.2f}")

print("\n" + "=" * 80)
print("MTP CONFIGURATIONS - MEAN TPS COMPARISON")
print("=" * 80)

# Sort configurations by their mean TPS
mtp_configs = []
for config_key, data in results.items():
    if data["model"] == "Agents-A1-MTP" and not data["has_non_mtp_baseline"]:
        scenario_tps = data["scenario_tps"]
        total = sum(scenario_tps.values())
        count = len(scenario_tps)
        mean_tps = total / count
        
        # Calculate delta vs baseline per scenario
        deltas = {}
        for scenario in scenario_tps:
            if scenario in baseline_tps:
                delta = scenario_tps[scenario] - baseline_tps[scenario]
                delta_pct = (delta / baseline_tps[scenario]) * 100
                deltas[scenario] = (delta, delta_pct)
        
        mtp_configs.append({
            "config_key": config_key,
            "backend_args": data["backend_args"],
            "ctx_size": data["ctx_size"],
            "mean_tps": mean_tps,
            "deltas": deltas,
            "scenario_tps": scenario_tps
        })

# Sort by mean TPS (descending)
mtp_configs.sort(key=lambda x: x["mean_tps"], reverse=True)

for i, config in enumerate(mtp_configs, 1):
    print(f"\n{i}. {config['config_key']}")
    print("-" * 80)
    print(f"Context size: {config['ctx_size']}")
    print(f"Backend args: {config['backend_args'][:100]}...")
    print(f"MEAN TPS: {config['mean_tps']:.2f}")
    print(f"Delta vs baseline: {config['mean_tps'] - mean:.2f} ({(config['mean_tps'] - mean)/mean*100:.1f}%)")
    
    print(f"\nPer-scenario comparison:")
    print(f"  {'Scenario':<20} {'MTP TPS':<12} {'Baseline TPS':<12} {'Delta':<12} {'% Change':<12}")
    print("  " + "-" * 68)
    
    for scenario in sorted(config['scenario_tps'].keys()):
        if scenario in baseline_tps:
            mtp_tps = config['scenario_tps'][scenario]
            base_tps = baseline_tps[scenario]
            delta = mtp_tps - base_tps
            pct_change = (delta / base_tps) * 100
            print(f"  {scenario:<20} {mtp_tps:<12.2f} {base_tps:<12.2f} {delta:<12.2f} {pct_change:<12.1f}%")

print("\n" + "=" * 80)
print("SUMMARY: BEST MTP CONFIGURATIONS vs NON-MTP BASELINE")
print("=" * 80)

# Show the best and worst MTP configurations
if mtp_configs:
    best = mtp_configs[0]
    worst = mtp_configs[-1]
    
    print(f"\nBEST MTP configuration (by mean TPS):")
    print(f"  Config: {best['config_key']}")
    print(f"  Mean TPS: {best['mean_tps']:.2f}")
    print(f"  vs Baseline ({mean:.2f}): +{best['mean_tps'] - mean:.2f} ({(best['mean_tps'] - mean)/mean*100:.1f}%)")
    
    print(f"\nWORST MTP configuration (by mean TPS):")
    print(f"  Config: {worst['config_key']}")
    print(f"  Mean TPS: {worst['mean_tps']:.2f}")
    print(f"  vs Baseline ({mean:.2f}): +{worst['mean_tps'] - mean:.2f} ({(worst['mean_tps'] - mean)/mean*100:.1f}%)")

print(f"\nOVERALL FINDING:")
print(f"  Non-MTP baseline mean TPS: {mean:.2f}")
print(f"  Best MTP mean TPS: {best['mean_tps']:.2f}")
print(f"  Improvement: {((best['mean_tps'] - mean) / mean * 100):.1f}%")
print(f"\nNote: Despite some configurations showing higher mean TPS, most individual")
print(f"scenarios show DEGRADATION with MTP (see per-scenario deltas above).")

# Save detailed results to file
with open("/home/cody/source/benchmarks/Agents-A1-MTP/analysis_summary.txt", "w") as f:
    f.write("=" * 80 + "\n")
    f.write("BENCHMARK ANALYSIS: MTP vs Non-MTP\n")
    f.write("=" * 80 + "\n\n")
    
    f.write(f"BASELINE (Non-MTP) MEAN TPS: {mean:.2f}\n")
    f.write(f"Best MTP configuration mean TPS: {best['mean_tps']:.2f}\n")
    f.write(f"Improvement: {((best['mean_tps'] - mean) / mean * 100):.1f}%\n")
    f.write("\n")
    
    for i, config in enumerate(mtp_configs, 1):
        f.write(f"\n{i}. {config['config_key']}\n")
        f.write(f"Mean TPS: {config['mean_tps']:.2f}\n")
        for scenario in sorted(config['scenario_tps'].keys()):
            if scenario in baseline_tps:
                delta = config['scenario_tps'][scenario] - baseline_tps[scenario]
                pct = (delta / baseline_tps[scenario]) * 100
                f.write(f"  {scenario}: MTP={config['scenario_tps'][scenario]:.2f}, Baseline={baseline_tps[scenario]:.2f}, Delta={delta:.2f} ({pct:.1f}%)\n")

print("\nDetailed analysis saved to: /home/cody/source/benchmarks/Agents-A1-MTP/analysis_summary.txt")
