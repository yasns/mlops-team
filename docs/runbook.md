# Runbook

Ką daryti suveikus alert'ui. Taisyklės: `k8s/monitoring/alerts.yaml`, Prometheus ir Grafana: [monitoring.md](monitoring.md).

Pirmiausia patikrinam:

```bash
kubectl config use-context kind-mlops-team
kubectl -n mlops-team get pods,hpa
```

Jei nėra nė vieno ready pod'o – iškart į [InferenceNoReadyPods](#pod-down). Kitu atveju atskirame terminale paleidžiame API port-forward ir patikriname modelio versiją:

```bash
kubectl -n mlops-team port-forward svc/inference 8005:80
curl -s localhost:8005/health
```

Port-forward nutrūksta kaskart, kai pod'ai perkraunami (restart, rollback). Tada jį paleidžiame iš naujo.

## Alertai

<a id="high-latency"></a>
### InferenceHighLatencyP95

**Ką reiškia.** /predict p95 > 200 ms jau minutę (NFR-03). Įprastai ~52 ms, tad greičiausiai perkrova arba trūksta pod'ų.

**Kaip patikrinti.**
- Grafana: ar kartu išaugo req/s? Jei taip – apkrova.
- `kubectl -n mlops-team get hpa` – ar jau 4 replikos?
- `kubectl -n mlops-team top pods` – ar pod'ai ties CPU limitu (1 CPU)?

