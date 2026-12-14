import json
from io import StringIO

import pandas as pd
import pytest

from bbor_client import BBORClient


class FakeResponse:
    status_code = 200

    def __init__(self, text: str):
        self.text = text
        self.content = text.encode()

    def json(self):
        return json.loads(self.text)


# Values that a plain text replacement of \" would break: quotes, backslashes, newlines, non-ASCII
TABLE = pd.DataFrame(
    {
        "number": [0, 1],
        "value": [12.5, 9.75],
        "user_attrs_note": ['said "hi"', "C:\\data\nY2O3 é 日本"],
    }
)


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


@pytest.mark.parametrize(
    "body",
    [json.dumps(TABLE.to_json()), TABLE.to_json()],
    ids=["encoded twice (servers before 2026-12)", "plain JSON"],
)
def test_get_optuna_study_reads_the_table(client, monkeypatch, body):
    serve(client, monkeypatch, body)
    table = client.get_optuna_study("Y2O3")
    pd.testing.assert_frame_equal(table, pd.read_json(StringIO(TABLE.to_json())))
    assert client.get_optuna_study("Y2O3", return_json=True) == TABLE.to_json()


def test_get_optuna_study_quotes_the_study_name(client, monkeypatch):
    sent = serve(client, monkeypatch, TABLE.to_json())
    client.get_optuna_study("Y2O3?50%#1 試料")
    assert sent == ["/study/Y2O3%3F50%25%231%20%E8%A9%A6%E6%96%99/optunadf"]
