.PHONY: help review-setup review review-direct review-smart clean-review test-review

# Color output
BLUE := \033[0;34m
GREEN := \033[0;32m
YELLOW := \033[0;33m
RED := \033[0;31m
NC := \033[0m # No Color

# Configuration variables with defaults
STANDARDS_REPO ?=
CODING_STANDARD ?=
GUIDELINES_FILE ?=
PR_URL ?=
PUBLISH_TO_GITHUB ?= true
DRY_RUN ?= false
SKIP_FULL_FILES ?= false

# Gemini configuration
GEMINI_MODEL ?= gemini/gemini-3-flash-preview
GEMINI_FALLBACK ?= gemini/gemini-2.5-flash

# Secrets file location
SECRETS_FILE ?= pr_agent/settings/.secrets.toml

# Output file for review results
OUTPUT_FILE ?= review_output.txt
REVIEW_FILE ?= review.md

# Python and pip commands
PYTHON_COMMAND := python3.12
PIP_COMMAND := pip
VENV_PATH ?= venv
VENV_BIN ?= $(VENV_PATH)/bin/


help:
	@echo "$(BLUE)Code Review Makefile with Gemini AI$(NC)"
	@echo ""
	@echo "$(GREEN)Usage:$(NC)"
	@echo "  make review PR_URL=<github-pr-url> [OPTIONS]"
	@echo ""
	@echo "$(GREEN)Required Arguments:$(NC)"
	@echo "  PR_URL                GitHub pull request URL to review"
	@echo ""
	@echo "$(GREEN)Optional Arguments:$(NC)"
	@echo "  STANDARDS_REPO        Git repository URL with markdown coding standards"
	@echo "  CODING_STANDARD       Coding standard name (e.g., 'PEP 8')"
	@echo "  GUIDELINES_FILE       Path to text file with review guidelines"
	@echo "  PUBLISH_TO_GITHUB     Post comments to GitHub (true/false, default: false)"
	@echo ""
	@echo "$(GREEN)Gemini Configuration:$(NC)"
	@echo "  GEMINI_MODEL          Gemini model to use (default: $(GEMINI_MODEL))"
	@echo "  GEMINI_FALLBACK       Fallback model (default: $(GEMINI_FALLBACK))"
	@echo "  GEMINI_API_KEY        Set via environment variable"
	@echo ""
	@echo "$(GREEN)Examples:$(NC)"
	@echo "  # Basic review"
	@echo "  make review PR_URL=https://github.com/org/repo/pull/123"
	@echo ""
	@echo "  # With PEP 8 standard"
	@echo "  make review PR_URL=https://github.com/org/repo/pull/123 CODING_STANDARD='PEP 8'"
	@echo ""
	@echo "  # With custom guidelines"
	@echo "  make review PR_URL=https://github.com/org/repo/pull/123 GUIDELINES_FILE=./guidelines.txt"
	@echo ""
	@echo "  # With standards repository"
	@echo "  make review PR_URL=https://github.com/org/repo/pull/123 \\"
	@echo "      STANDARDS_REPO=https://github.com/org/standards"
	@echo ""
	@echo "  # All together"
	@echo "  make review PR_URL=https://github.com/org/repo/pull/123 \\"
	@echo "      STANDARDS_REPO=https://github.com/org/standards \\"
	@echo "      CODING_STANDARD='PEP 8' \\"
	@echo "      GUIDELINES_FILE=./guidelines.txt"
	@echo ""
	@echo "  # Smart review with repo exploration (recommended)"
	@echo "  make review-smart PR_URL=https://github.com/org/repo/pull/123 \\"
	@echo "      GUIDELINES_FILE=~/prompts/review.txt"
	@echo ""
	@echo "  # Direct review with publishing"
	@echo "  make review-direct PR_URL=https://github.com/org/repo/pull/123 \\"
	@echo "      GUIDELINES_FILE=~/prompts/review.txt \\"
	@echo "      PUBLISH_TO_GITHUB=true"
	@echo ""
	@echo "$(GREEN)Available Gemini Models:$(NC)"
	@echo "  - gemini/gemini-2.5-pro          (1M context, most capable)"
	@echo "  - gemini/gemini-2.5-flash        (1M context, fast)"
	@echo "  - gemini/gemini-1.5-pro          (1M context)"
	@echo "  - gemini/gemini-1.5-flash        (1M context)"
	@echo ""
	@echo "$(GREEN)Other Targets:$(NC)"
	@echo "  make review           Use PR-Agent with Gemini (default, posts to GitHub)"
	@echo "  make review-direct    Use Gemini directly (respects custom format)"
	@echo "  make review-smart     Use Gemini with smart repo exploration (recommended)"
	@echo "  make review-setup     Set up Gemini configuration"
	@echo "  make test-review      Run a test review on a sample PR"
	@echo "  make clean-review     Clean temporary review files"

venv: ## set up virtual environment
	$(PYTHON_COMMAND) -m venv $(VENV_PATH)

submodule-update: 
	git submodule update --init --recursive

install: submodule-update venv ## activate virtual environment and install dependencies for server execution
	$(VENV_BIN)$(PYTHON_COMMAND) -m $(PIP_COMMAND) install --upgrade pip
	$(VENV_BIN)$(PYTHON_COMMAND) -m $(PIP_COMMAND) install -r requirements.txt

review-setup:
	@echo "$(BLUE)Setting up Gemini configuration...$(NC)"
	@if [ ! -f "$(SECRETS_FILE)" ]; then \
		echo "$(YELLOW)Creating $(SECRETS_FILE) from template...$(NC)"; \
		cp pr_agent/settings/.secrets_template.toml $(SECRETS_FILE); \
	fi
	@if [ -z "$$GEMINI_API_KEY" ] && [ -z "$$GOOGLE_AI_STUDIO__GEMINI_API_KEY" ]; then \
		echo "$(RED)Error: GEMINI_API_KEY environment variable is not set$(NC)"; \
		echo "$(YELLOW)Please set it with: export GEMINI_API_KEY=your-api-key$(NC)"; \
		echo "$(YELLOW)Or in your shell profile, or in $(SECRETS_FILE)$(NC)"; \
		echo "$(YELLOW)Get your API key from: https://aistudio.google.com/apikey$(NC)"; \
		exit 1; \
	fi
	@echo "$(GREEN)✓ Gemini API key found$(NC)"
	@echo "$(GREEN)✓ Configuration ready$(NC)"

review: review-setup
	@if [ -z "$(PR_URL)" ]; then \
		echo "$(RED)Error: PR_URL is required$(NC)"; \
		echo "Usage: make review PR_URL=<github-pr-url>"; \
		exit 1; \
	fi
	@echo "$(BLUE)Starting code review with Gemini...$(NC)"
	@echo "$(BLUE)Model: $(GEMINI_MODEL)$(NC)"
	@echo "$(BLUE)PR URL: $(PR_URL)$(NC)"
	@if [ -n "$(STANDARDS_REPO)" ]; then \
		echo "$(BLUE)Standards Repo: $(STANDARDS_REPO)$(NC)"; \
	fi
	@if [ -n "$(CODING_STANDARD)" ]; then \
		echo "$(BLUE)Coding Standard: $(CODING_STANDARD)$(NC)"; \
	fi
	@if [ -n "$(GUIDELINES_FILE)" ]; then \
		echo "$(BLUE)Guidelines File: $(GUIDELINES_FILE)$(NC)"; \
	fi
	@echo ""
	@# Set environment variables for Gemini
	@export CONFIG__MODEL="$(GEMINI_MODEL)"; \
	export CONFIG__FALLBACK_MODELS='["$(GEMINI_FALLBACK)"]'; \
	export CONFIG__PUBLISH_OUTPUT="$(PUBLISH_TO_GITHUB)"; \
	export CONFIG__VERBOSITY_LEVEL="2"; \
	if [ -n "$$GEMINI_API_KEY" ]; then \
		export GOOGLE_AI_STUDIO__GEMINI_API_KEY="$$GEMINI_API_KEY"; \
	fi; \
	CMD="$(VENV_BIN)$(PYTHON_COMMAND) custom_review.py --pr-url \"$(PR_URL)\" --output \"$(REVIEW_FILE)\""; \
	if [ -n "$(STANDARDS_REPO)" ]; then \
		CMD="$$CMD --standards-repo \"$(STANDARDS_REPO)\""; \
	fi; \
	if [ -n "$(CODING_STANDARD)" ]; then \
		CMD="$$CMD --standard \"$(CODING_STANDARD)\""; \
	fi; \
	if [ -n "$(GUIDELINES_FILE)" ]; then \
		CMD="$$CMD --guidelines \"$(GUIDELINES_FILE)\""; \
	fi; \
	echo "$(YELLOW)Executing: $$CMD$(NC)"; \
	echo ""; \
	eval $$CMD 2>&1 | tee $(OUTPUT_FILE); \
	EXIT_CODE=$${PIPESTATUS[0]}; \
	if [ $$EXIT_CODE -eq 0 ]; then \
		echo ""; \
		echo "$(GREEN)✓ Review completed successfully!$(NC)"; \
		echo "$(GREEN)✓ Review saved to: $(REVIEW_FILE)$(NC)"; \
		echo "$(GREEN)✓ Full logs saved to: $(OUTPUT_FILE)$(NC)"; \
		echo "$(YELLOW)Note: The review was also posted to GitHub PR$(NC)"; \
		echo "$(YELLOW)View at: $(PR_URL)$(NC)"; \
		if [ -f "$(REVIEW_FILE)" ]; then \
			echo ""; \
			echo "$(BLUE)════════════════════════════════════════════════════════════════$(NC)"; \
			echo "$(BLUE)Review Preview:$(NC)"; \
			echo "$(BLUE)════════════════════════════════════════════════════════════════$(NC)"; \
			head -50 "$(REVIEW_FILE)"; \
			LINE_COUNT=$$(wc -l < "$(REVIEW_FILE)"); \
			if [ $$LINE_COUNT -gt 50 ]; then \
				echo "$(YELLOW)... (showing first 50 lines of $$LINE_COUNT total)$(NC)"; \
				echo "$(YELLOW)Full review in: $(REVIEW_FILE)$(NC)"; \
			fi; \
			echo "$(BLUE)════════════════════════════════════════════════════════════════$(NC)"; \
		fi; \
	else \
		echo ""; \
		echo "$(RED)✗ Review failed with exit code $$EXIT_CODE$(NC)"; \
		exit $$EXIT_CODE; \
	fi

review-direct: review-setup
	@if [ -z "$(PR_URL)" ]; then \
		echo "$(RED)Error: PR_URL is required$(NC)"; \
		echo "Usage: make review-direct PR_URL=<github-pr-url>"; \
		exit 1; \
	fi
	@echo "$(BLUE)Starting direct Gemini code review...$(NC)"
	@echo "$(BLUE)Model: $(GEMINI_MODEL)$(NC)"
	@echo "$(BLUE)PR URL: $(PR_URL)$(NC)"
	@if [ -n "$(STANDARDS_REPO)" ]; then \
		echo "$(BLUE)Standards Repo: $(STANDARDS_REPO)$(NC)"; \
	fi
	@if [ -n "$(CODING_STANDARD)" ]; then \
		echo "$(BLUE)Coding Standard: $(CODING_STANDARD)$(NC)"; \
	fi
	@if [ -n "$(GUIDELINES_FILE)" ]; then \
		echo "$(BLUE)Guidelines File: $(GUIDELINES_FILE)$(NC)"; \
	fi
	@echo ""
	@# Build command
	@CMD="$(VENV_BIN)$(PYTHON_COMMAND) direct_gemini_review.py --pr-url \"$(PR_URL)\" --model \"$(GEMINI_MODEL)\" --output \"$(OUTPUT_FILE)\""; \
	if [ -n "$(STANDARDS_REPO)" ]; then \
		CMD="$$CMD --standards-repo \"$(STANDARDS_REPO)\""; \
	fi; \
	if [ -n "$(CODING_STANDARD)" ]; then \
		CMD="$$CMD --standard \"$(CODING_STANDARD)\""; \
	fi; \
	if [ -n "$(GUIDELINES_FILE)" ]; then \
		CMD="$$CMD --guidelines \"$(GUIDELINES_FILE)\""; \
	fi; \
	if [ "$(PUBLISH_TO_GITHUB)" = "true" ]; then \
		CMD="$$CMD --publish"; \
		echo "$(BLUE)Publishing: Will post comments to GitHub PR$(NC)"; \
	fi; \
	if [ "$(DRY_RUN)" = "true" ]; then \
		CMD="$$CMD --dry-run"; \
		echo "$(YELLOW)Dry Run: Will show preview without posting to GitHub$(NC)"; \
	fi; \
	if [ "$(SKIP_FULL_FILES)" = "true" ]; then \
		CMD="$$CMD --skip-files"; \
		echo "$(YELLOW)Fast mode: Skipping full file fetch$(NC)"; \
	fi; \
	echo "$(YELLOW)Executing: $$CMD$(NC)"; \
	echo ""; \
	eval $$CMD; \
	EXIT_CODE=$$?; \
	if [ $$EXIT_CODE -eq 0 ]; then \
		echo ""; \
		echo "$(GREEN)✓ Review completed successfully!$(NC)"; \
		echo "$(GREEN)✓ Output saved to: $(OUTPUT_FILE)$(NC)"; \
	else \
		echo ""; \
		echo "$(RED)✗ Review failed with exit code $$EXIT_CODE$(NC)"; \
		exit $$EXIT_CODE; \
	fi

review-smart: review-setup
	@if [ -z "$(PR_URL)" ]; then \
		echo "$(RED)Error: PR_URL is required$(NC)"; \
		echo "Usage: make review-smart PR_URL=<github-pr-url>"; \
		exit 1; \
	fi
	@echo "$(BLUE)Starting smart Gemini code review with repo exploration...$(NC)"
	@echo "$(BLUE)Model: $(GEMINI_MODEL)$(NC)"
	@echo "$(BLUE)PR URL: $(PR_URL)$(NC)"
	@if [ -n "$(GUIDELINES_FILE)" ]; then \
		echo "$(BLUE)Guidelines File: $(GUIDELINES_FILE)$(NC)"; \
	fi
	@echo ""
	@echo "$(YELLOW)This will clone the PR branch and give Gemini tools to explore$(NC)"
	@echo ""
	@# Build command
	@CMD="$(VENV_BIN)$(PYTHON_COMMAND) smart_gemini_review.py --pr-url \"$(PR_URL)\" --model \"$(GEMINI_MODEL)\" --output \"$(OUTPUT_FILE)\""; \
	if [ -n "$(GUIDELINES_FILE)" ]; then \
		CMD="$$CMD --guidelines \"$(GUIDELINES_FILE)\""; \
	fi; \
	echo "$(YELLOW)Executing: $$CMD$(NC)"; \
	echo ""; \
	eval $$CMD; \
	EXIT_CODE=$$?; \
	if [ $$EXIT_CODE -eq 0 ]; then \
		echo ""; \
		echo "$(GREEN)✓ Smart review completed successfully!$(NC)"; \
		echo "$(GREEN)✓ Output saved to: $(OUTPUT_FILE)$(NC)"; \
	else \
		echo ""; \
		echo "$(RED)✗ Review failed with exit code $$EXIT_CODE$(NC)"; \
		exit $$EXIT_CODE; \
	fi

test-review:
	@echo "$(BLUE)Running test review...$(NC)"
	@echo "$(YELLOW)Note: This requires a valid GitHub PR URL for testing$(NC)"
	@echo "$(YELLOW)Replace with your test PR URL below:$(NC)"
	@make review PR_URL=https://github.com/Codium-ai/pr-agent/pull/1 CODING_STANDARD="PEP 8"

clean-review:
	@echo "$(BLUE)Cleaning review output files...$(NC)"
	@rm -f $(OUTPUT_FILE)
	@rm -rf /tmp/pr-agent-review-*
	@echo "$(GREEN)✓ Cleanup complete$(NC)"

# Quick review shortcuts for common standards
review-pep8: CODING_STANDARD=PEP 8
review-pep8: review

review-google: CODING_STANDARD=Google Python Style Guide
review-google: review

review-airbnb-js: CODING_STANDARD=Airbnb JavaScript Style Guide
review-airbnb-js: review

review-java: CODING_STANDARD=Google Java Style Guide
review-java: review

# Environment check
check-env:
	@echo "$(BLUE)Checking environment...$(NC)"
	@command -v $(VENV_BIN)$(PYTHON_COMMAND) >/dev/null 2>&1 || { echo "$(RED)Python is not installed$(NC)"; exit 1; }
	@command -v git >/dev/null 2>&1 || { echo "$(RED)Git is not installed$(NC)"; exit 1; }
	@echo "$(GREEN)✓ Python: $$($(VENV_BIN)$(PYTHON_COMMAND) --version)$(NC)"
	@echo "$(GREEN)✓ Git: $$(git --version)$(NC)"
	@if [ -n "$$GEMINI_API_KEY" ] || [ -n "$$GOOGLE_AI_STUDIO__GEMINI_API_KEY" ]; then \
		echo "$(GREEN)✓ Gemini API key is set$(NC)"; \
	else \
		echo "$(YELLOW)⚠ Gemini API key is not set$(NC)"; \
	fi
	@if [ -f "custom_review.py" ]; then \
		echo "$(GREEN)✓ custom_review.py exists$(NC)"; \
	else \
		echo "$(RED)✗ custom_review.py not found$(NC)"; \
	fi
	@if [ -f "pr_agent/cli.py" ]; then \
		echo "$(GREEN)✓ PR-Agent CLI found$(NC)"; \
	else \
		echo "$(RED)✗ PR-Agent not installed$(NC)"; \
	fi
