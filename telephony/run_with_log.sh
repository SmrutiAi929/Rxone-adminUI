#!/bin/bash
# Run the telephony/call service and write live output to a log file.
# Replace YOUR_TELEPHONY_COMMAND with how you actually start the service (e.g. python3 main.py).
# Then in another terminal: tail -f /opt/rxoneadminui/telephony/logs/telephony.log

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR="${SCRIPT_DIR}/logs"
LOG_FILE="${LOG_DIR}/telephony.log"
mkdir -p "$LOG_DIR"

# If you have a main.py or other entry point, set it here. Example:
# exec python3 "${SCRIPT_DIR}/main.py" 2>&1 | tee -a "$LOG_FILE"

# Default: just tee so you can attach your own command
# Usage: ./run_with_log.sh python3 /path/to/your_entry.py
if [ $# -gt 0 ]; then
  exec "$@" 2>&1 | tee -a "$LOG_FILE"
else
  echo "Usage: $0 <your telephony start command>"
  echo "Example: $0 python3 main.py"
  echo "Then in another terminal: tail -f $LOG_FILE"
  exit 1
fi
