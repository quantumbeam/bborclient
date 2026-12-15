import os
import subprocess
import sys
import textwrap

import pytest

# A user's own module that uses deprecated parts. The warnings are triggered from here, not
# from __main__, which is where Python hides a DeprecationWarning by default.
WRAPPER = textwrap.dedent(
    """
    import warnings

    from pydantic import BaseModel, Field

    import bbor_client  # noqa: F401


    class Model(BaseModel):
        old: int = Field(default=0, deprecated="bborclient: Model.old is deprecated")


    @warnings.deprecated("bborclient: old_function() is deprecated")
    def old_function():
        pass


    def use_deprecated_parts():
        Model().old
        old_function()
        warnings.warn("another package's deprecation", DeprecationWarning)
    """
)


@pytest.fixture
def stderr_of_wrapper(tmp_path):
    (tmp_path / "wrapper.py").write_text(WRAPPER)
    env = {k: v for k, v in os.environ.items() if k != "PYTHONWARNINGS"}
    result = subprocess.run(
        [sys.executable, "-c", "import wrapper; wrapper.use_deprecated_parts()"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stderr


def test_bborclient_deprecations_are_shown_outside_main(stderr_of_wrapper):
    assert "DeprecationWarning: bborclient: Model.old is deprecated" in stderr_of_wrapper
    assert "DeprecationWarning: bborclient: old_function() is deprecated" in stderr_of_wrapper


def test_other_deprecations_keep_pythons_default(stderr_of_wrapper):
    assert "another package's deprecation" not in stderr_of_wrapper
