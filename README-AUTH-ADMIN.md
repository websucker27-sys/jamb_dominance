# JAMB Dominance auth/admin isolated patch

This is a **separate copy**, not deployed. Production source and deployment remain unchanged. Review `../JAMB-Dominance-auth-admin-deploy-guide.md` for Vercel/GitHub handoff. Code needs a production PostgreSQL smoke test against Supabase before a user-facing rollout.

- `app/main.py`: server-side learner/admin authentication, rate-limited login, forced temporary-password changes, role-gated admin routes, PostgreSQL learner schemas or local SQLite learner files, and explicit one-time legacy copy.
- `app/static/index.html`: learner sign-in state and protected API handling.
- `requirements.txt`: FastAPI/Uvicorn and Psycopg 3.
- `.env.example`: safe configuration names only; never commit real secrets.

Run locally with Python 3.11+:

```sh
python -m pip install -r requirements.txt
CREATOR_USERNAME=owner CREATOR_PASSWORD='use-a-strong-16-character-secret' uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Local auth/data are stored under `data/` (ignored by Git). Set `DATABASE_URL` to PostgreSQL for production; make sure the connection role can create schemas, tables, and enforce privileges. Set `CREATOR_USERNAME` and `CREATOR_PASSWORD` in Vercel before deploying. Do not disable auth for production.

For a no-cost Preview sandbox in the same Supabase project, `JD_DB_NAMESPACE=authpreview` is an optional staging-only mode. It routes auth, baseline, and learner data into `jd_authpreview_*` schemas, disables legacy import, and fails startup unless the PostgreSQL login is non-superuser, lacks `BYPASSRLS`, cannot create objects in `public`, is not a member of Supabase privileged roles, and cannot access existing public tables. The login still needs database-level `CREATE` so the app can create its namespaced learner schemas. This is logical data isolation on shared infrastructure, not a separate database or compute boundary. It requires a separate restricted DB login and a deliberate SQL setup; never use the existing Production `DATABASE_URL` as the Preview secret.

The admin dashboard displays aggregate learner metrics; learner records are schema-isolated server-side. Learners see a privacy notice: the creator can see per-learner aggregate attempts/accuracy and question-report content, but not question-by-question study history in the dashboard. Question reports are stored centrally without reporter identity and can be marked reviewed by the creator. The health panel probes the auth store, current learner-scoped store, and loaded question bank; it is a lightweight application check, not external uptime monitoring. Learners can request account/progress removal; only the creator can fulfill that request, and fulfillment permanently deletes that learner's isolated store and login. The UI requires a final confirmation.

Any old shared data must be copied only after the owner confirms sole ownership; copy leaves the source intact. Local API tests cover report visibility, privacy filtering, health authorization and removal on an isolated test account. PostgreSQL/Vercel preview, external monitoring, production migrations, and live rollout remain unverified and have not been performed.
