import pytest

from bbor_client import BBORClient


class FakeResponse:
    status_code = 200
    content = b"{}"


@pytest.fixture
def client(monkeypatch):
    """A client with a token and file lists, whose requests are recorded instead of sent."""
    client = BBORClient(server="http://api.example.org")
    client.token = "test-token"  # noqa: S105 not a secret: the requests that would carry it are faked
    client.prmlist = ["PXC-BB.instprm"]
    client.ciflist = ["Y2O3.cif"]
    client.sent = []

    def send_api(endpoint, method, params=None, **kwargs):
        client.sent.append((endpoint, method, params))
        return FakeResponse()

    monkeypatch.setattr(client, "_send_api", send_api)
    monkeypatch.setattr(client, "get_prm_list", lambda *args, **kwargs: None)
    monkeypatch.setattr(client, "get_cif_list", lambda *args, **kwargs: None)
    return client


def test_delete_cif_checks_the_cif_list(client):
    client.delete_cif("Y2O3.cif", ignore_absent_files=False)
    assert client.sent == [("file/cif", "delete", {"filenames": ["Y2O3.cif"]})]


def test_delete_cif_raises_for_an_absent_file_when_asked(client):
    with pytest.raises(ValueError):
        client.delete_cif("missing.cif", ignore_absent_files=False)
    assert client.sent == []


@pytest.mark.parametrize(
    "method, present, endpoint",
    [("delete_prm", "PXC-BB.instprm", "file/prm"), ("delete_cif", "Y2O3.cif", "file/cif")],
)
def test_absent_files_are_not_sent(client, method, present, endpoint):
    getattr(client, method)([present, "missing"])
    assert client.sent == [(endpoint, "delete", {"filenames": [present]})]


@pytest.mark.parametrize("method", ["delete_prm", "delete_cif"])
def test_nothing_is_sent_when_no_file_is_on_the_server(client, method):
    assert getattr(client, method)("missing") is None
    assert client.sent == []


@pytest.mark.parametrize(
    "method, endpoint", [("upload_prm", "file/prm"), ("upload_cif", "file/cif")]
)
def test_upload_reads_a_read_only_file(client, tmp_path, method, endpoint):
    path = tmp_path / "input.txt"
    path.write_text("content")
    path.chmod(0o444)
    getattr(client, method)(path)
    assert [(sent_endpoint, sent_method) for sent_endpoint, sent_method, _ in client.sent] == [
        (endpoint, "post")
    ]
