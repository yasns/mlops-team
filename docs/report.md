---
title: "Banko klientų užklausų klasifikavimas"
subtitle: "Mašininio mokymo operacijų sistemų kursas, Vilniaus universitetas"
author: "Komanda \"Valanda\": Saulė Gylytė, Matas Jasiūnas"
date: "2026-12-09"
margin:
  x: 2cm
  y: 2cm
---

```{=typst}
#show table.cell: set align(left)
#show figure: set block(breakable: true)
```

## 1. Problema

Banko klientų aptarnavimas gauna laisvo teksto užklausas, ir kiekvieną reikia nukreipti į tinkamą eilę. Mūsų sistema užklausą priskiria vienam iš 77 ketinimų (pvz., `card_not_working`), o galutinį sprendimą vis tiek priima žmogus. Sistema svarbi dviem grupėms: aptarnavimo komandai reikia, kad užklausos patektų ten, kur reikia, o ML/MLOps inžinieriams – atkuriamų run'ų, saugaus diegimo ir greito rollback'o.

Siekėme viso modelio kelio į gamybą – nuo duomenų iki stebėsenos ir aiškių veiksmų, kai kas nors sugenda. Reikalavimai (5 FR, 17 NFR) ir jų įrodymai – atsekamumo matricoje (žr. `docs/requirements.md`).

## 2. Metodologija

### Duomenys ir modelis

- **Duomenys:** BANKING77 [1], [2], fiksuota revizija `1846984`, CC BY 4.0. Išmetėme dublikatus ir mokymo užklausas, kurios pasikartoja test aibėje, – liko 9 993 mokymo ir 3 079 test užklausos.
- **Modelis:** TF-IDF (1–2-gramos) + LogisticRegression (`C=10`). Jis apsimoko per kelias sekundes ant CPU, todėl galime jį permokyti po kiekvieno push'o ir tiksliai atkurti bet kurį run'ą. Reikalaujamą tikslumą (≥ 0.85) jis viršija, tad transformerio neprireikė.

### Pipeline'as ir registras

- **DVC:** `prepare → train → evaluate`. Duomenų kontraktas (žr. `tests/test_data.py`) yra `train` etapo dalis, todėl blogais duomenimis modelio neapmokysi nei CI, nei savo kompiuteryje.
- **MLflow:** prie kiekvieno run'o įrašome git commit, duomenų md5 ir parametrus. Pagal juos `reproduce.py <run_id>` atkuria bet kurį seną run'ą.
- **Registras:** servisas pasiima `models:/banking77@champion` pod'ui startuojant, tad naujam modeliui įdiegti ar atšaukti užtenka perkelti alias'ą ir perkrauti pod'us – vaizdo perkurti nereikia.

### CI/CD

Kiekvienas push'as į `main` paleidžia GitHub Actions:

| Job'as | Kur vyksta | Ką daro |
|---|------|------------|
| `test` | GitHub | `ruff`, unit testai |
| `train` | self-hosted | `dvc repro` su kontraktu, kokybės vartas (accuracy ≥ 0.85) |
| `release` | GitHub | vaizdas `sha-<commit>` į GHCR, Trivy, manifesto atnaujinimas |
| `deploy` | tas pats runner'is kaip `train` | `@champion`, `rollout restart`, E2E testas per `/predict` |

`deploy` visada vyksta tame pačiame kompiuteryje kaip `train`, nes MLflow veikia to kompiuterio klasteryje (žr. 6 skyrių). Trivy sustabdo diegimą, bet vaizdas į GHCR tuo metu jau būna įkeltas. Be to, Trivy žiūri tik į tuos CRITICAL pažeidžiamumus, kuriems jau yra pataisymas.

### Hostingas ir saugumas

- API (`/predict`, `/health`, `/metrics`) veikia kind klasteryje, HPA pagal CPU laiko 2–4 replikas.
- Konteineris veikia be root privilegijų (UID 1000). MLflow adresą jis gauna iš Kubernetes Secret'o, kurį kuriame per `kubectl`, todėl Git'e jo nėra. NetworkPolicy prie MLflow prileidžia tik inference pod'us.
- Vėlinimą, pralaidumą ir HPA patikrinome apkrovos testu (žr. `scripts/loadtest.py`).

