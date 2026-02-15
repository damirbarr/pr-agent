# Direct Gemini Code Review (Custom Format)

This tool allows you to use Gemini AI directly with **your exact custom review format**, bypassing PR-Agent's format restrictions.

## The Problem

When using `make review` (PR-Agent), your custom guidelines are loaded but PR-Agent forces its own YAML output format, ignoring your custom format specification.

## The Solution

Use `make review-direct` to call Gemini directly with full control over the output format.

## Setup

### 1. Install Dependencies

You need the `google-generativeai` Python package:

```bash
# If you have a venv already
source venv/bin/activate  # or whatever your venv path is
pip install google-generativeai

# Or install globally
pip install google-generativeai
```

### 2. Install GitHub CLI

The script uses `gh` CLI to fetch PR diffs:

```bash
# macOS
brew install gh

# Or download from: https://cli.github.com/
```

### 3. Authenticate GitHub CLI

```bash
gh auth login
```

### 4. Set Gemini API Key

```bash
export GEMINI_API_KEY="your-api-key-here"

# Or add to your ~/.zshrc or ~/.bashrc
echo 'export GEMINI_API_KEY="your-api-key"' >> ~/.zshrc
source ~/.zshrc
```

Get your API key from: https://aistudio.google.com/apikey

## Usage

### Basic Review with Custom Format (Local Only)

```bash
make review-direct \
  PR_URL=https://github.com/ottopia-tech/station-communicator/pull/15 \
  GUIDELINES_FILE=~/prompts/review.txt
```

This will:
- ✅ Use your exact review format from `~/prompts/review.txt`
- ✅ Output clean markdown without PR-Agent logs
- ✅ Respect all your formatting rules (CRITICAL/HIGH/MEDIUM, line anchors, etc.)
- ✅ Save results locally (does NOT post to GitHub)

### Post Review Comments to GitHub PR

To automatically post inline comments on the PR:

```bash
make review-direct \
  PR_URL=https://github.com/ottopia-tech/station-communicator/pull/15 \
  GUIDELINES_FILE=~/prompts/review.txt \
  PUBLISH_TO_GITHUB=true
```

This will:
- ✅ Parse your review output (CRITICAL/HIGH/MEDIUM items)
- ✅ Post each comment as an inline PR review comment at the correct file/line
- ✅ Format comments nicely with severity, Why, and Fix sections
- ✅ Use `gh` CLI to post comments (must be authenticated)

### With All Options

```bash
make review-direct \
  PR_URL=https://github.com/ottopia-tech/station-communicator/pull/15 \
  GUIDELINES_FILE=~/prompts/review.txt \
  CODING_STANDARD="PEP 8" \
  STANDARDS_REPO=https://github.com/your-org/coding-standards \
  GEMINI_MODEL=gemini/gemini-2.5-pro
```

### Direct Script Usage (Without Makefile)

If you don't want to use the Makefile:

```bash
# Local only
python3 direct_gemini_review.py \
  --pr-url https://github.com/ottopia-tech/station-communicator/pull/15 \
  --guidelines ~/prompts/review.txt \
  --model gemini-2.5-flash \
  --output review_output.txt

# With publishing to GitHub
python3 direct_gemini_review.py \
  --pr-url https://github.com/ottopia-tech/station-communicator/pull/15 \
  --guidelines ~/prompts/review.txt \
  --model gemini-2.5-flash \
  --publish
```

## Comparison: review vs review-direct

### `make review` (PR-Agent)
- ✅ Can post review directly to GitHub as PR comments
- ✅ Integrates with PR-Agent ecosystem
- ❌ Forces YAML output format
- ❌ Ignores your custom format specification
- ❌ Lots of debug logs mixed with output

### `make review-direct` (Direct Gemini)
- ✅ Respects your exact custom format
- ✅ Clean output without logs
- ✅ Full control over prompt and formatting
- ✅ Can post inline comments to GitHub with `PUBLISH_TO_GITHUB=true`
- ❌ No PR-Agent features (like auto-labeling, etc.)

