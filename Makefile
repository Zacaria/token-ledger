.PHONY: up down logs ci test infra-check workflow-check
up:
	docker compose up --build --wait -d
down:
	docker compose down
logs:
	docker compose logs -f app
test:
	./scripts/test-stack.sh
infra-check:
	./scripts/check-infra.sh
workflow-check:
	python3 scripts/test-pr-title.py
	docker run --rm --network none -v "$(CURDIR)/.github/workflows:/work:ro" -w /work rhysd/actionlint:1.7.7 ci.yml lint.yml release.yml pr-title.yml
ci: workflow-check infra-check test
