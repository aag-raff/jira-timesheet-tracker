#!/bin/bash
# Jira Time Report Wrapper Script
# Usage: ./jira-report.sh --start-date 2025-09-19 --end-date 2025-10-18

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/.env.jira"
"$SCRIPT_DIR/venv/bin/python" "$SCRIPT_DIR/jira_time_report.py" "$@"
