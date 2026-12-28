# LLMs: output is quiet by default to save tokens.

.DEFAULT_GOAL := help

##@ Start here

.PHONY: help install run run-writer run-memo run-file run-widgets run-reader run-fed run-specimen new-app guide test lint mypy format check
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

##@ Quality

test: ## Run the tests
	@uv run pytest -q

lint: ## Ruff
	@uv run ruff check --quiet .
	@uv run ruff format --quiet --check .

mypy: ## Type-check
	@uv run mypy --no-error-summary

format: ## Fix formatting and simple lint
	@uv run ruff check --quiet --fix .
	@uv run ruff format --quiet .

check: test lint mypy ## Everything; run before calling work done
