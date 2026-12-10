"""
Contains some functions that dealing with 3rd party api
"""
import requests

from core_lib.i18n import translate
from core_lib.common.exception import ThirdPartyAPIException

MC_HEADS_HEAD_ENDPOINT = "https://api.mcheads.org/head/{username}/{size}"

def get_minecraft_head_url(username: str, size: int=256) -> str:
    if not 256 >= size >= 32:
        raise ValueError(translate("size must be between 256 and 32"))

    return MC_HEADS_HEAD_ENDPOINT.format(username=username, size=size)

def get_minecraft_head(username: str, size: int=256, timeout: float=10.0) -> bytes:
    """
    Get minecraft head
    :param username:
    :param size:
    :return:
        head_data: bytes
    """
    url = get_minecraft_head_url(username, size)

    try:
        r = requests.get(url, timeout=timeout)
        r.raise_for_status()
        return r.content
    except requests.exceptions.HTTPError as e:
        status_code = e.response.status_code

        if status_code == 404:
            raise ThirdPartyAPIException(
                translate(
                    "Got HTTP 404 when fetching api {MC_HEADS_HEAD_ENDPOINT}. Did the provider still "
                    "running this service ?",
                    MC_HEADS_HEAD_ENDPOINT=MC_HEADS_HEAD_ENDPOINT,
                ),
                user_message=translate("Unable to fetch third party API. Provider may no longer exist. Try updating the launcher.")
            )
        elif status_code == 500:
            raise ThirdPartyAPIException(
                translate(
                    "Got HTTP 500 when fetching api {MC_HEADS_HEAD_ENDPOINT}. Did the head size is correct?",
                    MC_HEADS_HEAD_ENDPOINT=MC_HEADS_HEAD_ENDPOINT,
                ),
                user_message=translate("Unable to fetch third party API. Try updating the launcher."),
            )
        else:
            raise ThirdPartyAPIException(
                translate(
                    "Got HTTP {status_code} unhandled error. Result: {text}",
                    status_code=status_code, text=e.response.text,
                ),
                user_message=translate(
                    "Unable to fetch third party API. Unknown HTTP Error: {status_code}",
                    status_code=status_code,
                ),
            )
    except requests.exceptions.RequestException as e:
        raise ThirdPartyAPIException(
            translate("An error occurred while fetching third party API: {e}", e=e),
            user_message=translate("Unable to fetch third party API. Try updating the launcher."),
        )

