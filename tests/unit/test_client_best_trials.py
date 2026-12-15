from types import SimpleNamespace

from bbor_client import BBORClient

TRIAL_ID = "6b1f7a3a10029c5f49a8496f"


class ObjectIdLike:
    """Stands for bson's ObjectId, which a link's id is when bunnet is installed: not a str."""

    def __str__(self):
        return TRIAL_ID


def test_get_best_trials_passes_the_trial_id_as_a_string(monkeypatch):
    client = BBORClient(server="http://api.example.org")
    client.token = "test-token"  # noqa: S105 not a secret: no request is sent
    study = SimpleNamespace(best_trials=[SimpleNamespace(trial=SimpleNamespace(id=ObjectIdLike()))])
    asked = []
    monkeypatch.setattr(client, "get_study", lambda study_id: study)
    monkeypatch.setattr(
        client, "get_trial", lambda id, return_dict=False: asked.append(id) or {"id": id}
    )

    trials = client.get_best_trials("6b1f7a3a10029c5f49a8496e")

    assert asked == [TRIAL_ID]
    assert trials == [{"id": TRIAL_ID}]
