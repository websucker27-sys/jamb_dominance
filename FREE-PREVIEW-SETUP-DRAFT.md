# No-cost Preview sandbox setup (draft only; not executed)

This is an alternative to Supabase database branching. It reuses the existing Supabase **project/database infrastructure** but creates a separate restricted PostgreSQL login. It is **logical isolation, not a separate database/compute/backup boundary**. Production tables and credentials must remain untouched. The app's Preview namespace mode refuses to start if its DB login has dangerous access to existing `public` tables or roles.

## Current state

- No Supabase branch was created: Supabase reports branching requires Pro or higher.
- No Vercel or Supabase configuration has been changed.
- Vercel currently has only the Production-scoped `DATABASE_URL`.
- Do not copy/decrypt the Production `DATABASE_URL` for Preview.

## Human review/approval gate

Before running any SQL, review the role privileges and approve creating one PostgreSQL login role named `jd_authpreview`, granting it `CONNECT` and database-level `CREATE` only (needed because each new test learner gets a new schema). It must not be a member of `postgres`, `service_role`, `anon`, or `authenticated`; it must not have `BYPASSRLS`, `SUPERUSER`, or `CREATE` on the existing `public` schema. The app verifies these conditions on startup and fails closed if they are not met.

Use a new random, URL-safe password (letters and digits only, at least 32 chars). Keep it private and do not send it in chat. Store it in Vercel as a Preview-only secret. No Production environment variable should be edited.

## SQL shape to review

Run only from the Supabase SQL editor as the project database owner, after approval. Replace the password literal locally with your own newly generated random URL-safe password; do not paste it into a public document or commit it.

```sql
CREATE ROLE jd_authpreview
  LOGIN
  PASSWORD 'REPLACE_WITH_PRIVATE_RANDOM_URL_SAFE_PASSWORD'
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;

DO $$
BEGIN
  EXECUTE format(
    'GRANT CONNECT, CREATE ON DATABASE %I TO jd_authpreview',
    current_database()
  );
END $$;

REVOKE ALL ON SCHEMA public FROM jd_authpreview;
```

Do **not** run this if the role already exists; inspect first. The code then creates only `jd_authpreview_auth`, `jd_authpreview_legacy`, and `jd_authpreview_learner_<random-id>` schemas. It disables legacy-data import when `JD_DB_NAMESPACE` is set. It never assigns production legacy records to preview learners.

## Vercel Preview variables (only after SQL is approved and role tested)

In the `jamb-dominance` Vercel project, add these with target **Preview only** and (if available) Git branch scope `auth-isolation-preview`:

- `DATABASE_URL`: connect as `jd_authpreview` using the same Supabase host/database, URL-encode the generated password if needed; never use the Production URL/role.
- `CREATOR_USERNAME`: a throwaway Preview admin username.
- `CREATOR_PASSWORD`: a distinct random Preview bootstrap secret, 16+ characters.
- `JD_DB_NAMESPACE`: `authpreview`.

Do not add these to Production. Do not deploy until the connection has been verified as the `jd_authpreview` role and the app's startup guard passes.

## Limitations / acceptance checks

This shares the Production Supabase project's compute, connection pool, and backup window. The role guard is designed to prevent Preview from reading/writing public learner tables, but this remains a weaker boundary than a separate database branch/project. Test first with `SELECT current_user`, `has_schema_privilege(current_user,'public','CREATE')`, `has_table_privilege(current_user,'public.attempts','SELECT')`, and role membership checks. `current_user` should be `jd_authpreview`; public CREATE and table privileges should be false; privileged role memberships and RLS bypass must be false. Never run any data import from the public schema.
