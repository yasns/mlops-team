# GCP kaštų analizė

Data: 2026-12-09  
Regionas: `europe-north1` (Suomija)

Kiek kainuotų mūsų sistema, perkelta į GCP taip, kaip aprašyta [ataskaitos](report.pdf) 6 skyriuje. Kainos yra viešai prieinami Google įkainiai eurais, be PVM ir nuolaidų [1]–[4].

## Santrauka

- **Bazinė konfigūracija kainuoja ~€151 per mėnesį.**
- **Rekomenduojama naudoti vieną on-demand ir vieną Spot mazgą (~€118).** Manifestai ir Helm chart'as veikia be pakeitimų, o vienas mazgas visada lieka.
- **Autopilot būtų dar pigesnis (~€97),** bet tektų pritaikyti stebėsenos stack'ą.
- **Srautas sumos beveik nekeičia.** Didžiąją jos dalį sudaro visą parą veikianti infrastruktūra, o net 10 kartų didesnį srautą atlaikytų tos pačios 2 replikos.

## Kas keičiasi

| Dabar (demo) | GCP |
|---|---|
| kind klasteris kiekvieno nario kompiuteryje | zoninis GKE Standard klasteris, 2 mazgai `e2-standard-2` |
| MLflow su SQLite ir PVC | MLflow pod'as + Cloud SQL (PostgreSQL) metaduomenims + GCS artefaktams |
| DVC remote `~/dvcstore` | GCS bucket'as |
| `kubectl port-forward` į `/predict` | `Service` tipo `LoadBalancer` |
| Prometheus + Grafana be nuolatinio disko | tas pats Helm chart'as + 10 GB diskas Prometheus duomenims |
| self-hosted runner'iai | GitHub runner'iai (viešam repo nemokami [5]) |
| vaizdai GHCR | Artifact Registry (arba GHCR, viešiems paketams nemokamas [6]) |

## Prielaidos

- **Srautas:** 10 000 `/predict` užklausų per dieną (~300 000 per mėnesį, vidutiniškai 0,12 req/s). Apkrovos teste 2 replikos atlaikė 232,9 req/s (`docs/load-test.json`), tad HPA laikys minimalias 2 replikas.
- **Veikimo laikas:** 24/7, 730 valandų per mėnesį.
- **Resursai:** inference pod'as prašo 250m CPU ir 512Mi, replikų yra 2–4 (`k8s/api.yaml`, `k8s/hpa.yaml`). MLflow prašo 250m CPU ir 1,5Gi (`k8s/mlflow.yaml`). Stebėsenos stack'as requests nenurodo, tad imame išmatuotą naudojimą (`kubectl top pods`): ~0,1 vCPU ir 0,8 GiB.

**Kodėl 2 mazgai.** Su 4 replikomis pod'ai prašo ~1,4 vCPU ir ~4,3 GiB, dar reikia vietos GKE sisteminiams pod'ams, tad vienas `e2-standard-2` (2 vCPU, 8 GB) būtų per ankštas. Be to, kai replikos skirtinguose mazguose, API veikia ir nukritus vienam mazgui.

## Mėnesio kaštai

| Komponentas | Kiekis | Kaina | €/mėn. |
|---|---|---|---:|
| GKE valdymo mokestis | 1 zoninis klasteris | €66,47, padengia nemokamas lygis [3] | 0,00 |
| GKE mazgai | 2 × `e2-standard-2` | €0,0672/val. | 98,08 |
| Mazgų diskai | 2 × 30 GB `pd-balanced` | €0,10/GB | 6,01 |
| Prometheus diskas | 10 GB `pd-balanced` | €0,10/GB | 1,00 |
| Load balancer'is | 1 forwarding rule, ~1 GB srauto | €0,0255/val. | 18,63 |
| Cloud SQL (PostgreSQL) | `db-g1-small` | €0,0351/val. | 25,59 |
| Cloud SQL diskas | 10 GB SSD | €0,17/GB | 1,70 |
| Cloud SQL backup'ai | 1 GB | €0,08/GB | 0,08 |
| Cloud Storage | 5 GB Standard | €0,018/GB | 0,09 |
| Artifact Registry | 10 paskutinių vaizdų, ~2,3 GB | €0,09/GB virš 0,5 GB | 0,16 |
| Išeinantis srautas | 1 GB į Europą | €0,11/GB | 0,11 |
| Cloud Logging | ~0,1 GB | pirmi 50 GiB nemokami [7] | 0,00 |
| **Iš viso** | | | **≈ 151** |

