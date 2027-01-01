# Status

Where each change stands, as of 2026-12-30. Update it when a change is started, finished or merged. The details are in
the intent and plan of each one.

## Changes

| Change | Status | Branch | Documents |
|---|---|---|---|
| 01 Database speed-up | Implemented | Merged into `main` | [intent](changes/01-db-speedup/intent.md), [plan](changes/01-db-speedup/plan.md) |
| 02 Database backups and local access | Implemented | Merged into `main` | [intent](changes/02-db-backups/intent.md), [plan](changes/02-db-backups/plan.md) |
| 03 Map redesign | Implemented, one check not done | Merged into `main` | [intent](changes/03-map-redesign/intent.md), [plan](changes/03-map-redesign/plan.md) |
| 04 React frontend | Implemented | Merged into `main` | [intent](changes/04-react-frontend/intent.md), [plan](changes/04-react-frontend/plan.md) |
| 05 Copilot | Implemented | Merged into `main` | [intent](changes/05-copilot/intent.md), [plan](changes/05-copilot/plan.md) |
| 06 Export and import the portfolio | Implemented | Merged into `main` | [intent](changes/06-export-import/intent.md), [plan](changes/06-export-import/plan.md) |
| 07 Change the type of a transaction | Implemented | Merged into `main` | [intent](changes/07-transaction-type/intent.md), [plan](changes/07-transaction-type/plan.md) |
| 08 Splits already recorded | Implemented | Merged into `main` | [intent](changes/08-splits-already-recorded/intent.md), [plan](changes/08-splits-already-recorded/plan.md) |
| 09 Export through the Copilot | Implemented | Merged into `main` | [intent](changes/09-copilot-export/intent.md), [plan](changes/09-copilot-export/plan.md) |
| 10 The app in several languages | Implemented | Merged into `main` | [intent](changes/10-multi-language/intent.md), [plan](changes/10-multi-language/plan.md) |
| 11 Simpler and faster tests | Implemented | Merged into `main` | [intent](changes/11-faster-tests/intent.md), [plan](changes/11-faster-tests/plan.md) |
| 12 Language, export and account in the top bar | Implemented. Not merged: the checks on GitHub have to pass first | `top-bar-redesign` | [intent](changes/12-top-bar/intent.md), [plan](changes/12-top-bar/plan.md), [mockups](mockups/12-top-bar/README.md) |

## Pending

The owner's database already has the column of change 10; any other needs `make db-schema` first. The comparison of figures of change 03 was [closed without doing it](changes/03-map-redesign/plan.md#comparing-figures).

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
| 06 | All | The files that the browser downloads and sends, their operations, services and adapter in the API, the process that opens Excel files, and the lock on a customer's changes |
| 07 | Web app components | The turns that the changes of each customer take |
| 08 | Containers, web app components | The choices about splits, among what is stored and what CustomerService does |
| 09 | Web app components | The Copilot panel also asks to confirm an export |
| 10 | Containers, web app components | The texts of the client in each language, the language of each customer, the API that sends reasons instead of sentences, and the names in the files |
