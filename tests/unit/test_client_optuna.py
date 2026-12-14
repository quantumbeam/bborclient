import json

import pytest

from bbor_client import BBORClient


class FakeResponse:
    status_code = 200

    def __init__(self, text: str):
        self.text = text
        self.content = text.encode()

    def json(self):
        return json.loads(self.text)


@pytest.fixture
def client():
    client = BBORClient(server="http://api.example.org")
    client.token = "test-token"  # noqa: S105 not a secret: the requests that would carry it are faked
    return client


def serve(client, monkeypatch, text):
    sent = []

    def send_api(endpoint, method, **kwargs):
        sent.append(endpoint)
        return FakeResponse(text)

    monkeypatch.setattr(client, "_send_api", send_api)
    return sent


def test_get_optuna_study_quotes_the_study_name(client, monkeypatch):
    sent = serve(client, monkeypatch, json.dumps('{"number":{"0":0}}'))
    client.get_optuna_study("Y2O3?50%#1 試料")
    assert sent == ["/study/Y2O3%3F50%25%231%20%E8%A9%A6%E6%96%99/optunadf"]