**Ką daryti.**
- HPA dar ne ties maksimumu – palaukiame 1–2 min ([hpa.md](hpa.md)).
- HPA ties 4 – laikinai pakeliame ribą: `kubectl -n mlops-team patch hpa inference -p '{"spec":{"maxReplicas":6}}'`. CI šios pataisos neatšauks, tad po incidento grąžiname ranka: `kubectl apply -f k8s/hpa.yaml`.
- Apkrova normali, bet sulėtėjo po deploy – [rollback](#rollback).

**Jei nepadeda.** Replikų užtenka, o p95 po 10 min vis dar > 200 ms – kaltas ne krūvis, o modelis ar vaizdas. Darome [rollback](#rollback), net jei deploy buvo seniai.

<a id="error-rate"></a>
### InferenceHighErrorRate

**Ką reiškia.** > 5 % /predict atsakymų yra 5xx. Reikia iš karto tvarkyti.

**Kaip patikrinti.**
- Kurios užklausos krenta: `kubectl -n mlops-team logs -l app=inference --since=5m --tail=-1 | grep '"status": 5'` (5xx užklausos irgi log'uojamos INFO lygiu, tad paieška pagal „error“ jų neras).
- Ar neseniai buvo deploy: `kubectl -n mlops-team rollout history deploy/inference`, GitHub Actions.
- `curl -s localhost:8005/health` – kuri modelio versija serviruojama?

**Ką daryti.**
- Prasidėjo po naujo vaizdo – [vaizdo rollback](#image-rollback).
- Po naujo modelio – [modelio rollback](#rollback).
- Nei taip, nei taip – `kubectl -n mlops-team rollout restart deploy/inference` ir žiūrime logus.

**Jei nepadeda.** Po rollback klaidos per 5 min neišnyko – ieškome Python traceback loguose (`kubectl -n mlops-team logs -l app=inference --since=10m --tail=-1`) ir tikriname, ar pod'ų nežudo atminties limitas (`describe pod` → `OOMKilled`). Neradę priežasties – iškeliame problemą komandoje.

<a id="pod-down"></a>
### InferenceNoReadyPods

**Ką reiškia.** Nėra nė vieno ready inference pod'o – API neveikia.

**Kaip patikrinti.** `kubectl -n mlops-team get pods -l app=inference`, priežastis – `kubectl -n mlops-team describe pod <pod>`, skiltis `Events`:
- `Running`, bet `0/1`, `RESTARTS` auga kas ~1,5 min – modelis neužsikrovė. Pod'as modelį krauna iš MLflow registro, tad dažniausia priežastis – MLflow neveikia: `kubectl -n mlops-team get pods -l app=mlflow`. Tada programa užstringa paleidime: `Events` rodo `connection refused`, o paskutinė log'o eilutė – `Waiting for application startup.`

  Jei `Events` rodo `503`, MLflow pasiekiamas, bet modelio gauti nepavyko. Priežastis – `/health` atsakyme:
  ```bash
  kubectl -n mlops-team port-forward pod/<pod> 8006:8000
  curl -s localhost:8006/health
  ```
- `CreateContainerConfigError` – trūksta Secret'o `mlflow-credentials`.
- `ImagePullBackOff` – blogas vaizdo tag'as `k8s/api.yaml`.
- Pod'ų išvis nėra – nuskalinta iki 0: `kubectl -n mlops-team get deploy inference`.

**Ką daryti.**
- Nuskalinta iki 0 – `kubectl -n mlops-team scale deploy/inference --replicas=2`.
- MLflow nukritęs – `kubectl -n mlops-team rollout restart deploy/mlflow`. Kai MLflow pakyla, inference pod'ai atsigauna patys per kitą perkrovimą. Arba jei norite perkrauti dabar – `kubectl -n mlops-team rollout restart deploy/inference`.
- Blogas vaizdas – [vaizdo rollback](#image-rollback).
- Trūksta Secret'o – sukuriame iš naujo ([README, Prognozių API](../README.md#6-prognozių-api)).

**Jei nepadeda.** Per 5 min pod'ai netapo ready – atkuriame deployment'ą iš Git (tai atšaukia ir rankinį vaizdo rollback) ir paleidžiame iš naujo:

```bash
kubectl apply -f k8s/api.yaml
kubectl -n mlops-team rollout restart deploy/inference
```

Jei vis tiek stringa – iškeliame problemą komandoje.

<a id="drift"></a>
### InferenceLowConfidence

**Ką reiškia.** Vidutinis confidence (10 min vidurkis) jau 2 min < 0.4. Modelis atsako, bet nebeatpažįsta įvesčių: dreifas arba ne bankiniai klausimai.

**Kaip patikrinti.**
- Grafana: ar pasikeitė prognozių pasiskirstymas pagal ketinimą?
- Pačios užklausos: `kubectl -n mlops-team logs -l app=inference --since=10m --tail=-1 | grep '"event": "request"' | tail`.
- Evidently ataskaita – kurie požymiai nudreifavo ([drift.md](drift.md)).

**Ką daryti.**
- Užklausos ne iš mūsų srities (spam, testai) – nieko nekeičiame.
- Prasidėjo po naujo modelio – [rollback](#rollback).
- Vartotojai klausia kitaip nei mokymo duomenyse – [permokome](#retrain).

**Jei nepadeda.** Po rollback confidence nepakilo, o Evidently rodo dreifą – pasikeitė vartotojai, ne modelis. Reikia naujų pažymėtų duomenų.

<a id="accuracy-drop"></a>
## Tikslumo kritimas

**Ką reiškia.** Accuracy < 0.85 (NFR-01). Gamyboje teisingų atsakymų nėra, tad ir alert'o nėra: kritimą rodo tik CI kokybės vartas arba `evaluate` su naujais pažymėtais duomenimis. Ankstyvas signalas – `InferenceLowConfidence`.

**Kaip patikrinti.**
- Naujo modelio accuracy (`dvc metrics show`) palyginame su `@champion` accuracy: MLflow UI (`kubectl -n mlops-team port-forward svc/mlflow 5005:5000`, http://127.0.0.1:5005) → Models → `banking77`, žyma `accuracy`.
- CI raudonas ties `gate` – modelis į klasterį nepateko, gamyboje niekas nepasikeitė.

**Ką daryti.**
- Blogas modelis jau serviruojamas – [rollback](#rollback).
- Sugedo duomenys – sutvarkome ir [permokome](#retrain).

**Jei nepadeda.** Ir permokytas modelis nepasiekia 0.85 – problema duomenyse. Iškeliame problemą komandoje, jokiais būdais `gate` slenksčio nemažiname.

<a id="rollback"></a>
## Modelio rollback

`@champion` → ankstesnė versija, ~30 s ([rollback.md](rollback.md)). Rollback [laikinas](#rollback-temporary).

```bash
kubectl -n mlops-team port-forward svc/mlflow 5005:5000    # atskirame terminale
source .envrc    # MLFLOW_TRACKING_URI
python src/promote.py rollback
kubectl -n mlops-team rollout restart deploy/inference
kubectl -n mlops-team rollout status deploy/inference
curl -s localhost:8005/health    # "version" turi sumažėti
```

<a id="image-rollback"></a>
## Vaizdo rollback

`kubectl rollout undo` netinka: kiekvienas deploy daro `apply` + `rollout restart`, tad ankstesnė revizija dažniausiai turi tą patį, dabartinį vaizdą. Kiekvieną kodo commit'ą X `main`'e seka jo `deploy sha-X`. Reikia paskutinio `deploy sha-…` prieš blogą kodo commit'ą, ne tiesiog antro iš viršaus: po blogo commit'o galėjo būti daugiau push'ų su tuo pačiu blogu kodu.

```bash
git fetch                                # deploy commit'us pushina CI
git log --oneline -20 origin/main        # randame blogą commit'ą ir deploy commit'ą prieš jį
kubectl -n mlops-team set image deploy/inference api=ghcr.io/yasns/mlops-team:sha-<ankstesnis>
kubectl -n mlops-team rollout status deploy/inference
```

<a id="rollback-temporary"></a>
**Abu rollback'ai laikini.** Kiekvienas push į `main` be `[skip ci]`, net vien dokumentacijos, vėl įdiegia tai, kas Git'e: run'ą iš `models/run_id.txt` ir vaizdą iš `main` kodo. Kol priežastis nesutvarkyta, į `main` nepushiname. Kad rollback išliktų, darome `git revert` blogo commit'o ir pushiname.

<a id="retrain"></a>
## Permokymas

Atnaujiname duomenis arba `params.yaml` ir pushiname į `main`: CI perleidžia pipeline'ą ir, praėjus kokybės vartui, įdiegia naują `@champion`. Be CI – paleidžiame MLflow port-forward ir `source .envrc` (kaip [modelio rollback](#rollback)), tada `dvc repro && scripts/deploy.sh`.
