#!/usr/bin/env python3
"""
Smart Gemini code review with tool-based repo exploration.
Instead of dumping full files, gives Gemini tools to explore the codebase.
"""
import argparse
import os
import sys
import subprocess
import tempfile
from pathlib import Path
import json
import re

try:
    import google.generativeai as genai
except ImportError:
    print("Error: google-generativeai is not installed", file=sys.stderr)
    print("Install with: pip install google-generativeai", file=sys.stderr)
    sys.exit(1)


class RepoExplorer:
    """Provides tools for Gemini to explore the codebase."""

    def __init__(self, repo_dir):
        self.repo_dir = repo_dir

    def grep(self, pattern, file_pattern="*"):
        """Search for pattern in files."""
        try:
            result = subprocess.run(
                ["grep", "-r", "-n", "--include", file_pattern, pattern, self.repo_dir],
                capture_output=True,
                text=True,
                timeout=10
            )
            return result.stdout if result.returncode == 0 else f"No matches found for: {pattern}"
        except Exception as e:
            return f"Error: {e}"

    def read_file(self, path, start_line=None, end_line=None):
        """Read file content, optionally with line range."""
        try:
            full_path = os.path.join(self.repo_dir, path)
            with open(full_path, 'r') as f:
                lines = f.readlines()

            if start_line is not None:
                lines = lines[start_line-1:end_line] if end_line else lines[start_line-1:]

            return ''.join(lines)
        except Exception as e:
            return f"Error reading {path}: {e}"

    def find_definition(self, symbol):
        """Find where a symbol is defined."""
        # Try to find class, function, or variable definition
        patterns = [
            f"class {symbol}",
            f"def {symbol}",
            f"function {symbol}",
            f"interface {symbol}",
            f"type {symbol}",
        ]

        results = []
        for pattern in patterns:
            result = self.grep(pattern)
            if "No matches" not in result:
                results.append(result)

        return "\n".join(results) if results else f"No definition found for: {symbol}"

    def list_files(self, directory=".", extension=None):
        """List files in directory."""
        try:
            full_dir = os.path.join(self.repo_dir, directory)
            files = []
            for item in os.listdir(full_dir):
                if extension:
                    if item.endswith(extension):
                        files.append(item)
                else:
                    files.append(item)
            return "\n".join(files) if files else "No files found"
        except Exception as e:
            return f"Error: {e}"


def clone_pr_branch(pr_url, temp_dir):
    """Clone the PR branch to a temporary directory."""
    # Get PR info
    parts = pr_url.rstrip('/').split('/')
    owner = parts[-4]
    repo = parts[-3]
    pr_number = parts[-1]

    # Get branch name
    try:
        result = subprocess.run(
            ["gh", "pr", "view", pr_number, "-R", f"{owner}/{repo}", "--json", "headRefName,headRepositoryOwner"],
            capture_output=True,
            text=True,
            check=True
        )
        data = json.loads(result.stdout)
        branch = data.get('headRefName')
        head_owner = data.get('headRepositoryOwner', {}).get('login', owner)

        # Clone the repo
        repo_url = f"https://github.com/{head_owner}/{repo}.git"
        repo_dir = os.path.join(temp_dir, "repo")

        print(f"Cloning {repo_url} (branch: {branch})...")
        subprocess.run(
            ["git", "clone", "--depth", "1", "--branch", branch, repo_url, repo_dir],
            capture_output=True,
            check=True
        )
        print(f"✓ Repository cloned to {repo_dir}\n")
        return repo_dir

    except Exception as e:
        print(f"✗ Failed to clone repository: {e}", file=sys.stderr)
        return None


def build_tool_prompt(diff, guidelines):
    """Build prompt that instructs Gemini to use tools for exploration."""
    prompt = f"""You are a code reviewer with access to explore a codebase.

{guidelines}

## Available Tools

You have these tools to explore the codebase:

1. **grep(pattern, file_pattern)** - Search for text/code patterns
   Example: grep("class MyClass", "*.cpp")

2. **read_file(path, start_line, end_line)** - Read file contents
   Example: read_file("src/main.cpp", 10, 50)

3. **find_definition(symbol)** - Find where something is defined
   Example: find_definition("IV4l2LoopbackCtl")

4. **list_files(directory, extension)** - List files
   Example: list_files("src", ".h")

## IMPORTANT Instructions

**Before reporting something as missing or undefined:**
1. Use `find_definition(symbol)` to check if it exists
2. Use `grep(pattern)` to search for it in the codebase
3. Use `read_file(path)` to see the full context
4. Only report as CRITICAL if you've verified it's truly missing

**Workflow:**
1. First, review the diff below
2. If you see potential issues (missing definitions, unclear context):
   - DESCRIBE what tool you want to use: "I need to check if X is defined, using find_definition(X)"
   - I will run the tool and give you results
   - Review the results
3. After verification, provide your final review

## Pull Request Diff

```diff
{diff}
```

## Your Task

1. Review the diff above
2. For anything unclear or potentially missing, DESCRIBE what tool you need
3. Format like: "TOOL_REQUEST: find_definition(IV4l2LoopbackCtl) - to verify method exists"
4. I will provide results, then you give final review
"""
    return prompt


