# Direct Gemini Code Review

A standalone code review system that uses Google's Gemini AI to review GitHub Pull Requests and post inline comments directly to GitHub - bypassing PR-Agent to use your custom review format and guidelines.

## Overview

This tool:
- ✅ Fetches PR diffs from GitHub
- ✅ Analyzes code using Gemini AI with your custom guidelines
- ✅ Posts inline comments at the exact correct lines
- ✅ Auto-corrects line numbers using validation layer
- ✅ Supports dry-run mode for testing without posting
- ✅ Automatically sets review status (REQUEST_CHANGES vs COMMENT) based on severity

## Features

### 🎯 Accurate Line Positioning
- Uses GitHub's `line` + `side` API for exact placement
- Validates line numbers against diff content
- Auto-corrects Gemini's mistakes by searching for quoted code snippets
- Typically achieves exact or ±1 line accuracy

### 🔍 Smart Validation Layer
When Gemini provides a line number, the system:
1. Extracts the code snippet Gemini quoted
2. Verifies it actually exists at the claimed line
3. If mismatch detected, searches ±10 lines for the best match
4. Auto-corrects and reports the correction

Example:
```
⚠ Line 108 mismatch in src/file.tsx
  Gemini quoted: 'return () => {'
  Actually at L108: '}, timeout);'
  Searching nearby lines...
  ✓ Found at L115 (offset +7, score 99.3): correcting line number
```

### 🧪 Dry-Run Mode
Test reviews without posting to GitHub:
```bash
make review-direct \
  PR_URL=https://github.com/owner/repo/pull/123 \
  GUIDELINES_FILE=~/prompts/pr_review.txt \
  DRY_RUN=true
```

Shows exactly what would be posted:
```
WOULD POST 3 COMMENTS:
1. [HIGH] src/file.tsx:L115 (auto-corrected from L108)
   Side: RIGHT (new file)
   **[HIGH]** Missing timer cleanup...
```

## Installation

### Prerequisites
1. **GitHub CLI** - Install from https://cli.github.com/
   ```bash
   brew install gh
   gh auth login
   ```

2. **Python 3.12** with virtual environment
   ```bash
   python3.12 -m venv venv
   source venv/bin/activate
   pip install google-generativeai
   ```

3. **Gemini API Key** - Get from https://aistudio.google.com/app/apikey
   ```bash
   export GEMINI_API_KEY="your-key-here"
   ```

## Usage

### Basic Usage

**Dry-run (test without posting):**
```bash
make review-direct \
  PR_URL=https://github.com/owner/repo/pull/123 \
  GUIDELINES_FILE=~/prompts/pr_review.txt \
  DRY_RUN=true
```

**Post review to GitHub:**
```bash
make review-direct \
  PR_URL=https://github.com/owner/repo/pull/123 \
  GUIDELINES_FILE=~/prompts/pr_review.txt \
  PUBLISH_TO_GITHUB=true
```

**Just generate review (save to file only):**
```bash
make review-direct \
  PR_URL=https://github.com/owner/repo/pull/123 \
  GUIDELINES_FILE=~/prompts/pr_review.txt
```

### Advanced Options

**Change Gemini model:**
```bash
make review-direct \
  PR_URL=https://github.com/owner/repo/pull/123 \
  GEMINI_MODEL=gemini/gemini-2.0-flash-exp \
  PUBLISH_TO_GITHUB=true
```

**Specify output file:**
```bash
make review-direct \
  PR_URL=https://github.com/owner/repo/pull/123 \
  OUTPUT_FILE=my_review.txt \
  DRY_RUN=true
```

### Direct Python Script Usage

```bash
python3 direct_gemini_review.py \
  --pr-url https://github.com/owner/repo/pull/123 \
  --model gemini/gemini-2.0-flash-exp \
  --guidelines ~/prompts/pr_review.txt \
  --output review.txt \
  --dry-run
```

**Options:**
- `--pr-url` - GitHub PR URL (required)
- `--model` - Gemini model (default: gemini-3-flash-preview)
- `--guidelines` - Path to custom review guidelines file
- `--output` - Output file for review results (default: review_output.txt)
- `--publish` - Post review to GitHub
- `--dry-run` - Show preview without posting
- `--skip-files` - Skip fetching full file contents (faster, diff-only mode)

## Custom Review Guidelines

