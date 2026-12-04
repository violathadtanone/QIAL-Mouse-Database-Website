# Deployment and security gates

This runbook prepares the existing Docker/FastAPI, Neo4j, Supabase, Cloud Run,
and GitHub Pages architecture. It does not authorize or perform remote changes,
service creation, credential rotation, deployment, or publication.

## Deployment gates

### Frontend-only Pages

The static frontend can be deployed independently of the hosted Assistant.
Before publishing, an authorized owner must approve the public Supabase
records, static analysis artifacts, and any remote GCS imaging objects the site
can access. The owner must review existing Supabase security findings and
GraphQL/future-object qualifications, confirm applicable GCS object access, use
only the public Supabase URL and publishable key, select `frontend-only`, and
verify the resulting Pages site. This mode sends no Assistant API request and
includes no Neo4j/OpenAI credentials. It does not expose the FastAPI backend or
authorize public Cloud Run invocation.

### Hosted Assistant or other public backend exposure

Do not grant public Cloud Run invocation or publish an Assistant-connected
frontend until all of these are separately reviewed:

1. The accepted AuraDB Free privilege limitation and application compensating
   controls are documented and explicitly considered for backend exposure.
2. The owner-reviewed Supabase catalog results are retained; publication
   approval, GraphQL exposure, and future-object qualifications are addressed.
3. Cloud Run IAM, application access-code behavior, CORS origin, per-process
   limits, and the actual OpenAI project/key spend configuration are reviewed.
   These controls are not interchangeable.
4. The Cloud Run runtime identity is least-privilege and deployment scaling is
   bounded; this does not remove the AuraDB privilege limitation.
5. CI, clean-checkout Docker smoke, security checks, and authenticated health
   checks pass.

## Neo4j AuraDB Free: accepted residual risk

The owner has approved retaining the existing AuraDB Free subscription after an
independent audit. The audited application credentials have `PUBLIC` and
`console_admin_free` roles, including effective graph `MATCH` and `WRITE`
privileges plus broad procedure/function, data-loading, index, and constraint
management privileges. Fine-grained database privilege management is not
available on this subscription. The application's Neo4j credentials therefore
remain write-capable; database-enforced least-privilege access is an unresolved
infrastructure limitation, not a completed security control.

The backend compensates at the application layer with approved parameterized
read queries, bounded graph retrieval, no arbitrary AI-generated Cypher
execution, read-mode transaction routing, protected backend access,
server-side credential storage, and safe logging. The driver's `READ_ACCESS`
mode is a routing hint and application guard; it is not database authorization
and does not remove the account's write privileges.

Do not repeat the audit, upgrade the subscription, recreate or re-ingest the
graph, or attempt to change its privileges as part of this work. The owner's
decision to retain AuraDB Free accepts this specific residual risk only; it does
not authorize public backend exposure. Preserve these controls and disclose the
database privilege limitation in deployment approval and the Phase 11 report.

## Supabase: verified current-table controls and qualifications

The owner has completed and reviewed a live PostgreSQL catalog audit of the
existing project. All 15 research tables have RLS enabled and a `Public read
only` SELECT policy for both API roles (`anon` and `authenticated`). Across all
30 role/table combinations, effective privileges are SELECT-only: INSERT,
UPDATE, DELETE, TRUNCATE, REFERENCES, and TRIGGER are denied. No additional
column-level write grants were found. Neither API role has superuser,
schema-creation, or RLS-bypass privileges. The exposed schemas are `public` and
`graphql_public`; automatic Data API exposure of newly created tables is
disabled. The API row cap is 1,000, compatible with the pipeline's page size of
500.

The audit also confirmed `public.rls_auto_enable` is a `SECURITY DEFINER`
event-trigger function with restricted `pg_catalog` search path. The
`ensure_rls` event trigger is enabled for `ddl_command_end`. Its complete
function body was not independently inspected. This is the automatic RLS
event-trigger mechanism, not an ordinary research RPC. Preserve the function
and trigger unchanged.

Supabase Security Advisor was unavailable under the project's current access;
this is an audit-tool limitation, not an identified implementation failure.
The catalog review independently covered existing table/column grants, RLS
policies, API roles, schema permissions, and database constraints, but it is
not an exhaustive infrastructure security certification. Future-object default
privileges require an authorized administrative review before adding research
tables. GraphQL exposure remains a consideration. Publication of existing
research records still requires appropriate scientific authorization.

