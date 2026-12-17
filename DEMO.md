# Gynimo demo

Eilė: Matas (pipeline, registras) → Saulė (`/predict`, CI/CD, rollback, stebėsena, HPA) → Matas (governance).

## Setup
```bash
cd ~/mlops-team && git status && git pull        # Matas: ~/code/mlops-team
source .venv/bin/activate && source .envrc
docker ps
kubectl get pods -A
```

## Port-forward (atskiri terminalai, palikti)
```bash
kubectl port-forward -n mlops-team svc/mlflow 5005:5000
kubectl port-forward -n mlops-team svc/inference 8005:80
kubectl port-forward -n monitoring svc/prometheus-grafana 3000:80
kubectl port-forward -n monitoring svc/prometheus-kube-prometheus-prometheus 9090:9090
```

## Patikra prieš
```bash
curl -s localhost:8005/health; echo     # champion run_id: ________________
git status                              # turi būti švarus, kitaip reproduce.py nesuveiks
dvc status                              # duomenys DVC cache'e (kitaip dvc pull)
python src/gate.py
kubectl -n mlops-team get hpa
kubectl -n mlops-team get prometheusrule
```
Registre turi būti ≥ 2 versijos, kitaip rollback neturės kur grįžti (komanda skiltyje [Registras](#3-registras-matas)).

Naršyklėje atidaryti:
- MLflow http://127.0.0.1:5005 (eksperimentas `banking77`, Models → `banking77`)
- `docs/img/architecture.png`, `docs/cost.md`, `docs/model_card.md` (GitHub)
- GitHub Actions: žalias run'as ir raudono varto run'as
- Grafana http://localhost:3000 (admin / admin), Prometheus http://localhost:9090/alerts

## 1. Pipeline (Matas)
```bash
dvc dag
cat params.yaml
```

## 2. Atkūrimas, NFR-08 (Matas, ~45 s)
```bash
time python reproduce.py <run_id>       # kalbėti, kol eina: kontraktas -> train -> evaluate
git status                              # vėl švarus
```
MLflow UI: naujas run'as su žyma `reproduces=<run_id>`; Tags `git_commit`, `dvc_raw_md5`; Parameters; Δaccuracy terminale.

## 3. Registras (Matas)
MLflow UI → Models → `banking77` → versijos, alias `@champion`, žyma `accuracy`.
```bash
python -c "
from mlflow import MlflowClient
c = MlflowClient()
for v in sorted(c.search_model_versions(\"name='banking77'\"), key=lambda v: int(v.version)):
    print(f'v{v.version}  run={v.run_id}  aliases={v.aliases}')
"
```

## 4. /predict (Saulė)
```bash
curl -s localhost:8005/health
curl -s -X POST localhost:8005/predict -H 'Content-Type: application/json' -d '{"text": "my card was declined"}'
curl -s -X POST localhost:8005/predict -H 'Content-Type: application/json' -d '{"text": "I want to top up my account"}'
```

## 5. CI/CD (Saulė)
GitHub Actions: žalias run'as, tada raudono varto run'as (`gate` job'as, accuracy 0.013 < 0.85, deploy neįvyko).

## 6. Rollback (Saulė)
```bash
curl -s localhost:8005/health          # run_id turi sutapti su užsirašytu
time (python src/promote.py rollback && kubectl -n mlops-team rollout restart deployment/inference && kubectl -n mlops-team rollout status deployment/inference)
# T2: perleisti port-forward
curl -s localhost:8005/health
```

## 7. Atstatymas po rollback
```bash
python src/promote.py <run_id>
kubectl -n mlops-team rollout restart deployment/inference && kubectl -n mlops-team rollout status deployment/inference
# T2: perleisti port-forward
```

## 8. Stebėsena (Saulė)
```bash
python scripts/loadtest.py http://127.0.0.1:8005 500 10
kubectl -n mlops-team scale deploy/inference --replicas=0
# ... dreifas (9) ...
# Prometheus /alerts -> Firing
kubectl -n mlops-team scale deploy/inference --replicas=2
kubectl -n mlops-team rollout status deploy/inference
# T2: perleisti port-forward
```

## 9. Dreifas (Saulė)
```bash
explorer.exe "$(wslpath -w docs/drift-report.html)"   # WSL
open docs/drift-report.html                            # macOS
```

## 10. HPA (Saulė, du terminalai)
```bash
kubectl -n mlops-team get hpa -w
for i in 1 2 3 4 5; do python scripts/loadtest.py http://127.0.0.1:8005 20000 20; done
git restore docs/load-test.json
```

## 11. Governance (Matas)
GitHub: `docs/model_card.md` (8–9 skyriai: rizikos, EU AI Act).

## Jei paklaus
```bash
# live raudonas vartas: params.yaml -> gate.accuracy: 0.95
python src/gate.py                      # GATE FAIL
git checkout params.yaml

REQUIRE_DATA=1 pytest -v tests/test_data.py   # duomenų kontraktas
pytest -v tests/test_gate.py
dvc metrics show
git log --oneline -6                    # deploy sha-… commit'ai po kiekvieno push'o
cat .github/workflows/ci-cd.yaml

curl -s localhost:8005/metrics | grep banking77
kubectl -n mlops-team logs -l app=inference --tail=5
kubectl exec -n mlops-team deploy/inference -- id
kubectl get secret -n mlops-team
kubectl -n mlops-team get networkpolicy
kubectl -n mlops-team describe hpa inference
kubectl -n mlops-team get events --sort-by=.lastTimestamp | tail
```

## Po demo
```bash
git status
git restore docs/load-test.json
git checkout params.yaml
```
