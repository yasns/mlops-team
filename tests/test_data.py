import os
from pathlib import Path

import pandas as pd
import pytest

DATA = Path(__file__).resolve().parents[1] / "data/processed"
pytestmark = pytest.mark.skipif(
    not (DATA / "train.csv").exists() and not os.environ.get("REQUIRE_DATA"),  # set in CI after prepare: missing data must fail
    reason="no data/processed (dvc repro prepare)",
)

ROWS = {"train": 9993, "test": 3079}  # pinned banking77 revision after prepare.py de-duplication


@pytest.fixture(scope="module")
def splits():
    return {name: pd.read_csv(DATA / f"{name}.csv") for name in ROWS}


@pytest.mark.parametrize("name", ROWS)
def test_split_contract(splits, name):
    df = splits[name]
    assert list(df.columns) == ["text", "target"]
    assert df.notna().all().all()
    assert (df["text"].str.strip() != "").all()
    assert df["target"].nunique() == 77
    assert len(df) == ROWS[name]


def test_same_labels_and_no_leak(splits):
    train, test = splits["train"], splits["test"]
    assert set(train["target"]) == set(test["target"])
    assert not set(train["text"]) & set(test["text"])