## Example Output

With your `~/prompts/review.txt` guidelines, you'll get output like:

```markdown
### Code Review (ordered by severity)

- [CRITICAL] src/redis/utils.ts:L27-L37 --- Fragile binary decoding logic

  Why: Conversion from corrupted string to Uint8Array relies on untested assumptions.

  Fix: Add explicit format detection or use proper binary transport for Redis.

- [HIGH] src/config.ts:L45 --- Default phase changed from Phase1 to Phase2

  Why: Changes default behavior without migration path or documentation.

  Fix: Document in CHANGELOG or add config validation with warning on startup.

- [MEDIUM] src/redis/atoServerInterface.ts:L44-L75 --- Duplicated error handling

  Why: Three identical error logging blocks reduce maintainability.

  Fix: Extract to private helper: `logHandlerError(handlerName, error)`.
```

## Parameters

| Parameter | Description | Required | Default |
|-----------|-------------|----------|---------|
| `PR_URL` | GitHub PR URL to review | ✅ Yes | - |
| `GUIDELINES_FILE` | Your custom review format file | No | None |
| `CODING_STANDARD` | Named standard (e.g., "PEP 8") | No | None |
| `STANDARDS_REPO` | Git repo with markdown standards | No | None |
| `GEMINI_MODEL` | Gemini model to use | No | `gemini-2.5-flash` |
| `OUTPUT_FILE` | Output file path | No | `review_output.txt` |
| `PUBLISH_TO_GITHUB` | Post comments to GitHub PR | No | `false` |

## Available Gemini Models

- `gemini-2.5-pro` - Most capable, best for complex reviews
- `gemini-2.5-flash` - Fast and efficient (default)
- `gemini-1.5-pro` - Previous generation
- `gemini-1.5-flash` - Previous generation, faster

## Troubleshooting

### "GEMINI_API_KEY not set"

```bash
export GEMINI_API_KEY="your-key-here"
```

### "'gh' is not installed"

```bash
brew install gh
gh auth login
```

### "google.generativeai module not found"

```bash
pip install google-generativeai
```

### "Failed to fetch PR diff"

Make sure you're authenticated with GitHub CLI:
```bash
gh auth status
gh auth login  # if needed
```

## Files

- `direct_gemini_review.py` - Main script that calls Gemini directly
- `Makefile` - Includes `review-direct` target
- `DIRECT_GEMINI_README.md` - This file

## Tips

1. **Use `review-direct` for custom format control**
2. **Use `review` (PR-Agent) if you want automatic GitHub posting**
3. **Start with `gemini-2.5-flash` for speed, upgrade to `gemini-2.5-pro` for better quality**
4. **Your guidelines file is the single source of truth for format**

## How Comment Posting Works

When you use `PUBLISH_TO_GITHUB=true`:

1. **Parsing**: The script parses your review output looking for this pattern:
   ```
   - [SEVERITY] file.ext:L123 --- summary
     Why: reason
     Fix: suggestion
   ```

2. **Extraction**: Each comment is extracted with:
   - File path
   - Line number (or line range like L123-L456)
   - Severity (CRITICAL/HIGH/MEDIUM)
   - Summary, Why, and Fix text

3. **Posting**: Uses `gh pr review` to post each as an inline comment:
   ```
   **[CRITICAL]** Summary text

   **Why:** Reason here

   **Fix:** Suggestion here

   _Generated by Gemini AI Code Review_
   ```

4. **Fallback**: If no parseable comments found, posts the entire review as a general PR comment

## Next Steps

Try it locally first:

```bash
make review-direct \
  PR_URL=https://github.com/ottopia-tech/station-communicator/pull/15 \
  GUIDELINES_FILE=~/prompts/review.txt
```

Then publish to GitHub:

```bash
make review-direct \
  PR_URL=https://github.com/ottopia-tech/station-communicator/pull/15 \
  GUIDELINES_FILE=~/prompts/review.txt \
  PUBLISH_TO_GITHUB=true
```
