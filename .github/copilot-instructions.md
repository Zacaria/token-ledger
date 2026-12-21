Agent rules, layout and commands are in `AGENTS.md`; run and team workflow are in `CONTRIBUTING.md`: « Run locally »,
« Native checks without Docker » and « Contribuer ». Every change goes through its own pull
request with the `Linux` and `Windows` checks green; never push to `main`.

When reviewing a pull request, check in priority:
- a test covers the changed behaviour;
- model changes come with their migration, API/MCP changes with `docs/` and `openapi.yaml`;
- nothing breaks on Windows (hard-coded `/` paths, shell-only commands);
- no secret, `.env` file or personal data is committed;
- deployment files (`infra/`, `release.yml`, `scripts/release.sh`, `railway.json`) are untouched
  unless the PR says why.

Write review comments in simple French: the team includes non-developers.
