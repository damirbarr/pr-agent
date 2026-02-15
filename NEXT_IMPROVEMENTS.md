# Next Improvements Needed

## 1. Smart Repo Exploration (Instead of Dumping Context)

### Current Problem
`direct_gemini_review.py` fetches **entire files** and dumps them in the prompt:
- ❌ Wastes tokens (Gemini sees 10 full files even if it only needs 1 function)
- ❌ Hits context limits on large PRs
- ❌ Not how humans review code

### Better Approach: Tool-Based Exploration (Like Claude Code)

Give Gemini **tools to explore**, not full context:

```python
Tools available to Gemini:
- grep_repo(pattern, file_pattern) - Search codebase
- read_file(path, start_line, end_line) - Read specific sections
- find_definition(symbol) - Find where something is defined
- list_files(directory) - Explore structure
```

**How it works:**
1. Gemini sees the diff
2. Gemini: "I need to check if `IV4l2LoopbackCtl` has the method"
3. **Tool call**: `find_definition("IV4l2LoopbackCtl")`
4. Script runs grep, returns results
5. Gemini: "OK, found it at line 45, no issue"

### Benefits
- ✅ Uses tokens efficiently (only fetches what's needed)
- ✅ Can explore iteratively
- ✅ Scales to large repos
- ✅ More like how humans review

### Implementation Options

**Option A: Use Gemini Function Calling** (Recommended)
```python
tools = [
    {
        "name": "search_codebase",
        "description": "Search for pattern in codebase",
        "parameters": {
            "type": "object",
            "properties": {
                "pattern": {"type": "string"},
                "file_pattern": {"type": "string"}
            }
        }
    },
    # ... more tools
]

model = genai.GenerativeModel(model_name, tools=tools)
```

**Option B: Text-based tool requests** (quick POC - see `smart_gemini_review.py`)
- Gemini writes `TOOL_REQUEST: grep("pattern")`
- Script parses and executes
- Returns results

### Files
- `smart_gemini_review.py` - Proof of concept with text-based tools
- TODO: Implement with proper Gemini function calling

---

## 2. Comment Alignment Issue

### The Problem

Comments appear at **wrong lines** in GitHub:

![image](https://github.com/user-attachments/assets/...)

Expected: Comment at line 88 (where the issue is)
Actual: Comment appears elsewhere

### Root Cause

Your review format: `src/file.cpp:L86`
- This is the **absolute line number in the file**
- But GitHub API needs **position in the diff**

**Diff format:**
```diff
@@ -86,6 +88,7 @@ void Function() {
```
- Old file: line 86
- New file: line 88
- **GitHub needs the position (line 3 in the diff chunk)**

### Current Code (Wrong)
```python
api_comments.append({
    "path": comment['file'],
    "line": comment['start_line'],  # ← This is absolute line number!
    "body": body
})
```

### What's Needed

Map absolute line numbers → diff positions:

```python
def get_diff_position(file_path, line_number, diff_text):
    """
    Convert absolute line number to position in diff.

    GitHub API needs position (1-indexed line in diff),
    not absolute line number in file.
    """
    # Parse diff hunks for this file
    # Find which hunk contains this line number
    # Return position within that hunk
    pass
```

### GitHub API Actually Wants

```json
{
  "path": "src/file.cpp",
  "position": 5,  // ← Line 5 in the DIFF, not line 88 in the FILE
  "body": "Review comment"
}
```

### Fix Required

1. Parse the diff to build a mapping: `{file: {line_number: diff_position}}`
2. When posting comments, convert line numbers to positions
3. If line number isn't in diff (not changed), use `line` instead of `position` (GitHub allows this for unchanged lines nearby)

### Reference
- GitHub API docs: https://docs.github.com/en/rest/pulls/reviews#create-a-review-for-a-pull-request
- `position` vs `line`: position is in diff, line is in file (only works for certain cases)

---

## Priority

1. **HIGH**: Fix comment alignment (blocking - comments are posted wrong)
2. **MEDIUM**: Add smart repo exploration (quality - reduces false positives)

## Next Steps

### For Comment Alignment Fix:

```python
def parse_diff_positions(diff_text):
    """
    Parse diff and create mapping of {file: {line_num: position}}.

    Example diff:
    diff --git a/src/file.cpp b/src/file.cpp
    @@ -86,6 +88,7 @@ void Function() {
     line 86 content
     line 87 content
    +line 88 new content  ← Position 3 in this hunk

    Returns: {"src/file.cpp": {88: 3}}
    """
    positions = {}
    # Parse diff hunks...
    return positions
```

### For Smart Exploration:

See `smart_gemini_review.py` for POC, but should use Gemini's native function calling:
https://ai.google.dev/gemini-api/docs/function-calling

---

## Files to Update

- `direct_gemini_review.py` - Add `parse_diff_positions()`, use in `post_review_to_github()`
- `smart_gemini_review.py` - Evolve POC into production using Gemini function calling
- `Makefile` - Add targets for smart review