### Stebėsena ir operacijos

- **Grafana** rodo vėlinimą, klaidas, pralaidumą, ketinimų pasiskirstymą, replikas ir `confidence`. Alert'ai yra keturi: didelis p95, daug 5xx, nėra ready pod'ų ir žemas `confidence`.
- **Modelio kokybė gamyboje.** Teisingų atsakymų gamyboje neturime, todėl kokybę sekame per `confidence`: alert'as suveikia, kai 10 min vidurkis nukrenta žemiau 0.4. Evidently log'us lygina su etalonu.
- **Runbook** (žr. `docs/runbook.md`) aprašo, ką daryti suveikus kiekvienam alert'ui, nukritus accuracy ar nulūžus vienam ar visiems pod'ams. Du dalykus lengva praleisti:
  - `kubectl rollout undo` vaizdo neatšaukia: kiekvienas deploy daro `apply` ir `rollout restart`, tad ankstesnė revizija dažniausiai turi tą patį vaizdą. Todėl vaizdą grąžiname per `kubectl set image`.
  - Bet koks rollback'as laikinas: kitas push'as į `main` vėl įdiegs tai, kas yra Git'e. Kad jis išliktų, reikia `git revert`.

## 3. Architektūra

Diagrama pateikta 1 priede. Pilnos rodyklės žymi tai, kas vyksta automatiškai, punktyrinės – ką daro žmogus: po alert'o ar dreifo sprendžiame, ar daryti rollback'ą, ar permokyti modelį. Failų paskirtis aprašyta atskirai (žr. `docs/architecture.md`).

## 4. Rezultatai

Išmatavome visus 17 NFR. Svarbiausi rezultatai:

| NFR | Reikalavimas | Rezultatas |
|--|--------|--------|
| NFR-01 | accuracy ≥ 0.85 | **0.893** (macro F1 0.893) |
| NFR-02 | blogas modelis nepatenka į klasterį | `C=0.0001`: accuracy 0.013, deploy sustabdytas |
| NFR-03 | p95 ≤ 200 ms | **51.8 ms** (200 užklausų, 10 lygiagrečių) |
| NFR-04 | ≥ 50 req/s | **232.9 req/s** |
| NFR-05 | 0 klaidų apkrovos teste | 0 / 200 |
| NFR-06 | rollback ≤ 2 min | **27 s** iki `/health` su ankstesne versija |
| NFR-07 | HPA 2 → 4 per ≤ 3 min | 2 → 3 → 4 per ~1 min |
| NFR-08 | atkuriamas run'as, Δaccuracy ≤ 0.005 | Δaccuracy = 0.0000, 43 s |
| NFR-10 | 0 CRITICAL pažeidžiamumų | 0 CRITICAL, 48 HIGH |
| NFR-13 | alert'as ≤ 2 min nuo sąlygos | `InferenceNoReadyPods` FIRING po 1 min 47 s |
| NFR-14 | dreifas aptinkamas | 4/4 požymiai, confidence 0.73 → 0.11 |
| NFR-16 | MLflow izoliuotas | pašalinis pod'as: timeout |
| NFR-17 | mokymas tik su galiojančiais duomenimis | 3/3 kontrakto testai CI |