Create a file with your custom review format and guidelines. Example structure:

```markdown
**Comment Format (strict)**
---------------------------

Output **only** a single Markdown section with this exact structure:
```
### Code Review (ordered by severity)

- [CRITICAL] path/to/file.ext:L123 `exact code from diff` --- <summary>

  Why: <1 short sentence>

  Fix: <1 short sentence>

- [HIGH] path/to/file.ext:L45 `code snippet` --- <summary>

  Why: <1 sentence>

  Fix: <1 sentence>
```

**🚨 CRITICAL FORMAT REQUIREMENTS 🚨**
1. **ALWAYS include code snippet in backticks** - Used for validation!
2. **The code snippet MUST be the exact text from the diff**
3. **The code snippet should be short** - 5-15 characters ideal

**Line Number Extraction:**
- Find `@@` hunk header: `@@ -old +NEW_START,count @@`
- Count from NEW_START
- Count lines with `+` or ` ` (space) prefix
- Skip lines with `-` prefix (deleted lines)
- Verify by manually counting line-by-line
```

See `~/prompts/pr_review.txt` for a complete example with detailed instructions.

## How It Works

### Architecture

```
┌─────────────────┐
│   GitHub PR     │
│   (via gh CLI)  │
└────────┬────────┘
         │ Fetch diff
         ▼
┌─────────────────────────┐
│  direct_gemini_review.py│
│                         │
│  1. Parse diff          │
│  2. Build prompt        │
│  3. Call Gemini         │
└────────┬────────────────┘
         │ Review text
         ▼
┌─────────────────────────┐
│  Validation Layer       │
│                         │
│  - Parse comments       │
│  - Extract code snippets│
│  - Validate line numbers│
│  - Auto-correct errors  │
└────────┬────────────────┘
         │ Validated comments
         ▼
┌─────────────────────────┐
│  GitHub PR Review API   │
│  (via gh api)           │
│                         │
│  - Post inline comments │
│  - Set review status    │
└─────────────────────────┘
```

### Line Number Validation Algorithm

1. **Parse Gemini's output** - Extract file path, line number, and code snippet
2. **Build diff content map** - Map line numbers to actual code from diff
3. **Validate quoted code** - Check if code snippet matches the line
4. **Auto-correct if needed**:
   - Search ±10 lines for the quoted code
   - Score matches (exact = 100, substring = 60-100)
   - Prefer closer lines
   - Use best match

### Review Decision Logic

Automatically sets review status based on severity:

**REQUEST_CHANGES** if any:
- CRITICAL issues found
- HIGH priority issues found

**COMMENT** otherwise:
- Only MEDIUM or LOW issues
- Or no issues at all

**Special handling:**
- If posting to your own PR, REQUEST_CHANGES fails → automatically retries with COMMENT

## Output Examples

### Dry-Run Output

```
================================================================================
DRY RUN - Preview of what would be posted to PR #488
================================================================================

Parsing diff positions for accurate comment placement...

================================================================================
WOULD POST 3 COMMENTS:
================================================================================

1. [HIGH] src/sockets/utils/useVehicleDataHandler.tsx:L115 (auto-corrected from L108)
   Side: RIGHT (new file)
   **[HIGH]** Missing timer cleanup on unmount

**Why:** The `videoProfileTimerRef` interval is not cle...

2. [MEDIUM] component_tests/mocks/station_communicator.py:L444 (auto-corrected from L443)
   Side: RIGHT (new file)
   **[MEDIUM]** Incorrect return type hint

**Why:** The function `send_gps_data` does not return a val...

================================================================================
Review event: REQUEST_CHANGES
================================================================================

✓ DRY RUN COMPLETE - No comments were actually posted
  To post for real, use --publish instead of --dry-run
```

### Validation Output

```
================================================================================
Validating line numbers against diff content...
================================================================================

⚠ Line 108 mismatch in src/sockets/utils/useVehicleDataHandler.tsx
  Gemini quoted: 'return () => {'
  Actually at L108: '}, videoProfileChangeTimeoutMs);'
  Searching nearby lines...
  ✓ Found at L115 (offset +7, score 99.3): correcting line number

✓ Line 34 validated: const { handleResponse: handleModeResponse } = use
✓ Line 444 validated: ) -> List[ServerToStation]:
```

### GitHub PR Comments

