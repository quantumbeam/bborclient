import math
import random
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, Field, FilePath, field_validator, model_validator

from ...conf import DEFAULT_N_TRIALS_TOTAL, MAX_RANDOM_SEED
from .server import (
    DuplicateStudyControl,
    MeasurementConditions,
    RandomSeedConstraints,
    StudyNameConstraints,
    Tags,
)


class StudyNameInput(BaseModel):
    """
    Represents the input parameters for study_name.

    Specify either 'study_name' or 'study_name_base'.
    When 'study_name_base' is specified, the 'study_name' will be generated
    by appending the random seed number to the base name, e.g. study_name = study_name_base_s1234.

    Further validations are applied by limiting maximum length and usable characters.
    """

    study_name: Annotated[str, StudyNameConstraints] | None = None
    study_name_base: str | None = Field(None, exclude=True)

    @model_validator(mode="after")
    def validate_exclusive_study_names(self):
        studyname_present = self.study_name is not None
        studynamebase_present = self.study_name_base is not None
        if studyname_present + studynamebase_present == 2:
            raise KeyError(
                "Exclusive parameters are specified. Choose either study_name or study_name_base."
            )
        if studyname_present + studynamebase_present == 0:
            raise KeyError(
                "Required parameter is missing. Specify either study_name or study_name_base."
            )
        return self


class TrialNumberInput(BaseModel):
    n_trials_total: int = DEFAULT_N_TRIALS_TOTAL
    n_startup_trials: int | None = None

    @model_validator(mode="after")
    def generate_n_startup_trials(self):
        if self.n_startup_trials is None:
            self.n_startup_trials = math.ceil(self.n_trials_total / 3)
        return self


class RandomSeedInput(BaseModel):
    """
    Represents the random seed number used in initial random search by optuna.
    If not specified, a random number will be generated.
    """

    random_seed: Annotated[int, RandomSeedConstraints] = Field(
        default_factory=lambda _: random.randint(0, MAX_RANDOM_SEED - 1),  # noqa: S311 a seed for Optuna, not for cryptography
    )


class GPXFileInput(BaseModel):
    gpxfile: FilePath | None = Field(None, exclude=True)


class MeasurementFileInput(BaseModel):
    measurementfile: FilePath | None = Field(None, exclude=True)


class PRMFileInput(BaseModel):
    prm_filename: str | None = None
    prmfile: FilePath | None = Field(None, exclude=True)
    # prm_file_list: ClassVar[list[str]] = [] # Dynamically populated at runtime
    overwrite_prmfile: bool = Field(False, exclude=True)

    @model_validator(mode="after")
    def exclusive_prmfile_prmfilename(self):
        prm_filename_present = self.prm_filename is not None
        prmfile_present = self.prmfile is not None
        if prm_filename_present + prmfile_present > 1:
            raise KeyError("Exclusive parameters specified. Choose either prm_filename or prmfile")
        return self

    @model_validator(mode="after")
    def populate_prm_filename(self):
        necessary_to_populate = self.prm_filename is None and self.prmfile is not None
        if necessary_to_populate:
            filename = self.prmfile.name  # type: ignore
            # if filename in self.prm_file_list:
            #     if self.overwrite_prmfile:
            #         pass
            #     else:
            #         raise ValueError(
            #             f'PRM file with the name {filename} is already on the server. \
            #             If you use the uploaded file, just specify prm_filename={filename}, \
            #             or if replace the file, specify overwrite_prmfile=True.'
            #         )
            self.prm_filename = filename
        return self


