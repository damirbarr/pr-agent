# Context-Aware Code Review

## The Problem You Had

Gemini was reporting **false positives** like:

> [CRITICAL] Missing IV4l2LoopbackCtl overload
>
> Why: The CtlAddDevice call with three arguments is not defined in the provided diff
>
> Fix: Ensure the IV4l2LoopbackCtl interface defines this method

**But the method WAS defined** - just not in the diff, it was elsewhere in the codebase!

## Why This Happened

The original script only sent the **diff** to Gemini:
- ❌ Gemini couldn't see the full file context
- ❌ It assumed anything not in the diff was missing
- ❌ Generated many false "missing definition" errors

## The Fix

Now the script **fetches full file contents** from the PR branch:

```
## Full File Contents (for context verification)

### File: src/interface.h
```cpp
class IV4l2LoopbackCtl {
  int CtlAddDevice(const std::string& label, int caps, int reuse_id); // ← Gemini can now see this!
};
```

### File: src/implementation.cpp
```cpp
// Full implementation here...
```

## Pull Request Diff
```diff
// Only the changes...
```
```

## How It Works Now

1. **Fetches changed files** list from the PR
2. **Downloads full content** of each changed file (up to 10 files)
3. **Adds explicit instructions**:
   ```
   IMPORTANT: Context Verification
   Before flagging something as missing:
   1. Check if it's defined in the FULL FILE CONTENT sections
   2. Only report if truly missing from the codebase
   3. If unsure, mark as MEDIUM
   4. DO NOT report just because it's not in the diff
   ```
4. **Provides full context** to Gemini before showing the diff

## Usage

Just use it normally - the context fetching is automatic:

```bash
make review-direct \
  PR_URL=https://github.com/ottopia-tech/station-communicator/pull/15 \
  GUIDELINES_FILE=~/prompts/review.txt \
  PUBLISH_TO_GITHUB=true
```

Output will show:
```
Fetching PR diff...
✓ Fetched diff (50000 bytes)

Fetching changed files for context...
✓ Found 8 changed files
  Will fetch full content for context verification
```

## Benefits

- ✅ **Fewer false positives** - Gemini sees the full picture
- ✅ **More accurate reviews** - Can verify if things truly exist
- ✅ **Better context** - Understands the full file structure
- ✅ **Automatic** - No extra flags needed, works out of the box

## Limitations

- **Token limits**: Only fetches up to 10 files to avoid exceeding Gemini's context window
- **Large files**: Very large files might be truncated
- **External dependencies**: Can't see definitions in other repos/packages

## Before vs After

### Before (Diff Only)
```
[CRITICAL] Missing function definition
Why: function X is not defined in diff
Fix: Add the definition
```
❌ **False positive** - function exists elsewhere in file

### After (Full Context)
```
[MEDIUM] Verify function signature
Why: function X takes 3 params here but might expect 2
Fix: Check if signature matches interface
```
✅ **Real issue** - spotted actual mismatch after seeing full context

## Technical Details

The script now:
1. Calls `gh pr view --json files` to get changed files
2. Calls `gh api /repos/{owner}/{repo}/contents/{path}?ref={branch}` for each file
3. Decodes base64 content
4. Includes in prompt before the diff
5. Adds explicit "don't report false positives" instructions

This drastically reduces false positives while maintaining the ability to catch real issues!
