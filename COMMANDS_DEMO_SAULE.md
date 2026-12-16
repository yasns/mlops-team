## Setup
```bash
cd ~/mlops-team && git status && git pull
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
curl -s localhost:8005/health; echo
python src/gate.py
kubectl -n mlops-team get hpa
kubectl -n mlops-team get prometheusrule
```

## /predict
```bash
curl -s localhost:8005/health 
curl -s -X POST localhost:8005/predict -H 'Content-Type: application/json' -d '{"text": "my card was declined"}' 
curl -s -X POST localhost:8005/predict -H 'Content-Type: application/json' -d '{"text": "I want to top up my account"}' 
```

## Rollback
```bash
curl -s localhost:8005/health          # užsirašyti run_id: ________________
time (python src/promote.py rollback && kubectl -n mlops-team rollout restart deployment/inference && kubectl -n mlops-team rollout status deployment/inference)
# T2: perleisti port-forward
curl -s localhost:8005/health 
```

## Atstatymas po rollback
```bash
python src/promote.py <run_id>
kubectl -n mlops-team rollout restart deployment/inference && kubectl -n mlops-team rollout status deployment/inference
# T2: perleisti port-forward
```

## Stebėsena
```bash
python scripts/loadtest.py http://127.0.0.1:8005 500 10
kubectl -n mlops-team scale deploy/inference --replicas=0
# ... dreifas ...
# Prometheus /alerts -> Firing
kubectl -n mlops-team scale deploy/inference --replicas=2
kubectl -n mlops-team rollout status deploy/inference
# T2: perleisti port-forward
```

## Dreifas
```bash
explorer.exe "$(wslpath -w docs/drift-report.html)"
```

## HPA (du terminalai)
```bash
kubectl -n mlops-team get hpa -w
for i in 1 2 3 4 5; do python scripts/loadtest.py http://127.0.0.1:8005 20000 20; done
git restore docs/load-test.json
```

## Jei paklaus
```bash
curl -s localhost:8005/metrics | grep banking77
kubectl -n mlops-team logs -l app=inference --tail=5
kubectl exec -n mlops-team deploy/inference -- id
kubectl get secret -n mlops-team
kubectl -n mlops-team get networkpolicy
kubectl -n mlops-team describe hpa inference
kubectl -n mlops-team get events --sort-by=.lastTimestamp | tail
python -c "
from mlflow import MlflowClient
c = MlflowClient()
for v in sorted(c.search_model_versions(\"name='banking77'\"), key=lambda v: int(v.version)):
    print(f'v{v.version}  run={v.run_id}  aliases={v.aliases}')
"
```

## Po demo
```bash
git status
git restore docs/load-test.json
git checkout params.yaml
```