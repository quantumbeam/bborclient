import inspect
from collections import Counter

import pytest
from pydantic import BaseModel

from bbor_client.models import trial
from bbor_client.models.trial import SampleParametersBraggBrentano


def refinable(value: float) -> dict:
    return {"value": value, "refine": True}


def test_bragg_brentano_sample_parameters_survive_json():
    params = SampleParametersBraggBrentano(
        scale=refinable(1.0),
        shift=refinable(265.0),
        transparency=refinable(0.5),
        surf_roughA=refinable(0.0),
        surf_roughB=refinable(0.0),
    )
    restored = SampleParametersBraggBrentano.model_validate_json(params.model_dump_json())
    assert restored.shift.value == 265.0
    assert restored.transparency.value == 0.5


def json_names(model: type[BaseModel]) -> list[str]:
    """The keys a model's fields get in its JSON, which uses the aliases."""
    return [
        field.serialization_alias or field.alias or name
        for name, field in model.model_fields.items()
    ]


MODELS = [
    cls
    for _, cls in inspect.getmembers(trial, inspect.isclass)
    if issubclass(cls, BaseModel) and cls.__module__ == trial.__name__
]


@pytest.mark.parametrize("model", MODELS, ids=lambda model: model.__name__)
def test_no_two_fields_share_a_json_name(model):
    duplicated = [name for name, count in Counter(json_names(model)).items() if count > 1]
    assert duplicated == []