The owner has decided to retain this Supabase configuration. Do not repeat the
completed audit or change grants, policies, functions, triggers, schemas, or
research records. No extra admin access or destructive probe is required for
this runbook update.

## Assistant access, rate and spend controls

- The Cloud Run workflow sets `QIAL_REQUIRE_ASSISTANT_ACCESS=true`; the backend
  access code is a Secret Manager value, never a GitHub Actions variable or a
  Vite `VITE_*` setting. Researchers enter the code in the Assistant UI; the
  frontend sends it in an Authorization header, not in the request body or
  static bundle.
- Set CORS to the exact HTTPS GitHub Pages origin, without a path. CORS limits
  browser origins; it is not authentication and does not stop scripts or
  direct HTTP clients.
- Cloud Run IAM controls whether a caller can invoke the private service. A
  GitHub Pages browser cannot mint the required Cloud Run identity token; the
  Assistant's application access code is not an IAM credential. Keep the
  service private unless a separately approved browser-compatible auth or
  server-side mediation design exists.
- The backend rejects requests larger than 64 KiB, limits messages to 4,000
  characters, retains at most eight history turns, and bounds tool use. The
  existing default rate limits are five requests per minute and 20 per day per
  process. They are in-memory and reset on process restart; with Cloud Run
  scaling to two instances, they do not impose a durable cross-instance limit.
- OpenAI documents optional monthly hard limits at organization, project, and
  API-key scope. An organization limit applies across its projects, a project
  limit applies to traffic billed to that project, and an API-key limit applies
  only to requests using that key. When tracked spend reaches an applicable
  enforced limit, affected requests can fail with HTTP 429; enforcement can
  lag and allow slight overage. Spend alerts and budgets are advisory unless
  hard-limit enforcement is explicitly enabled. No provider limit or project
  setting has been verified for this deployment; do not claim a guaranteed
  total-spend cap. The application's request counters remain process-local.
- Do not enable public invocation until the access-code design, Cloud Run IAM
  path, provider project/key, actual enforced spend limit, and their
  limitations are separately approved. The Cloud Run workflow deploys private
  by default. Public `allUsers` invocation is a separate, owner-approved IAM
  action and is not authorized by accepting the AuraDB Free limitation.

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
4. Bind that repository/branch-restricted workload principal to the deployer
   service account with `roles/iam.workloadIdentityUser`. Grant the deployer
   `roles/artifactregistry.writer` on the image repository, the Cloud Run
   deployment permissions required by this workflow (for example
   `roles/run.admin` or a reviewed custom role), and
   `roles/iam.serviceAccountUser` on the runtime service account so it can be
   attached to the service. Grant the deployer `roles/run.invoker` on this
   service for the authenticated health check. The workflow uses the
   impersonated deployer identity to mint an ID token with the Cloud Run
   service URL—not the `/api/health` path—as its audience, then sends it as a
   bearer token to `/api/health`. The runtime identity needs Secret Accessor
   only on this service's OpenAI key, Neo4j username/password, and assistant-code
   secrets; do not grant project-wide Secret Accessor. The required IAM
   bindings and token-generation permissions must be confirmed by an
   authorized GCP administrator; they are not verified here.
5. Store versioned secrets in Secret Manager:
   `QIAL_OPENAI_API_KEY`, `QIAL_NEO4J_USERNAME`, `QIAL_NEO4J_PASSWORD`, and
   `QIAL_ASSISTANT_ACCESS_TOKEN`. Have an authorized owner verify which
   organization-, project-, or API-key hard limits apply and whether enforcement
   is enabled; configure alerts separately. Use the approved AuraDB Free credentials only with the
   application-level controls described above; do not describe them as
   database-enforced read-only credentials.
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

The manually dispatched artifact-based Pages workflow defaults to
`publish: false` and now supports a frontend-only build independently of the
Assistant backend. This is the preferred initial publishing option. The user
must preserve the existing `gh-pages` branch and current published site until
the replacement is deployed and verified.

### Frontend-only GitHub Pages deployment

Before approval:

1. In **Settings → Pages**, select **GitHub Actions** as the build and
   deployment source. Configure the `github-pages` environment with the
   desired reviewers and branch restrictions.
2. Add repository Actions variables:
   - `SUPABASE_URL`: the approved HTTPS Supabase project URL.
   - `SUPABASE_PUBLISHABLE_KEY`: the approved browser-safe publishable key.
   - `VITE_API_BASE_URL` is optional and is ignored in `frontend-only` mode.
     Do not put an OpenAI, Neo4j, service-account, or Assistant access-code
     credential in Actions variables or the public bundle.
