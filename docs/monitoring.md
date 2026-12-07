# Stebėsena

## Diegimas nuo nulio

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm install prometheus prometheus-community/kube-prometheus-stack \
  -n monitoring --create-namespace \
  --set prometheus.prometheusSpec.serviceMonitorSelectorNilUsesHelmValues=false \
  --set prometheus.prometheusSpec.ruleSelectorNilUsesHelmValues=false \
  --set grafana.adminPassword=admin
kubectl -n monitoring get pods -w        # palaukti, kol visi Running
kubectl apply -f k8s/monitoring/
```

## Prieiga

| Kas | Komanda | Adresas |
|---|---|---|
| Prometheus | `kubectl -n monitoring port-forward svc/prometheus-kube-prometheus-prometheus 9090:9090` | http://localhost:9090 |
| Grafana | `kubectl -n monitoring port-forward svc/prometheus-grafana 3000:80` | http://localhost:3000, admin / admin |

## Dashboard

Grafana → Dashboards → New → Import → įkelti `docs/grafana-dashboard.json` → duomenų šaltinis Prometheus.

Panelės: vėlinimas p50/p95, pralaidumas (req/s), klaidų dalis (errors %), prognozės pagal ketinimą (top 10).
Kad grafikai nebūtų tušti: `python scripts/loadtest.py http://127.0.0.1:8005 500 10` (po to `git restore docs/load-test.json`).

## Alert'ai (`k8s/monitoring/alerts.yaml`)

| Alert'as | Sąlyga (1 min) | Kaip sukelti demo |
|---|---|---|
| InferenceHighLatencyP95 | /predict p95 > 200 ms (NFR-03) | `kubectl -n mlops-team scale deploy/inference --replicas=1`, tada `loadtest.py ... 3000 50` |
| InferenceHighErrorRate | > 5 % /predict atsakymų 5xx | – |
| InferenceNoReadyPods | 0 ready inference pod'ų | `kubectl -n mlops-team scale deploy/inference --replicas=0` |

Būsena matoma Prometheus → Alerts (Inactive → Pending → Firing). Grąžinti: `--replicas=2`.