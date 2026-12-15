import inspect

import pytest

from bbor_client import BBORClient
from bbor_client.conf import API_URL_DOCKER, API_URL_LOCAL, API_URL_MDX
from bbor_client.util import api_url


@pytest.mark.parametrize(
    "server, expected",
    [
        ("mdx", API_URL_MDX),
        ("local", API_URL_LOCAL),
        ("docker", API_URL_DOCKER),
        ("http://api.example.org", "http://api.example.org"),
        ("https://api.example.org/", "https://api.example.org"),
        ("https://api.example.org:8443/prefix", "https://api.example.org:8443/prefix"),
    ],
)
def test_api_url_accepts_names_and_urls(server, expected):
    assert api_url(server) == expected


@pytest.mark.parametrize("server", ["dev", "api.example.org", "ftp://api.example.org", ""])
def test_api_url_rejects_other_values(server):
    with pytest.raises(ValueError):
        api_url(server)


def test_methods_needing_a_token_keep_their_name_docstring_and_signature():
    """help() and editors show what require_token wraps, not the wrapper."""
    method = BBORClient.get_optuna_study
    assert method.__name__ == "get_optuna_study"
    assert method.__doc__ == method.__wrapped__.__doc__
    assert list(inspect.signature(method).parameters) == [
        "self",
        "study_name",
        "return_json",
        "return_response",
    ]


def test_a_method_needing_a_token_refuses_without_one():
    client = BBORClient(server="http://api.example.org")
    with pytest.raises(ValueError, match="Token is empty"):
        client.get_optuna_study("Y2O3")
