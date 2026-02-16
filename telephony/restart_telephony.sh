#!/bin/bash
# Restart the telephony service (kill existing process, start main.py again).
# Looks for main.py in: telephony/, repo root, /opt/voiceagent/telephony/.

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# Find and kill existing telephony process (python main.py or telephony-related python)
OLD_PID=""
for pid in $(pgrep -f "python.*main\.py" 2>/dev/null); do
  if [ -n "$pid" ]; then
    echo "Stopping telephony (PID $pid)..."
    kill -TERM "$pid" 2>/dev/null || true
    OLD_PID="$pid"
  fi
done

if [ -n "$OLD_PID" ]; then
  echo "Waiting for process to exit..."
  sleep 3
  if kill -0 "$OLD_PID" 2>/dev/null; then
    echo "Force killing $OLD_PID"
    kill -9 "$OLD_PID" 2>/dev/null || true
    sleep 1
  fi
else
  echo "No existing telephony process found."
fi

# Find main.py: telephony dir first, then repo root, then /opt/voiceagent/telephony
MAIN_PY=""
RUN_DIR=""
if [ -f "$SCRIPT_DIR/main.py" ]; then
  MAIN_PY="$SCRIPT_DIR/main.py"
  RUN_DIR="$SCRIPT_DIR"
elif [ -f "$REPO_ROOT/main.py" ]; then
  MAIN_PY="$REPO_ROOT/main.py"
  RUN_DIR="$REPO_ROOT"
elif [ -f "/opt/voiceagent/telephony/main.py" ]; then
  MAIN_PY="/opt/voiceagent/telephony/main.py"
  RUN_DIR="/opt/voiceagent/telephony"
fi

if [ -z "$MAIN_PY" ] || [ -z "$RUN_DIR" ]; then
  echo "ERROR: main.py not found. Checked:"
  echo "  - $SCRIPT_DIR/main.py"
  echo "  - $REPO_ROOT/main.py"
  echo "  - /opt/voiceagent/telephony/main.py"
  echo "Add main.py to one of these locations (or symlink) and run again."
  exit 1
fi

echo "Using: $MAIN_PY (run from $RUN_DIR)"
cd "$RUN_DIR"
mkdir -p "$SCRIPT_DIR/logs"
LOG_FILE="$SCRIPT_DIR/logs/telephony.log"

# Use venv in telephony/ if present, else system python
if [ -x "$SCRIPT_DIR/venv/bin/python" ]; then
  PYTHON="$SCRIPT_DIR/venv/bin/python"
else
  PYTHON="python3"
fi

echo "Starting telephony..."
nohup "$PYTHON" "$MAIN_PY" >> "$LOG_FILE" 2>&1 &
NEW_PID=$!
sleep 1
if kill -0 $NEW_PID 2>/dev/null; then
  echo "Telephony started (PID $NEW_PID). Logs: tail -f $LOG_FILE"
else
  echo "Telephony may have exited. Check: tail -20 $LOG_FILE"
  exit 1
fi
