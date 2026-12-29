# LLMs: output is quiet by default to save tokens.

.DEFAULT_GOAL := help

##@ Start here

.PHONY: help install run run-writer run-memo run-file run-slides run-basic run-widgets run-reader run-fed run-specimen new-app guide test coverage screens monkey deep monkey-short mutants lint mypy format changelog check exe
help: ## List the jobs (this screen)
	@echo "Usage: make <job>"
	@awk 'BEGIN {FS = ":.*## "} /^##@ / {printf "\n%s\n", substr($$0, 5)} /^[a-zA-Z0-9_-]+:.*## / {printf "  %-14s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

install: ## Install / sync dependencies with uv
	@uv sync --quiet --no-progress

##@ Run the apps

run: ## Start Safari DOS, which launches everything else
	@uv run safari

run-writer: ## Word processor
	@uv run safari-write

run-memo: ## One memo, always saved
	@uv run safari-memo

run-file: ## Cards and mail merge
	@uv run safari-file

run-slides: ## Write and present slide decks
	@uv run safari-slides

run-basic: ## An Atari that starts at READY
	@uv run safari-basic

run-widgets: ## A tour of every widget
	@uv run safari-widgets

run-reader: ## Books, page by page
	@uv run safari-reader

run-fed: ## Mastodon, with a demo that needs no account
	@uv run safari-fed

run-specimen: ## Font, inverse video and block graphics
	@uv run safari-specimen

##@ Make an app

guide: ## Print the guide to writing an app
	@uv run safari-ui guide

new-app: ## Create an app: make new-app NAME=recipes
	@uv run safari-ui new "$(NAME)"

##@ Ship

exe: ## Build the standalone program in dist-exe/Safari, and check it
	@uv run --isolated --locked --no-default-groups --group exe pyinstaller packaging/safari.py \
		--name Safari --onedir --windowed --noconfirm --log-level ERROR \
		--distpath dist-exe --workpath build/exe --specpath build/exe \
		--collect-all safari_ui --collect-all safari_apps --copy-metadata safari-framework \
		--collect-all enchant --collect-submodules keyring.backends --copy-metadata keyring
	@SAFARI_HOME=build/exe/home ./dist-exe/Safari/Safari --check build/exe/check.json || \
		{ cat build/exe/check.json; exit 1; }
	@echo "dist-exe/Safari is ready"

##@ Quality

test: ## Run the tests, with a short visit from the monkey
	@uv run pytest -q

coverage: ## Tests with coverage; fails below the floors in scripts/coverage_floor.py
	@uv run pytest -q --ignore tests/test_monkey.py --cov --cov-report=json:build/coverage.json \
		--cov-report=html:build/coverage
	@uv run python scripts/coverage_floor.py build/coverage.json

screens: ## Approve how all screens look now; then read the difference in git
	@APPROVE_SCREENS=1 uv run pytest -q tests/test_screens.py tests/test_pictures.py
	@git status --short tests/screens

monkey: ## A long visit from the monkey: make monkey MONKEY_ROUNDS=100
	@MONKEY_ROUNDS=$(or $(MONKEY_ROUNDS),40) uv run pytest -q tests/test_monkey.py

deep: ## Look much longer for an input that breaks a rule
	@HYPOTHESIS_PROFILE=deep uv run pytest -q tests/test_properties.py

monkey-short:
	@uv run pytest -q tests/test_monkey.py

mutants: ## Plant bugs and see whether the tests notice (Linux; some minutes)
	@bash scripts/mutation.sh

lint: ## Ruff
	@uv run ruff check --quiet .
	@uv run ruff format --quiet --check .

mypy: ## Type-check
	@uv run mypy --no-error-summary

format: ## Fix formatting and simple lint
	@uv run ruff check --quiet --fix .
	@uv run ruff format --quiet .

changelog: ## Check the changelog's format
	@uv run kaclm validate >/dev/null

check: coverage monkey-short lint mypy changelog ## Everything; run before calling work done
