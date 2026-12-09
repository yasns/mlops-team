# Architektūra

Banking77 užklausų klasifikavimas (77 ketinimai): TF-IDF + LogisticRegression, servuojamas kind klasteryje `mlops-team`.

```mermaid
flowchart LR
    HF[("Hugging Face<br/>banking77")]
    subgraph ci["GitHub Actions + DVC"]
        PREP["prepare"] --> DC{"duomenų<br/>kontraktas"} --> TRN["train + evaluate"] --> GATE{"vartas<br/>accuracy ≥ 0.85"} --> IMG["GHCR vaizdas<br/>Trivy"] --> DEP["deploy<br/>+ E2E testas"]
    end
    subgraph kind["kind klasteris"]
        MLF[("MLflow<br/>registras")]
        API["inference API<br/>HPA 2–4"]
        PROM["Prometheus + Grafana<br/>4 alert'ai"]
    end
    EVI["Evidently"]

    HF --> PREP
    TRN -.->|"run"| MLF
    DEP -->|"@champion"| MLF
    MLF -->|"modelis<br/>pod'o starte"| API
    DEP -->|"rollout"| API
    API -->|"/metrics"| PROM
    API -->|"logai"| EVI
    EVI -.->|"dreifas → rankinis retrain"| TRN
    PROM -.->|"alert → rankinis rollback<br/>+ rollout restart"| MLF
```

| Komponentas | Failai |
|---|---|
| Duomenys + kontraktas | `src/fetch_data.py`, `src/prepare.py`, `tests/test_data.py` |
| Mokymas + vartas | `dvc.yaml`, `params.yaml`, `src/train.py`, `src/evaluate.py`, `src/gate.py`, `tests/test_gate.py` |
| CI/CD | `.github/workflows/ci-cd.yaml`, `docker/Dockerfile`, `scripts/deploy.sh`, `tests/test_e2e.py` |
| Registras / rollback | `k8s/mlflow.yaml`, `src/promote.py` |
| Inferencija | `src/serve.py`, `tests/test_serve.py`, `k8s/api.yaml`, `k8s/hpa.yaml`, `k8s/networkpolicy.yaml` |
| Stebėsena + dreifas | `k8s/monitoring/`, `scripts/drift_report.py` |
