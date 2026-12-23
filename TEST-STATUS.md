# Regression status

Run locally with a fresh SQLite data directory and `CREATOR_USERNAME` + `CREATOR_PASSWORD` configured.

Verified in the latest successful run:
- Anonymous API access denied; authenticated learner app route redirects until password changed.
- Admin and learner sign-in, admin dashboard access, learner restriction from admin API/page.
- Forced temporary-password change and admin password reset revoking active sessions.
- Two learner accounts have separate progress stores.
- Legacy attempt copied only after explicit confirmation, source retained, repeat copy rejected.
- Practice attempt, logout, session revocation.
- Smoke calls across principal study/read endpoints; no 401/403/500 after authentication (parameterized routes used valid sample inputs).
- JavaScript in login, change-password, admin, and learner pages passes `node --check`.
- PostgreSQL SQL translation spot-checks for DDL timestamps, upserts, and interval predicates.

Additional preview-sandbox code now supports `JD_DB_NAMESPACE` to route auth, legacy baseline, and learner tables into only an allowlisted namespaced schema family; it disables legacy import, refuses to run in `VERCEL_ENV=production`, and performs a startup privilege/RLS check before any schema/table writes. The namespace allowlist and fail-closed environment guards passed local unit checks; the original SQLite auth/isolation regression suite and all inline-JS syntax checks still pass.

Latest local regression checks for the newly added features: anonymous calls to admin endpoints returned 401; creator login succeeded; admin health returned healthy; learner submitted a question dispute that appeared in admin review without username/user ID; learner submitted a data-removal request; creator fulfillment removed only that isolated test account/store. Inline JS syntax checks and Python compilation passed. A failed preliminary test left a temporary regression account which was cleaned up. These are smoke/regression checks, not exhaustive integration tests.

Not verified: real Supabase/PostgreSQL integration of the restricted-role mode and new table migrations, Vercel build/runtime, creation of the restricted database role, production data migration/backup, rate-limit behavior under concurrent load, full browser accessibility/mobile UX, and external uptime/alerting. **No Supabase role/schema, Vercel variable, or deployment was created/changed.** The free same-project staging option shares DB compute and is weaker than a separate branch/database. A local test emits a Starlette/httpx deprecation warning; functionality passed.
