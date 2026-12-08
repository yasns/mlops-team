# NetworkPolicy

`k8s/networkpolicy.yaml` – trys taisyklės `mlops-team` namespace'ui:

| Policy | Kam | Leidžia |
|---|---|---|
| default-deny-ingress | visi pod'ai | nieko (viskas įeinantis blokuojama) |
| allow-inference-to-mlflow | mlflow | tik iš inference, portas 5000 |
| allow-prometheus-to-inference | inference | tik iš namespace monitoring, portas 8000 |

## Patikra

```bash
kubectl apply -f k8s/networkpolicy.yaml
kubectl -n mlops-team run attacker --image=busybox:1.36 --restart=Never -- sleep 3600
kubectl -n mlops-team exec attacker -- wget -qO- -T 3 http://mlflow:5000/health   # timed out
kubectl -n mlops-team exec deploy/inference -- python -c "import urllib.request; print(urllib.request.urlopen('http://mlflow:5000/health', timeout=3).read())"   # OK
kubectl -n mlops-team delete pod attacker
```

Prometheus → Status → Targets: inference 2/2 UP.