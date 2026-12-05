# Deployment and security runbook

The production frontend is hosted on GitHub Pages and the public FastAPI
Assistant backend runs on Cloud Run. A successful CI run for a push to `main`
triggers Pages deployment; the CI workflow also deploys Cloud Run when its
backend-change filter matches. Pull requests and failed CI runs do not deploy.
This runbook describes the configured automation and operational checks; it
does not verify the currently serving Cloud Run revision.

## Deployment flow

- CI tests and builds the application, validates repository security, and runs
  the isolated Docker/browser smoke checks.
- Cloud Run deploy is a CI job only for changes under `backend/` (excluding
  tests), the backend deployment workflow, `.dockerignore`,
  `python/pyproject.toml`, `python/qial_pipeline/`, or
  `frontend/public/data/analysis/`. It builds and deploys the exact CI commit.
  Freshness checks skip a commit if newer backend inputs are on `main`.
- After the entire CI workflow succeeds for a `main` push, Pages builds the
  exact CI commit and checks that `main` has not advanced before deploying.
  If both backend and frontend change, Pages follows the CI workflow, including
  the backend deployment job.
- Both workflows serialize deployments without cancelling an active
  deployment. Manual dispatch remains available: Cloud Run defaults to
  `deploy: false`; Pages defaults to `publish: false`.
- Pages uses hosted Assistant mode when `VITE_API_BASE_URL` is configured;
  otherwise it builds `frontend-only`. Frontend-only mode remains a fallback:
  the Assistant is unavailable and sends no chat requests. For hosted mode,
  set the variable to the public Cloud Run HTTPS URL ending in `/api`.

The `github-pages` and `cloud-run-production` GitHub environments remain the
deployment targets. Preserve their approved branch and reviewer policies.
Public access to research records and imaging remains subject to the applicable
scientific publication approval.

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
execution, read-mode transaction routing, server-side credential storage, and
safe logging. The driver's `READ_ACCESS` mode is a routing hint and application
guard; it is not database authorization and does not remove the account's write
privileges. Cloud Run is publicly invokable, so these application controls do
not make the Neo4j account database-read-only.

Do not repeat the audit, upgrade the subscription, recreate or re-ingest the
graph, or attempt to change its privileges as part of this work. The owner's
decision to retain AuraDB Free accepts this specific residual risk for the
public Assistant. Preserve the controls and disclose the database privilege
limitation in operational and academic reporting.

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

## Public Assistant, CORS, and cost controls

The Assistant is public: it requires no login, access code, or Cloud Run
identity token. The Cloud Run service is deployed with unauthenticated
invocation enabled. Provider credentials remain server-side in Secret Manager;
the browser receives only the public Supabase URL and publishable key.

The backend restricts answers to QIAL research. It rejects clearly unrelated
requests and recognized prompt-injection attempts before calling OpenAI, and
its system instructions preserve that scope. Retrieval uses bounded,
allowlisted, parameterized read tools; the model cannot execute arbitrary SQL
or Cypher. Scope screening is heuristic rather than a formal semantic
guarantee, so preserve the server-side restrictions and review unexpected
responses.

`QIAL_ALLOWED_ORIGINS` is set from the exact HTTPS `PAGES_ORIGIN` with no path.
CORS allows `GET`/`POST` and the `Content-Type` header without credentials.
CORS is a browser policy, not authentication: non-browser clients can call the
public API directly.

Request and retrieval bounds include:

- 64 KiB maximum POST body, 4,000-character message, and eight history turns.
- Five chat requests per minute and 20 per day, counted in memory by each
  backend process. These are shared by callers of that process, not per-user
  or globally coordinated. Limits reset on process restart; separate Cloud Run
  instances have separate counters.
- At most 1,200 output tokens, three tool rounds, and six tool calls per
  request. Animal examples default to three and are capped at ten.
- Cloud Run is capped at one vCPU, 1 GiB memory, zero minimum and two maximum
  instances, concurrency four, and a 90-second request timeout.

These controls reduce exposure but do not guarantee a total usage or spending
cap. Configure and verify OpenAI project/key hard limits and billing alerts
directly in the provider account; budgets and alerts may be advisory, and
enforcement can lag. Cloud Run, Artifact Registry storage, Secret Manager,
GitHub Actions, and provider usage may incur charges.

## GitHub Actions and Cloud Run operations

The Cloud Run workflow uses Workload Identity Federation (no service-account
key stored in GitHub), builds an image in Artifact Registry tagged with the
source commit SHA, and deploys that revision publicly. Confirm the
`cloud-run-production` environment retains its intended branch and reviewer
policies.

