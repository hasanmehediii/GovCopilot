.PHONY: setup dev test lint build up down ingest
setup:
	npm install
	npm run setup
dev:
	npm run dev
test:
	npm test
lint:
	npm run lint
build:
	npm run build
up:
	docker compose --profile app up --build -d
down:
	docker compose --profile app down
ingest:
	npm run ingest
