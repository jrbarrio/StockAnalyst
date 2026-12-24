POSTGRES_USER ?= stockanalyst
POSTGRES_DB   ?= stockanalyst

.PHONY: help app load test test-ui db-up db-down db-restart db-status db-logs db-psql db-schema db-reset

help:
	@echo "  app         Start the single-ticker Streamlit app (needs db-up)"
	@echo "  load        Download fresh data from Yahoo Finance into the database (TICKERS=\"TEF.MC SAN.MC\" for just those)"
	@echo "  test        Run the unit tests"
	@echo "  test-ui     Test the pages in a browser (first: uv run playwright install --only-shell chromium)"
	@echo "Database targets:"
	@echo "  db-up       Start the Postgres container"
	@echo "  db-down     Stop the container (data is kept)"
	@echo "  db-restart  Restart the container"
	@echo "  db-status   Show container status and health"
	@echo "  db-logs     Follow the container logs"
	@echo "  db-psql     Open a psql shell"
	@echo "  db-schema   Apply db/init/*.sql to the running database"
	@echo "  db-reset    Delete all data and recreate the database (asks for confirmation)"

app:
	uv run streamlit run app.py

load:
	uv run python update_db.py $(TICKERS)

test:
	uv run pytest

test-ui:
	uv run pytest tests/ui -n 6

db-up:
	docker compose up -d db

db-down:
	docker compose down

db-restart:
	docker compose restart db

db-status:
	docker compose ps

db-logs:
	docker compose logs -f db

db-psql:
	docker compose exec db psql -U $(POSTGRES_USER) -d $(POSTGRES_DB)

db-schema:
	@for f in db/init/*.sql; do \
		echo "Applying $$f"; \
		docker compose exec -T db psql -U $(POSTGRES_USER) -d $(POSTGRES_DB) -v ON_ERROR_STOP=1 < $$f || exit 1; \
	done

db-reset:
	@read -p "This deletes ALL database data. Continue? [y/N] " ans; \
	if [ "$$ans" = "y" ]; then \
		docker compose down -v && docker compose up -d db; \
	else \
		echo "Aborted."; \
	fi