Configure these **repository Actions variables** (not GitHub secrets):

- `GCP_PROJECT_ID`, `GCP_REGION`, `GCP_CLOUD_RUN_SERVICE`,
  `GCP_ARTIFACT_REPOSITORY`
- `GCP_DEPLOYER_SERVICE_ACCOUNT`, `GCP_RUNTIME_SERVICE_ACCOUNT`,
  `GCP_WORKLOAD_IDENTITY_PROVIDER`
- `NEO4J_URI`, `NEO4J_DATABASE`, `OPENAI_MODEL`
- `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `PAGES_ORIGIN`
- `VITE_API_BASE_URL` for the Pages hosted-Assistant build; it must be the
  Cloud Run HTTPS URL ending in `/api`. Leave it unset to use frontend-only
  mode.

No GitHub Actions secrets are required by the workflows. Cloud Run reads these
**Secret Manager secrets** at runtime: `QIAL_OPENAI_API_KEY`,
`QIAL_NEO4J_USERNAME`, and `QIAL_NEO4J_PASSWORD`. Grant the runtime service
account Secret Accessor only on those secrets. Do not configure an Assistant
access-code secret.

Restrict the Workload Identity Federation provider to this repository and the
approved branch. Grant its principal Workload Identity User on the deployer
service account. The deployer requires Artifact Registry Writer on the image
repository, reviewed Cloud Run deployment permissions, and Service Account
User on the runtime account. The Cloud Run service must permit unauthenticated
invocation (`allUsers` with Cloud Run Invoker), as required by the public
browser client. Keep the runtime identity otherwise least-privilege.

The workflow sets the public Supabase configuration, `NEO4J_URI`,
`NEO4J_DATABASE`, `OPENAI_MODEL`, the Pages origin, and request limits (5 per
minute, 20 per day). It preserves Cloud Run limits of one vCPU, 1 GiB, zero
minimum/two maximum instances, concurrency four, and 90 seconds. Startup and
liveness probes use `/api/health`.

Automatic backend deployment follows successful CI on a `main` push only when
backend inputs changed. The reusable deploy workflow checks out the exact CI
SHA and checks `main` freshness before building and before deployment.
Deployments are serialized. Manual Cloud Run dispatch remains available but
defaults to `deploy: false`; provide `deploy: true` and, when needed, an exact
`source_sha`.

1. Keep the `cloud-run-production` environment restricted to the approved
   deployment branch, with its configured reviewers.
2. Maintain the repository Actions variables listed above. Do not put
   credentials in Actions variables.
3. Keep Workload Identity Federation restricted to this repository and the
   approved branch; ensure the deployer retains the required Artifact Registry,
   Cloud Run, and runtime-service-account permissions.
4. Ensure the runtime identity has Secret Accessor only on the three secrets
   listed above. Do not grant project-wide Secret Accessor. Cloud Run health
   checks are unauthenticated HTTPS requests; no deployer invoker role or
   identity-token generation is used for health verification.
5. Confirm the three Secret Manager secret versions are current and that
   OpenAI project/key spending controls and alerts match the owner's approved
   settings. Provider-side limits are not configured by these workflows.
6. Preserve the deployed resource limits and review Cloud Run usage, Artifact
   Registry storage, Secret Manager use, GitHub Actions consumption, and
   OpenAI usage. These services may incur costs.

## GitHub Pages deployment

The Pages workflow listens for completion of **CI — Build, Test & Validate**.
It deploys only after successful CI for a push to `main`, checks out the
commit tested by CI, and skips deployment if `main` advances before publishing.
It has its own serialized deployment group. CI must complete successfully,
including the backend deployment job when backend inputs changed, before Pages
starts. Pull requests do not publish.

The workflow uses repository Actions variables `SUPABASE_URL` and
`SUPABASE_PUBLISHABLE_KEY`. Set `VITE_API_BASE_URL` to the public Cloud Run
HTTPS URL ending in `/api` for the hosted Assistant; the automatic build uses
frontend-only mode when this variable is empty. The hosted URL is public and
the frontend contains no OpenAI, Neo4j, service-account, or other private
credentials.

For manual recovery or an intentional frontend-only build, use **Actions →
Deploy frontend to GitHub Pages → Run workflow**, choose `main`, set
`publish: true`, then select `frontend-only` or `hosted-api`. `publish` defaults
to `false`. Frontend-only mode keeps the Assistant unavailable and sends no
chat requests; it remains a supported fallback.

After a deployment, confirm the repository base path
`/QIAL-Mouse-Database-Website/`, client-side routes, Supabase reads, imaging
links, analysis artifacts, and the Assistant's connection status. For hosted
mode, also complete the health and CORS checks below. Public availability of
research records, static analytical artifacts, and remote GCS imaging remains
subject to scientific publication approval.

Keep the existing `gh-pages` branch as a rollback option. To revert Pages,
open **Settings → Pages**, select **Deploy from a branch**, choose `gh-pages`
and `/(root)`, then save. Setting `publish: false` only prevents a manual
workflow deployment; it does not roll back the current site. Do not delete the
branch while it is needed for rollback.

## Health checks, troubleshooting, and rollback

The Cloud Run workflow verifies the deployed public HTTPS endpoint directly;
it does not mint an identity token. To inspect the current deployment:

```sh
SERVICE_URL="$(gcloud run services describe "$SERVICE" \
  --project "$PROJECT_ID" --region "$REGION" --format='value(status.url)')"
