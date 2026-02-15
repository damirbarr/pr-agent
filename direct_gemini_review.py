#!/usr/bin/env python3
"""
Direct Gemini code review script that bypasses PR-Agent and uses your exact format.
This script calls Gemini directly with your custom review guidelines.
"""
import argparse
import os
import sys
import tempfile
import subprocess
from pathlib import Path
import json
import re

try:
    import google.generativeai as genai
except ImportError:
    print("Error: google-generativeai is not installed", file=sys.stderr)
    print("Install with: pip install google-generativeai", file=sys.stderr)
    sys.exit(1)


def clone_standards_repo(repo_url, target_dir):
    """Clone a repository containing coding standards."""
    print(f"Cloning standards repository: {repo_url}")
    try:
        subprocess.run(
            ["git", "clone", "--depth", "1", repo_url, target_dir],
            check=True,
            capture_output=True,
            text=True
        )
        print(f"✓ Standards repository cloned to {target_dir}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"✗ Failed to clone repository: {e.stderr}", file=sys.stderr)
        return False


def load_markdown_files(directory):
    """Load all markdown files from a directory and combine them."""
    md_files = list(Path(directory).rglob("*.md"))
    if not md_files:
        return ""

    content = []
    content.append("# Coding Standards from Repository\n")

    for md_file in md_files:
        try:
            with open(md_file, 'r', encoding='utf-8') as f:
                file_content = f.read()
                content.append(f"\n## From: {md_file.name}\n")
                content.append(file_content)
        except Exception as e:
            print(f"Warning: Could not read {md_file}: {e}", file=sys.stderr)

    return "\n".join(content)


def load_guidelines_file(filepath):
    """Load code review guidelines from a file."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        print(f"✓ Loaded guidelines from {filepath}")
        return content
    except Exception as e:
        print(f"✗ Failed to load guidelines: {e}", file=sys.stderr)
        return ""


def get_pr_info(pr_url):
    """Extract owner, repo, pr_number from PR URL."""
    parts = pr_url.rstrip('/').split('/')
    if 'github.com' not in pr_url or 'pull' not in parts:
        return None, None, None

    try:
        owner = parts[-4]
        repo = parts[-3]
        pr_number = parts[-1]
        return owner, repo, pr_number
    except:
        return None, None, None


def get_pr_diff(pr_url):
    """Fetch PR diff from GitHub."""
    owner, repo, pr_number = get_pr_info(pr_url)
    if not owner:
        print(f"Invalid GitHub PR URL: {pr_url}", file=sys.stderr)
        return None

    try:
        # Use gh CLI to get PR diff
        result = subprocess.run(
            ["gh", "pr", "diff", pr_number, "-R", f"{owner}/{repo}"],
            capture_output=True,
            text=True,
            check=True
        )
        return result.stdout
    except subprocess.CalledProcessError as e:
        print(f"✗ Failed to fetch PR diff: {e.stderr}", file=sys.stderr)
        return None
    except Exception as e:
        print(f"✗ Error parsing PR URL: {e}", file=sys.stderr)
        return None


def get_changed_files(pr_url):
    """Get list of files changed in the PR."""
    owner, repo, pr_number = get_pr_info(pr_url)
    if not owner:
        return []

    try:
        result = subprocess.run(
            ["gh", "pr", "view", pr_number, "-R", f"{owner}/{repo}", "--json", "files"],
            capture_output=True,
            text=True,
            check=True
        )
        data = json.loads(result.stdout)
        return [f['path'] for f in data.get('files', [])]
    except Exception as e:
        print(f"Warning: Could not get changed files: {e}", file=sys.stderr)
        return []


def get_file_content_from_pr(pr_url, file_path):
    """Get the content of a file from the PR branch."""
    owner, repo, pr_number = get_pr_info(pr_url)
    if not owner:
        return None

    try:
        # Get PR info to find the head ref
        result = subprocess.run(
            ["gh", "pr", "view", pr_number, "-R", f"{owner}/{repo}", "--json", "headRefName"],
            capture_output=True,
            text=True,
            check=True
        )
        data = json.loads(result.stdout)
        branch = data.get('headRefName')

        if not branch:
            return None

        # Fetch file content from the branch
        result = subprocess.run(
            ["gh", "api", f"/repos/{owner}/{repo}/contents/{file_path}?ref={branch}"],
            capture_output=True,
            text=True,
            check=True
        )

        content_data = json.loads(result.stdout)
        if content_data.get('encoding') == 'base64':
            import base64
            content = base64.b64decode(content_data['content']).decode('utf-8')
            return content

        return None
    except Exception as e:
        print(f"Warning: Could not fetch {file_path}: {e}", file=sys.stderr)
        return None


def build_review_prompt(pr_url, diff, changed_files, standards_repo, coding_standard, guidelines_file, temp_dir):
    """Build the complete review prompt for Gemini.

    Note: pr_url is kept in signature but unused - we don't fetch full files anymore
    to prevent Gemini from getting confused about line numbers.
    """
    parts = []

    # Add custom guidelines if provided
    if guidelines_file:
        guidelines_content = load_guidelines_file(guidelines_file)
        if guidelines_content:
            parts.append(guidelines_content)
            parts.append("\n---\n")

    # Add standards repository
    if standards_repo:
        standards_dir = os.path.join(temp_dir, "standards")
        if clone_standards_repo(standards_repo, standards_dir):
            standards_content = load_markdown_files(standards_dir)
            if standards_content:
                parts.append("## Additional Coding Standards\n")
                parts.append(standards_content)
                parts.append("\n---\n")

    # Add coding standard reference
    if coding_standard:
        parts.append(f"\n## Coding Standard: {coding_standard}\n")
        parts.append(f"Ensure the code adheres to {coding_standard} guidelines.\n")
        parts.append("\n---\n")

    # DIFF COMES FIRST - This is what you're reviewing!
    parts.append("\n## Pull Request Diff to Review\n\n")
    parts.append("**THIS IS THE PRIMARY ARTIFACT TO REVIEW. ALL LINE NUMBERS MUST COME FROM THIS DIFF.**\n\n")
    parts.append("```diff\n")
    parts.append(diff)
    parts.append("\n```\n\n")

    # Add explicit instruction about line numbers IMMEDIATELY after showing the diff
    parts.append("\n## ⚠️ CRITICAL: How to Extract Line Numbers From The Diff\n\n")
    parts.append("**STEP-BY-STEP PROCESS for finding line numbers:**\n\n")

    parts.append("**Step 1: Find the hunk header**\n")
    parts.append("- Look for lines starting with `@@`\n")
    parts.append("- Example: `@@ -86,6 +88,7 @@` or `@@ -0,0 +1,75 @@`\n\n")

    parts.append("**Step 2: Extract the starting line number**\n")
    parts.append("- The number after `+` is the starting line in the NEW file\n")
    parts.append("- `@@ -86,6 +88,7 @@` → New file starts at line 88\n")
    parts.append("- `@@ -0,0 +1,75 @@` → New file starts at line 1\n\n")

    parts.append("**Step 3: Count lines in the hunk**\n")
    parts.append("- Start counting from the line number in step 2\n")
    parts.append("- Only count lines starting with `+` (added) or ` ` (space = context)\n")
    parts.append("- Do NOT count lines starting with `-` (deleted from old file)\n\n")

    parts.append("**Example:**\n")
    parts.append("```diff\n")
    parts.append("@@ -10,3 +50,5 @@              ← Start at line 50\n")
    parts.append(" context line                  ← Line 50 (space = context line)\n")
    parts.append("+new line                      ← Line 51 (+ = added line)\n")
    parts.append("-old line                      ← NOT a line (- = deleted, doesn't exist in new file)\n")
    parts.append(" context line                  ← Line 52 (space = context line)\n")
    parts.append("+another new line              ← Line 53 (+ = added line)\n")
    parts.append("```\n\n")

    parts.append("**Valid comments from above example:**\n")
    parts.append("- ✅ `src/file.ts:L50` - Context line, exists in diff\n")
    parts.append("- ✅ `src/file.ts:L51` - Added line, exists in diff\n")
    parts.append("- ✅ `src/file.ts:L52` - Context line, exists in diff\n")
    parts.append("- ✅ `src/file.ts:L53` - Added line, exists in diff\n")
    parts.append("- ❌ `src/file.ts:L100` - Does NOT appear in any @@ hunk\n\n")

    parts.append("**MANDATORY RULES:**\n")
    parts.append("1. 🚨 ONLY use line numbers that you extracted using the process above\n")
    parts.append("2. 🚨 NEVER count lines in the full file contents below (those are for context ONLY)\n")
    parts.append("3. 🚨 If a line doesn't appear in a diff hunk, you CANNOT comment on it with a line number\n")
    parts.append("4. 🚨 When in doubt, leave out the line number and just reference the file\n\n")
    parts.append("\n---\n")

    # DON'T provide full file contents - it confuses Gemini about line numbers
    # The diff has enough context, and if something is missing, Gemini can note it
    # without needing to see the full file
    if not changed_files or True:  # Disabled for now - causes line number confusion
        parts.append("\n## ⚠️ Important Note About Missing Context\n\n")
        parts.append("If you need to verify whether a type, function, or interface exists but it's not visible in the diff above:\n")
        parts.append("- DO NOT report it as missing with HIGH/CRITICAL severity\n")
        parts.append("- Instead, use MEDIUM severity and phrase it as: \"Verify that X is defined elsewhere in the codebase\"\n")
        parts.append("- Focus your review on the code changes that ARE visible in the diff\n\n")

    return "\n".join(parts)


def call_gemini(prompt, model="gemini-3-flash-preview"):
    """Call Gemini API with the review prompt."""
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_AI_STUDIO__GEMINI_API_KEY")

    if not api_key:
        print("✗ Error: GEMINI_API_KEY environment variable is not set", file=sys.stderr)
        print("Get your API key from: https://aistudio.google.com/apikey", file=sys.stderr)
        sys.exit(1)

    genai.configure(api_key=api_key)

    # Extract model name without gemini/ prefix if present
    model_name = model.replace("gemini/", "")

    print(f"\n{'='*80}")
    print(f"Calling Gemini ({model_name})...")
    print(f"{'='*80}\n")

    try:
        model_obj = genai.GenerativeModel(model_name)
        response = model_obj.generate_content(prompt)
        return response.text
    except Exception as e:
        print(f"✗ Error calling Gemini: {e}", file=sys.stderr)
        sys.exit(1)


def parse_review_comments(review_text):
    """
    Parse review text to extract individual comments with file paths and line numbers.
    Expected format from your guidelines:
    - [SEVERITY] path/to/file.ext:L123 `code snippet` --- summary
      Why: reason
      Fix: suggestion

    Returns list of dicts with: {severity, file, line, start_line, end_line, summary, why, fix, code_snippet}
    """
    comments = []

    # Pattern to match various formats Gemini might use:
    # - [SEVERITY] file.ext:L123 `code snippet` --- summary
    # - [SEVERITY] `file.ext:L123` `code snippet` --- summary (Gemini wraps in backticks)

    # Try pattern with backticks around file:line first
    pattern_with_backticks = r'^\-\s*\[(\w+)\]\s+`([^:]+):L?(\d+)(?:-L?(\d+))?`\s*`([^`]+)`\s*---\s*(.+)$'
    # Fallback to pattern without backticks around file but WITH code snippet
    pattern_no_backticks = r'^\-\s*\[(\w+)\]\s+([^:]+):L?(\d+)(?:-L?(\d+))?\s*`([^`]+)`\s*---\s*(.+)$'
    # Last resort: no code snippet at all
    pattern_no_code = r'^\-\s*\[(\w+)\]\s+([^:]+):L?(\d+)(?:-L?(\d+))?\s*---\s*(.+)$'

    lines = review_text.split('\n')
    i = 0

    while i < len(lines):
        line = lines[i].strip()
        # Try all three patterns
        match = re.match(pattern_with_backticks, line)
        code_snippet = None

        if match:
            severity = match.group(1)
            file_path = match.group(2).strip()
            start_line = int(match.group(3))
            end_line = int(match.group(4)) if match.group(4) else start_line
            code_snippet = match.group(5).strip()
            summary = match.group(6).strip()
        else:
            match = re.match(pattern_no_backticks, line)
            if match:
                severity = match.group(1)
                file_path = match.group(2).strip()
                start_line = int(match.group(3))
                end_line = int(match.group(4)) if match.group(4) else start_line
                code_snippet = match.group(5).strip()
                summary = match.group(6).strip()
            else:
                match = re.match(pattern_no_code, line)
                if match:
                    severity = match.group(1)
                    file_path = match.group(2).strip()
                    start_line = int(match.group(3))
                    end_line = int(match.group(4)) if match.group(4) else start_line
                    summary = match.group(5).strip()

        if match:
            # Look ahead for Why: and Fix: lines
            why = ""
            fix = ""
            i += 1

            # Skip empty lines and capture Why/Fix
            while i < len(lines):
                next_line = lines[i].strip()

                if not next_line:
                    i += 1
                    continue

                if next_line.startswith('Why:'):
                    why = next_line[4:].strip()
                    i += 1
                elif next_line.startswith('Fix:'):
                    fix = next_line[4:].strip()
                    i += 1
                elif next_line.startswith('- ['):
                    # Next comment starting, back up
                    break
                else:
                    # Could be continuation of Why/Fix
                    i += 1

            comments.append({
                'severity': severity,
                'file': file_path,
                'start_line': start_line,
                'end_line': end_line,
                'summary': summary,
                'why': why,
                'fix': fix,
                'code_snippet': code_snippet
            })
        else:
            i += 1

    return comments


def build_diff_line_content_map(diff_text):
    """
    Build a map of line numbers to their actual content from the diff.
    This allows us to validate that Gemini's quoted code actually exists at the claimed line.

    Returns: {file_path: {line_num: stripped_content}}
    """
    line_content = {}
    current_file = None
    new_line = 0
    in_hunk = False

    for line in diff_text.split('\n'):
        if line.startswith('diff --git'):
            match = re.search(r'b/(.+)$', line)
            if match:
                current_file = match.group(1).strip()
                line_content[current_file] = {}
            in_hunk = False

        elif line.startswith('@@'):
            match = re.search(r'@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@', line)
            if match:
                new_line = int(match.group(1))
                in_hunk = True

        elif in_hunk and current_file:
            if line.startswith('+'):
                # Added line - strip the + prefix and trailing whitespace
                content = line[1:].strip()
                line_content[current_file][new_line] = content
                new_line += 1
            elif line.startswith(' '):
                # Context line - strip the space prefix and trailing whitespace
                content = line[1:].strip()
                line_content[current_file][new_line] = content
                new_line += 1
            elif line.startswith('-'):
                # Deleted line - doesn't exist in new file
                pass
            elif not line.startswith('\\'):
                in_hunk = False

    return line_content


def validate_and_correct_line_numbers(comments, diff_text):
    """
    Validate that the code snippet Gemini quoted actually exists at the claimed line number.
    If not, search nearby lines (±5) and auto-correct.

    Returns: corrected comments list with validation warnings
    """
    line_content_map = build_diff_line_content_map(diff_text)
    corrected_comments = []

    for comment in comments:
        file_path = comment['file']
        claimed_line = comment['start_line']
        code_snippet = comment.get('code_snippet')

        if not code_snippet:
            # No code snippet to validate, trust Gemini's line number
            corrected_comments.append(comment)
            continue

        if file_path not in line_content_map:
            print(f"⚠ Warning: File {file_path} not found in diff, cannot validate line {claimed_line}")
            corrected_comments.append(comment)
            continue

        file_lines = line_content_map[file_path]
        code_snippet_stripped = code_snippet.strip()

        # Check if the claimed line has the quoted code
        actual_content = file_lines.get(claimed_line, "").strip()

        if code_snippet_stripped in actual_content or actual_content in code_snippet_stripped:
            # Perfect match!
            print(f"✓ Line {claimed_line} validated: {code_snippet_stripped[:50]}")
            corrected_comments.append(comment)
            continue

        # Not a match - search nearby lines (±10 lines)
        print(f"⚠ Line {claimed_line} mismatch in {file_path}")
        print(f"  Gemini quoted: '{code_snippet_stripped[:60]}'")
        print(f"  Actually at L{claimed_line}: '{actual_content[:60]}'")
        print(f"  Searching nearby lines...")

        found = False
        search_range = 10
        best_match_line = None
        best_match_score = 0

        for offset in range(-search_range, search_range + 1):
            if offset == 0:
                continue  # Already checked
            check_line = claimed_line + offset
            check_content = file_lines.get(check_line, "").strip()

            # Calculate match score (prefer exact matches, then substring matches)
            if check_content == code_snippet_stripped:
                score = 100  # Exact match
            elif code_snippet_stripped in check_content:
                score = 80 + len(code_snippet_stripped) / max(len(check_content), 1) * 20
            elif check_content in code_snippet_stripped:
                score = 60 + len(check_content) / max(len(code_snippet_stripped), 1) * 20
            else:
                score = 0

            # Prefer closer lines if scores are equal
            if score > 0:
                score -= abs(offset) * 0.1  # Small penalty for distance

            if score > best_match_score:
                best_match_score = score
                best_match_line = check_line

        if best_match_line is not None:
            offset = best_match_line - claimed_line
            print(f"  ✓ Found at L{best_match_line} (offset {offset:+d}, score {best_match_score:.1f}): correcting line number")
            comment['start_line'] = best_match_line
            comment['end_line'] = best_match_line
            comment['corrected'] = True
            comment['original_line'] = claimed_line
            corrected_comments.append(comment)
            found = True

        if not found:
            print(f"  ✗ Could not find quoted code within ±{search_range} lines")
            print(f"  ✗ Keeping original line {claimed_line} (may be incorrect!)")
            comment['validation_failed'] = True
            corrected_comments.append(comment)

    return corrected_comments


def parse_diff_positions(diff_text):
    """
    Parse diff to build mapping of absolute line numbers to diff positions.

    GitHub counts position as: continuous counter for ALL HUNKS in a file's diff!

    Diff format for stationSocketContainer.ts:
    diff --git a/src/app/stationSocketContainer.ts b/src/app/stationSocketContainer.ts
    @@ -9,10 +9,12 @@              ← Position 0 (first hunk header)
     import                          ← Position 1
    +import handleServerToStation    ← Position 2
     import OneOfMessageWrapper      ← Position 3
    +import config                   ← Position 4
    ... (positions continue incrementing)
    @@ -83,10 +85,17 @@             ← Position 13 (second hunk header)
     (blank)                         ← Position 14
     private subscriberHandler       ← Position 15
     if ('stationAdapter...          ← Position 16
    -handleStationAdapter...         ← Position 17 (deleted line)
    +if (config.rover...              ← Position 21 (line 88)

    Returns: {file_path: {absolute_line_num: diff_position}}
    """
    positions = {}
    current_file = None
    file_position = -1  # Position counter for ENTIRE file's diff (not reset per hunk!)
    new_line = 0  # Absolute line number in the new version of the file
    in_hunk = False

    for line in diff_text.split('\n'):
        # Track which file we're in
        if line.startswith('diff --git'):
            match = re.search(r'b/(.+)$', line)
            if match:
                current_file = match.group(1).strip()
                positions[current_file] = {}
                file_position = -1  # Reset position counter for new file
            in_hunk = False

        # Hunk header: start new hunk (but DON'T reset position counter!)
        elif line.startswith('@@'):
            # Format: @@ -old_start,old_count +new_start,new_count @@
            match = re.search(r'@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@', line)
            if match:
                new_line = int(match.group(1))
                file_position += 1  # @@ line itself counts as a position
                in_hunk = True

        # Hunk content lines
        elif in_hunk and current_file:
            file_position += 1  # Every line in hunk increments position

            if line.startswith('+'):
                # Added line - exists in new file
                if current_file in positions:
                    positions[current_file][new_line] = file_position
                new_line += 1
            elif line.startswith(' '):
                # Context line - exists in both old and new
                if current_file in positions:
                    positions[current_file][new_line] = file_position
                new_line += 1
            elif line.startswith('-'):
                # Deleted line - doesn't exist in new file, don't increment new_line
                # But position still increments (already done above)
                pass
            elif line.startswith('\\'):
                # "\ No newline at end of file" - doesn't count toward position
                file_position -= 1  # Undo the increment
            else:
                # End of hunk (empty line or new file header)
                in_hunk = False
                file_position -= 1  # Undo increment for non-hunk line

    return positions


def get_pr_commit_id(pr_url):
    """Get the latest commit ID from the PR."""
    parts = pr_url.rstrip('/').split('/')
    owner = parts[-4]
    repo = parts[-3]
    pr_number = parts[-1]

    try:
        result = subprocess.run(
            ["gh", "pr", "view", pr_number, "-R", f"{owner}/{repo}", "--json", "commits"],
            capture_output=True,
            text=True,
            check=True
        )
        data = json.loads(result.stdout)
        if data.get('commits'):
            # Get the last commit
            return data['commits'][-1]['oid']
        return None
    except Exception as e:
        print(f"Warning: Could not get commit ID: {e}", file=sys.stderr)
        return None


def show_dry_run_preview(pr_url, diff_text, comments_data):
    """
    Show what would be posted to GitHub without actually posting.
    This is for testing/validation purposes.
    """
    parts = pr_url.rstrip('/').split('/')
    owner = parts[-4]
    repo = parts[-3]
    pr_number = parts[-1]

    print(f"\n{'='*80}")
    print(f"DRY RUN - Preview of what would be posted to PR #{pr_number}")
    print(f"{'='*80}\n")

    if not comments_data:
        print("✗ No comments found in review")
        return

    # Parse diff to get position mappings (same as real posting)
    print("Parsing diff positions for accurate comment placement...")
    positions_map = parse_diff_positions(diff_text)

    # Build the review comments
    review_comments = []
    for comment in comments_data:
        file_path = comment['file']
        line_num = comment['start_line']

        # Verify line exists in diff
        if file_path not in positions_map or line_num not in positions_map[file_path]:
            print(f"⚠ Warning: {file_path}:L{line_num} not found in diff, comment will be skipped")
            continue

        # Build comment body
        body = f"**[{comment['severity']}]** {comment['summary']}\n\n"
        if comment['why']:
            body += f"**Why:** {comment['why']}\n\n"
        if comment['fix']:
            body += f"**Fix:** {comment['fix']}\n\n"
        body += "_Generated by Gemini AI Code Review_"

        review_comments.append({
            'path': file_path,
            'line': line_num,
            'side': 'RIGHT',
            'body': body,
            'severity': comment['severity']
        })

    if not review_comments:
        print("✗ No valid comments with positions found")
        return

    # Show what would be posted
    print(f"\n{'='*80}")
    print(f"WOULD POST {len(review_comments)} COMMENTS:")
    print(f"{'='*80}\n")

    for i, comment in enumerate(review_comments, 1):
        corrected = ""
        if 'corrected' in comments_data[i-1]:
            orig = comments_data[i-1].get('original_line')
            corrected = f" (auto-corrected from L{orig})"

        print(f"{i}. [{comment['severity']}] {comment['path']}:L{comment['line']}{corrected}")
        print(f"   Side: {comment['side']} (new file)")
        print(f"   {comment['body'][:100]}...")
        print()

    # Determine review status
    critical_count = sum(1 for c in comments_data if c['severity'] == 'CRITICAL')
    high_count = sum(1 for c in comments_data if c['severity'] == 'HIGH')

    if critical_count > 0 or high_count > 0:
        event = "REQUEST_CHANGES"
    else:
        event = "COMMENT"

    print(f"{'='*80}")
    print(f"Review event: {event}")
    print(f"{'='*80}\n")
    print("✓ DRY RUN COMPLETE - No comments were actually posted")
    print(f"  To post for real, use --publish instead of --dry-run\n")


def post_review_to_github(pr_url, diff_text, comments_data):
    """
    Post review comments to GitHub PR using gh CLI and GitHub API.
    Uses diff positions for proper comment alignment.
    """
    # Extract owner, repo, pr_number from URL
    parts = pr_url.rstrip('/').split('/')
    owner = parts[-4]
    repo = parts[-3]
    pr_number = parts[-1]

    print(f"\n{'='*80}")
    print(f"Posting review to GitHub PR #{pr_number}")
    print(f"{'='*80}\n")

    if not comments_data:
        print("✗ No comments found in review to post", file=sys.stderr)
        return False

    # Get commit ID for the review
    commit_id = get_pr_commit_id(pr_url)
    if not commit_id:
        print("✗ Could not get PR commit ID, cannot post inline comments", file=sys.stderr)
        return False

    # Parse diff to verify lines exist in diff
    print("Verifying lines exist in diff...")
    positions_map = parse_diff_positions(diff_text)

    # Build review with inline comments using GitHub API via gh
    # Format for gh api: array of {path, line, side, body}
    api_comments = []
    skipped = []

    for comment in comments_data:
        body = f"**[{comment['severity']}]** {comment['summary']}\n\n"
        if comment['why']:
            body += f"**Why:** {comment['why']}\n\n"
        if comment['fix']:
            body += f"**Fix:** {comment['fix']}\n\n"
        body += f"\n_Generated by Gemini AI Code Review_"

        # Use line number directly (RIGHT side = new file)
        file_path = comment['file']
        line_num = comment['start_line']

        # Verify line exists in diff
        if file_path in positions_map and line_num in positions_map[file_path]:
            print(f"  Posting comment on {file_path}:L{line_num} (RIGHT side)")
            api_comments.append({
                "path": file_path,
                "line": line_num,
                "side": "RIGHT",
                "body": body
            })
        else:
            # Line not in diff - skip
            skipped.append(f"{file_path}:L{line_num}")
            print(f"⚠ Warning: Line {line_num} in {file_path} not found in diff, skipping")

    if skipped:
        print(f"\nSkipped {len(skipped)} comments (lines not in diff):")
        for s in skipped[:5]:
            print(f"  - {s}")
        if len(skipped) > 5:
            print(f"  ... and {len(skipped) - 5} more")

    # Check if we have any comments to post
    if not api_comments:
        print("\n✗ No valid comments to post (all lines were outside the diff)", file=sys.stderr)
        return False

    # Determine review event based on severity
    critical_count = sum(1 for c in comments_data if c['severity'] == 'CRITICAL')
    high_count = sum(1 for c in comments_data if c['severity'] == 'HIGH')
    medium_count = sum(1 for c in comments_data if c['severity'] == 'MEDIUM')

    # Request changes if there are CRITICAL or HIGH issues
    if critical_count > 0 or high_count > 0:
        event = "REQUEST_CHANGES"

        # Generate summary
        issues = []
        if critical_count > 0:
            issues.append(f"{critical_count} critical issue{'s' if critical_count > 1 else ''}")
        if high_count > 0:
            issues.append(f"{high_count} high-priority issue{'s' if high_count > 1 else ''}")
        if medium_count > 0:
            issues.append(f"{medium_count} medium issue{'s' if medium_count > 1 else ''}")

        issues_str = ", ".join(issues)
        summary = f"Nice work! Please address {issues_str} before merging."
    else:
        event = "COMMENT"
        if medium_count > 0:
            summary = f"Looks good overall! Found {medium_count} medium-priority suggestion{'s' if medium_count > 1 else ''} for consideration."
        else:
            summary = "Looks good! A few minor suggestions for your consideration."

    # Create review with comments
    review_body = {
        "commit_id": commit_id,
        "event": event,
        "body": summary,
        "comments": api_comments
    }

    print(f"\nPreparing to post review with {len(api_comments)} comments...")
    print(f"Event: {event}")
    print(f"Summary: {summary}")
    print(f"Commit ID: {commit_id}")

    # Write JSON to temp file for gh api
    import tempfile
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(review_body, f, indent=2)
        temp_file = f.name

    # Debug: show the JSON being sent
    print(f"\nDEBUG: Review JSON:")
    print(json.dumps(review_body, indent=2))

    try:
        result = subprocess.run(
            [
                "gh", "api",
                f"/repos/{owner}/{repo}/pulls/{pr_number}/reviews",
                "--method", "POST",
                "--input", temp_file
            ],
            capture_output=True,
            text=True,
            check=True
        )
        print(f"\nDEBUG: API Response: {result.stdout}")

        print(f"\n{'='*80}")
        print(f"✓ Review posted to PR #{pr_number}")
        print(f"✓ Decision: {event}")
        print(f"✓ Summary: {summary}")
        print(f"✓ Posted {len(api_comments)} inline comments:")
        print(f"{'='*80}")
        for comment in comments_data:
            print(f"  [{comment['severity']}] {comment['file']}:L{comment['start_line']} - {comment['summary'][:60]}")
        print(f"{'='*80}\n")

        return True

    except subprocess.CalledProcessError as e:
        # Check if error is due to "can't request changes on own PR"
        if "Can not request changes on your own pull request" in e.stdout:
            print(f"\n⚠ Cannot REQUEST_CHANGES on your own PR, retrying with COMMENT...", file=sys.stderr)

            # Retry with COMMENT instead
            review_body["event"] = "COMMENT"
            review_body["body"] = f"⚠ **Would request changes but this is your own PR.**\n\n{summary}"

            with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
                json.dump(review_body, f, indent=2)
                temp_file2 = f.name

            try:
                result = subprocess.run(
                    [
                        "gh", "api",
                        f"/repos/{owner}/{repo}/pulls/{pr_number}/reviews",
                        "--method", "POST",
                        "--input", temp_file2
                    ],
                    capture_output=True,
                    text=True,
                    check=True
                )

                print(f"\n{'='*80}")
                print(f"✓ Review posted to PR #{pr_number} (as COMMENT)")
                print(f"✓ Summary: {review_body['body']}")
                print(f"✓ Posted {len(api_comments)} inline comments:")
                print(f"{'='*80}")
                for comment in comments_data:
                    print(f"  [{comment['severity']}] {comment['file']}:L{comment['start_line']} - {comment['summary'][:60]}")
                print(f"{'='*80}\n")

                return True
            except subprocess.CalledProcessError as e2:
                print(f"\n✗ Failed to post review even with COMMENT", file=sys.stderr)
                print(f"Error: {e2.stderr}", file=sys.stderr)
                return False
            finally:
                try:
                    os.unlink(temp_file2)
                except:
                    pass
        else:
            print(f"\n✗ Failed to post review via API", file=sys.stderr)
            print(f"Error: {e.stderr}", file=sys.stderr)
            if e.stdout:
                print(f"Response: {e.stdout}", file=sys.stderr)
            return False
    finally:
        # Clean up temp file
        try:
            os.unlink(temp_file)
        except:
            pass


def main():
    parser = argparse.ArgumentParser(
        description="Direct Gemini code review with custom format (bypasses PR-Agent)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic review with custom guidelines
  python direct_gemini_review.py --pr-url https://github.com/org/repo/pull/123 \\
      --guidelines ~/prompts/review.txt

  # With PEP 8 standard
  python direct_gemini_review.py --pr-url https://github.com/org/repo/pull/123 \\
      --standard "PEP 8" --guidelines ~/prompts/review.txt

  # With all options
  python direct_gemini_review.py --pr-url https://github.com/org/repo/pull/123 \\
      --standards-repo https://github.com/org/coding-standards \\
      --standard "PEP 8" \\
      --guidelines ~/prompts/review.txt \\
      --model gemini-2.5-pro
        """
    )

    parser.add_argument(
        "--pr-url",
        required=True,
        help="GitHub pull request URL to review"
    )

    parser.add_argument(
        "--standards-repo",
        help="Git repository URL containing markdown files with coding standards"
    )

    parser.add_argument(
        "--standard",
        help="Coding standard name (e.g., 'PEP 8', 'Google Style Guide')"
    )

    parser.add_argument(
        "--guidelines",
        help="Path to text file containing custom code review guidelines"
    )

    parser.add_argument(
        "--model",
        default="gemini-3-flash-preview",
        help="Gemini model to use (default: gemini-3-flash-preview)"
    )

    parser.add_argument(
        "--output",
        default="review_output.txt",
        help="Output file for review results (default: review_output.txt)"
    )

    parser.add_argument(
        "--publish",
        action="store_true",
        help="Post review comments directly to GitHub PR (requires gh CLI)"
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be posted without actually posting to GitHub (test mode)"
    )

    parser.add_argument(
        "--skip-files",
        action="store_true",
        help="Skip fetching full file contents (faster, but may have false positives)"
    )

    args = parser.parse_args()

    # Check for gh CLI
    try:
        subprocess.run(["gh", "--version"], capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("✗ Error: 'gh' (GitHub CLI) is not installed or not in PATH", file=sys.stderr)
        print("Install from: https://cli.github.com/", file=sys.stderr)
        sys.exit(1)

    print(f"{'='*80}")
    print(f"Direct Gemini Code Review")
    print(f"{'='*80}")
    print(f"PR URL: {args.pr_url}")
    print(f"Model: {args.model}")
    if args.guidelines:
        print(f"Guidelines: {args.guidelines}")
    if args.standard:
        print(f"Standard: {args.standard}")
    if args.standards_repo:
        print(f"Standards Repo: {args.standards_repo}")
    print(f"{'='*80}\n")

    # Fetch PR diff
    print("Fetching PR diff...")
    diff = get_pr_diff(args.pr_url)
    if not diff:
        print("✗ Failed to fetch PR diff", file=sys.stderr)
        sys.exit(1)
    print(f"✓ Fetched diff ({len(diff)} bytes)\n")

    # NEVER fetch full files - causes Gemini to use wrong line numbers
    # Gemini must ONLY use line numbers from the diff
    changed_files = []
    print("⚠ Full file fetching disabled to ensure accurate line numbers")
    print("  Gemini will only see the diff and must extract line numbers from @@ hunks\n")

    # Build prompt
    with tempfile.TemporaryDirectory() as temp_dir:
        prompt = build_review_prompt(
            args.pr_url,
            diff,
            changed_files,
            args.standards_repo,
            args.standard,
            args.guidelines,
            temp_dir
        )

    # Call Gemini
    review = call_gemini(prompt, args.model)

    # Display and save results
    print(f"\n{'='*80}")
    print("Review Results")
    print(f"{'='*80}\n")
    print(review)
    print(f"\n{'='*80}")

    # Save to file
    with open(args.output, 'w', encoding='utf-8') as f:
        f.write(review)

    print(f"\n✓ Review saved to: {args.output}")

    # Post to GitHub if requested, or show dry-run preview
    if args.publish or args.dry_run:
        print("\n")
        comments = parse_review_comments(review)
        if comments:
            print(f"Found {len(comments)} review comments to post")
            print("\n" + "="*80)
            print("Validating line numbers against diff content...")
            print("="*80 + "\n")
            comments = validate_and_correct_line_numbers(comments, diff)
            print("")

        if args.dry_run:
            show_dry_run_preview(args.pr_url, diff, comments)
        else:
            post_review_to_github(args.pr_url, diff, comments)


if __name__ == "__main__":
    main()
