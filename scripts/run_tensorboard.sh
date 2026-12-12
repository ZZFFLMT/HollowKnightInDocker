#!/usr/bin/env bash
set -euo pipefail

: "${TENSORBOARD_LOGDIR:?Set TENSORBOARD_LOGDIR to the STORM log directory}"
exec tensorboard --logdir "$TENSORBOARD_LOGDIR" --host 0.0.0.0 --port 3390
