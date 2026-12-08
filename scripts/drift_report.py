import json
import sys
from pathlib import Path

import pandas as pd
from evidently import DataDefinition, Dataset, Report
from evidently.presets import DataDriftPreset

OUT_HTML = Path("docs/drift-report.html")
OUT_JSON = Path("docs/drift-summary.json")


def load_logs(path: str) -> pd.DataFrame:
    rows = [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]
    df = pd.DataFrame(rows)
    df = df[df["path"] == "/predict"]
    return pd.DataFrame({
        "text_len": df["text"].str.len(),
        "word_count": df["text"].str.split().str.len(),
        "confidence": df["confidence"].astype(float),
        "intent": df["intent"],
    })


def main() -> None:
    baseline, current = load_logs(sys.argv[1]), load_logs(sys.argv[2])
    definition = DataDefinition(
        numerical_columns=["text_len", "word_count", "confidence"],
        categorical_columns=["intent"],
    )
    ref = Dataset.from_pandas(baseline, data_definition=definition)
    cur = Dataset.from_pandas(current, data_definition=definition)

    snapshot = Report([DataDriftPreset()]).run(cur, ref)
    snapshot.save_html(str(OUT_HTML))

    drifted = None
    for m in snapshot.dict()["metrics"]:
        if m["metric_name"].startswith("DriftedColumnsCount"):
            drifted = m["value"]
            break
    summary = {
        "baseline_rows": len(baseline),
        "current_rows": len(current),
        "drifted_columns": int(drifted["count"]),
        "drifted_share": round(float(drifted["share"]), 2),
        "drift_detected": float(drifted["share"]) >= 0.5,
        "mean_confidence_baseline": round(float(baseline["confidence"].mean()), 3),
        "mean_confidence_current": round(float(current["confidence"].mean()), 3),
    }
    OUT_JSON.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()