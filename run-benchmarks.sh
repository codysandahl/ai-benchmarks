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
      --qwen                use Qwen-default llama.cpp args
      --n-min N             minimum --spec-draft-n-max value (default: 1)
      --n-max N             maximum --spec-draft-n-max value (default: 5)
      --baseline-model ID   model ID for the non-MTP baseline
                            (default: same as MODEL_ID)
      --overwrite yes|no    overwrite existing JSON output files (default: yes)
      --dry-run             print the lemonade commands instead of running them
  -h, --help                show this message

Example:
  ./run-benchmarks.sh --model Gemma-4-E4B-it-MTP --n-min 2 --n-max 12

Note: Output files are placed in a directory named after the model ID, with slashes replaced by dashes.
EOF
}

MODEL=""
BACKEND="rocm"
QWEN=false
N_MIN=1
N_MAX=8
BASELINE_MODEL=""
OVERWRITE="yes"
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
    --qwen)
      QWEN=true
      shift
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
    --overwrite)
      OVERWRITE="$2"
      if [[ "$OVERWRITE" != "yes" && "$OVERWRITE" != "no" ]]; then
        echo "Error: --overwrite must be 'yes' or 'no'." >&2
        usage >&2
        exit 1
      fi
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

if [[ "$QWEN" == true ]]; then
  COMMON_LLAMACPP_ARGS="--temp 1.0 --top-p 0.95 --top-k 20 --min-p 0.00 --presence-penalty 1.5 --repeat-penalty 1.0 -fa on -np 1"
else
  COMMON_LLAMACPP_ARGS="--temp 1 --top-p 0.95 --top-k 64 -fa off"
fi
DEFAULT_LLAMACPP_ARGS="$COMMON_LLAMACPP_ARGS -b 4096 -ub 1024"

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

skip_if_exists() {
  local file="$1"
  if [[ "$DRY_RUN" == false && "$OVERWRITE" == "no" && -e "$file" ]]; then
    echo "Skipping existing file: $file"
    return 0
  fi
  return 1
}

echo "Running benchmarks for model: $MODEL"
echo "Backend: $BACKEND"
echo "Spec-draft-n-max range: $N_MIN to $N_MAX"
echo "Overwrite existing outputs: $OVERWRITE"

# 1. Speculative draft count sweep
SPEC_OUTPUT="${MODEL_SAFE}/${MODEL_SAFE}-spec-draft-n-max.json"
if ! skip_if_exists "$SPEC_OUTPUT"; then
  SPEC_ARGS=()
  for ((n = N_MIN; n <= N_MAX; n++)); do
    SPEC_ARGS+=(
      --llamacpp-args
      "$DEFAULT_LLAMACPP_ARGS --spec-draft-n-max $n"
    )
  done

  run_cmd lemonade bench "$MODEL" --backend "$BACKEND" --json \
    --output "$SPEC_OUTPUT" \
    "${SPEC_ARGS[@]}"
fi

# 2. Speculative draft count sweep with quantized K cache
Q8_OUTPUT="${MODEL_SAFE}/${MODEL_SAFE}-spec-draft-n-max-q8_0.json"
if ! skip_if_exists "$Q8_OUTPUT"; then
  Q8_ARGS=()
  for ((n = N_MIN; n <= N_MAX; n++)); do
    Q8_ARGS+=(
      --llamacpp-args
      "$DEFAULT_LLAMACPP_ARGS --spec-draft-n-max $n --cache-type-k q8_0"
    )
  done

  run_cmd lemonade bench "$MODEL" --backend "$BACKEND" --json \
    --output "$Q8_OUTPUT" \
    "${Q8_ARGS[@]}"
fi

# 3. Non-MTP baseline
BASELINE_OUTPUT="${MODEL_SAFE}/${BASELINE_SAFE}-baseline.json"
if ! skip_if_exists "$BASELINE_OUTPUT"; then
  run_cmd lemonade bench "$BASELINE_MODEL" --backend "$BACKEND" --json \
    --output "$BASELINE_OUTPUT"
fi

# 4. Context-size sweep
CTX_OUTPUT="${MODEL_SAFE}/${MODEL_SAFE}-ctx-size.json"
if ! skip_if_exists "$CTX_OUTPUT"; then
  run_cmd lemonade bench "$MODEL" --backend "$BACKEND" --json \
    --output "$CTX_OUTPUT" \
    --ctx-size 65536 \
    --ctx-size 131072 \
    --ctx-size 262144 \
    --llamacpp-args "$COMMON_LLAMACPP_ARGS"
fi

# 5. Batch / micro-batch sweep
BUB_OUTPUT="${MODEL_SAFE}/${MODEL_SAFE}-b-ub-sweep.json"
if ! skip_if_exists "$BUB_OUTPUT"; then
  run_cmd lemonade bench "$MODEL" --backend "$BACKEND" --json \
    --output "$BUB_OUTPUT" \
    --llamacpp-args "$COMMON_LLAMACPP_ARGS -b 4096 -ub 1024 --spec-draft-n-max 6" \
    --llamacpp-args "$COMMON_LLAMACPP_ARGS -b 4096 -ub 2048 --spec-draft-n-max 6" \
    --llamacpp-args "$COMMON_LLAMACPP_ARGS -b 8192 -ub 1024 --spec-draft-n-max 6" \
    --llamacpp-args "$COMMON_LLAMACPP_ARGS -b 8192 -ub 2048 --spec-draft-n-max 6" \
    --llamacpp-args "$COMMON_LLAMACPP_ARGS -b 8192 -ub 4096 --spec-draft-n-max 6"
fi

echo "Benchmark sweeps complete. Results saved in: $MODEL_SAFE/"
echo ""
echo "Next: run the optimization report and apply the recommended settings from:"
echo "  ${MODEL_SAFE}/optimize-${MODEL_SAFE}.md"
echo ""
echo "After adjusting the model / server configuration and restarting lemonade,"
echo "run the optimized benchmark with the recommended llamacpp args, for example:"
echo ""
echo "  lemonade bench \"$MODEL\" --backend \"$BACKEND\" --json \\"
echo "    --output \"${MODEL_SAFE}/${MODEL_SAFE}-optimized.json\" \\"
echo "    --llamacpp-args \"<recommended args from optimize-${MODEL_SAFE}.md>\""
