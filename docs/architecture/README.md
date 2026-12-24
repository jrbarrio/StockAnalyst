# Architecture diagrams

[C4 model](https://c4model.com) diagrams in PlantUML:

| Diagram | Shows |
|---|---|
| [1-context.puml](1-context.puml) | Who uses StockAnalyst and the external systems it depends on |
| [2-containers.puml](2-containers.puml) | React client, API, loader, database and backups |
| [3-components-web-app.puml](3-components-web-app.puml) | Inside the web app: the React client and the HTTP API |
| [3-components-loader.puml](3-components-loader.puml) | Inside the loader |
| [deployment.puml](deployment.puml) | Where everything runs locally |

The API and the loader share the `stockanalyst` package: hexagonal, wired in `stockanalyst/bootstrap.py`. The client is in
`frontend/`, and the API serves it.

Preview them with the VS Code PlantUML extension, or render them with `plantuml -tsvg docs/architecture/*.puml`.
The C4 library ships with PlantUML, so rendering works offline.
