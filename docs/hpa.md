# HPA

## Diegimas

Reikia metrics-server:

```bash
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
kubectl -n kube-system patch deployment metrics-server --type=json \
  -p='[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'
kubectl apply -f k8s/hpa.yaml
kubectl -n mlops-team get hpa        
```

## Demo

```bash
kubectl -n mlops-team get hpa -w                              
python scripts/loadtest.py http://127.0.0.1:8005 20000 20     
git restore docs/load-test.json
```

Rezultatas: 2 → 3 → 4 replikos per ~1 min, po apkrovos grįžta į 2.