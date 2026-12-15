import pytest
import requests

import bbor_client
from bbor_client import BBORClient
from bbor_client._version import USER_AGENT


@pytest.fixture
def client():
    client = BBORClient(server="http://api.example.org")
    client.token = "test-token"  # noqa: S105 not a secret: requests.request is faked
    return client


@pytest.fixture
def sent(monkeypatch):
    calls = []
    monkeypatch.setattr(
        requests, "request", lambda method, url, **kwargs: calls.append((method, url, kwargs))
    )
    return calls


@pytest.mark.parametrize("method", ["get", "post", "delete", "put"])
def test_each_method_is_sent_with_its_arguments(client, sent, method):
    client._send_api("study", method=method, params={"a": 1}, authorization=True)
    ((sent_method, url, kwargs),) = sent
    assert sent_method == method.upper()
    assert url == "http://api.example.org/study"
    assert kwargs["params"] == {"a": 1}
    assert kwargs["headers"]["Authorization"] == "Bearer test-token"
    assert kwargs["timeout"] == client.timeout


def test_an_unsupported_method_is_refused_before_sending(client, sent):
    with pytest.raises(ValueError, match="Unsupported HTTP method"):
        client._send_api("study", method="patch")
    assert sent == []


def test_the_callers_headers_are_left_as_they_were(client, sent):
    header = {"X-Test": "1"}
    client._send_api("study", header=header, authorization=True)
    assert header == {"X-Test": "1"}
    assert sent[0][2]["headers"] == {
        "X-Test": "1",
        "Authorization": "Bearer test-token",
        "User-Agent": USER_AGENT,
    }


def test_every_request_names_the_client_version(client, sent):
    client._send_api("study")
    user_agent = sent[0][2]["headers"]["User-Agent"]
    assert user_agent.startswith(f"bborclient/{bbor_client.__version__} ")


@pytest.mark.parametrize("name", ["User-Agent", "user-agent"])
def test_a_user_agent_from_the_caller_is_kept(client, sent, name):
    client._send_api("study", header={name: "my-script/1.0"})
    headers = sent[0][2]["headers"]
    assert headers["User-Agent"] == "my-script/1.0"
    assert len(headers) == 1
