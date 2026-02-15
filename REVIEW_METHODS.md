# Review Methods Comparison

## Three Ways to Review PRs

### 1. `make review` (PR-Agent)
**Uses:** PR-Agent's infrastructure with Gemini backend

```bash
make review PR_URL=https://github.com/org/repo/pull/123 \
  CODING_STANDARD="PEP 8"
```

**Pros:**
- ✅ Posts to GitHub automatically
- ✅ Integrates with PR-Agent ecosystem
- ✅ Supports auto-labeling, metrics, etc.

**Cons:**
- ❌ Forces YAML output format
- ❌ Ignores custom format guidelines
- ❌ Lots of debug logs

**When to use:** You want PR-Agent features and don't care about custom format

---

### 2. `make review-direct` (Direct Gemini)
**Uses:** Direct Gemini API with full file context

```bash
make review-direct PR_URL=https://github.com/org/repo/pull/123 \
  GUIDELINES_FILE=~/prompts/review.txt \
  PUBLISH_TO_GITHUB=true
```

**Pros:**
- ✅ Respects your exact custom format
- ✅ Clean output without logs
- ✅ Can post to GitHub with `PUBLISH_TO_GITHUB=true`
- ✅ Fetches full file contents for context

**Cons:**
- ❌ Dumps entire files (wastes tokens)
- ❌ False positives still possible
- ❌ Comment alignment bug (wrong lines)
- ❌ Hits token limits on large PRs

**When to use:** You need custom format and PR is small (<10 files)

---

### 3. `make review-smart` (Smart Exploration) ⭐ **RECOMMENDED**
**Uses:** Gemini with tool-based repo exploration

```bash
make review-smart PR_URL=https://github.com/org/repo/pull/123 \
  GUIDELINES_FILE=~/prompts/review.txt
```

**Pros:**
- ✅ Respects custom format
- ✅ Clones repo and gives Gemini tools to explore
- ✅ Only fetches what it needs (efficient)
- ✅ Fewer false positives
- ✅ Scales to large PRs
- ✅ Like Claude Code's approach

**Cons:**
- ⚠️ POC implementation (needs Gemini function calling)
- ❌ Doesn't post to GitHub yet (local only)
- ⚠️ Slower (clones repo, iterative exploration)

**When to use:** You want accurate reviews with custom format, especially for large PRs

---

## Quick Reference

| Feature | `review` | `review-direct` | `review-smart` |
|---------|----------|-----------------|----------------|
| Custom format | ❌ | ✅ | ✅ |
| Posts to GitHub | ✅ | ✅ | ❌ (yet) |
| Token efficient | ➖ | ❌ | ✅ |
| False positives | Medium | High | Low |
| Speed | Fast | Fast | Slow |
| Scales to large PRs | ✅ | ❌ | ✅ |
| Comment alignment | ✅ | ❌ Bug | N/A |

---

## Recommended Workflow

### For Small PRs (<5 files, <500 lines)
```bash
make review-direct \
  PR_URL=... \
  GUIDELINES_FILE=~/prompts/review.txt \
  PUBLISH_TO_GITHUB=true
```

### For Large PRs or Complex Codebases
```bash
# 1. Review locally with smart exploration
make review-smart \
  PR_URL=... \
  GUIDELINES_FILE=~/prompts/review.txt

# 2. Review the output
cat review_output.txt

# 3. Manually post key findings to GitHub
```

### If You Don't Care About Custom Format
```bash
make review PR_URL=... CODING_STANDARD="PEP 8"
```

---

## Known Issues

### `review-direct`
1. **Comment alignment bug** - Comments appear at wrong lines
   - Root cause: Using absolute line numbers instead of diff positions
   - See: [NEXT_IMPROVEMENTS.md](NEXT_IMPROVEMENTS.md)

2. **Token waste** - Dumps full files even if only one function is needed

### `review-smart`
1. **POC only** - Needs proper Gemini function calling implementation
2. **No GitHub posting** - Local output only (for now)

---

## Examples

### Example 1: Quick review with custom format
```bash
make review-direct \
  PR_URL=https://github.com/ottopia-tech/station-communicator/pull/15 \
  GUIDELINES_FILE=~/prompts/review.txt
```

### Example 2: Avoid false positives on large codebase
```bash
make review-smart \
  PR_URL=https://github.com/ottopia-tech/station-communicator/pull/15 \
  GUIDELINES_FILE=~/prompts/review.txt
```

### Example 3: Standard PR-Agent review
```bash
make review \
  PR_URL=https://github.com/ottopia-tech/station-communicator/pull/15 \
  CODING_STANDARD="PEP 8"
```

---

## Future Improvements

1. **Fix `review-direct` comment alignment** (HIGH priority)
2. **Implement proper function calling in `review-smart`** (MEDIUM priority)
3. **Add GitHub posting to `review-smart`** (MEDIUM priority)
4. **Combine best of both:** Smart exploration + GitHub posting (LONG-term)
