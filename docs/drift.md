# Dreifo ataskaita (Evidently)

Lyginami inference logai: etalonas (loadtest iš test.csv) vs dabartinis srautas. Požymiai: text_len, word_count, confidence, intent.
Atskiras venv – Evidently reikia pandas < 3.

```bash
uv venv .venv-drift --python 3.12 && source .venv-drift/bin/activate
uv pip install -r requirements-drift.txt

python scripts/loadtest.py http://127.0.0.1:8005 500 10 && git restore docs/load-test.json
kubectl -n mlops-team logs -l app=inference --tail=-1 --since=2m | grep '"event": "request"' > data/drift/baseline.jsonl

python scripts/send_offtopic.py http://127.0.0.1:8005 5       
kubectl -n mlops-team logs -l app=inference --tail=-1 --since=1m | grep '"event": "request"' > data/drift/current.jsonl

python scripts/drift_report.py data/drift/baseline.jsonl data/drift/current.jsonl
```

Rezultatas: `docs/drift-report.html` (atidaryti naršyklėje: `explorer.exe "$(wslpath -w docs/drift-report.html)"`), `docs/drift-summary.json`.