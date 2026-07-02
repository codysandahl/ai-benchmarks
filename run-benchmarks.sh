#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: ./run-benchmarks.sh --model MODEL_ID [OPTIONS]

Run the lemonade benchmark sweeps for a given model.

Required:
  -m, --model MODEL_ID      Model ID to benchmark.

Optional:
      --backend BACKEND     lemonade backend to use (default: rocm)
      --n-min N             minimum --spec-draft-n-max value (default: 1)
      --n-max N             maximum --spec-draft-n-max value (default: 5)
      --baseline-model ID   model ID for the non-MTP baseline
                            (default: same as MODEL_ID)
      --dry-run             print the lemonade commands instead of running them
  -h, --help                show this message

Example:
  ./run-benchmarks.sh --model Gemma-4-E4B-it-MTP --n-min 2 --n-max 12

Note: Output files are placed in a directory named after the model ID, with slashes replaced by dashes.
EOF
}

MODEL=""
BACKEND="rocm"
N_MIN=1
N_MAX=5
BASELINE_MODEL=""
DRY_RUN=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    -m|--model)
      MODEL="$2"
      shift 2
      ;;
    --backend)
      BACKEND="$2"
      shift 2
      ;;
    --n-min)
      N_MIN="$2"
      shift 2
      ;;
    --n-max)
      N_MAX="$2"
      shift 2
      ;;
    --baseline-model)
      BASELINE_MODEL="$2"
      shift 2
      ;;
    --dry-run)
      DRY_RUN=true
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

if [[ -z "$MODEL" ]]; then
  echo "Error: --model is required." >&2
  usage >&2
  exit 1
fi

if [[ -z "$BASELINE_MODEL" ]]; then
  BASELINE_MODEL="$MODEL"
fi

safe() {
  printf '%s' "$1" | tr '/' '-'
}

MODEL_SAFE="$(safe "$MODEL")"
BASELINE_SAFE="$(safe "$BASELINE_MODEL")"

mkdir -p "$MODEL_SAFE"

run_cmd() {
  if [[ "$DRY_RUN" == true ]]; then
    printf '%s\n' "$*"
  else
    "$@"
  fi
}

echo "Running benchmarks for model: $MODEL"
echo "Backend: $BACKEND"
echo "Spec-draft-n-max range: $N_MIN to $N_MAX"

# 1. Speculative draft count sweep
SPEC_ARGS=()
for ((n = N_MIN; n <= N_MAX; n++)); do
  SPEC_ARGS+=(
    --llamacpp-args
    "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max $n"
  )
done

run_cmd lemonade bench "$MODEL" --backend "$BACKEND" --json \
  --output "${MODEL_SAFE}/${MODEL_SAFE}-spec-draft-n-max.json" \
  "${SPEC_ARGS[@]}"

# 2. Speculative draft count sweep with quantized K cache
Q8_ARGS=()
for ((n = N_MIN; n <= N_MAX; n++)); do
  Q8_ARGS+=(
    --llamacpp-args
    "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max $n --cache-type-k q8_0"
  )
done

run_cmd lemonade bench "$MODEL" --backend "$BACKEND" --json \
  --output "${MODEL_SAFE}/${MODEL_SAFE}-spec-draft-n-max-q8_0.json" \
  "${Q8_ARGS[@]}"

# 3. Non-MTP baseline
run_cmd lemonade bench "$BASELINE_MODEL" --backend "$BACKEND" --json \
  --output "${MODEL_SAFE}/${BASELINE_SAFE}-baseline.json"

# 4. Optimized benchmark
run_cmd lemonade bench "$MODEL" --backend "$BACKEND" --json \
    --output "${MODEL_SAFE}/${MODEL_SAFE}-optimized.json"

# 5. Context-size sweep
run_cmd lemonade bench "$MODEL" --backend "$BACKEND" --json \
  --output "${MODEL_SAFE}/${MODEL_SAFE}-ctx-size.json" \
  --ctx-size 65536 \
  --ctx-size 131072 \
  --ctx-size 262144

# 6. Batch / micro-batch sweep
run_cmd lemonade bench "$MODEL" --backend "$BACKEND" --json \
  --output "${MODEL_SAFE}/${MODEL_SAFE}-b-ub-sweep.json" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 1024 -fa off --spec-draft-n-max 6" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 4096 -ub 2048 -fa off --spec-draft-n-max 6" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 8192 -ub 1024 -fa off --spec-draft-n-max 6" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 8192 -ub 2048 -fa off --spec-draft-n-max 6" \
  --llamacpp-args "--temp 1 --top-p 0.95 --top-k 64 -b 8192 -ub 4096 -fa off --spec-draft-n-max 6"

echo "Benchmarks complete. Results saved in: $MODEL_SAFE/"
