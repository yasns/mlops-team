import json
import os
import urllib.request

import pytest

URL = os.environ.get("E2E_URL")  # deployed service, CI deploy job sets it
pytestmark = pytest.mark.skipif(not URL, reason="E2E_URL not set")


def call(path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(URL + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.status, json.load(resp)


def test_predict_through_cluster():
    _, health = call("/health")
    status, body = call("/predict", {"text": "my card was declined"})
    assert status == 200
    assert set(body) == {"intent", "confidence", "model_version"}
    assert isinstance(body["intent"], str) and body["intent"]
    assert 0.0 <= body["confidence"] <= 1.0
    assert body["model_version"] == health["version"]
