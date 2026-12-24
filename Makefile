BACKUP_DIR ?= $(HOME)/backups/stockanalyst
export BACKUP_DIR

SYSTEMD_USER_DIR = $(HOME)/.config/systemd/user

.PHONY: help app app-react frontend-dev api-types load test test-ui db-up db-down db-restart db-status db-logs db-psql db-schema db-backup db-backup-schedule db-backup-unschedule db-restore db-reset

help:
	@echo "  app         Start the single-ticker Streamlit app (needs db-up)"
	@echo "  app-react   Start the new version, with a React client, on port 8502 (needs db-up; first add its address to Google)"
	@echo "  frontend-dev  Serve the React client on port 5173, updated as you edit it (needs app-react)"
	@echo "  api-types   Generate the client's types from the API, after changing it"
	@echo "  load        Download fresh data from Yahoo Finance into the database (TICKERS=\"TEF.MC SAN.MC\" for just those)"
	@echo "  test        Run the unit tests"
	@echo "  test-ui     Test the pages in a browser (first: uv run playwright install --only-shell chromium)"
	@echo "Database targets:"
	@echo "  db-up       Start the Postgres container"
	@echo "  db-down     Stop the container (data is kept)"
	@echo "  db-restart  Restart the container"
	@echo "  db-status   Show container status and health, and the latest backup"
	@echo "  db-logs     Follow the container logs"
	@echo "  db-psql     Open a psql shell"
	@echo "  db-schema   Apply db/init/*.sql to the running database"
	@echo "  db-backup   Back up the whole database to BACKUP_DIR (default ~/backups/stockanalyst)"
	@echo "  db-backup-schedule    Back up every day, with a systemd user timer"
	@echo "  db-backup-unschedule  Stop the daily backups"
	@echo "  db-restore  Replace the data with a backup (FILE=path; asks for confirmation, and backs up first)"
	@echo "  db-reset    Delete all data and recreate the database (asks for confirmation, and backs up first unless SKIP_BACKUP=1)"

app:
	uv run streamlit run app.py

# npm ci installs exactly what package-lock.json says.
frontend/node_modules/.package-lock.json: frontend/package-lock.json
	cd frontend && npm ci --no-fund --no-audit
	@touch $@

frontend/dist/index.html: frontend/node_modules/.package-lock.json frontend/index.html frontend/vite.config.ts $(shell find frontend/src -type f)
	cd frontend && npm run build

app-react: frontend/dist/index.html
	uv run python api.py

frontend-dev: frontend/node_modules/.package-lock.json
	cd frontend && npm run dev

api-types: frontend/node_modules/.package-lock.json
	uv run python -m stockanalyst.adapters.api.describe > frontend/openapi.json
	cd frontend && npx openapi-typescript openapi.json -o src/api/schema.d.ts

load:
	uv run python update_db.py $(TICKERS)

test: frontend/node_modules/.package-lock.json
	uv run pytest
	cd frontend && npm test

test-ui: frontend/dist/index.html
	uv run pytest tests/ui -n 6 --ui streamlit
	uv run pytest tests/ui -n 6 --ui react

db-up:
	docker compose up -d db

db-down:
	docker compose down

db-restart:
	docker compose restart db

db-status:
	docker compose ps
	@latest=$$(ls -t "$(BACKUP_DIR)"/stockanalyst-*.dump 2>/dev/null | head -n 1); \
	if [ -n "$$latest" ]; then \
		echo "Latest backup: $$(date -r "$$latest" '+%Y-%m-%d %H:%M') ($$latest)"; \
	else \
		echo "Latest backup: none in $(BACKUP_DIR)"; \
	fi

db-logs:
	docker compose logs -f db

db-psql:
	docker compose exec db sh -c 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'

db-schema:
	@for f in db/init/*.sql; do \
		echo "Applying $$f"; \
		docker compose exec -T db sh -c 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -v ON_ERROR_STOP=1' < $$f || exit 1; \
	done

db-backup:
	@scripts/db_backup.sh

# Other characters are special to sed or systemd.
db-backup-schedule:
	@if printf '%s\n' "$(CURDIR)" "$(BACKUP_DIR)" | grep -qvE '^/[[:alnum:] /._,:=@+-]*$$'; then \
		echo "The project folder and BACKUP_DIR must be absolute paths without special characters" >&2; \
		exit 1; \
	fi
	@mkdir -p "$(SYSTEMD_USER_DIR)"
	@sed -e 's|@PROJECT@|$(CURDIR)|' -e 's|@BACKUP_DIR@|$(BACKUP_DIR)|' ops/stockanalyst-backup.service \
		> "$(SYSTEMD_USER_DIR)/stockanalyst-backup.service"
	@cp ops/stockanalyst-backup.timer "$(SYSTEMD_USER_DIR)/"
	systemctl --user daemon-reload
	systemctl --user enable --now stockanalyst-backup.timer

db-backup-unschedule:
	systemctl --user disable --now stockanalyst-backup.timer
	rm -f "$(SYSTEMD_USER_DIR)/stockanalyst-backup.service" "$(SYSTEMD_USER_DIR)/stockanalyst-backup.timer"
	systemctl --user daemon-reload

# An old backup may lack later schema changes.
db-restore:
	@scripts/db_restore.sh "$(FILE)"
	@$(MAKE) --no-print-directory db-schema

db-reset:
	@if [ "$(SKIP_BACKUP)" = 1 ]; then backup="WITHOUT a backup"; else backup="after backing it up"; fi; \
	printf "This deletes ALL database data, $$backup. Continue? [y/N] "; read ans; \
	if [ "$$ans" = "y" ]; then \
		if [ "$(SKIP_BACKUP)" != 1 ] && ! scripts/db_backup.sh before-reset; then \
			echo "Nothing was deleted. To reset without a backup: make db-reset SKIP_BACKUP=1" >&2; \
			exit 1; \
		fi; \
		docker compose down -v && docker compose up -d db; \
	else \
		echo "Aborted."; \
	fi
