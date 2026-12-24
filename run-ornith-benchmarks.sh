#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: ./run-ornith-benchmarks.sh [OPTIONS]

Run the Ornith-1.5-35B-A3B-GGUF-Q4_K_M benchmark sweeps on rocm and vulkan.

Optional:
      --overwrite yes|no    overwrite existing JSON output files (default: yes)
      --dry-run             print the lemonade commands instead of running them
  -h, --help                show this message

Sweeps, run once per backend:
  1. --spec-draft-n-max 1..4 on Ornith-1.5-35B-A3B-GGUF-Q4_K_M
  2. --ctx-size 65536 131072 262144 on Ornith-1.5-35B-A3B-GGUF-Q4_K_M

Output files are placed in Ornith-1.5-35B-A3B-GGUF-Q4_K_M/.

Example:
  ./run-ornith-benchmarks.sh --dry-run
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

MODEL="Ornith-1.5-35B-A3B-GGUF-Q4_K_M"
BACKENDS=(rocm vulkan)
CTX_SIZES=(65536 131072 262144)
DRAFT_MIN=1
DRAFT_MAX=4

COMMON_LLAMACPP_ARGS="--temp 0.8 --top-p 0.95 --top-k 20 -fa on -np 1"

OUT_DIR="$MODEL"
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

echo "Running Ornith benchmarks"
echo "Model: $MODEL"
echo "Backends: ${BACKENDS[*]}"
echo "Spec-draft-n-max range: $DRAFT_MIN to $DRAFT_MAX"
echo "Overwrite existing outputs: $OVERWRITE"

for backend in "${BACKENDS[@]}"; do
  # 1. Speculative draft count sweep
  DRAFT_OUTPUT="${OUT_DIR}/${MODEL}-spec-draft-n-max-${backend}.json"
  if ! skip_if_exists "$DRAFT_OUTPUT"; then
    DRAFT_ARGS=()
    for ((n = DRAFT_MIN; n <= DRAFT_MAX; n++)); do
      DRAFT_ARGS+=(
        --llamacpp-args
        "$COMMON_LLAMACPP_ARGS --spec-draft-n-max $n"
      )
    done

    run_cmd lemonade bench "$MODEL" --backend "$backend" --json \
      --output "$DRAFT_OUTPUT" \
      "${DRAFT_ARGS[@]}"
  fi

  # 2. Context-size sweep
  CTX_OUTPUT="${OUT_DIR}/${MODEL}-ctx-size-${backend}.json"
  if ! skip_if_exists "$CTX_OUTPUT"; then
    run_cmd lemonade bench "$MODEL" --backend "$backend" --json \
      --output "$CTX_OUTPUT" \
      "${CTX_ARGS[@]}"
  fi
done

echo "Benchmark sweeps complete. Results saved in: $OUT_DIR/"
echo ""
echo "Next: write the optimization note at:"
echo "  ${OUT_DIR}/optimize-${OUT_DIR}.md"
