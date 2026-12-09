# Banko klientų užklausų klasifikavimas

## Paleidimas nuo nulio
Reikia: Docker, kind, kubectl, helm, Python 3.14, git.

### 1. Repo ir Python aplinka
```bash
git clone https://github.com/yasns/mlops-team && cd mlops-team
python3.14 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Duomenys
Jei DVC remote (`~/dvcstore`) yra šiame kompiuteryje, duomenis paimame iš jo:
```bash
dvc pull
```
Kitu atveju atsisiunčiame tą pačią rinkinio reviziją iš Hugging Face:
```bash
python src/fetch_data.py
```

### 3. Klasteris ir MLflow
```bash
kind create cluster --config k8s/kind-config.yaml
kubectl apply -f k8s/namespace.yaml -f k8s/mlflow.yaml
kubectl rollout status deployment/mlflow -n mlops-team
```
Atskirame terminale paleidžiame MLflow port-forward ir paliekame veikti:
```bash
kubectl port-forward -n mlops-team svc/mlflow 5005:5000
```
MLflow UI pasiekiamas adresu http://127.0.0.1:5005, eksperimentas `banking77`.

### 4. Pipeline'as
`.envrc` nustato `MLFLOW_TRACKING_URI` (su direnv užtenka `direnv allow`). Tada paleidžiame pipeline'ą:
```bash
source .envrc
dvc repro
```
Nepasikeitusius etapus DVC praleidžia. Norint naujo run'o su tais pačiais parametrais, naudojame `dvc repro -f`.

### 5. Modelio registras
Ką tik apmokytą run'ą (jo ID yra `models/run_id.txt`) užregistruojame kaip modelį `banking77` ir suteikiame jam alias'ą `@champion`:
```bash
python src/promote.py
```

### 6. Prognozių API
API Pod'o paleidimo metu iš registro nuskaito modelį `models:/banking77@champion`. MLflow adresą jis gauna iš Secret'o, kurį sukuriame per CLI, todėl Git'e jo nėra:
```bash
kubectl create secret generic mlflow-credentials -n mlops-team \
  --from-literal=MLFLOW_TRACKING_URI=http://mlflow.mlops-team.svc.cluster.local:5000
kubectl apply -f k8s/api.yaml
kubectl rollout status deployment/inference -n mlops-team
```
Atskirame terminale paleidžiame API port-forward:
```bash
kubectl port-forward -n mlops-team svc/inference 8005:80
```
Ir išbandome prognozę:
```bash
curl -s -X POST localhost:8005/predict -H 'Content-Type: application/json' -d '{"text": "my card was declined"}'
```

### 7. Stebėsena, HPA, NetworkPolicy, dreifas
Toliau diegiame šia tvarka, kiekvieno žingsnio instrukcijos yra atskirame faile:
1. Prometheus, Grafana ir alert'ai: [monitoring.md](docs/monitoring.md)
2. HPA: [hpa.md](docs/hpa.md)
3. NetworkPolicy: [networkpolicy.md](docs/networkpolicy.md)
4. Evidently dreifo ataskaita: [drift.md](docs/drift.md)

## Portai
| Portas | Kas | Port-forward |
|---|---|---|
| 5005 | MLflow UI | `svc/mlflow 5005:5000` (namespace `mlops-team`) |
| 8005 | Prognozių API (`/predict`, `/health`, `/metrics`) | `svc/inference 8005:80` (namespace `mlops-team`) |
| 9090 | Prometheus | `svc/prometheus-kube-prometheus-prometheus 9090:9090` (namespace `monitoring`) |
| 3000 | Grafana (prisijungimas admin / admin) | `svc/prometheus-grafana 3000:80` (namespace `monitoring`) |

## CI/CD
Kiekvienas push'as į `main` paleidžia `.github/workflows/ci-cd.yaml`, kuris:
1. paleidžia `ruff` ir testus;
2. vykdo `dvc repro`: paruošia duomenis, patikrina duomenų kontraktą, apmoko ir įvertina modelį;
3. tikrina kokybės vartą (`src/gate.py`);
4. sukuria Docker vaizdą, įkelia jį į GHCR ir patikrina Trivy;
5. modeliui suteikia `@champion` ir atnaujina API klasteryje;
6. paleidžia E2E testą per `/predict`.

Jei duomenų kontraktas arba kokybės vartas nepraeina, deploy neįvyksta. Paleidimų istorija yra [GitHub Actions](https://github.com/yasns/mlops-team/actions), vaizdai yra [ghcr.io/yasns/mlops-team](https://github.com/users/yasns/packages/container/package/mlops-team).

Mokymas ir deploy vyksta self-hosted runner'yje tame kompiuteryje, kuriame veikia klasteris (jam reikia `python3.14` ir `kubectl`). Runner'is registruojamas repo nustatymuose: Settings > Actions > Runners. Jei runner'is išjungtas, tą patį galima padaryti ranka (Docker vaizdas tada nesikeičia):
```bash
dvc repro && scripts/deploy.sh
```

## Kiti veiksmai
### Istorinio run'o atkūrimas
Run ID nukopijuojame iš MLflow UI. Prieš paleidžiant darbinis medis turi būti švarus (`git status`).
```bash
time python reproduce.py <run_id>
```
Skriptas atkuria to run'o kodą (git), duomenis (DVC) ir parametrus, iš naujo paleidžia pipeline'ą ir palygina metrikas. MLflow UI atsiranda naujas run'as su žyma `reproduces=<run_id>`.

### Kito run'o paskyrimas `@champion`
```bash
python src/promote.py <run_id>
```

### Testai
```bash
ruff check src tests scripts && pytest -v
```

### Išjungimas
Dėmesio: kartu ištrinami ir visi MLflow run'ai (PVC).
```bash
kind delete cluster --name mlops-team
```

## Kas ką demonstruoja
| Gynimo dalis | Narys |
|---|---|
| Problema, NFR | Saulė |
| Architektūra | Matas |
| Duomenys, pipeline'as, MLflow, registras | Matas |
| CI/CD, `/predict`, raudonas vartas, rollback | Saulė |
| Stebėsena, alert'ai, dreifas, HPA | Saulė |
| Governance | Matas |

## Dokumentacija
- [requirements.md](docs/requirements.md): FR, NFR, KPI ir atsekamumo matrica su įrodymais
- [architecture.md](docs/architecture.md): architektūros diagrama
- [runbook.md](docs/runbook.md): ką daryti suveikus alert'ui, rollback, permokymas
- [rollback.md](docs/rollback.md): rollback įrodymas (`/health` prieš ir po, trukmė)
- [model_card.md](docs/model_card.md): model card ir EU AI Act klasifikacija
- [cost.md](docs/cost.md): GCP kaštų analizė (`europe-north1`)
- [report.pdf](docs/report.pdf): ataskaita, sugeneruota iš [report.md](docs/report.md) (su pandoc ir Typst)
