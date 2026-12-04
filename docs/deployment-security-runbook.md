# Deployment and security gates

This runbook prepares the existing Docker/FastAPI, Neo4j, Supabase, Cloud Run,
and GitHub Pages architecture. It does not authorize or perform remote changes,
service creation, credential rotation, deployment, or publication.

## Required gates before public deployment

Do not grant public Cloud Run invocation or publish Pages until the owner has
reviewed the following evidence:

1. A dedicated Neo4j database identity has database-enforced read-only access.
2. The Supabase audit below shows no effective write, truncate, schema-creation,
   or unauthorized function privileges for API roles.
3. The assistant requires a separately supplied access code, its token exists
   only in Secret Manager, and an OpenAI project hard spend limit is configured.
4. The Cloud Run deployment uses a least-privilege runtime identity, bounded
   scaling, and an approved Pages origin.
5. CI, clean-checkout Docker smoke tests, security checks, and authenticated
   deployment health checks pass.

## Neo4j Aura read-only identity

The existing application already opens Neo4j sessions with the driver's
`READ_ACCESS` mode. That is an application-side guard, not a substitute for
database authorization.

1. In Aura Console, confirm the instance tier and open **Users and roles**.
   Neo4j documents custom RBAC for AuraDB Business Critical and Virtual
   Dedicated Cloud. If this Aura instance does not expose database roles, stop:
   a database-enforced least-privilege identity cannot be established on that
   tier through the supported RBAC path.
2. Create a separate database user for the web backend. Assign only the built-in
   `reader` role, or a custom role limited to `ACCESS` and `MATCH` on the
   application database. The built-in role may be broader than a single graph;
   prefer a custom database-scoped role when the Aura tier supports it. Do not
   assign `admin`, `editor`, `publisher`, or `architect`; do not reuse the
   owner/admin account.
3. For a custom role, deny graph writes and procedure/user-function execution
   unless a documented application query requires them. Review the effective
   `PUBLIC` role as well: Neo4j documents default procedure and function
   execution for `PUBLIC`. The backend currently uses direct read queries and
   does not need procedures.
4. In Aura's query console, inspect `SHOW ROLE PUBLIC PRIVILEGES` and
   `SHOW ROLE reader PRIVILEGES`; inspect the new user's assigned roles and
   effective privileges using the Aura-supported `SHOW USER ... PRIVILEGES`
   command. Confirm there is no effective graph-write or schema-write
   privilege and that access is limited to the intended graph wherever the
   Aura tier supports that scope.
5. Set the new username/password in the approved Secret Manager secrets
   `QIAL_NEO4J_USERNAME` and `QIAL_NEO4J_PASSWORD`, then verify the local
   read-only application can query using that identity before authorizing a
   deployment.

Do not change Aura privileges or reuse administrator credentials as part of CI.
If the tier has no supported separate read-only user, public deployment remains
blocked pending an owner-approved tier or provider-supported alternative.

## Supabase read-only audit

An expanded read-only audit is available at
[`sql/security/read_only_audit.sql`](../sql/security/read_only_audit.sql). An
authorized Supabase project owner should run it in the SQL Editor against the
correct project, review every result set, and retain the output with the
deployment approval. It checks effective grants for both `anon` and
`authenticated`, RLS state/policies, function execution permissions, and
prohibited write/truncate/schema privileges.

This audit has not been run against the live Supabase project. Do not perform
destructive permission probes. Any unexpected effective write privilege,
disabled required RLS policy, or public function execution must be resolved
and re-audited by an authorized administrator before deployment.

## Assistant access, rate and spend controls

- The Cloud Run workflow sets `QIAL_REQUIRE_ASSISTANT_ACCESS=true`; the backend
  access code is a Secret Manager value, never a GitHub Actions variable or a
  Vite `VITE_*` setting. Researchers enter the code in the Assistant UI; the
  frontend sends it in an Authorization header, not in the request body or
  static bundle.
- Set CORS to the exact HTTPS GitHub Pages origin, without a path. CORS limits
  browser origins; it is not authentication and does not stop scripts or
  direct HTTP clients.
- The backend rejects requests larger than 64 KiB, limits messages to 4,000
  characters, retains at most eight history turns, and bounds tool use. The
  existing default rate limits are five requests per minute and 20 per day per
  process. They are in-memory and reset on process restart; with Cloud Run
  scaling to two instances, they are not a durable global limit.
- Before enabling public invocation, configure an OpenAI project hard spend
  limit and usage alerts, and verify the project/key assigned to this service.
  Alerts are not a hard cap, and provider enforcement can lag. Do not treat
  CORS or the shared access code as a global billing limit. If a durable
  cross-instance quota is required, the owner must approve a backing service;
  none is introduced by this change.
- Never enable public invocation until the access code and hard spend control
  are verified. The Cloud Run workflow deploys a private service by default.
  Public `allUsers` invocation is a separate, owner-approved IAM action.

## GitHub Actions and Cloud Run preparation

