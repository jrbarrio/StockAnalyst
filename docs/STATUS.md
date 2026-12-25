# Status

Where each change stands, as of 2026-12-25. Update it when a change is started, finished or merged. The details are in
the intent and plan of each one.

## Changes

| Change | Status | Branch | Documents |
|---|---|---|---|
| 01 Database speed-up | Implemented | Merged into `main` | [intent](changes/01-db-speedup/intent.md), [plan](changes/01-db-speedup/plan.md) |
| 02 Database backups and local access | Implemented | Merged into `main` | [intent](changes/02-db-backups/intent.md), [plan](changes/02-db-backups/plan.md) |
| 03 Map redesign | Implemented, one check not done | Merged into `main` | [intent](changes/03-map-redesign/intent.md), [plan](changes/03-map-redesign/plan.md) |
| 04 React frontend | Implemented | Merged into `main` | [intent](changes/04-react-frontend/intent.md), [plan](changes/04-react-frontend/plan.md) |
| 05 Copilot | Implemented | Merged into `main` | [intent](changes/05-copilot/intent.md), [plan](changes/05-copilot/plan.md) |
| 06 Export and import the portfolio | Implemented, in review; two checks for the owner | `export-import-data` | [intent](changes/06-export-import/intent.md), [plan](changes/06-export-import/plan.md) |

## Pending

Of [change 06](changes/06-export-import/plan.md#step-7-try-it-for-real-and-finish), two checks that only the owner can do:
their real portfolio, and editing the files in their own spreadsheet.

The comparison of figures of change 03 was [closed without doing it](changes/03-map-redesign/plan.md#comparing-figures).

Known defects are in [known gaps](spec/known-gaps.md).

## Architecture diagrams

What each change altered in the [diagrams](architecture/README.md):

| Change | Diagrams | What changed |
|---|---|---|
| 01 | Web app and loader components | Connection pool shared by both repositories |
| 02 | Context, containers, deployment | Backup scripts, backup folder and daily timer; the database accepts only local connections |
| 03 | Web app components, containers, deployment | Map and grid components in JavaScript, the theme, and the font served by the app |
| 04 | Web app components, containers, deployment | The HTTP API, with its guard and session, and the React client, in place of the previous UI, its components and its theme |
| 05 | Context, containers, web app components, deployment | OpenRouter, the Copilot panel in the client, and its operation, service and adapter in the API |
| 06 | Containers, web app components | The files that the browser downloads and sends, and their service and adapter in the API |
