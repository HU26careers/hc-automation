#!/usr/bin/env bash
# Installs the cron job that runs reflection_job.py
# every Tuesday and Friday at 07:00 JST (= Mon & Thu 22:00 UTC).
#
# Usage:  bash cron_setup.sh
#         bash cron_setup.sh --remove    # removes the job

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="$(which python3)"
JOB_SCRIPT="$SCRIPT_DIR/reflection_job.py"
LOG_FILE="$SCRIPT_DIR/reflection.log"
# Mon & Thu 22:00 UTC = Tue & Fri 07:00 JST
CRON_SCHEDULE="0 22 * * 1,4"
CRON_CMD="$CRON_SCHEDULE $PYTHON $JOB_SCRIPT >> $LOG_FILE 2>&1"
MARKER="# hc-automation reflection job"

remove_job() {
  crontab -l 2>/dev/null | grep -v "$MARKER" | crontab -
  echo "Cron job removed."
}

if [[ "${1:-}" == "--remove" ]]; then
  remove_job
  exit 0
fi

# Sanity checks
if [[ ! -f "$JOB_SCRIPT" ]]; then
  echo "ERROR: $JOB_SCRIPT not found."
  exit 1
fi

if [[ ! -f "$SCRIPT_DIR/token.json" ]]; then
  echo "WARNING: token.json not found — run 'python setup_oauth.py' before the first scheduled run."
fi

if [[ -z "${ANTHROPIC_API_KEY:-}" ]]; then
  echo "WARNING: ANTHROPIC_API_KEY is not set in the current shell."
  echo "         Make sure it is in $SCRIPT_DIR/.env so the cron job can load it."
fi

# Remove any existing entry, then add fresh
(crontab -l 2>/dev/null | grep -v "$MARKER"; echo "$CRON_CMD $MARKER") | crontab -

echo "✅  Cron job installed:"
echo "    $CRON_CMD"
echo ""
echo "    Runs every Tuesday & Friday at 07:00 JST (Mon & Thu 22:00 UTC)."
echo "    Logs → $LOG_FILE"
echo ""
echo "    To remove:  bash cron_setup.sh --remove"
