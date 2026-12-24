# Architecture diagrams

[C4 model](https://c4model.com) diagrams in PlantUML:

| Diagram | Shows |
|---|---|
| [1-context.puml](1-context.puml) | Who uses StockAnalyst and the external systems it depends on |
| [2-containers.puml](2-containers.puml) | Both versions of the web app, loader, database and backups |
| [3-components-web-app.puml](3-components-web-app.puml) | Inside both versions of the web app, including the map and grid components and the theme |
| [3-components-loader.puml](3-components-loader.puml) | Inside the loader |
| [deployment.puml](deployment.puml) | Where everything runs locally |

The web app and the loader share the `stockanalyst` package: hexagonal, wired in `stockanalyst/bootstrap.py`.

Preview them with the VS Code PlantUML extension, or render them with `plantuml -tsvg docs/architecture/*.puml`.
The C4 library ships with PlantUML, so rendering works offline.
