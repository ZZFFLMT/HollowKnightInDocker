#!/usr/bin/env bash
set -euo pipefail

cd /workspace
exec jupyter-lab --allow-root --ip=0.0.0.0 --port=3389 --no-browser
