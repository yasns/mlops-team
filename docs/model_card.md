# Model card: banking77

Autoriai: Saule Gylyte (@lumiflarez), Matas Jasiūnas (@yasns)  
Data: 2026-12-09

## 1. Modelis

- **Kas:** TF-IDF (žodžių 1–2-gramos) + LogisticRegression (`C=10`, `max_iter=1000`), scikit-learn.
- **Užduotis:** banko kliento užklausą priskirti vienam iš 77 ketinimų (intent).
- **Kur laikoma:** MLflow registras, `models:/banking77@champion`. Veikiančią versiją grąžina `GET /health`.
- **Kodas:** `src/train.py`, hiperparametrai `params.yaml`.

Rinktasi paprastas modelis (ne transformeris). Jis mokosi per kelias sekundes, veikia CPU ir lengvai atkuriamas (NFR-08). Accuracy jam pakanka.

## 2. Paskirtis

- **Kam:** klientų aptarnavimo komandai, kad užklausa iškart patektų į tinkamą eilę.
- **Kaip naudojama:** `POST /predict` grąžina `intent` ir `confidence`. Modelis tik pasiūlo eilę, sprendimus dėl kliento priima žmogus.
- **Neįeina:** sprendimai dėl kliento (kreditas, sąskaitos blokavimas, sukčiavimas), ne angliškos užklausos, temos ne iš banking77 sąrašo.

## 3. Mokymo duomenys

- **Rinkinys:** [PolyAI/banking77](https://huggingface.co/datasets/PolyAI/banking77), revizija `1846984`, licencija CC BY 4.0. Versijuojama per DVC.
- **Apimtis:** 9 993 užklausos, 77 ketinimai (35–187 vienam ketinimui). Dublikatai ir užklausos, kurios kartojasi test aibėje, pašalinti (`src/prepare.py`).
- **Kalba:** tik anglų. Tai trumpi vieno sakinio kliento klausimai.
- **Asmens duomenys:** rinkinyje jų nėra.
- **Kontraktas:** prieš mokymą duomenis tikrina `tests/test_data.py`. Jį pažeidus, mokymas nevyksta (NFR-17).

## 4. Vertinimo duomenys

- **Aibė:** oficiali banking77 test aibė, 3 079 užklausos. Mokymo aibėje šių užklausų nėra.
- **Kaip vertinama:** `src/evaluate.py` modelį tikrina su šia aibe ir rezultatą rašo į `metrics.json`.
- **Ko nėra:** tikrų gamybos užklausų su teisingais atsakymais. Kaip modelis veikia su tikrais klientais, rodo tik `confidence` (6 ir 7 skyriai).

## 5. Metrikos

Matuota test aibėje (`metrics.json`). F1, precision ir recall yra macro vidurkiai.

| Metrika | Reikšmė | Slenkstis |
|---|---|---|
| Accuracy | 0.893 | ≥ 0.85 (NFR-01) |
| F1 | 0.893 | — |
| Precision | 0.897 | — |
| Recall | 0.893 | — |

## 6. Kur modelis klysta

Silpniausi ketinimai (F1):

| Ketinimas | F1 |
|---|---|
| balance_not_updated_after_bank_transfer | 0.68 |
| wrong_exchange_rate_for_cash_withdrawal | 0.77 |
| top_up_failed | 0.78 |
| card_not_working | 0.78 |
| verify_my_identity | 0.78 |

Daugiausia painiojami panašūs ketinimai, pvz., skirtingi pavedimų ar kortelių sutrikimai. TF-IDF mato žodžius, o ne prasmę, todėl perfrazuotą klausimą atpažįsta prasčiau.

Ne iš banko srities modelis vis tiek grąžina vieną iš 77 ketinimų, tik su žemu `confidence`. Su bankiniais klausimais vidutinis confidence buvo 0.73, su pašaliniais – 0.11 ([drift.md](drift.md)).

## 7. Stebėsena gamyboje

- Teisingų atsakymų gamyboje nėra, todėl accuracy tiesiogiai nematuojama.
- Netiesioginis signalas yra `confidence`. Jei vidurkis nukrenta žemiau 0.4, modelis nebeatpažįsta, ką gauna.
- Dreifas tikrinamas pagal užklausos ilgį, žodžių skaičių, `confidence` ir ketinimų pasiskirstymą (NFR-14).

## 8. Rizikos ir etika

- **Klaidingas nukreipimas.** Klientas patenka į ne tą eilę ir laukia ilgiau. Pasekmės nedidelės, nes klausimą vis tiek perskaito žmogus.
- **Užklausų tekstas log'uose.** `/predict` log'as saugo pilną užklausos tekstą, nes jis reikalingas dreifo analizei. Tikras klientas gali įrašyti kortelės numerį ar vardą. Prieš naudojant su tikrais klientais, tekstą reikia maskuoti arba nustatyti trumpą log'ų saugojimo laiką.
- **Šališkumas.** Visi duomenys angliški, demografinių požymių nėra, tad grupių teisingumo patikrinti negalime. Kitaip rašantys klientai (ne gimtakalbiai, su rašybos klaidomis) gali gauti prastesnį rezultatą.
## 9. EU AI Act klasifikacija

**Minimali rizika.** Užklausų nukreipimas nepatenka į III priedo didelės rizikos sritis. Modelis nevertina kreditingumo, nepriima sprendimų dėl paslaugų prieinamumo ir klientų nevertina.

Jei sistema kada nors kalbėtųsi su klientu tiesiogiai (pvz., kaip pokalbių robotas), taikytųsi 50 str. skaidrumo prievolė: klientui reikėtų pasakyti, kad jis bendrauja su DI. Jei modelis būtų naudojamas sprendimams dėl kreditų, klasifikaciją reikėtų peržiūrėti iš naujo.

## 10. Apribojimai ir rekomendacijos

- Naudoti tik nukreipimui, galutinis sprendimas lieka žmogui.
- Užklausas, kurių `confidence` žemesnis nei ~0.4, siųsti į bendrą eilę.
- Permokyti, kai Evidently rodo dreifą arba nauji pažymėti duomenys rodo accuracy < 0.85 ([runbook.md](runbook.md#retrain)). Vartų slenksčio nemažinti.
- Lietuviškoms užklausoms modelis netinka, tam reikia naujų duomenų.
