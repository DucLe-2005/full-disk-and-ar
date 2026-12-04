SHELL := /bin/sh

DOCKER_COMPOSE = docker compose
DEV_COMPOSE := $(DOCKER_COMPOSE) -f docker-compose.yml -f docker-compose.dev.yml
TEST_COMPOSE := $(DOCKER_COMPOSE) -f docker-compose.test.yml
PROD_COMPOSE := $(DOCKER_COMPOSE) -f docker-compose.prod.yml

START_TIME ?= 2026-01-01
END_TIME ?=
export START_TIME END_TIME

define sync_forecast_window
status=0; \
$(1) exec -T solar-events-api python scrape_window.py --start-time "$(2)" --end-time "$(3)" || status=1; \
$(1) run $(4) --rm -T predictor --start-time "$(2)" --end-time "$(3)" $(5) || status=1; \
exit $$status
endef

.DEFAULT_GOAL := help

.PHONY: help up down purge pages-build pages-publish pages-update \
	backfill prod-pull prod-up prod-backfill test test-api test-solar-events test-web

help: ## Show the available commands.
	@awk 'BEGIN {FS = ":.*## "; printf "Usage: make <target>\n\n"} /^[a-zA-Z0-9_-]+:.*## / {printf "  %-20s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

up: ## Build the images and start the development stack.
		
	$(DEV_COMPOSE) up -d --build --wait

down: ## Stop and remove containers and networks while keeping data volumes.
	$(DEV_COMPOSE) down --remove-orphans

purge: ## Stop the stack and delete its containers and data volumes.
	$(DEV_COMPOSE) down --volumes --remove-orphans

pages-build: ## Install frontend dependencies and build the static dashboard.
	npm --prefix web ci
	npm --prefix web run build:pages

pages-publish: ## Publish the built dashboard and preserve the forecast snapshot.
	python3 deploy/pages/publish.py

pages-update: ## Run one forecast and publish the rolling snapshot on the Linux host.
	deploy/pages/run-hourly.sh

backfill: ## Sync events and forecasts from START_TIME (default 2026-01-01) through END_TIME.
	@test -n "$$START_TIME" && test -n "$$END_TIME" || (echo "START_TIME and END_TIME are required" >&2; exit 2)
	$(DEV_COMPOSE) up -d --wait solar-events-api
	$(call sync_forecast_window,$(DEV_COMPOSE),$$START_TIME,$$END_TIME)

test-api: ## Run the main API test suite.
	$(TEST_COMPOSE) run --build --rm api-test

test-solar-events: ## Run the solar-events service test suite.
	$(TEST_COMPOSE) run --build --rm solar-events-test

test-web: ## Run the web test suite.
	$(TEST_COMPOSE) run --build --rm web-test

prod-pull: ## Pull images declared by the production Compose file.
	$(PROD_COMPOSE) --profile forecast pull

prod-up: ## Start the production stack using previously pulled images.
	$(PROD_COMPOSE) up -d --wait --no-build --pull never

prod-backfill: ## Sync production events and forecasts from START_TIME through END_TIME.
	@test -n "$$START_TIME" && test -n "$$END_TIME" || (echo "START_TIME and END_TIME are required" >&2; exit 2)
	$(call sync_forecast_window,$(PROD_COMPOSE),$$START_TIME,$$END_TIME,--no-deps --pull never)

test: test-api test-solar-events test-web ## Run all isolated test suites.
