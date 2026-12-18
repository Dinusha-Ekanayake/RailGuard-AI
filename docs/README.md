# RailGuard AI documentation

Start with the [project README](../README.md) for an overview and quick start. This page lists every document by purpose.

## Using the system

| Document | Read it to |
|---|---|
| [Demo script](demo-script.md) | walk through the dashboard in about ten minutes |
| [Deployment guide](deployment/README.md) | run the Docker stack, load real data, use MLflow |
| [Dashboard guide](../frontend/README.md) | understand each page and develop the dashboard |
| [API guide](api/README.md) | call the REST and WebSocket endpoints |
| [Simulator guide](simulation/README.md) | understand the scenarios and rules, or add a scenario |
| [Command reference](cli.md) | look up any script and its options |
| [Configuration reference](configuration.md) | change environment variables and YAML settings |
| [Troubleshooting](troubleshooting.md) | fix a common problem |

## Understanding the design

| Document | Content |
|---|---|
| [Architecture](architecture/README.md) | components, data model, data flow, alert tracing, safety boundary |
| [Decisions](decisions/) | ADR-0001 to ADR-0006: foundations, windows and gaps, simulator conventions, database, dashboard, deployment |
| [Master document](RailGuard_AI_Project_Master_Document.docx) | the project's source of truth, with [errata](master-doc-errata.md) |
| [Diagrams](RailGuard_AI_Diagrams.pdf) | the original design diagrams |

## Data and results

| Document | Content |
|---|---|
| [Dataset register](../datasets/metadata/dataset-register.md) | sources, licences, sizes and checksums |
| [MetroPT-3 card](datasets/metropt3.md) · [Track card](datasets/track_vibration.md) · [FRA card](datasets/fra_form54.md) | what each dataset contains and its caveats |
| [EXP-002](experiments/EXP-002-metropt-baselines.md) | equipment baselines on MetroPT-3, with results |
| [EXP-003](experiments/EXP-003-track-vibration.md) | track vibration scoring design and how to run it |
| [FRA analysis](analysis/fra/README.md) | accident analysis outputs |
| [Final report](report.md) | methods, evaluation and future work |
| [Limitations](limitations.md) | what the results can and cannot support |

## Working on the project

| Document | Content |
|---|---|
| [CONTRIBUTING.md](../CONTRIBUTING.md) | workflow, branches, commits, pull request checklist |
| [Testing guide](testing.md) | test layout, CI jobs, how to write tests |
| [specs/](../specs/) | spec, plan and tasks for each phase (000 to 010) |
| [DEVLOG](logs/DEVLOG.md) | dated record of what was done and decided |
| [CHANGELOG](../CHANGELOG.md) | changes per version |
| [Risk register](risk-register.md) | project risks and mitigations |
