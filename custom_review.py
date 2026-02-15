#!/usr/bin/env python3
"""
Custom code review script that integrates coding standards and guidelines.
This script wraps PR-Agent's review functionality with custom instructions.
"""
import argparse
import os
import sys
import tempfile
import subprocess
import re
from pathlib import Path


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


def build_extra_instructions(standards_repo, coding_standard, guidelines_file, temp_dir):
    """Build the extra_instructions parameter for PR-Agent."""
    instructions = []

    # Add header
    instructions.append("You are performing a code review with the following requirements:\n")

    # Clone and load standards repository
    if standards_repo:
        standards_dir = os.path.join(temp_dir, "standards")
        if clone_standards_repo(standards_repo, standards_dir):
            standards_content = load_markdown_files(standards_dir)
            if standards_content:
                instructions.append("## Repository Coding Standards")
                instructions.append(standards_content)
                instructions.append("\nEnsure the code follows these repository standards.\n")

    # Add coding standard reference
    if coding_standard:
        instructions.append(f"## Coding Standard: {coding_standard}")
        instructions.append(f"Ensure the code adheres to {coding_standard} guidelines.\n")

    # Add custom guidelines
    if guidelines_file:
        guidelines_content = load_guidelines_file(guidelines_file)
        if guidelines_content:
            instructions.append("## Custom Code Review Guidelines")
            instructions.append(guidelines_content)
            instructions.append("\nApply these guidelines during the review.\n")

    if not instructions:
        return ""

    return "\n".join(instructions)


def extract_review_from_logs(output):
    """Extract the actual review markdown from PR-Agent logs."""
    # Look for the markdown review comment that gets posted to GitHub
    # It's usually after "publish_comment" or in the final output

    # Try to find YAML review block first (contains the structured review)
    yaml_match = re.search(r'review:\s*\n(.*?)(?=\n\d{4}-\d{2}-\d{2}|\Z)', output, re.DOTALL)

    # Also look for the actual comment markdown
    comment_patterns = [
        r'## PR Reviewer Guide.*?(?=\n\d{4}-\d{2}-\d{2}|\Z)',
        r'### Code Review.*?(?=\n\d{4}-\d{2}-\d{2}|\Z)',
        r'\*\*Estimated effort to review.*?(?=\n\d{4}-\d{2}-\d{2}|\Z)',
    ]

    for pattern in comment_patterns:
        match = re.search(pattern, output, re.DOTALL)
        if match:
            return match.group(0).strip()

    # If we found YAML, format it nicely
    if yaml_match:
        return "# Code Review Results\n\n```yaml\n" + yaml_match.group(0).strip() + "\n```"

    return None


def run_pr_review(pr_url, extra_instructions, output_file=None):
    """Execute PR-Agent review with custom instructions."""
    print("\n" + "="*80)
    print("Starting Code Review with Gemini")
    print("="*80 + "\n")

    # Build the command - use the same Python executable that's running this script
    cmd = [
        sys.executable, "-m", "pr_agent.cli",
        f"--pr_url={pr_url}",
        "review"
    ]

    if extra_instructions:
        # Escape quotes and format for command line
        instructions_escaped = extra_instructions.replace('"', '\\"')
        cmd.append(f'--pr_reviewer.extra_instructions={instructions_escaped}')

    # Run the review and capture output
    try:
        result = subprocess.run(cmd, check=True, text=True, capture_output=True)

        # Combine stdout and stderr for full output
        full_output = result.stdout + result.stderr

        # Print both stdout and stderr
        if result.stdout:
            print(result.stdout)
        if result.stderr:
            print(result.stderr, file=sys.stderr)

        # Extract and save just the review if output file specified
        if output_file:
            review_content = extract_review_from_logs(full_output)
            if review_content:
                try:
                    with open(output_file, 'w', encoding='utf-8') as f:
                        f.write(review_content)
                    print(f"\n📝 Review extracted and saved to: {output_file}")
                except Exception as e:
                    print(f"\n⚠ Could not save review to file: {e}", file=sys.stderr)
            else:
                print(f"\n⚠ Could not extract review from output", file=sys.stderr)

        print("\n✓ Code review completed successfully!")
        return result.returncode, result.stdout, result.stderr
    except subprocess.CalledProcessError as e:
        # Print error output
        if e.stdout:
            print(e.stdout)
        if e.stderr:
            print(e.stderr, file=sys.stderr)

        print(f"\n✗ Code review failed with exit code {e.returncode}", file=sys.stderr)
        return e.returncode, e.stdout, e.stderr


def main():
    parser = argparse.ArgumentParser(
        description="Custom code review with Gemini AI and coding standards",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic review
  python custom_review.py --pr-url https://github.com/org/repo/pull/123

  # With PEP 8 standard
  python custom_review.py --pr-url https://github.com/org/repo/pull/123 --standard "PEP 8"

  # With custom guidelines
  python custom_review.py --pr-url https://github.com/org/repo/pull/123 --guidelines ./review-guide.txt

  # With standards repository
  python custom_review.py --pr-url https://github.com/org/repo/pull/123 \\
      --standards-repo https://github.com/org/coding-standards

  # All together
  python custom_review.py --pr-url https://github.com/org/repo/pull/123 \\
      --standards-repo https://github.com/org/coding-standards \\
      --standard "PEP 8" \\
      --guidelines ./review-guide.txt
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
        help="Coding standard name (e.g., 'PEP 8', 'Google Style Guide', 'Airbnb JavaScript')"
    )

    parser.add_argument(
        "--guidelines",
        help="Path to text file containing custom code review guidelines"
    )

    parser.add_argument(
        "--output",
        help="Path to save the extracted review markdown (optional)"
    )

    args = parser.parse_args()

    # Create temporary directory for cloning standards repo
    with tempfile.TemporaryDirectory() as temp_dir:
        # Build extra instructions
        extra_instructions = build_extra_instructions(
            args.standards_repo,
            args.standard,
            args.guidelines,
            temp_dir
        )

        # Run the review
        exit_code, _, _ = run_pr_review(args.pr_url, extra_instructions, args.output)
        sys.exit(exit_code)


if __name__ == "__main__":
    main()
