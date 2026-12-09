# Projekto reikalavimai

Versija: 1.7
Data: 2026-12-09
Autoriai: Saule Gylyte (@lumiflarez), Matas Jasiūnas (@yasns) 

## 1. Problemos aprašymas

Sistema priskiria banko klientų užklausas vienam iš 77 ketinimų (intents). Duomenys: [PolyAI/banking77](https://huggingface.co/datasets/PolyAI/banking77), oficialus train/test skaidymas. Modelis: TF-IDF + LogisticRegression. Iš dalies remtasi straipsniu: [Efficient Intent Detection with Dual Sentence Encoders](https://arxiv.org/pdf/2003.04807).

## 2. Stakeholder'iai

| Kas | Ko reikia |
|---|---|
| Klientų aptarnavimo komanda | Teisingas nukreipimas, žemas klaidingų nukreipimų skaičius |
| ML / MLOps inžinieriai | Atkartojami run'ai, saugus deploy, greitas rollback |

## 3. Funkciniai reikalavimai (FR)

| ID | Reikalavimas | Prioritetas |
|-------|-------------------------------------|-------------|
| FR-01 | POST /predict priima {"text": "..."} ir grąžina intent, confidence, model_version | Must |
| FR-02 | GET /health grąžina modelio versiją; 503, jei modelis nepakrautas | Must |
| FR-03 | Mokymas per DVC pipeline, kiekvienas run'as registruojamas MLflow | Must |
| FR-04 | Servisas krauna modelį iš registro per alias @champion; rollback perkelia alias į ankstesnę versiją | Must |
| FR-05 | GET /metrics Prometheus formatu | Must |

## 4. Nefunkciniai reikalavimai (NFR)

| ID | Kategorija | Reikalavimas | Metrika/KPI |
|--------|---------------|---------------------------|--------------------|
| NFR-01 | Kokybė | Modelio tikslumas | accuracy ≥ 0.85 |
| NFR-02 | Kokybės vartas | Modelis, nepasiekęs NFR-01, nepatenka į registrą ir klasterį | 100 % raudonų run'ų sustabdo deploy |
| NFR-03 | Našumas | /predict vėlinimas | p95 ≤ 200 ms (200 užklausų, 10 lygiagrečių) |
| NFR-04 | Našumas | Pralaidumas | ≥ 50 req/s (200 užklausų, 10 lygiagrečių) |
| NFR-05 | Patikimumas | Klaidos apkrovos teste | 0 klaidų iš 200 užklausų |
| NFR-06 | Operacijos | Rollback laikas | ≤ 2 min iki /health su senesne versija |
| NFR-07 | Mastelis | HPA scale-out po apkrova | 2 → 4 replikos per ≤ 3 min |
| NFR-08 | Atkartojamumas | Istorinis run'as atkuriamas su reproduce.py <run_id> | Δaccuracy ≤ 0.005 |
| NFR-09 | Atsekamumas | Kiekvienas run'as turi git commit, duomenų md5, params| 100 % run'ų |
| NFR-10 | Saugumas | Vaizdas be CRITICAL pažeidžiamumų | 0 CRITICAL (Trivy) |
| NFR-11 | Saugumas | Servisas veikia ne root | UID ≠ 0 |
| NFR-12 | Saugumas | Secret'ai ne Git'e | 0 secret'ų repo; Secret kuriamas per kubectl |
| NFR-13 | Stebėsena | Vėlinimas, klaidos, pralaidumas matomi Grafana dashboard'e; ≥ 2 alert'ai | alert firing ≤ 2 min nuo sąlygos |
| NFR-14 | Dreifas | Įvesties / prognozių dreifas aptinkamas Evidently ataskaita | simuliuotas dreifas aptiktas |
| NFR-15 | Stebėsena | Kiekviena /predict užklausa palieka struktūrinį JSON log įrašą (request_id, status, latency, intent, confidence, model_version) | 100 % /predict užklausų; /health ir /metrics nelog'uojami |
| NFR-16 | Saugumas | Vidiniai servisai izoliuoti: MLflow pasiekiamas tik iš inference | pašalinis pod'as nepasiekia MLflow |
| NFR-17 | Duomenų kokybė | Prieš mokymą duomenys tikrinami pagal kontraktą, o jį pažeidus mokymas nevyksta | 100% mokymų atitinka kontraktą |

## 5. Atsekamumo matrica

| NFR | Testas / matavimas | Įrodymas | Išmatuota |
|---|---|---|---|
| NFR-01 | src/evaluate.py → metrics.json | metrics.json, MLflow run | 0.8928 (commit 973b953) |
| NFR-02 | src/gate.py CI; red run su C: 0.0001 | docs/img/gate-red-log.png, docs/img/gate-red-run.png | accuracy 0.013 < 0.85, deploy neįvyko |
| NFR-03 | scripts/loadtest.py http://localhost:8005 200 10 | docs/load-test.json (p95_ms) | 51.8 |
| NFR-04 | scripts/loadtest.py http://localhost:8005 200 10 | docs/load-test.json (throughput_rps) | 232.9 |
| NFR-05 | scripts/loadtest.py baigiasi be klaidos | docs/load-test.json | 0 klaidų |
| NFR-06 | time (promote.py rollback + rollout restart + rollout status) | docs/rollback.md (/health prieš / po) | 27s |
| NFR-07 | k8s/hpa.yaml; loadtest.py 20000 20 + kubectl get hpa -w | docs/img/hpa-scale.png, docs/img/hpa-grafana.png | 2 → 3 → 4 per ~1 min |
| NFR-08 | python reproduce.py 16f71a9b19284753966ecbf32168cf5b | MLflow run dbac81b8 su tag reproduces=16f71a9b19284753966ecbf32168cf5b | Δaccuracy = 0.0000, 43 s |
| NFR-09 | MLflow run Tags skiltis | MLflow UI | 100 % |
| NFR-10 | Trivy CI job (release), exit-code 1 ant CRITICAL | docs/trivy.json, Actions release job'as | 0 CRITICAL, 48 HIGH |
| NFR-11 | kubectl exec deploy/inference -- id | k8s/api.yaml, docker/Dockerfile | uid=1000 |
| NFR-12 | git log -p \| grep -i secret; README §6 | kubectl get secret -n mlops-team | 0 |
| NFR-13 | k8s/monitoring/alerts.yaml; scale --replicas=0 | docs/grafana-dashboard.json, docs/img/grafana-dashboard.png, docs/img/alert-firing.png | FIRING po 1 min 47 s; 4 alert'ai; 5 panelės |
| NFR-14 | scripts/drift_report.py (Evidently), off-topic srautas | docs/drift-report.html, docs/drift-summary.json | 4/4 stulpeliai, confidence 0.73 → 0.11 |
| NFR-15 | tests/test_serve.py::test_predict_writes_json_log_line, ::test_health_is_not_logged | kubectl -n mlops-team logs deploy/inference | 100 % |
| NFR-16 | k8s/networkpolicy.yaml; wget iš attacker pod'o | docs/networkpolicy.md | attacker: timed out; inference: OK |
| NFR-17 | tests/test_data.py dvc `train` etape prieš mokymą | [Actions run 48361235134](https://github.com/yasns/mlops-team/actions/runs/48361235134), train job'o log'as | 3/3 testai praėjo |


## 6. Keitimo istorija

| Versija | Data | Autorius | Pakeitimai |
|---|---|---|---|
| 0.0 | 2026-10-30 | Matas | Pradinė struktūra, problema |
| 1.0 | 2026-11-16 | Saule | Stakeholder'iai, FR-01–05, NFR-01–14, atsekamumo matrica |
| 1.1 | 2026-11-21 | Saule | NFR-15, išmatuoti NFR-03–06, NFR-08 |
| 1.2 | 2026-12-07 | Saule | NFR-13 išmatuotas (alert'ai, dashboard) |
| 1.3 | 2026-12-07 | Saule | NFR-07 išmatuotas (HPA) |
| 1.4 | 2026-12-08 | Saule | NFR-02 išmatuotas (raudonas vartas) |
| 1.5 | 2026-12-08 | Saule | NFR-16 (NetworkPolicy) |
| 1.6 | 2026-12-08 | Saule | NFR-14 išmatuotas (Evidently), confidence alert'as |
| 1.7 | 2026-12-09 | Matas | NFR-17 (duomenų kontraktas) |