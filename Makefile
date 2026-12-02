.PHONY: up down logs ci test infra-check
LOCAL = docker compose -p token-ledger -f compose.yaml -f compose.local.yaml
up:
	$(LOCAL) up --build --wait -d
down:
	$(LOCAL) down
logs:
	$(LOCAL) logs -f app
test:
	./scripts/test-stack.sh
infra-check:
	./scripts/check-infra.sh
workflow-check:
	docker run --rm --network none -v "$(CURDIR)/.github/workflows:/work:ro" -w /work rhysd/actionlint:1.7.7 ci.yml release.yml
ci: workflow-check infra-check test
