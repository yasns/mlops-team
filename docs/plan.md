# Team project plan — what is left for `team-final`

Source: `komandine.md`.

## Done

- Pipeline: DVC `prepare → train → evaluate`, team MLflow in the kind cluster, registry `banking77@champion`, `reproduce.py`.
- Hosting: inference service in the cluster, CI/CD with quality gate (red run saved), versioned images on GHCR, rollback measured.
- Monitoring: Prometheus + Grafana dashboard, 4 alerts, Evidently drift report, JSON request logs.
- Scale / security / tests: HPA + load test, non-root image, Trivy in CI, Secret outside Git, NetworkPolicy, data contract + gate + E2E tests in CI.
- `docs/requirements.md` with all 16 NFRs measured in the traceability matrix.

## Tasks

| # | Task | Notes |
|---|---|---|
| 1 | `docs/architecture.md` | One Mermaid diagram: HF → DVC → MLflow → registry → CI / GHCR → kind `inference` → Prometheus / Grafana / Evidently. Must match the demo. |
| 2 | `docs/runbook.md` | One section per alert (`InferenceHighLatencyP95`, `InferenceHighErrorRate`, `InferenceNoReadyPods`, `InferenceLowConfidence`) plus accuracy drop: meaning, how to check, action (rollback, scale, retrain). Link `rollback.md`, `monitoring.md`, `drift.md`. |
| 3 | `docs/model_card.md` | ≥ 8 sections: details, intended use, out of scope, data, metrics, evaluation results, limitations / bias, ethics, maintenance. Plus EU AI Act: intent routing is not Annex III high-risk → limited / minimal risk; short risk table. |
| 4 | Report ≤ 4 pages (PDF) | Methodology, architecture diagram (from 1), results (numbers from the traceability matrix), conclusions. |
| 5 | README | Port table (MLflow 5005, API 8005, Grafana 3000, Prometheus 9090), who demos what, links to monitoring, runbook, architecture, model card. |
| 6 | Tag | CI green on main, then `git tag team-final && git push origin team-final`. |
| 7 | Defence prep | Rehearse once from a fresh cluster (incl. the Helm monitoring install). Each person explains their part and live-edits one file of the other's. |

## Cheapest optionals for extra points

Ordered by effort, cheapest first.

| # | Optional | Effort | What |
|---|---|---|---|
| 1 | GCP cost analysis | ~30 min | Half a page in the report: GKE Autopilot for `inference` + a small VM for MLflow, monthly estimate from the GCP pricing calculator. |
| 2 | Self-healing agent | ~1–2 h | Script polling the Prometheus alerts API: `InferenceNoReadyPods` / `InferenceHighErrorRate` → `rollout restart`; `InferenceLowConfidence` → `src/promote.py rollback` + restart. Run it locally to skip in-cluster RBAC; demo with `scale --replicas=0`. |
| 3 | Edge variant | ~1–2 h | Export the TF-IDF + LogisticRegression model to ONNX (`skl2onnx`), run it with `onnxruntime` outside the cluster, compare size, latency and accuracy with the served model. |
| 4 | GPU challenger | ~2–3 h | `src/train_gpu.py` fine-tuning `distilbert-base-uncased` on MPS / CUDA, logged to MLflow as `@challenger`, compared with `@champion`. Check first whether Apple MPS counts as GPU. |
