#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: ./run-qwen4-benchmarks.sh [OPTIONS]

Run the Qwen4-35B-A3B MTP vs ngram benchmark sweeps on rocm and vulkan.

Optional:
      --overwrite yes|no    overwrite existing JSON output files (default: yes)
      --dry-run             print the lemonade commands instead of running them
  -h, --help                show this message

Sweeps, run once per backend:
  1. --spec-draft-n-max 1..4 on Qwen4-35B-A3B-MTP
  2. --ctx-size 65536 131072 262144 on Qwen4-35B-A3B-MTP
  3. --ctx-size 65536 131072 262144 on Qwen4-35B-A3B (ngram baseline)

Output files are placed in Qwen4-35B-A3B/.

Example:
  ./run-qwen4-benchmarks.sh --dry-run
EOF
}

OVERWRITE="yes"
DRY_RUN=false

while [[ $# -gt 0 ]]; do
  case "$1" in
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

MTP_MODEL="Qwen4-35B-A3B-MTP"
BASELINE_MODEL="Qwen4-35B-A3B"
BACKENDS=(rocm vulkan)
CTX_SIZES=(65536 131072 262144)
DRAFT_MIN=1
DRAFT_MAX=4

COMMON_LLAMACPP_ARGS="--temp 1.0 --top-p 0.95 --top-k 20 --min-p 0.0 --presence-penalty 0.0 -fa on -np 1"

OUT_DIR="Qwen4-35B-A3B"
mkdir -p "$OUT_DIR"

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

CTX_ARGS=()
for c in "${CTX_SIZES[@]}"; do
  CTX_ARGS+=(--ctx-size "$c")
done

echo "Running Qwen4 benchmarks"
echo "MTP model: $MTP_MODEL"
echo "Baseline model: $BASELINE_MODEL"
echo "Backends: ${BACKENDS[*]}"
echo "Spec-draft-n-max range: $DRAFT_MIN to $DRAFT_MAX"
echo "Overwrite existing outputs: $OVERWRITE"

for backend in "${BACKENDS[@]}"; do
  # 1. Speculative draft count sweep (MTP)
  DRAFT_OUTPUT="${OUT_DIR}/${MTP_MODEL}-spec-draft-n-max-${backend}.json"
  if ! skip_if_exists "$DRAFT_OUTPUT"; then
    DRAFT_ARGS=()
    for ((n = DRAFT_MIN; n <= DRAFT_MAX; n++)); do
      DRAFT_ARGS+=(
        --llamacpp-args
        "$COMMON_LLAMACPP_ARGS --spec-draft-n-max $n"
      )
    done

    run_cmd lemonade bench "$MTP_MODEL" --backend "$backend" --json \
      --output "$DRAFT_OUTPUT" \
      "${DRAFT_ARGS[@]}"
  fi

  # 2. Context-size sweep (MTP)
  MTP_CTX_OUTPUT="${OUT_DIR}/${MTP_MODEL}-ctx-size-${backend}.json"
  if ! skip_if_exists "$MTP_CTX_OUTPUT"; then
    run_cmd lemonade bench "$MTP_MODEL" --backend "$backend" --json \
      --output "$MTP_CTX_OUTPUT" \
      "${CTX_ARGS[@]}"
  fi

  # 3. Context-size sweep (ngram baseline, uses its own recipe args)
  BASELINE_CTX_OUTPUT="${OUT_DIR}/${BASELINE_MODEL}-ctx-size-${backend}.json"
  if ! skip_if_exists "$BASELINE_CTX_OUTPUT"; then
    run_cmd lemonade bench "$BASELINE_MODEL" --backend "$backend" --json \
      --output "$BASELINE_CTX_OUTPUT" \
      "${CTX_ARGS[@]}"
  fi
done

echo "Benchmark sweeps complete. Results saved in: $OUT_DIR/"
echo ""
echo "Next: write the optimization note at:"
echo "  ${OUT_DIR}/optimize-${OUT_DIR}.md"
