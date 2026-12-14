import json
from io import StringIO
from pathlib import Path
from typing import Literal
from urllib.parse import quote

import pandas as pd
import requests
from pydantic import FilePath
from requests.models import Response

from .conf import VERIFY_CERT
from .models.study import Study
from .models.task import TaskAggregation
from .models.trial import Refine, Trial
from .models.user import UserResponse as User
from .params.post_study.client import PostStudyClientParams
from .params.post_study.server import PostStudyServerParams
from .parsers import selector
from .util import api_url, require_token, validate_id


def optuna_table_json(response: Response) -> str:
    """The trials table of GET /study/{name}/optunadf as JSON text.
    Servers before 2026-12 sent the table's JSON as a JSON string (encoded twice), later ones send it as is.
    """
    body = response.json()
    return body if isinstance(body, str) else response.text


def present_files(filenames: list[str] | str, on_server: list[str], ignore_absent_files: bool) -> list[str]:
    """The names among filenames that are in on_server. An absent one is skipped with a message,
    or raises ValueError if ignore_absent_files is False."""
    if isinstance(filenames, str):
        filenames = [filenames]
    present = []
    for file in filenames:
        if file in on_server:
            present.append(file)
        elif ignore_absent_files:
            print(f"{file} not found in the server. Skipped.")
        else:
            raise ValueError(f"{file} not found in the server")
    return present