3. From **Actions → Deploy frontend to GitHub Pages → Run workflow**, select
   branch `main`, set `publish` to `true`, and choose `assistant_mode`:
   - `frontend-only` (default): no API URL is required; the Assistant is
     visibly unavailable and disabled, while local development still uses its
     local API.
   - `hosted-api`: requires the optional API URL to be an approved HTTPS
     Cloud Run API endpoint ending in `/api`. Do not use this until the
     separate hosted-Assistant authentication design is approved.
4. Before publishing, confirm that scientific approval covers the public
   Supabase records, static analytical artifacts, and any remote GCS imaging
   objects accessible from the site. After the run completes, open its
   deployment URL and confirm the repository
   base path `/QIAL-Mouse-Database-Website/`, homepage and client-side routes,
   Supabase-backed read access, remote imaging actions, analysis artifacts,
   and Assistant status. In frontend-only mode verify chat is disabled and no
   API request is sent. Confirm that only public Supabase configuration is
   present in static assets and that private provider credentials are absent.
   Publishing publicly accessible records still requires scientific
   publication authorization.

Keep the current `gh-pages` branch and deployment intact until this verification
passes and the owner accepts the replacement. If rollback is needed, an
authorized owner must open **Settings → Pages**, change the build and
deployment source to **Deploy from a branch**, select `gh-pages`, select
`/(root)`, and save. Setting the workflow's `publish` input to `false` only
prevents a new workflow deployment; it does not restore the prior site. The
existing branch has its site files at its root. Once the Actions deployment is
verified and rollback is no longer needed, an authorized repository owner may
retire `gh-pages` from **Settings → Branches** or with
`git push origin --delete gh-pages`. Do not delete it before that point.

### Optional hosted Assistant build

The hosted mode additionally requires:

- `VITE_API_BASE_URL`: approved Cloud Run HTTPS URL ending in `/api`.
- The existing `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` public variables.

The Vite production check rejects non-HTTPS API URLs, credentials in URLs,
localhost, and paths other than `/api`. Both modes retain the
`/QIAL-Mouse-Database-Website/` base path. The Assistant access code does not
satisfy Cloud Run IAM, and a public bundle must not contain a service-account
credential or IAM token. The currently private Cloud Run API is therefore not
callable directly from the Pages browser. Keep the frontend-only option
independent of this unresolved hosted Assistant decision.

## Smoke test, rollback, and cost handling

After an approved hosted-Assistant deployment, verify `GET /api/health` over HTTPS using an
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

For Pages, use the **Settings → Pages** branch-source rollback above; do not
edit the deployed artifact in place. Check Cloud Run
instance, request, and egress metrics; Artifact Registry storage; Secret Manager
usage; GitHub Actions consumption; and OpenAI project usage after each rollout.

## Official references

- [Neo4j Aura role-based access control](https://support.neo4j.com/s/article/5787249790739-Role-Based-Access-Control-RBAC-in-Neo4j-Aura)
- [Neo4j role management and built-in roles](https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-roles/)
- [Cloud Run service secrets](https://docs.cloud.google.com/run/docs/configuring/services/secrets)
- [Cloud Run container health checks](https://docs.cloud.google.com/run/docs/configuring/instances/healthchecks)
- [Cloud Run authenticated requests](https://docs.cloud.google.com/run/docs/authenticating/developers)
- [Cloud Run service-to-service authentication](https://docs.cloud.google.com/run/docs/authenticating/service-to-service)
- [Workload Identity Federation for deployment pipelines](https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines)
- [Service account authentication roles](https://docs.cloud.google.com/iam/docs/service-account-permissions)
- [gcloud print-identity-token](https://docs.cloud.google.com/sdk/gcloud/reference/auth/print-identity-token)
- [Cloud Run IAM roles](https://docs.cloud.google.com/run/docs/reference/iam/roles)
- [Artifact Registry access control](https://docs.cloud.google.com/artifact-registry/docs/access-control)
- [GitHub Pages custom workflows](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)
- [Supabase API security](https://supabase.com/docs/guides/api/securing-your-api)
- [Supabase row-level security](https://supabase.com/docs/guides/database/postgres/row-level-security)
- [OpenAI API spend limits](https://developers.openai.com/api/docs/guides/spend-limits)
- [OpenAI API usage and spend limit troubleshooting](https://help.openai.com/en/articles/6614457-troubleshooting-api-usage-and-spend-limits)