def main():
    parser = argparse.ArgumentParser(description="Smart Gemini review with repo exploration")
    parser.add_argument("--pr-url", required=True, help="GitHub PR URL")
    parser.add_argument("--guidelines", help="Review guidelines file")
    parser.add_argument("--model", default="gemini-2.5-flash", help="Gemini model")
    parser.add_argument("--output", default="review_output.txt", help="Output file")

    args = parser.parse_args()

    # Check Gemini API key
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_AI_STUDIO__GEMINI_API_KEY")
    if not api_key:
        print("✗ Error: GEMINI_API_KEY not set", file=sys.stderr)
        sys.exit(1)

    genai.configure(api_key=api_key)

    # Load guidelines
    guidelines = ""
    if args.guidelines:
        try:
            with open(args.guidelines, 'r') as f:
                guidelines = f.read()
        except Exception as e:
            print(f"Warning: Could not load guidelines: {e}")

    # Get PR diff
    parts = args.pr_url.rstrip('/').split('/')
    owner, repo, pr_number = parts[-4], parts[-3], parts[-1]

    print("Fetching PR diff...")
    result = subprocess.run(
        ["gh", "pr", "diff", pr_number, "-R", f"{owner}/{repo}"],
        capture_output=True,
        text=True,
        check=True
    )
    diff = result.stdout
    print(f"✓ Fetched diff ({len(diff)} bytes)\n")

    # Clone repo for exploration
    with tempfile.TemporaryDirectory() as temp_dir:
        repo_dir = clone_pr_branch(args.pr_url, temp_dir)
        if not repo_dir:
            print("✗ Failed to clone repo, proceeding without exploration")
            sys.exit(1)

        explorer = RepoExplorer(repo_dir)

        # Build initial prompt
        prompt = build_tool_prompt(diff, guidelines)

        print(f"{'='*80}")
        print("Starting interactive review with Gemini...")
        print(f"{'='*80}\n")

        model = genai.GenerativeModel(args.model.replace("gemini/", ""))

        # Interactive loop: Gemini requests tools, we provide results
        max_iterations = 5
        conversation = prompt

        for iteration in range(max_iterations):
            print(f"\n--- Iteration {iteration + 1} ---")

            response = model.generate_content(conversation)
            response_text = response.text

            print(response_text[:500] + "..." if len(response_text) > 500 else response_text)

            # Check if Gemini wants to use tools
            if "TOOL_REQUEST:" in response_text:
                # Extract and execute tool requests
                tool_pattern = r'TOOL_REQUEST:\s*(\w+)\((.*?)\)'
                matches = re.findall(tool_pattern, response_text)

                if matches:
                    tool_results = []
                    for tool_name, tool_args in matches:
                        print(f"\n→ Executing: {tool_name}({tool_args})")

                        # Parse args and execute
                        if tool_name == "grep":
                            args_list = [arg.strip(' "\'') for arg in tool_args.split(',')]
                            result = explorer.grep(*args_list)
                        elif tool_name == "read_file":
                            args_list = [arg.strip(' "\'') for arg in tool_args.split(',')]
                            result = explorer.read_file(*args_list)
                        elif tool_name == "find_definition":
                            symbol = tool_args.strip(' "\'')
                            result = explorer.find_definition(symbol)
                        elif tool_name == "list_files":
                            args_list = [arg.strip(' "\'') for arg in tool_args.split(',')]
                            result = explorer.list_files(*args_list)
                        else:
                            result = f"Unknown tool: {tool_name}"

                        tool_results.append(f"{tool_name}({tool_args}) result:\n{result}")
                        print(f"✓ Got result ({len(result)} chars)")

                    # Add results to conversation
                    conversation += f"\n\nTOOL RESULTS:\n" + "\n\n".join(tool_results)
                    conversation += "\n\nNow provide your final review based on these results."
                else:
                    # No more tool requests, this is the final review
                    final_review = response_text
                    break
            else:
                # No tool requests, this is the final review
                final_review = response_text
                break
        else:
            final_review = response_text

        # Save and display results
        print(f"\n{'='*80}")
        print("Final Review")
        print(f"{'='*80}\n")
        print(final_review)

        with open(args.output, 'w') as f:
            f.write(final_review)

        print(f"\n✓ Review saved to: {args.output}")


if __name__ == "__main__":
    main()