Mazgai su diskais kainuoja €104, Cloud SQL ir load balancer'is dar €46. Visa kita kartu sudaro apie €1,40.

Skaičiuoklė rodo €217,93, nes neatima GKE nemokamo lygio (74,40 USD per mėnesį vienam zoniniam klasteriui [3]). Atėmus klasterio mokestį (€66,47), lieka €151,46.

`db-g1-small` neturi Cloud SQL SLA [8]. Jei MLflow taptų kritinis, reikėtų brangesnės dedikuoto branduolio instancijos.

## Pigesni variantai

| Variantas | €/mėn. | Kas keičiasi |
|---|---:|---|
| **1 on-demand + 1 Spot mazgas** | **~118** | Spot mazgas kainuoja €15,55 vietoj €49,04 [2]. Google gali jį atimti bet kada, bet antras mazgas lieka. |
| 1 metų įsipareigojimas (CUD) | ~115 | €30,90 vietoj €49,04 už mazgą [2]. Apsimoka tik žinant, kad sistema veiks visus metus. |
| GKE Autopilot | ~97 | Mokama tik už pod'ų requests [4]: €49,52 vietoj €104,09 už mazgus su diskais. Stebėsenos pod'ams reikia nurodyti requests, kitaip Autopilot priskiria didesnes numatytas reikšmes. |
| Abu mazgai Spot | ~84 | Abu mazgai gali dingti vienu metu. Tinka tik staging aplinkai. |

## Šaltiniai

Visi tikrinti 2026-12-09, regionas `europe-north1`.

1. [Google Cloud Pricing Calculator, bazinis įvertis](https://cloud.google.com/products/calculator?hl=en&dl=CjhDaVJpWWpRNU1qazRPUzFqWmpFM0xUUXlPV010T1RNNVppMWhOREUwTURRM056QXlZbVlRQVE9PRAHGiQ1NTcwQkZGMi00QTNBLTRGQTItQTBFNC1GNkU3RUNGNzcxQjU), eksportas su SKU [cost-estimate.csv](cost-estimate.csv): visos kaštų lentelės eilutės, išskyrus Cloud Logging.
2. [Google Cloud Pricing Calculator, pigesni variantai](https://cloud.google.com/products/calculator?hl=en&dl=CjhDaVJsTVRFME5qQTNPUzA1WlRVeUxUUmlZakl0WWpJMFpDMDVOV1ZqWldKbVlqY3dPV01RQVE9PRAPGiQzODRDRDM4OC00RTlGLTQ4M0YtOTRGRC1BQzNFNzEzRjQ4Q0E), eksportas su SKU [cost-variants.csv](cost-variants.csv): 2 Spot mazgai (€31,11) ir 2 mazgai su 1 metų resource-based CUD (€61,79), be diskų.
3. [GKE pricing](https://cloud.google.com/kubernetes-engine/pricing): 74,40 USD nemokamas mėnesio kreditas vienam zoniniam arba Autopilot klasteriui.
4. [Google Cloud SKUs, EUR](https://cloud.google.com/skus?hl=en&currency=EUR&filter=europe-north1%20Autopilot): „Autopilot Pod mCPU Requests“ (SKU 5334-D937-B284) €0,0446 už vCPU-valandą, „Autopilot Pod Memory Requests“ (SKU FF52-CE79-6678) €0,0049 už GiB-valandą. Autopilot skaičiuoklėje nėra.
5. [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions): GitHub runner'iai viešuose repo nemokami.
6. [GitHub Packages billing](https://docs.github.com/en/billing/concepts/product-billing/github-packages): vieši paketai nemokami.
7. [Google Cloud Observability pricing](https://cloud.google.com/stackdriver/pricing): Cloud Logging pirmi 50 GiB per projektą per mėnesį nemokami.
8. [Cloud SQL pricing](https://cloud.google.com/sql/pricing): shared-core instancijos (`db-f1-micro`, `db-g1-small`) nepatenka į Cloud SQL SLA.
