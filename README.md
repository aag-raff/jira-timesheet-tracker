# Jira Time Tracking Report

A Python script to generate detailed daily time tracking reports from Jira worklogs, including work descriptions and support for multiple export formats.

## Features

- ✅ **Daily time breakdown** by ticket and work date
- ✅ **Work descriptions** from worklog comments (including bullet lists)
- ✅ **Multiple export formats** (CSV, JSON, TXT)
- ✅ **Query any user's time logs** (with appropriate permissions)
- ✅ **Proper ticket keys** (OVER-1234 format)
- ✅ **Performance optimized** with bulk API calls
- ✅ **No credential prompts** when using environment variables

## Setup

1. **Install dependencies:**
   ```bash
   pip install -r requirements-jira-report.txt
   ```
   Or if using the virtual environment:
   ```bash
   ./venv/bin/pip install -r requirements-jira-report.txt
   ```

2. **Configure credentials (optional):**
   
   To avoid entering credentials every time, set up environment variables:
   
   ```bash
   # Copy the example file
   cp .env.jira.example .env.jira
   
   # Edit .env.jira and add your credentials:
   # JIRA_URL=https://your-company.atlassian.net
   # JIRA_EMAIL=your.email@company.com
   # JIRA_API_TOKEN=your_api_token_here
   
   # Load the environment variables
   source .env.jira
   ```

## Usage

### Quick Start (Recommended - Using Wrapper Script)

The easiest way to run the script:

```bash
# Run for your own time logs
./jira-report.sh --start-date 2025-10-14 --end-date 2025-10-20

# Run for another user's time logs
./jira-report.sh --start-date 2025-10-14 --end-date 2025-10-20 --user-email john.doe@example.com

# Export to CSV
./jira-report.sh --start-date 2025-10-14 --end-date 2025-10-20 --export csv --output report.csv

# Export to JSON
./jira-report.sh --start-date 2025-10-14 --end-date 2025-10-20 --export json --output report.json
```

The wrapper script (`jira-report.sh`) automatically loads your `.env.jira` credentials.

### Manual Usage (With Environment Variables)

```bash
# Load credentials (do this once per terminal session)
source .env.jira

# Run for your own time logs
./venv/bin/python jira_time_report.py --start-date 2025-10-14 --end-date 2025-10-20

# Run for another user's time logs
./venv/bin/python jira_time_report.py \
  --start-date 2025-10-14 \
  --end-date 2025-10-20 \
  --user-email john.doe@example.com

# Export to CSV
source .env.jira && ./venv/bin/python jira_time_report.py \
  --start-date 2025-10-14 \
  --end-date 2025-10-20 \
  --export csv \
  --output report.csv

# Export to JSON
source .env.jira && ./venv/bin/python jira_time_report.py \
  --start-date 2025-10-14 \
  --end-date 2025-10-20 \
  --export json \
  --output report.json

# Export to text file
source .env.jira && ./venv/bin/python jira_time_report.py \
  --start-date 2025-10-14 \
  --end-date 2025-10-20 \
  --export txt \
  --output report.txt
```

### Without Environment Variables (Will Prompt)

```bash
./venv/bin/python jira_time_report.py --start-date 2025-10-14 --end-date 2025-10-20
```

## Environment Variables

The script uses these environment variables (in order of priority):

1. **Command line arguments** (highest priority)
2. **Environment variables**:
   - `JIRA_URL` - Your Jira instance URL
   - `JIRA_EMAIL` - Your Jira account email
   - `JIRA_API_TOKEN` - Your Jira API token
3. **User input** (will prompt if neither above is set)

## Generating an API Token

1. Visit: https://id.atlassian.com/manage-profile/security/api-tokens
2. Click "Create API token"
3. Give it a name (e.g., "Time Report Script")
4. Copy the token and save it in your `.env.jira` file

## Output Examples

### Console Output (with Work Descriptions)

The report shows work descriptions from your Jira worklog comments, including bullet lists:

```
================================================================================
DAILY TIME TRACKING REPORT - John Doe
================================================================================

Thursday, 2025-10-09
--------------------------------------------------------------------------------
  PROJ-1445: 8.00h - Implement user approval workflow
    └─ 8.00h:
       • debug approval flow logic
       • write unit tests
       • cleanup redundant files
  PROJ-540: 1.50h - Add analytics tracking
    └─ 1.50h: revert changes that broke form validation

  Daily Total: 9.50h

================================================================================
GRAND TOTAL: 9.50h
================================================================================
```