The CI workflow runs deterministic backend/pipeline/validation and frontend
tests, TypeScript/Vite production build, repository security checks, Docker
image-layer scanning, and a synthetic clean-checkout smoke test. It uses no
production credentials and makes no paid provider calls.

The manually dispatched Cloud Run workflow defaults to `deploy: false`, uses
Workload Identity Federation, deploys a private revision, and verifies health
with an authenticated request. Before an owner enables it:

1. Configure the GitHub `cloud-run-production` environment with required
   reviewers and restrict deployment branches.
2. Set Actions variables for the project, region, service, Artifact Registry
   repository, Workload Identity provider, deployer/runtime service accounts,
   Neo4j URI/database, Supabase public configuration, Pages origin, and model.
   Do not put credentials in Actions variables.
3. An authorized GCP administrator enables the existing Cloud Run and Artifact
   Registry APIs and provisions the Artifact Registry repository if absent.
   Configure Workload Identity Federation with an attribute condition limited
   to this repository and the approved deployment branch.
4. Grant the deployer only the permissions needed to push to that repository,
   deploy this Cloud Run service, attach the runtime service account, and invoke
   the private service for its smoke test. Grant the Cloud Run runtime identity
   Secret Accessor only on this service's OpenAI key, Neo4j username/password,
   and assistant-code secrets; do not grant project-wide Secret Accessor.
5. Store versioned secrets in Secret Manager:
   `QIAL_OPENAI_API_KEY`, `QIAL_NEO4J_USERNAME`, `QIAL_NEO4J_PASSWORD`, and
   `QIAL_ASSISTANT_ACCESS_TOKEN`. Configure the OpenAI project hard limit and
   Neo4j least-privilege credentials before dispatch.
6. Review the workflow's limits (one vCPU, 1 GiB memory, zero minimum and two
   maximum instances, concurrency four, 90-second request timeout), health
   probes, environment values, and authenticated health result.
7. After all security gates pass and the owner explicitly approves public API
   access, an authorized administrator may grant `roles/run.invoker` to
   `allUsers` on only this service. This is not part of the workflow. Verify
   the access-code gate and spend control again before that IAM change.

Keep Cloud Run minimum instances at zero unless the owner approves the ongoing
cost. Apply an Artifact Registry cleanup policy for superseded image tags and
revisions. Cloud Run, Artifact Registry, Secret Manager, GitHub Actions, and
OpenAI usage can incur costs; no cost estimate is possible without region,
traffic, and the approved provider budget.

## GitHub Pages deployment preparation

The manually dispatched Pages workflow defaults to `publish: false`. Before
approval, an owner must enable Pages for this repository using **GitHub Actions**
as the build/deployment source, configure the `github-pages` environment with
reviewers/branch protection, and set Actions variables:

- `VITE_API_BASE_URL`: the approved Cloud Run HTTPS URL ending in `/api`.
- `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY`: approved public Supabase
  configuration only.

The Vite production check rejects non-HTTPS API URLs, credentials in URLs,
localhost, and paths other than `/api`. The build retains the existing
`/QIAL-Mouse-Database-Website/` base path and includes no OpenAI, Neo4j, or
assistant access credential. The deployed frontend is not usable against a
private Cloud Run API from a public browser; do not publish until the API's
public-access security gate is approved.

## Smoke test, rollback, and cost handling

After an approved deployment, verify `GET /api/health` over HTTPS using an
authorized identity, confirm provider configuration booleans and
`assistant_access_required: true` plus `assistant_access_configured: true`,
verify the approved Pages origin in CORS,
and confirm an unauthenticated chat request is denied before provider access.
Use mocked responses for browser conversation tests; do not run paid chat
requests as a smoke test.

Cloud Run creates immutable revisions. Record the last known-good revision
before rollout; an authorized operator can roll traffic back with:

```sh
gcloud run services update-traffic "$SERVICE" \
  --project "$PROJECT_ID" \
  --region "$REGION" \
  --to-revisions="$PREVIOUS_REVISION=100"
```

For Pages, disable the workflow input and redeploy the last reviewed commit
after approval; do not edit the deployed artifact in place. Check Cloud Run
instance, request, and egress metrics; Artifact Registry storage; Secret Manager
usage; GitHub Actions consumption; and OpenAI project usage after each rollout.

## Official references

- [Neo4j Aura role-based access control](https://support.neo4j.com/s/article/5787249790739-Role-Based-Access-Control-RBAC-in-Neo4j-Aura)
- [Neo4j role management and built-in roles](https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-roles/)
- [Cloud Run service secrets](https://docs.cloud.google.com/run/docs/configuring/services/secrets)
- [Cloud Run container health checks](https://docs.cloud.google.com/run/docs/configuring/instances/healthchecks)
- [GitHub Pages custom workflows](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)
- [Supabase API security](https://supabase.com/docs/guides/api/securing-your-api)
- [Supabase row-level security](https://supabase.com/docs/guides/database/postgres/row-level-security)
- [OpenAI API spend limits](https://developers.openai.com/api/docs/guides/spend-limits)