Likusius NFR ir įrodymus (log'us, screenshot'us, CI run'us) rasite atsekamumo matricoje (žr. `docs/requirements.md`).

**Kur modelis klysta.** Dažniausiai jis painioja panašius pavedimų ir kortelių sutrikimus (silpniausio ketinimo F1 0.68), nes TF-IDF mato žodžius, o ne prasmę. Gavęs ne bankinį klausimą, modelis vis tiek parenka kurį nors ketinimą, tik su žemu `confidence` – būtent tai ir naudojame dreifui aptikti.

**Governance.** Model card (žr. `docs/model_card.md`) turi 10 skyrių. Pagal EU AI Act sistema yra minimalios rizikos: užklausų nukreipimas nepatenka į III priedo sritis, o sprendimą dėl kliento priima žmogus. Realiausia rizika – log'uose saugomas visas užklausos tekstas, o jame klientas gali palikti kortelės numerį ar vardą. Dirbant su tikrais klientais, tekstą reikėtų maskuoti.

## 5. Išvados

- Įvykdėme visus 17 NFR, ir kiekvieną pagrindžia matavimas ar testas.
- Labiausiai pasiteisino sprendimas laikyti modelį atskirai nuo vaizdo. Kadangi modelis kraunamas iš registro per alias'ą, jį įdiegti ar atšaukti užtrunka 27 s, ir nieko perkurti nereikia.
- Blogas pakeitimas turi praeiti keturis patikrinimus: duomenų kontraktą, kokybės vartą, Trivy ir E2E testą. Užkliuvęs už bet kurio, jis į klasterį nepatenka – raudoną vartą parodėme su tikru run'u.

## 6. Spragos ir tolesni darbai

Mūsų aplinka tinka demo, bet ne gamybai. Visas kelias nuo push'o iki `/predict` veikia vienoje mašinoje, tačiau komandos lygiu viskas padalyta per du kompiuterius:

| | Dabar (demo) | Gamyboje (idealiu atveju) |
|---|--------|--------|
| CI runner'iai | 2 self-hosted, po vieną kiekvienam nariui | runner'iai be būsenos |
| Klasteris | kind pas kiekvieną narį (2 klasteriai) | vienas GKE klasteris, sukurtas per Terraform |
| MLflow | po vieną klasteryje; istorija nesidalijama, dingsta su klasteriu | vienas komandos serveris (Cloud SQL + GCS) |
| DVC remote | lokalus `~/dvcstore`; CI duomenis siunčiasi iš Hugging Face | bendras GCS bucket'as |
| Orkestravimas | DVC + GitHub Actions, permokymas rankinis | Prefect / Ray DAG su žmogaus patvirtinimu |

GCP `europe-north1` regione tai kainuotų ~€151 per mėnesį, o su vienu Spot mazgu – ~€118. Sumą lemia nuolat veikianti infrastruktūra (žr. `docs/cost.md`).

Kitos spragos:

- Trivy praleidžia 48 HIGH pažeidžiamumus – padėtų lengvesnis bazinis vaizdas.
- Dreifas pats permokymo nepaleidžia; kitas žingsnis – automatinis permokymas su žmogaus patvirtinimu.

## Komandos indėlis

| Narys | Indėlis |
|--|----------|
| Saulė Gylytė | Reikalavimai ir atsekamumo matrica, NFR-02–16 matavimai; `/metrics` ir JSON log'ai; Prometheus, 4 alert'ai, Grafana, Evidently; HPA, NetworkPolicy, Trivy vartas; raudono varto eksperimentas; `monitoring.md`, `hpa.md`, `drift.md`, `networkpolicy.md`, `rollback.md` |
| Matas Jasiūnas | Duomenys, DVC pipeline'as, duomenų kontraktas, `reproduce.py`; MLflow, registras, `promote.py`, `gate.py`; inferencijos API ir Dockerfile; GitHub Actions, self-hosted runner, E2E testas; `loadtest.py`; NFR-01 ir NFR-17; README, `architecture.md`, `runbook.md`, `model_card.md`; GCP kaštų analizė (`cost.md`); ši ataskaita ir architektūros diagrama |

```{=typst}
#page(flipped: true)[
  == Šaltiniai

  + I. Casanueva, T. Temčinas, D. Gerz, M. Henderson, I. Vulić. _Efficient Intent Detection with Dual Sentence Encoders._ arXiv:2003.04807, 2020. #link("https://arxiv.org/pdf/2003.04807")
  + PolyAI/banking77, Hugging Face. #link("https://huggingface.co/datasets/PolyAI/banking77")

  == 1 priedas. Architektūros diagrama

  #figure(image("img/architecture.png", width: 100%), caption: [Sistemos architektūra])
]
```
