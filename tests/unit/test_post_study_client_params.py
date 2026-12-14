import pytest

from bbor_client.params.post_study.client import CIFFileInput


@pytest.fixture
def cif(tmp_path):
    path = tmp_path / "NaCl.cif"
    path.write_text("data_NaCl\n")
    return path


@pytest.mark.parametrize("given", [str, lambda path: path, lambda path: [path], lambda path: [str(path)]])
def test_ciffiles_accepts_a_path_string_or_a_list(cif, given):
    params = CIFFileInput(ciffiles=given(cif))
    assert params.ciffiles == [cif]
    assert params.cif_filenames == ["NaCl.cif"]