class BBORClient:
    def __init__(
        self,
        username: str | None = None,
        password: str | None = None,
        server: Literal["mdx", "local", "docker"] | str = "mdx",
        timeout: tuple[float, float] = (10, 300),
    ):
        # Initialization
        self.server = server
        # (connect, read) seconds for every request: give up on an unreachable server after 10 s,
        # and on a reply that stalls for 300 s (long enough for large uploads and results)
        self.timeout = timeout
        self.history: list = []
        self.prmlist = []
        self.ciflist = []
        self.seqlist = []

        # Log in only when both username and password are given
        self.token = None
        if username is None and password is None:
            return
        if username is None or password is None:
            print("Both username and password are required for token generation")
            print("Token is not generated")
            return
        self.get_token(username, password)

    def _send_api(
        self,
        endpoint: str = "/",
        method: Literal["get", "post", "delete", "put"] = "get",
        params: dict | None = None,
        data: dict | None = None,
        json: dict | None = None,
        files: list[tuple] | None = None,
        header: dict | None = None,
        authorization: bool = False,
    ) -> Response:
        if not endpoint.startswith("/"):
            endpoint = "/" + endpoint
        url = api_url(self.server) + endpoint
        if authorization:
            if self.token is None:
                raise ValueError("Token is empty")
            if header:
                header.update({"Authorization": f"Bearer {self.token}"})
            else:
                header = {"Authorization": f"Bearer {self.token}"}
        if method == "get":
            response = requests.get(
                url, params=params, files=files, headers=header, verify=VERIFY_CERT, timeout=self.timeout
            )
        elif method == "post":
            response = requests.post(
                url,
                params=params,
                data=data,
                json=json,
                files=files,
                headers=header,
                verify=VERIFY_CERT,
                timeout=self.timeout,
            )
        elif method == "delete":
            response = requests.delete(
                url, data=data, params=params, files=files, headers=header, verify=VERIFY_CERT, timeout=self.timeout
            )
        elif method == "put":
            response = requests.put(
                url, data=data, params=params, files=files, headers=header, verify=VERIFY_CERT, timeout=self.timeout
            )
        return response

    ### Update instance parameters ###
    @require_token
    def _get_me(
        self,
        return_dict: bool = False,
        return_response: bool = False,
    ) -> User | Response | dict | None:
        response = self._send_api(
            endpoint="/user/me",
            method="get",
            authorization=True,
        )
        if response.status_code == 200:
            self.me = User.model_validate(response.json())
            if return_dict:
                return response.json()
            else:
                return User.model_validate(response.json())
        else:
            print("Request failed", response.content)
            self.me = None
            if return_response:
                return response

    @require_token
    def update_client_params(
        self,
        update_me: bool = True,
        update_prmlist: bool = True,
        update_ciflist: bool = True,
        update_seqlist: bool = True,
    ):
        """Synchronize client parameters with the server."""
        if update_me:
            _ = self._get_me()
        if update_prmlist:
            _ = self.get_prm_list()
        if update_ciflist:
            _ = self.get_cif_list()
        if update_seqlist:
            _ = self.get_sequence_list()

    ### Accont managements ###
    def get_token(
        self,
        username: str,
        password: str,
        return_response: bool = False,
    ) -> Response | None:
        """
        Get a token from the server. Also, get me, prmlist, ciflist.
        """
        response = self._send_api(
            endpoint="/token",
            method="post",
            data={
                "username": username,
                "password": password,
            },
        )
        if response.status_code == 200:
            self.token = response.json()["access_token"]
            print("Token received successfully")
            self.update_client_params()
        else:
            self.token = None
            print("Failed in getting a token")
            print(f"{response.status_code}: {response.content.decode()}")
        if return_response:
            return response

    def create_user(
        self,
        username: str,
        password: str,
        group_id: str,
        return_response: bool = False,
    ) -> Response | None:
        data = dict(
            name=username,
            pwd=password,
            pwd2=password,
            group=str(group_id),
        )
        response = self._send_api(
            endpoint="/user",
            method="post",
            json=data,
        )
        if response.status_code == 200:
            print("User created successfully. Please make sure to store the password securely.")
            self.get_token(username, password)
        else:
            print("Request failed")
            print(f"{response.status_code}: {response.content.decode()}\n")
        if return_response:
            return response

    ### Instrprm files ###
    @require_token
    def get_prm_list(
        self,
        return_response: bool = False,
    ) -> list[str] | Response | None:
        response = self._send_api(
            endpoint="file/prm",
            method="get",
            authorization=True,
        )
        if response.status_code == 200:
            self.prmlist = json.loads(response.content)
            PostStudyServerParams.prm_file_list = self.prmlist
            print("prmlist updated")
            return self.prmlist
        else:
            if return_response:
                return response

    @require_token
    def upload_prm(
        self,
        file: FilePath,
        overwrite: bool = False,
        return_response: bool = False,
    ):
        file = Path(file)
        if not file.is_file():
            raise FileNotFoundError(f"{file} is not a file")
        with file.open(mode="rb") as f:
            response = self._send_api(
                endpoint="file/prm",
                method="post",
                files=[("files", f)],
                params=dict(overwrite=overwrite),
                authorization=True,
            )
        if response.status_code == 200:
            print(json.loads(response.content))
            _ = self.get_prm_list(return_response=False)
        if return_response:
            return response

    @require_token
    def delete_prm(
        self,
        filenames: list[str] | str,
        ignore_absent_files: bool = True,
        return_response: bool = False,
    ):
        filenames = present_files(filenames, self.prmlist, ignore_absent_files)
        if not filenames:
            return None
        response = self._send_api(
            endpoint="file/prm",
            method="delete",
            params=dict(filenames=filenames),
            authorization=True,
        )
        if response.status_code == 200:
            print(json.loads(response.content))
        else:
            print("Request failed")
        _ = self.get_prm_list()
        if return_response:
            return response

    ### CIF files ###
    @require_token
    def get_cif_list(
        self,
        return_response: bool = False,
    ) -> list[str] | Response | None:
        response = self._send_api(
            endpoint="file/cif",
            method="get",
            authorization=True,
        )
        if response.status_code == 200:
            self.ciflist = json.loads(response.content)
            PostStudyServerParams.cif_file_list = self.ciflist
            print("ciflist updated")
            return self.ciflist
        else:
            if return_response:
                return response

    @require_token
    def upload_cif(
        self,
        file: FilePath,
        overwrite: bool = False,
        return_response: bool = False,
    ):
        file = Path(file)
        if not file.is_file():
            raise FileNotFoundError(f"{file} is not a file")
        with file.open(mode="rb") as f:
            response = self._send_api(
                endpoint="file/cif",
                method="post",
                files=[("files", f)],
                params=dict(overwrite=overwrite),
                authorization=True,
            )
        if response.status_code == 200:
            print(json.loads(response.content))
            _ = self.get_cif_list(return_response=False)
        if return_response:
            return response

    @require_token
    def delete_cif(
        self,
        filenames: list[str] | str,
        ignore_absent_files: bool = True,
        return_response: bool = False,
    ):
        filenames = present_files(filenames, self.ciflist, ignore_absent_files)
        if not filenames:
            return None
        response = self._send_api(
            endpoint="file/cif",
            method="delete",
            params=dict(filenames=filenames),
            authorization=True,
        )
        if response.status_code == 200:
            print(json.loads(response.content))
        else:
            print("Request failed")
        _ = self.get_cif_list()
        if return_response:
            return response

    ### Sequence files ###
    @require_token
    def get_sequence_list(
        self,
        return_response: bool = False,
    ):
        response = self._send_api(
            endpoint="file/seq",
            method="get",
            authorization=True,
        )
        if response.status_code == 200:
            self.seqlist = json.loads(response.content)
            print("seqlist updated")
            PostStudyServerParams.sequence_list = self.seqlist
            return json.loads(response.content)
        else:
            if return_response:
                return response

    # @require_token
    # def upload_seq(
    #     self,
    #     file: FilePath,
    #     overwrite: bool = False,
    #     return_response: bool = False,
    # ):
    #     file = Path(file)
    #     assert file.is_file()
    #     with file.open(mode='r+b') as f:
    #         response = self._send_api(
    #             endpoint = 'file/seq',
    #             method = 'post',
    #             files = [('files', f)],
    #             params = dict(overwrite=overwrite),
    #             authorization = True,
    #         )
    #     if response.status_code==200:
    #         print(json.loads(response.content))
    #         _ = self.get_cif_list(return_response=False)
    #     if return_response:
    #         return response

    # @require_token
    # def delete_seq(
    #     self,
    #     filenames: Union[list[str], str],
    #     ignore_absent_files: bool = True,
    #     return_response: bool = False,
    # ):
    #     if isinstance(filenames, str):
    #         filenames = [filenames]
    #     for file in filenames:
    #         if file not in self.prmlist:
    #             if ignore_absent_files:
    #                 print(f'{file} not found in the server. Skipped.')
    #                 continue
    #             else:
    #                 raise ValueError(f'{file} not found in the server')
    #     response = self._send_api(
    #         endpoint = 'file/seq',
    #         method = 'delete',
    #         params = dict(filenames=filenames),
    #         authorization = True,
    #     )
    #     if response.status_code==200:
    #         print(json.loads(response.content))
    #     else:
    #         print('Request failed')
    #     _ = self.get_sequence_list()
    #     if return_response:
    #         return response

    ### BBO-Rietveld ###
    @require_token
    def _post_study_task(
        self,
        **kwargs,
    ) -> Response:
        """Used internally from client and from the web app"""
        # Parse the measurement file if provided
        if kwargs.get("gpxfile"):
            m_parser = None
        elif kwargs.get("measurementfile"):
            parser = selector(
                filename=kwargs["measurementfile"].name,
            )
            m_parser = parser(filepath=kwargs["measurementfile"])
        elif kwargs.get("measurement_filename") and kwargs.get("measurement_filecontent"):
            parser = selector(
                filename=kwargs["measurement_filename"],
            )
            m_parser = parser(
                filename=kwargs["measurement_filename"],
                filecontent=kwargs["measurement_filecontent"],
            )
        else:
            m_parser = None

        # Validate the arguments with Server Parameter model
        server_side_arg_model = PostStudyServerParams.model_validate(
            kwargs
            | dict(  # Overwrite the following keys in kwargs
                measurement_filecontent=m_parser._to_csv_bytesio() if m_parser else None,
                measurement_filename=m_parser.csvname if m_parser else None,
            )
        )

        # From Server Parameter model to request parameters
        s = server_side_arg_model
        data = s.model_dump()
        files = []
        if s.measurement_filecontent:
            files.append(("files", (s.measurement_filename, s.measurement_filecontent)))

        response = self._send_api(
            endpoint="/task/study",
            method="post",
            data=data,
            files=files,
            authorization=True,
        )
        return response

    @require_token
    def post_bborietveld_study_task(
        self,
        return_response: bool = False,
        **kwargs,
    ) -> Response | None:
        """Used from client"""
        # Validate with Client Parameter model and do some preprocessing
        client_interface_arg_model = PostStudyClientParams.model_validate(kwargs)
        c = client_interface_arg_model

        # Upload files if necessary
        if c.prmfile:
            self.upload_prm(c.prmfile, overwrite=c.overwrite_prmfile)
        if c.ciffiles:
            for ciffile in c.ciffiles:
                self.upload_cif(ciffile, overwrite=c.overwrite_ciffiles)

        # Post the study task
        response = self._post_study_task(
            **c.model_dump(),
            measurement_filecontent=c.measurementfile.read_bytes() if c.measurementfile else None,
            measurement_filename=c.measurementfile.name if c.measurementfile else None,
        )

        if response.status_code == 202:
            # print('Request successful')
            print(f"{response.json()}")
            study_id = response.json()["study_id"]
            self.history.append(study_id)
        else:
            print("Request failed")
            print(f"{response.status_code}: {response.content.decode()}")
        if return_response:
            return response

    ### Tasks ###
    @require_token
    def ask_task_status(
        self,
        study_id: str | None = None,
        return_dict: bool = False,
        return_response: bool = False,
    ) -> TaskAggregation | Response | None:
        if study_id is not None:
            param = {"study_id": study_id}
        else:
            param = None
        response = self._send_api(
            endpoint="/task/status",
            method="get",
            params=param,
            authorization=True,
        )
        if response.status_code == 200:
            res_dict = response.json()
            if return_dict:
                return res_dict
            else:
                return TaskAggregation.model_validate(res_dict)
        else:
            print("Request failed")
            print(f"{response.status_code}: {response.content.decode()}")
            if return_response:
                return response
            else:
                return None

    @require_token
    def post_finishing_task(
        self,
        study_id: str,
        return_response: bool = False,
    ) -> Response | None:
        validate_id(study_id)
        response = self._send_api(
            endpoint="task/finish",
            method="post",
            params={"study_id": study_id},
            authorization=True,
        )
        if response.status_code == 202:
            print(response.json())
        else:
            print("Request failed")
            print("f{response.status_code}: {response.content.decode()}")
        if return_response:
            return response

    ### Get study results ###
    @require_token
    def get_study(
        self,
        id: str,
        return_dict: bool = False,
        return_response: bool = False,
    ) -> Study | dict | None | Response:
        validate_id(id)
        response = self._send_api(
            endpoint="/study",
            method="get",
            params={"study_id": str(id)},
            authorization=True,
        )
        if response.status_code == 200:
            if return_dict:
                return response.json()
            else:
                return Study.model_validate(response.json())
        else:
            print("Request failed")
            print(f"{response.status_code}: {response.content.decode()}")
            if return_response:
                return response

    @require_token
    def find_studies(
        self,
        query: dict | None = None,
        scope: Literal["account", "group"] = "group",
        return_dict: bool = False,
        return_response: bool = False,
    ) -> list[Study] | list[dict] | None | Response:
        query = dict(query or {})
        if scope == "account":
            query |= {"user.$id": self.me.id}  # type: ignore
        response = self._send_api(
            endpoint="/studies",
            method="post",
            json=query,
            authorization=True,
        )
        if response.status_code == 200:
            if return_dict:
                return response.json()
            else:
                return [Study.model_validate(study) for study in response.json()]
        else:
            print("Request failed")
            print(f"{response.status_code}: {response.content.decode()}")
            if return_response:
                return response

    @require_token
    def find_my_studies(
        self,
        query: dict | None = None,
        return_dict: bool = False,
        return_response: bool = False,
    ) -> list[Study] | list[dict] | None | Response:
        return self.find_studies(
            query=query,
            scope="account",
            return_dict=return_dict,
            return_response=return_response,
        )

    @require_token
    def get_optuna_study(
        self,
        study_name: str,
        return_json: bool = False,
        return_response: bool = False,
    ) -> pd.DataFrame | str | None | Response:
        response = self._send_api(
            endpoint=f"/study/{quote(study_name, safe='')}/optunadf",
            method="get",
            authorization=True,
        )
        if response.status_code == 200:
            table_json = optuna_table_json(response)
            if return_json:
                return table_json
            else:
                return pd.read_json(StringIO(table_json))
        else:
            print("Request failed")
            print(f"{response.status_code}: {response.content.decode()}")
            if return_response:
                return response

    @require_token
    def delete_study(
        self,
        study_name: str,
        return_response: bool = False,
    ):
        data = {"study_name": study_name}
        response = self._send_api(
            endpoint="/study",
            method="delete",
            params=data,
            authorization=True,
        )
        if response.status_code == 200:
            print(f"{study_name} deleted successfully")
        else:
            print("Request failed")
            if return_response:
                return response

    ### Get trials ###
    @require_token
    def get_trial(
        self,
        id: str,
        return_dict: bool = False,
        return_response: bool = False,
    ) -> Trial | dict | None | Response:
        validate_id(id)
        response = self._send_api(
            endpoint="/trial",
            method="get",
            params={"trial_id": str(id)},
            authorization=True,
        )
        if response.status_code == 200:
            if return_dict:
                return response.json()
            else:
                return Trial.model_validate(response.json())
        else:
            print("Request failed")
            print(f"{response.status_code}: {response.content.decode()}")
            if return_response:
                return response

    @require_token
    def find_trials(
        self,
        query: dict | None = None,
        return_dict: bool = False,
        return_response: bool = False,
    ) -> list[Trial] | list[dict] | None | Response:
        response = self._send_api(
            endpoint="/trials",
            method="post",
            json=query or {},
            authorization=True,
        )
        if response.status_code == 200:
            if return_dict:
                return response.json()
            else:
                return [Trial.model_validate(trial) for trial in response.json()]
        else:
            print("Request failed")
            print(f"{response.status_code}: {response.content.decode()}")
            if return_response:
                return response

    @require_token
    def get_study_trials(
        self,
        study_id: str,
        return_dict: bool = False,
        return_response: bool = False,
    ) -> list[Trial] | list[dict] | None | Response:
        validate_id(study_id)
        query = {
            "parent_study.$id": str(study_id),
        }
        return self.find_trials(query=query, return_dict=return_dict, return_response=return_response)

    @require_token
    def get_best_trials(
        self,
        study_id: str,
        return_dict: bool = False,
        # return_response: bool = False,
    ) -> list[Trial] | list[dict] | None:
        validate_id(study_id)
        study = self.get_study(study_id)
        if study is None:
            # print(f'Study "{study_id}" not found')
            return None
        # With bunnet installed the link's id is an ObjectId, which validate_id can't take
        best_trial_ids = [str(best.trial.id) for best in study.best_trials]
        trials = []
        for id in best_trial_ids:
            trial = self.get_trial(id, return_dict=return_dict)
            if trial is None:
                print(f"Trial {id} not found")
            trials.append(trial)
        return trials

    ### Get refines ###
    @require_token
    def get_refine(
        self,
        id: str,
        return_dict: bool = False,
        return_response: bool = False,
    ) -> Refine | dict | None | Response:
        validate_id(id)
        response = self._send_api(
            endpoint="/refine",
            method="get",
            params={"refine_id": str(id)},
            authorization=True,
        )
        if response.status_code == 200:
            if return_dict:
                return response.json()
            else:
                return Refine.model_validate(response.json())
        else:
            print("Request failed")
            print(f"{response.status_code}: {response.content.decode()}")
            if return_response:
                return response

    @require_token
    def find_refines(
        self,
        query: dict | None = None,
        return_dict: bool = False,
        return_response: bool = False,
    ) -> list[Refine] | list[dict] | None | Response:
        response = self._send_api(
            endpoint="/refines",
            method="post",
            json=query or {},
            authorization=True,
        )
        if response.status_code == 200:
            if return_dict:
                return response.json()
            else:
                return [Refine.model_validate(refine) for refine in response.json()]
        else:
            print("Request failed")
            print(f"{response.status_code}: {response.content.decode()}")
            if return_response:
                return response
