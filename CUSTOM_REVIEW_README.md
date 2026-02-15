# Custom Code Review with Gemini AI

This setup provides a Makefile-based workflow for performing AI-powered code reviews using Google's Gemini models with custom coding standards and guidelines.

## Features

- **Gemini AI Integration**: Uses Google's Gemini 2.5 Flash (or other Gemini models) for code review
- **Coding Standards**: Reference external repositories with markdown coding standards
- **Custom Guidelines**: Load custom review guidelines from text files
- **Named Standards**: Specify well-known standards like PEP 8, Google Style Guide, etc.
- **Simple Interface**: Easy-to-use Makefile commands

## Setup

### 1. Install Dependencies

Make sure you have PR-Agent dependencies installed:

```bash
pip install -r requirements.txt
```

### 2. Get Gemini API Key

Get your API key from [Google AI Studio](https://aistudio.google.com/apikey)

### 3. Set Environment Variable

```bash
export GEMINI_API_KEY="your-api-key-here"
```

Or add it to your shell profile (`~/.bashrc`, `~/.zshrc`, etc.):

```bash
echo 'export GEMINI_API_KEY="your-api-key-here"' >> ~/.zshrc
source ~/.zshrc
```

Alternatively, add it to `pr_agent/settings/.secrets.toml`:

```toml
[google_ai_studio]
gemini_api_key = "your-api-key-here"
```

### 4. Configure GitHub Token

Set your GitHub token for accessing pull requests:

```bash
export GITHUB__USER_TOKEN="your-github-token"
```

Or in `.secrets.toml`:

```toml
[github]
user_token = "your-github-token"
deployment_type = "user"
```

## Usage

### Quick Start

```bash
make help
```

### Basic Review

Review a pull request with default Gemini settings:

```bash
make review PR_URL=https://github.com/org/repo/pull/123
```

### Review with Coding Standard

Review with a named coding standard (e.g., PEP 8):

```bash
make review PR_URL=https://github.com/org/repo/pull/123 CODING_STANDARD="PEP 8"
```

### Review with Custom Guidelines

Review with custom guidelines from a file:

```bash
make review PR_URL=https://github.com/org/repo/pull/123 GUIDELINES_FILE=./my-review-guidelines.txt
```

### Review with Standards Repository

Review with coding standards from a Git repository containing markdown files:

```bash
make review \
  PR_URL=https://github.com/org/repo/pull/123 \
  STANDARDS_REPO=https://github.com/your-org/coding-standards
```

### Complete Example

Use all features together:

```bash
make review \
  PR_URL=https://github.com/org/repo/pull/123 \
  STANDARDS_REPO=https://github.com/your-org/coding-standards \
  CODING_STANDARD="PEP 8" \
  GUIDELINES_FILE=./review-guidelines.txt \
  GEMINI_MODEL=gemini/gemini-2.5-pro
```

## Available Gemini Models

You can specify different Gemini models with the `GEMINI_MODEL` parameter:

- `gemini/gemini-2.5-pro` - Most capable, 1M token context (default for complex reviews)
- `gemini/gemini-2.5-flash` - Fast and efficient, 1M token context (default)
- `gemini/gemini-1.5-pro` - Previous generation, 1M token context
- `gemini/gemini-1.5-flash` - Previous generation, 1M token context

Example:

```bash
make review PR_URL=https://github.com/org/repo/pull/123 GEMINI_MODEL=gemini/gemini-2.5-pro
```

## Quick Shortcuts

Convenient shortcuts for common coding standards:

```bash
# PEP 8 (Python)
make review-pep8 PR_URL=https://github.com/org/repo/pull/123

# Google Python Style Guide
make review-google PR_URL=https://github.com/org/repo/pull/123

# Airbnb JavaScript Style Guide
make review-airbnb-js PR_URL=https://github.com/org/repo/pull/123

# Google Java Style Guide
make review-java PR_URL=https://github.com/org/repo/pull/123
```

## Configuration Parameters

### Required

| Parameter | Description | Example |
|-----------|-------------|---------|
| `PR_URL` | GitHub pull request URL | `https://github.com/org/repo/pull/123` |

### Optional

| Parameter | Description | Default | Example |
|-----------|-------------|---------|---------|
| `STANDARDS_REPO` | Git repo URL with markdown standards | None | `https://github.com/org/standards` |
| `CODING_STANDARD` | Named coding standard | None | `PEP 8` |
| `GUIDELINES_FILE` | Path to guidelines text file | None | `./guidelines.txt` |
| `GEMINI_MODEL` | Gemini model to use | `gemini/gemini-2.5-flash` | `gemini/gemini-2.5-pro` |
| `GEMINI_FALLBACK` | Fallback model | `gemini/gemini-1.5-flash` | `gemini/gemini-1.5-pro` |
| `OUTPUT_FILE` | Output file for results | `review_output.txt` | `my-review.txt` |

## Example Guidelines File

Create a file `review-guidelines.txt`:

```
Code Review Guidelines:

1. Security: Check for SQL injection, XSS, authentication issues
2. Performance: Look for N+1 queries, inefficient algorithms
3. Maintainability: Ensure code is readable and well-documented
4. Testing: Verify adequate test coverage
5. Error Handling: Check for proper exception handling
6. Code Duplication: Identify and suggest refactoring opportunities
7. Best Practices: Ensure adherence to language idioms
```

Then use it:

```bash
make review PR_URL=https://github.com/org/repo/pull/123 GUIDELINES_FILE=review-guidelines.txt
```

## Example Standards Repository Structure

Your standards repository can have markdown files organized like this:

```
coding-standards/
├── python/
│   ├── style-guide.md
│   ├── security.md
│   └── testing.md
├── javascript/
│   ├── react-patterns.md
│   └── testing.md
└── general/
    ├── git-commits.md
    └── code-review.md
```

All markdown files will be loaded and included in the review instructions.

## Utility Commands

```bash
# Check environment setup
make check-env

# Clean output files
make clean-review

# Set up Gemini configuration (checks API key)
make review-setup
```

## Output

Review results are:
1. Displayed in the terminal
2. Saved to `review_output.txt` (or custom `OUTPUT_FILE`)
3. Posted as comments on the GitHub PR (if configured)

## Troubleshooting

### API Key Not Found

```
Error: GEMINI_API_KEY environment variable is not set
```

**Solution**: Set the environment variable:
```bash
export GEMINI_API_KEY="your-api-key"
```

### GitHub Token Issues

```
Error: Failed to fetch PR data
```

**Solution**: Set your GitHub token:
```bash
export GITHUB__USER_TOKEN="your-token"
```

### Model Not Available

```
Error: Model not found
```

**Solution**: Use a valid Gemini model name:
```bash
make review PR_URL=... GEMINI_MODEL=gemini/gemini-2.5-flash
```

### Standards Repository Clone Failed

```
Failed to clone repository
```

**Solution**:
- Check the repository URL is correct
- Ensure it's a public repository or you have access
- Check your git configuration

## Advanced Usage

### Custom PR-Agent Configuration

You can override any PR-Agent configuration using environment variables:

```bash
export PR_REVIEWER__NUM_MAX_FINDINGS=5
export CONFIG__VERBOSITY_LEVEL=2
make review PR_URL=https://github.com/org/repo/pull/123
```

### Using with CI/CD

Example GitHub Actions workflow:

```yaml
name: AI Code Review

on:
  pull_request:
    types: [opened, synchronize]

jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install dependencies
        run: pip install -r requirements.txt

      - name: Run AI Review
        env:
          GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
          GITHUB__USER_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        run: |
          make review \
            PR_URL=${{ github.event.pull_request.html_url }} \
            CODING_STANDARD="PEP 8" \
            GUIDELINES_FILE=.github/review-guidelines.txt
```

## Files

- `Makefile` - Main interface for code review commands
- `custom_review.py` - Python script that integrates standards with PR-Agent
- `CUSTOM_REVIEW_README.md` - This documentation file

## License

Same as PR-Agent project.