curl --fail --show-error "$SERVICE_URL/api/health"
```

Expect `status: "ok"`, configured provider flags, and
`assistant_access_required: false`. These flags report configuration, not
guaranteed live provider availability. The workflow also posts an unrelated
exchange-rate question and expects the fixed QIAL-only response with HTTP 200;
the backend rejects it before calling OpenAI. This is a safe public-access
smoke check. Do not use a paid in-scope prompt for health verification.

Check the browser origin with a CORS preflight:

```sh
curl --include --request OPTIONS "$SERVICE_URL/api/research/chat" \
  --header "Origin: $PAGES_ORIGIN" \
  --header "Access-Control-Request-Method: POST" \
  --header "Access-Control-Request-Headers: content-type"
```

If Cloud Run did not deploy, inspect the CI run and its `backend_changed`
output: documentation-only changes intentionally do not deploy the backend.
For build or deployment failures, check the exact SHA, freshness result,
Workload Identity Federation trust, deployer IAM permissions, Artifact
Registry access, and runtime access to the three Secret Manager secrets. If
health reports a provider as unconfigured, verify its Cloud Run variable or
secret mapping. If Pages cannot reach chat, verify `VITE_API_BASE_URL` ends in
`/api`, `PAGES_ORIGIN` exactly matches the deployed site origin, and the Cloud
Run service permits public invocation. HTTP 429 indicates a process-local
request limit; requests share each instance's counters.

Read service logs with:

```sh
gcloud run services logs read "$SERVICE" \
  --project "$PROJECT_ID" --region "$REGION" --limit 50
```

Cloud Run creates immutable revisions. Record the last known-good revision
before rollout; an authorized operator can roll traffic back with:

```sh
gcloud run services update-traffic "$SERVICE" \
  --project "$PROJECT_ID" \
  --region "$REGION" \
  --to-revisions="$PREVIOUS_REVISION=100"
```

For Pages, use the **Settings → Pages** branch-source rollback above; do not
edit the deployed artifact in place. Keep `gh-pages` until it is no longer
needed for rollback. Review Cloud Run instance, request, and egress metrics,
Artifact Registry storage, Secret Manager use, GitHub Actions consumption, and
OpenAI project usage after rollout.

## Official references

- [Neo4j Aura role-based access control](https://support.neo4j.com/s/article/5787249790739-Role-Based-Access-Control-RBAC-in-Neo4j-Aura)
- [Neo4j role management and built-in roles](https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-roles/)
- [Cloud Run service secrets](https://docs.cloud.google.com/run/docs/configuring/services/secrets)
- [Cloud Run container health checks](https://docs.cloud.google.com/run/docs/configuring/instances/healthchecks)
- [Workload Identity Federation for deployment pipelines](https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines)
- [Service account authentication roles](https://docs.cloud.google.com/iam/docs/service-account-permissions)
- [Cloud Run IAM roles](https://docs.cloud.google.com/run/docs/reference/iam/roles)
- [Artifact Registry access control](https://docs.cloud.google.com/artifact-registry/docs/access-control)
- [GitHub Pages custom workflows](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)
- [Supabase API security](https://supabase.com/docs/guides/api/securing-your-api)
- [Supabase row-level security](https://supabase.com/docs/guides/database/postgres/row-level-security)
- [OpenAI API spend limits](https://developers.openai.com/api/docs/guides/spend-limits)
- [OpenAI API usage and spend limit troubleshooting](https://help.openai.com/en/articles/6614457-troubleshooting-api-usage-and-spend-limits)
