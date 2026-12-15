import pytest
from pydantic import ValidationError

from bbor_client.params.post_study.client import CIFFileInput, PostStudyClientParams, SequenceInput


@pytest.fixture
def cif(tmp_path):
    path = tmp_path / "NaCl.cif"
    path.write_text("data_NaCl\n")
    return path


@pytest.mark.parametrize(
    "given", [str, lambda path: path, lambda path: [path], lambda path: [str(path)]]
)
def test_ciffiles_accepts_a_path_string_or_a_list(cif, given):
    params = CIFFileInput(ciffiles=given(cif))
    assert params.ciffiles == [cif]
    assert params.cif_filenames == ["NaCl.cif"]


def test_sequence_is_required():
    with pytest.raises(ValidationError):
        SequenceInput()


def test_sequence_is_kept_as_given():
    assert SequenceInput(sequence="PXCB5").sequence == "PXCB5"


def test_posting_can_ask_to_recreate_the_study():
    # Passed on to the server in the model's dump; a parameter the model lacks would be dropped silently
    assert PostStudyClientParams.model_fields["initialize_study"].default is False