Comments appear as inline PR review comments:

```
[HIGH] Missing timer cleanup on unmount

Why: The videoProfileTimerRef interval is not cleared when the
component unmounts, leading to memory leaks and unsafe state updates.

Fix: Add clearVideoProfileTimer(); inside the cleanup function.

Generated by Gemini AI Code Review
```

## Configuration

### Environment Variables

```bash
# Required
export GEMINI_API_KEY="your-key-here"

# Optional
export GEMINI_MODEL="gemini/gemini-2.0-flash-exp"
```

### Makefile Variables

```makefile
GEMINI_MODEL ?= gemini/gemini-3-flash-preview
GUIDELINES_FILE ?= ~/prompts/pr_review.txt
PUBLISH_TO_GITHUB ?= false
DRY_RUN ?= false
OUTPUT_FILE ?= review_output.txt
```

Override when running:
```bash
make review-direct \
  GEMINI_MODEL=gemini/gemini-2.0-flash-exp \
  OUTPUT_FILE=custom_review.txt \
  PR_URL=https://github.com/owner/repo/pull/123
```

## Troubleshooting

### "No comments found in review to post"

**Cause:** Gemini's output doesn't match expected format

**Solution:**
1. Check review guidelines file format
2. Verify Gemini output in `review_output.txt`
3. Ensure comments follow exact format: `- [SEVERITY] file:L123 \`code\` --- summary`

### "Could not get PR commit ID"

**Cause:** GitHub CLI not authenticated or no access to repo

**Solution:**
```bash
gh auth login
gh auth status
```

### "Line X not found in diff, skipping"

**Cause:** Gemini referenced a line not changed in the PR

**Solution:**
- This is expected - only lines in the diff can receive comments
- The comment will be skipped (Gemini shouldn't comment on unchanged lines)

### Comments appear at wrong lines

**Cause:** Line number validation failed or Gemini severely miscounted

**Check:**
1. Review validation output - were corrections applied?
2. Check if code snippet quoted by Gemini actually exists in diff
3. Try with `DRY_RUN=true` to see what would be posted

**Solution:**
- The validation layer should catch most errors
- If validation fails, improve the review guidelines to be more explicit
- Check `review_output.txt` to see what Gemini actually output

## Comparison: Direct Gemini Review vs PR-Agent

| Feature | Direct Gemini Review | PR-Agent |
|---------|---------------------|----------|
| Custom format | ✅ Full control | ❌ Fixed YAML format |
| Line accuracy | ✅ Exact (with validation) | ⚠️ Sometimes inaccurate |
| Gemini support | ✅ Native | ⚠️ Via LiteLLM wrapper |
| Dry-run mode | ✅ Built-in | ❌ Not available |
| Setup complexity | ✅ Simple | ⚠️ Complex config |
| Custom guidelines | ✅ Markdown file | ⚠️ TOML config |
| Validation layer | ✅ Auto-corrects errors | ❌ No validation |

## Files

- `direct_gemini_review.py` - Main review script
- `Makefile` - Build automation with `review-direct` target
- `~/prompts/pr_review.txt` - Custom review guidelines (example)
- `review_output.txt` - Generated review output (default)

## Best Practices

### 1. Always Test with Dry-Run First
```bash
# Test first
make review-direct PR_URL=... DRY_RUN=true

# Then publish
make review-direct PR_URL=... PUBLISH_TO_GITHUB=true
```

### 2. Keep Guidelines Explicit
- Be very specific about line number extraction
- Require code snippets in backticks for validation
- Provide examples of correct format

### 3. Monitor Validation Output
- Check how many corrections were applied
- If >50% need correction, improve guidelines
- Look for patterns in Gemini's mistakes

### 4. Use Appropriate Severity Levels
- CRITICAL: Security, data loss, crashes, broken build
- HIGH: Bugs, memory leaks, race conditions
- MEDIUM: Code quality, maintainability, minor bugs
- LOW: Nitpicks, style (usually filtered out)

### 5. Limit Review Scope
Set in guidelines:
```markdown
- Max 15 comments total
- No "low" items unless they impact correctness
- Focus on changes in this PR, not pre-existing issues
```

## License

Part of the pr-agent project.

## Credits

Built on top of:
- Google Gemini AI
- GitHub CLI (`gh`)
- PR-Agent (for inspiration and infrastructure)
