#!/bin/sh
set -e

output=${QUARTO_PROJECT_OUTPUT_DIR:-docs}
rsync -av --ignore-existing static/ "$output"

# A partial preview in a separate directory can lack the pages it lists.
if [ "$output" -ef docs ] || [ "${QUARTO_PROJECT_RENDER_ALL:-}" = 1 ]; then
    python3 scripts/llms.py
fi
