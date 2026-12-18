# Decision log

Short notes on why v2 is built the way it is. Add a line whenever you make a choice.

| Date | Decision | Why |
|---|---|---|
| 2026-12-18 | Keep v1 in `v1/`, build v2 in `v2/` in the same repo | Compare v1 and v2 directly |
| 2026-12-18 | React (JavaScript) frontend | Already familiar; learn integration, not a new language |
| 2026-12-18 | FastAPI backend | Same language as the ML code; automatic validation and API docs |
| 2026-12-18 | PostgreSQL | Real multi-user database, used in industry |
| 2026-12-18 | Model in a separate worker process | Video processing must not slow down the API |
| 2026-12-18 | Public datasets only | No personal data; reproducible |
| 2026-12-18 | Only teachers/organisers log in | Students are records, not users |
