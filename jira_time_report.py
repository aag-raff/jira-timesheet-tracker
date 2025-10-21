#!/usr/bin/env python3
"""
Jira Time Tracking Report Generator

This script queries Jira worklogs and generates a daily time tracking report
showing hours logged per ticket per day, based on the actual work date.

Usage:
    # Your own time logs
    python jira_time_report.py --start-date 2025-10-14 --end-date 2025-10-20
    
    # Another user's time logs
    python jira_time_report.py --start-date 2025-10-14 --end-date 2025-10-20 --user-email other@example.com

Environment Variables (optional - avoids prompting):
    JIRA_URL         - Your Jira instance URL (e.g., https://yourcompany.atlassian.net)
    JIRA_EMAIL       - Your Jira account email
    JIRA_API_TOKEN   - Your Jira API token (generate at https://id.atlassian.com/manage-profile/security/api-tokens)
    
    Setup:
    1. Copy .env.jira.example to .env.jira
    2. Fill in your credentials
    3. Run: source .env.jira
    4. Run the script normally

Requirements:
    pip install requests python-dateutil
"""

import argparse
import requests
import os
import csv
import json
from datetime import datetime, timedelta
from collections import defaultdict
from dateutil import parser as date_parser
import sys


class JiraTimeReporter:
    def __init__(self, jira_url, email, api_token):
        """
        Initialize Jira Time Reporter
        
        Args:
            jira_url: Your Jira instance URL (e.g., 'https://yourcompany.atlassian.net')
            email: Your Jira account email
            api_token: Your Jira API token (generate at https://id.atlassian.com/manage-profile/security/api-tokens)
        """
        self.jira_url = jira_url.rstrip('/')
        self.auth = (email, api_token)
        self.headers = {
            'Accept': 'application/json',
            'Content-Type': 'application/json'
        }
        self.account_id = None
        
    def get_current_user(self):
        """Get current user's account ID"""
        url = f'{self.jira_url}/rest/api/3/myself'
        response = requests.get(url, auth=self.auth, headers=self.headers)
        
        if response.status_code != 200:
            print(f"Error fetching user info: {response.status_code}")
            print(response.text)
            sys.exit(1)
            
        user_data = response.json()
        self.account_id = user_data.get('accountId')
        return user_data
    
    def get_user_by_email(self, email):
        """
        Get user account ID by email address
        
        Args:
            email: User's email address
            
        Returns:
            User data dictionary with accountId, displayName, etc.
        """
        url = f'{self.jira_url}/rest/api/3/user/search'
        params = {'query': email}
        
        response = requests.get(url, auth=self.auth, headers=self.headers, params=params)
        
        if response.status_code != 200:
            print(f"Error searching for user: {response.status_code}")
            print(response.text)
            return None
        
        users = response.json()
        
        # Find exact email match
        for user in users:
            if user.get('emailAddress', '').lower() == email.lower():
                return user
        
        # If no exact match, return first result if available
        if users:
            return users[0]
        
        return None
    
    def get_worklogs_updated_since(self, since_timestamp):
        """
        Get all worklogs updated since a given timestamp
        
        Args:
            since_timestamp: Unix timestamp in milliseconds
        """
        url = f'{self.jira_url}/rest/api/3/worklog/updated'
        params = {'since': since_timestamp}
        
        response = requests.get(url, auth=self.auth, headers=self.headers, params=params)
        
        if response.status_code != 200:
            print(f"Error fetching worklogs: {response.status_code}")
            print(response.text)
            return []
            
        return response.json().get('values', [])
    
    def get_worklog_details(self, worklog_ids):
        """
        Get detailed worklog information for specific worklog IDs
        
        Args:
            worklog_ids: List of worklog IDs
        """
        if not worklog_ids:
            return []
            
        url = f'{self.jira_url}/rest/api/3/worklog/list'
        
        # API limits to 1000 IDs per request
        all_worklogs = []
        for i in range(0, len(worklog_ids), 1000):
            batch = worklog_ids[i:i+1000]
            payload = {'ids': batch}
            
            response = requests.post(url, json=payload, auth=self.auth, headers=self.headers)
            
            if response.status_code != 200:
                print(f"Error fetching worklog details: {response.status_code}")
                print(response.text)
                continue
                
            all_worklogs.extend(response.json())
        
        return all_worklogs
    
    def get_issue_details(self, issue_key_or_id):
        """Get issue details including key and summary"""
        url = f'{self.jira_url}/rest/api/3/issue/{issue_key_or_id}'
        params = {'fields': 'summary'}
        
        response = requests.get(url, auth=self.auth, headers=self.headers, params=params)
        
        if response.status_code != 200:
            return {'key': str(issue_key_or_id), 'summary': 'Unknown'}
            
        issue_data = response.json()
        # The 'key' field is at the root level of the response, not in 'fields'
        return {
            'key': issue_data.get('key', str(issue_key_or_id)),
            'summary': issue_data.get('fields', {}).get('summary', 'Unknown')
        }
    
    def get_issues_bulk(self, issue_keys_or_ids):
        """
        Fetch multiple issues in a single API call (much faster than individual calls)
        
        Args:
            issue_keys_or_ids: List of issue keys or IDs
        
        Returns:
            Dictionary mapping both keys and IDs to their details
        """
        if not issue_keys_or_ids:
            return {}
        
        # Jira search API can handle up to 100 issues per request using JQL
        issues_dict = {}
        batch_size = 100
        
        for i in range(0, len(issue_keys_or_ids), batch_size):
            batch = issue_keys_or_ids[i:i+batch_size]
            
            # Build JQL query - use 'id in' for numeric IDs, 'key in' for keys
            # Try with id first since we often have numeric IDs from worklogs
            jql = f"id in ({','.join(str(k) for k in batch)})"
            
            url = f'{self.jira_url}/rest/api/3/search'
            params = {
                'jql': jql,
                'fields': 'summary',
                'maxResults': batch_size
            }
            
            response = requests.get(url, auth=self.auth, headers=self.headers, params=params)
            
            if response.status_code != 200:
                # Fall back to individual fetches for this batch
                for key_or_id in batch:
                    issue_detail = self.get_issue_details(key_or_id)
                    # Store by both the original lookup key and the actual key
                    issues_dict[str(key_or_id)] = issue_detail
                    issues_dict[issue_detail.get('key')] = issue_detail
                continue
            
            data = response.json()
            for issue in data.get('issues', []):
                issue_id = str(issue.get('id'))
                key = issue.get('key')
                issue_detail = {
                    'key': key,
                    'summary': issue.get('fields', {}).get('summary', 'Unknown')
                }
                # Store by both ID and key for easy lookup
                issues_dict[issue_id] = issue_detail
                issues_dict[key] = issue_detail
        
        return issues_dict
    
    def _extract_text_from_adf(self, adf_node):
        """
        Recursively extract text from Atlassian Document Format (ADF) structure.
        Handles paragraphs, bullet lists, numbered lists, and nested content.
        """
        if not isinstance(adf_node, dict):
            return ''
        
        node_type = adf_node.get('type', '')
        text_parts = []
        
        # Handle text nodes
        if node_type == 'text':
            return adf_node.get('text', '')
        
        # Handle nodes with content (recursive)
        content = adf_node.get('content', [])
        for child in content:
            if isinstance(child, dict):
                child_text = self._extract_text_from_adf(child)
                if child_text:
                    # Add bullet point for list items
                    if child.get('type') == 'listItem':
                        text_parts.append(f"• {child_text}")
                    else:
                        text_parts.append(child_text)
        
        # Join with appropriate separator
        if node_type in ['bulletList', 'orderedList']:
            return '; '.join(text_parts)
        elif text_parts:
            return ' '.join(text_parts)
        
        return ''
    
    def export_to_csv(self, daily_logs, issue_cache, output_file, target_display_name):
        """Export report data to CSV file"""
        with open(output_file, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(['Date', 'Day', 'Issue Key', 'Issue Summary', 'Hours', 'Work Description', 'User'])
            
            for date in sorted(daily_logs.keys()):
                day_name = date.strftime('%A')
                for issue_key in sorted(daily_logs[date].keys()):
                    worklog_entries = daily_logs[date][issue_key]
                    issue_info = issue_cache.get(issue_key, {})
                    summary = issue_info.get('summary', 'Unknown')
                    
                    for entry in worklog_entries:
                        comment = entry['comment'].strip() if entry['comment'] else ''
                        writer.writerow([date, day_name, issue_key, summary, f"{entry['hours']:.2f}", comment, target_display_name])
        
        print(f"\n✅ Exported to CSV: {output_file}")
    
    def export_to_json(self, daily_logs, issue_cache, output_file, target_display_name, start_date, end_date):
        """Export report data to JSON file"""
        report_data = {
            'user': target_display_name,
            'start_date': start_date.date().isoformat(),
            'end_date': end_date.date().isoformat(),
            'days': []
        }
        
        grand_total = 0
        for date in sorted(daily_logs.keys()):
            day_data = {
                'date': date.isoformat(),
                'day_name': date.strftime('%A'),
                'issues': [],
                'daily_total': 0
            }
            
            for issue_key in sorted(daily_logs[date].keys()):
                worklog_entries = daily_logs[date][issue_key]
                total_hours = sum(entry['hours'] for entry in worklog_entries)
                issue_info = issue_cache.get(issue_key, {})
                summary = issue_info.get('summary', 'Unknown')
                
                issue_data = {
                    'key': issue_key,
                    'summary': summary,
                    'total_hours': round(total_hours, 2),
                    'worklogs': []
                }
                
                for entry in worklog_entries:
                    worklog_data = {
                        'hours': round(entry['hours'], 2)
                    }
                    if entry['comment']:
                        worklog_data['description'] = entry['comment'].strip()
                    issue_data['worklogs'].append(worklog_data)
                
                day_data['issues'].append(issue_data)
                day_data['daily_total'] += total_hours
            
            day_data['daily_total'] = round(day_data['daily_total'], 2)
            grand_total += day_data['daily_total']
            report_data['days'].append(day_data)
        
        report_data['grand_total'] = round(grand_total, 2)
        
        with open(output_file, 'w', encoding='utf-8') as jsonfile:
            json.dump(report_data, jsonfile, indent=2, ensure_ascii=False)
        
        print(f"\n✅ Exported to JSON: {output_file}")
    
    def export_to_text(self, output_file, report_text):
        """Export report text to file"""
        with open(output_file, 'w', encoding='utf-8') as textfile:
            textfile.write(report_text)
        
        print(f"\n✅ Exported to text file: {output_file}")
    
    def generate_report(self, start_date, end_date, target_email=None, export_format=None, output_file=None):
        """
        Generate daily time tracking report
        
        Args:
            start_date: Start date (datetime object)
            end_date: End date (datetime object)
            target_email: Optional email of user to query (defaults to current user)
        """
        # Get current user for authentication
        current_user = self.get_current_user()
        print(f"Logged in as: {current_user.get('displayName')} ({current_user.get('emailAddress')})")
        
        # Determine target user
        if target_email:
            print(f"Fetching time logs for: {target_email}")
            target_user = self.get_user_by_email(target_email)
            if not target_user:
                print(f"Error: Could not find user with email '{target_email}'")
                sys.exit(1)
            target_account_id = target_user.get('accountId')
            target_display_name = target_user.get('displayName')
            print(f"Found user: {target_display_name}")
        else:
            target_account_id = self.account_id
            target_display_name = current_user.get('displayName')
        
        print(f"\nFetching time logs from {start_date.date()} to {end_date.date()}...\n")
        
        # Calculate timestamp for API query (fetch worklogs from a bit before start_date)
        since_timestamp = int((start_date - timedelta(days=7)).timestamp() * 1000)
        
        # Get updated worklogs
        print("Fetching worklogs...")
        worklog_updates = self.get_worklogs_updated_since(since_timestamp)
        worklog_ids = [w.get('worklogId') for w in worklog_updates]
        
        print(f"Found {len(worklog_ids)} worklogs, fetching details...")
        
        # Get detailed worklog information
        worklogs = self.get_worklog_details(worklog_ids)
        
        # Filter by target user and date range
        filtered_worklogs = []
        for worklog in worklogs:
            author = worklog.get('author', {})
            if author.get('accountId') != target_account_id:
                continue
                
            # Parse work date (started field)
            started_str = worklog.get('started')
            if not started_str:
                continue
                
            work_date = date_parser.parse(started_str)
            
            # Check if within date range (compare timezone-naive datetimes)
            work_date_naive = work_date.replace(tzinfo=None)
            if start_date <= work_date_naive <= end_date:
                filtered_worklogs.append(worklog)
        
        print(f"Found {len(filtered_worklogs)} worklogs by {target_display_name} in the date range\n")
        
        # First pass: collect all unique issue keys/IDs
        unique_issue_keys = set()
        for worklog in filtered_worklogs:
            self_link = worklog.get('self', '')
            issue_id = worklog.get('issueId')
            issue_key_or_id = self_link.split('/issue/')[1].split('/')[0] if '/issue/' in self_link else issue_id
            unique_issue_keys.add(str(issue_key_or_id))
        
        # Bulk fetch all issue details at once (much faster!)
        print(f"Fetching details for {len(unique_issue_keys)} unique issues...")
        issue_cache = self.get_issues_bulk(list(unique_issue_keys))
        
        # Organize by day and issue, storing worklog entries with comments
        daily_logs = defaultdict(lambda: defaultdict(list))
        
        for worklog in filtered_worklogs:
            work_date = date_parser.parse(worklog.get('started')).date()
            issue_id = worklog.get('issueId')
            time_spent_seconds = worklog.get('timeSpentSeconds', 0)
            hours = time_spent_seconds / 3600
            
            # Get worklog comment/description (can be string or dict with 'content')
            comment_raw = worklog.get('comment', '')
            if isinstance(comment_raw, dict):
                # New format: ADF (Atlassian Document Format)
                # Extract text from all content blocks (paragraphs, lists, etc.)
                comment = self._extract_text_from_adf(comment_raw)
            elif isinstance(comment_raw, str):
                comment = comment_raw
            else:
                comment = ''
            
            # Get issue key from the worklog's self link
            self_link = worklog.get('self', '')
            issue_key_or_id = self_link.split('/issue/')[1].split('/')[0] if '/issue/' in self_link else issue_id
            
            # Look up issue details from the bulk-fetched cache
            # Cache is keyed by both ID and key, so direct lookup works
            issue_details = issue_cache.get(str(issue_key_or_id))
            
            # If not found in cache (shouldn't happen, but fallback just in case)
            if not issue_details:
                issue_details = self.get_issue_details(issue_key_or_id)
                issue_cache[str(issue_key_or_id)] = issue_details
                issue_cache[issue_details.get('key', issue_key_or_id)] = issue_details
            
            actual_issue_key = issue_details.get('key', str(issue_key_or_id))
            
            # Store worklog entry with hours and comment
            daily_logs[work_date][actual_issue_key].append({
                'hours': hours,
                'comment': comment
            })
        
        # Generate and print report
        report_lines = []
        report_lines.append("=" * 80)
        report_lines.append(f"DAILY TIME TRACKING REPORT - {target_display_name}")
        report_lines.append("=" * 80)
        
        if not daily_logs:
            msg = "\nNo time logs found for the specified date range."
            print(msg)
            return
        
        grand_total = 0
        
        for date in sorted(daily_logs.keys()):
            day_name = date.strftime('%A')
            report_lines.append(f"\n{day_name}, {date}")
            report_lines.append("-" * 80)
            
            day_total = 0
            for issue_key in sorted(daily_logs[date].keys()):
                worklog_entries = daily_logs[date][issue_key]
                total_hours = sum(entry['hours'] for entry in worklog_entries)
                issue_info = issue_cache.get(issue_key, {})
                summary = issue_info.get('summary', 'Unknown')
                
                report_lines.append(f"  {issue_key}: {total_hours:.2f}h - {summary}")
                
                # Display worklog comments if they exist
                for entry in worklog_entries:
                    if entry['comment']:
                        comment_text = entry['comment'].strip()
                        
                        # Check if comment contains bullet list (separated by "; ")
                        if '; •' in comment_text:
                            # Split bullet points and show on separate lines
                            report_lines.append(f"    └─ {entry['hours']:.2f}h:")
                            bullet_items = comment_text.split('; ')
                            for item in bullet_items:
                                item = item.strip()
                                if item:
                                    report_lines.append(f"       {item}")
                        else:
                            # Single line comment
                            if len(comment_text) > 100:
                                comment_text = comment_text[:97] + "..."
                            report_lines.append(f"    └─ {entry['hours']:.2f}h: {comment_text}")
                
                day_total += total_hours
            
            report_lines.append(f"\n  Daily Total: {day_total:.2f}h")
            grand_total += day_total
        
        report_lines.append("\n" + "=" * 80)
        report_lines.append(f"GRAND TOTAL: {grand_total:.2f}h")
        report_lines.append("=" * 80)
        
        # Print to console
        for line in report_lines:
            print(line)
        
        # Export if requested
        if export_format:
            # Create out/ directory if it doesn't exist
            output_dir = 'out'
            os.makedirs(output_dir, exist_ok=True)
            
            # Auto-generate filename if not provided
            if not output_file:
                # Sanitize user name for filename (remove spaces, special chars)
                safe_username = target_display_name.replace(' ', '_').replace('@', '_at_')
                safe_username = ''.join(c for c in safe_username if c.isalnum() or c in ('_', '-'))
                
                # Format: out/username_YYYY-MM-DD_to_YYYY-MM-DD.ext
                start_str = start_date.strftime('%Y-%m-%d')
                end_str = end_date.strftime('%Y-%m-%d')
                filename = f"{safe_username}_{start_str}_to_{end_str}.{export_format}"
                output_file = os.path.join(output_dir, filename)
                print(f"\n📄 Auto-generated filename: {output_file}")
            else:
                # If user specified filename without directory, put it in out/
                if not os.path.dirname(output_file):
                    output_file = os.path.join(output_dir, output_file)
            
            if export_format == 'csv':
                self.export_to_csv(daily_logs, issue_cache, output_file, target_display_name)
            elif export_format == 'json':
                self.export_to_json(daily_logs, issue_cache, output_file, target_display_name, start_date, end_date)
            elif export_format == 'txt':
                report_text = '\n'.join(report_lines)
                self.export_to_text(output_file, report_text)


def main():
    parser = argparse.ArgumentParser(description='Generate Jira time tracking report')
    parser.add_argument('--jira-url', required=False, 
                       help='Jira instance URL (e.g., https://yourcompany.atlassian.net)')
    parser.add_argument('--email', required=False,
                       help='Your Jira account email')
    parser.add_argument('--api-token', required=False,
                       help='Your Jira API token')
    parser.add_argument('--start-date', required=True,
                       help='Start date (YYYY-MM-DD)')
    parser.add_argument('--end-date', required=True,
                       help='End date (YYYY-MM-DD)')
    parser.add_argument('--user-email', required=False,
                       help='Email of user to query (defaults to your account)')
    parser.add_argument('--export', required=False, choices=['csv', 'json', 'txt'],
                       help='Export format (csv, json, or txt)')
    parser.add_argument('--output', required=False,
                       help='Output file path for export')
    
    args = parser.parse_args()
    
    # Get credentials from args, environment variables, or prompt
    # Priority: 1. Command line args, 2. Environment variables, 3. User input
    jira_url = args.jira_url or os.environ.get('JIRA_URL')
    if not jira_url:
        jira_url = input('Enter your Jira URL (e.g., https://yourcompany.atlassian.net): ').strip()
    
    email = args.email or os.environ.get('JIRA_EMAIL')
    if not email:
        email = input('Enter your Jira email: ').strip()
    
    api_token = args.api_token or os.environ.get('JIRA_API_TOKEN')
    if not api_token:
        print('\nGenerate an API token at: https://id.atlassian.com/manage-profile/security/api-tokens')
        api_token = input('Enter your Jira API token: ').strip()
    
    # Parse dates
    try:
        start_date = datetime.strptime(args.start_date, '%Y-%m-%d')
        end_date = datetime.strptime(args.end_date, '%Y-%m-%d')
        # Set end date to end of day
        end_date = end_date.replace(hour=23, minute=59, second=59)
    except ValueError as e:
        print(f"Error parsing dates: {e}")
        sys.exit(1)
    
    # Generate report
    reporter = JiraTimeReporter(jira_url, email, api_token)
    reporter.generate_report(start_date, end_date, target_email=args.user_email, 
                           export_format=args.export, output_file=args.output)


if __name__ == '__main__':
    main()
