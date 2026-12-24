# Status

Where each change stands, as of 2026-12-24. Update it when a change is started, finished or merged. The details are in
the intent and plan of each one.

## Changes

| Change | Status | Branch | Documents |
|---|---|---|---|
| 01 Database speed-up | Implemented | Merged into `main` | [intent](changes/01-db-speedup/intent.md), [plan](changes/01-db-speedup/plan.md) |
| 02 Database backups and local access | Implemented | Merged into `main` | [intent](changes/02-db-backups/intent.md), [plan](changes/02-db-backups/plan.md) |
| 03 Map redesign | Implemented, one check pending | Merged into `main` | [intent](changes/03-map-redesign/intent.md), [plan](changes/03-map-redesign/plan.md) |
| 04 React frontend | Steps 1 to 8 done; step 9 waits for the owner's acceptance | `react` | [intent](changes/04-react-frontend/intent.md), [plan](changes/04-react-frontend/plan.md) |

## Pending

- **04**: the owner adds `http://localhost:8502/oauth2callback` to the Google OAuth client, uses `make app-react` for their
  normal tasks and accepts it. Then [step 9](changes/04-react-frontend/plan.md#step-9-remove-streamlit) removes Streamlit.
- **03**: [compare the figures before and after on real data](changes/03-map-redesign/plan.md#comparing-figures). The
  owner has to sign in with Google for it.

Known defects are in [known gaps](spec/known-gaps.md).

## Architecture diagrams

What each change altered in the [diagrams](architecture/README.md):

| Change | Diagrams | What changed |
|---|---|---|
| 01 | Web app and loader components | Connection pool shared by both repositories |
| 02 | Context, containers, deployment | Backup scripts, backup folder and daily timer; the database accepts only local connections |
| 03 | Web app components, containers, deployment | Map and grid components in JavaScript, the theme, and the font served by the app |
| 04 | Web app components, containers, deployment | The HTTP API and the React client, beside Streamlit until step 9 |