### CSV Export

Export includes all details in spreadsheet format:

| Date | Day | Issue Key | Issue Summary | Hours | Work Description | User |
|------|-----|-----------|---------------|-------|------------------|------|
| 2025-10-09 | Thursday | PROJ-1445 | Implement user approval workflow | 8.00 | • debug approval flow logic; • write unit tests; • cleanup redundant files | John Doe |
| 2025-10-09 | Thursday | PROJ-540 | Add analytics tracking | 1.50 | revert changes that broke form validation | John Doe |

### JSON Export

Structured JSON with nested worklog details:

```json
{
  "user": "John Doe",
  "start_date": "2025-10-09",
  "end_date": "2025-10-09",
  "days": [
    {
      "date": "2025-10-09",
      "day_name": "Thursday",
      "issues": [
        {
          "key": "PROJ-1445",
          "summary": "Implement user approval workflow",
          "total_hours": 8.0,
          "worklogs": [
            {
              "hours": 8.0,
              "description": "• debug approval flow logic; • write unit tests; • cleanup redundant files"
            }
          ]
        }
      ],
      "daily_total": 9.5
    }
  ],
  "grand_total": 9.5
}
```

## Command Line Options

```
--start-date YYYY-MM-DD    Start date for the report (required)
--end-date YYYY-MM-DD      End date for the report (required)
--user-email EMAIL         Query another user's time logs (optional)
--export FORMAT            Export format: csv, json, or txt (optional)
--output FILE              Output file path for export (optional)
--jira-url URL             Jira instance URL (optional, uses env var)
--email EMAIL              Your Jira email (optional, uses env var)
--api-token TOKEN          Your API token (optional, uses env var)
```

## Tips & Tricks

### Quick Aliases

Add this to your `~/.zshrc` or `~/.bashrc`:

```bash
# Simple alias
alias jira-report='cd ~/Desktop/Work/overchain && ./jira-report.sh'

# Or with full path (works from anywhere)
alias jira-report='~/Desktop/Work/overchain/jira-report.sh'
```

Then you can run from anywhere:
```bash
jira-report --start-date 2025-10-14 --end-date 2025-10-20
```

### Date Shortcuts

**This week's report:**
```bash
./jira-report.sh --start-date $(date -v-Mon +%Y-%m-%d) --end-date $(date +%Y-%m-%d)
```

**Last week's report:**
```bash
./jira-report.sh --start-date $(date -v-Mon-1w +%Y-%m-%d) --end-date $(date -v-Sun-1w +%Y-%m-%d)
```

**Current month:**
```bash
./jira-report.sh --start-date $(date +%Y-%m-01) --end-date $(date +%Y-%m-%d)
```

### Export Tips

**CSV for Excel/Google Sheets:**
```bash
./jira-report.sh --start-date 2025-10-01 --end-date 2025-10-31 --export csv --output october_report.csv
```
Perfect for creating pivot tables and time analysis.

**JSON for automated processing:**
```bash
./jira-report.sh --start-date 2025-10-01 --end-date 2025-10-31 --export json --output report.json
```
Great for integrating with other tools or scripts.

**Text file for archiving:**
```bash
./jira-report.sh --start-date 2025-10-01 --end-date 2025-10-31 --export txt --output october_report.txt
```
Clean text output for documentation or email.

## Performance

The script is optimized for speed:
- **Bulk API calls**: Fetches up to 100 issues per request
- **Efficient caching**: Minimizes redundant API calls
- **Fast processing**: Large reports (50+ tickets) complete in seconds

For best performance, the script automatically:
- Collects all unique issue IDs upfront
- Fetches issue details in a single bulk call
- Processes worklog comments efficiently

## Troubleshooting

**"Authentication failed" error:**
- Verify your API token is correct in `.env.jira`
- Check that your Jira URL is correct (include https://)
- Ensure your account has access to view worklogs

**"No worklogs found":**
- Verify the date range includes days you logged time
- Check that you're querying the correct user email
- Ensure time was logged in the actual Jira system

**Missing work descriptions:**
- Work descriptions only appear if you added comments when logging time in Jira
- The script supports both plain text and Atlassian Document Format (ADF)

**Slow performance:**
- The script should handle 100+ worklogs efficiently
- If it's slow, check your internet connection
- Try a smaller date range to test