class CIFFileInput(BaseModel):
    cif_filenames: list[str] | None = None
    ciffiles: list[FilePath] | None = Field(None, exclude=True)
    # cif_file_list: ClassVar[list[str]] = [] # Dynamically populated at runtime
    overwrite_ciffiles: bool = Field(False, exclude=True)

    @field_validator("cif_filenames", mode="before")
    def ensure_ciffilenames_list(cls, ciffiles):
        if isinstance(ciffiles, str):
            return [ciffiles]
        else:
            return ciffiles

    @field_validator("ciffiles", mode="before")
    def ensure_ciffiles_list(cls, ciffiles):
        if isinstance(ciffiles, (str, Path)):
            return [ciffiles]
        else:
            return ciffiles

    @model_validator(mode="after")
    def exclusive_ciffiles_ciffilenames(self):
        cif_filenames_present = self.cif_filenames is not None
        ciffiles_present = self.ciffiles is not None
        if cif_filenames_present + ciffiles_present > 1:
            raise KeyError(
                "Exclusive parameters specified. Choose either cif_filenames or ciffiles"
            )
        return self

    @model_validator(mode="after")
    def populate_cif_filename(self):
        necessary_to_populate = self.cif_filenames is None and self.ciffiles is not None
        if necessary_to_populate:
            # for ciffile in self.ciffiles:
            #     if not ciffile.name in self.cif_file_list:
            #         if not self.overwrite_ciffiles:
            #             raise ValueError(
            #                 f'CIF file with the name {ciffile.name} is already on the server. If you use the uploaded file, just specify prm_filename={ciffile.name}, or if replace the file, specify overwrite_prmfile=True.'
            #             )
            self.cif_filenames = [file.name for file in self.ciffiles]
        return self


# class Inputdir:
#     inputdir: Optional[DirectoryPath] = Field(None, exclude=True)


class InputFilesInput(
    GPXFileInput,
    MeasurementFileInput,
    PRMFileInput,
    CIFFileInput,
    # Inputdir,
):
    pass
    # @model_validator(mode='after')
    # def mutually_exclusive_parameters_with_inputdir(self):
    #     gpx_present = self.gpxfile is not None
    #     mfile_present = self.measurementfile is not None
    #     prm_present = self.prmfile is not None
    #     cif_present = self.prmfile is not None
    #     inputdir_present = self.inputdir is not None
    #     if inputdir_present:
    #         if any([gpx_present, mfile_present, prm_present, cif_present]):
    #             raise KeyError('Exclusive parameters specified. When specifying inputdir, gpxfile, measurementfile, prmfile, and ciffiles are not required.')
    #     return self

    # @model_validator(mode='after')
    # def load_files_from_dir(self):
    #     if self.inputdir is None:
    #         return self
    #     self.ciffiles = []
    #     for file in self.inputdir.iterdir():
    #         if not file.is_file():
    #             continue
    #         elif file.suffix.lower()=='.gpx':
    #             self.gpxfile = file
    #         elif file.suffix.lower() in MFILE_SUFFIXES:
    #             self.measurementfile = file
    #         elif file.suffix.lower() in PRM_SUFFIXES:
    #             self.prmfile = file
    #         elif file.suffix.lower() in CIF_SUFFIXES:
    #             self.ciffiles.append(file)
    #     return self


class SequenceInput(BaseModel):
    """
    Specify a BBO-Rietveld sequence by either a sequence name or a sequence file.

    When specifying by name, you have to choose from the list which can be seen by client.seqlist.

    """

    sequence: str
    # sequence: Optional[str] = None
    # sequencefile: Optional[FilePath] = Field(None, exclude=True)
    # sequence_args: Optional[dict] = None
    # sequence_args_json: Optional[str] = None
    # overwrite: bool = Field(False, exclude=True)

    # @model_validator(mode='after')
    # def dump_sequence_args(self):
    #     if self.sequence_args_json is None and self.sequence_args is not None:
    #         self.sequence_args_json = json.dumps(self.sequence_args)
    #     return self


class PostStudyClientParams(
    StudyNameInput,
    TrialNumberInput,
    RandomSeedInput,
    InputFilesInput,
    SequenceInput,
    DuplicateStudyControl,
    Tags,
    MeasurementConditions,
):
    """
    Represents the input parameters for users to post a new study to the BBOR API server.
    """

    @model_validator(mode="after")
    def generate_study_name(self):
        if self.study_name is None:
            self.study_name = f"{self.study_name_base}_s{self.random_seed:04d}"
            print(f"study_name is generated as {self.study_name}")
        return self
