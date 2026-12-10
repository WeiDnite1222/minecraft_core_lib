"""
Labrinth (Modrinth API) Python wrapper

All endpoints that required authentication or are rarely used are not implemented.

IMPORTANT: According to the Modrinth API documentation,
you should provide your custom headers. (Contains information about your application and contact information.
You may get block by their API due to use default headers)

Docs: https://docs.modrinth.com/
"""
import json
from collections.abc import Mapping
from typing import Any, Literal
from urllib.parse import quote

import requests
from requests.structures import CaseInsensitiveDict

from .. import PROJECT_URL, __version__
from ..common.exception import ThirdPartyAPIInvalidParamException

LABRINTH_API_V2 = "https://api.modrinth.com/v2"
LABRINTH_API_V2_DEV = "https://staging-api.modrinth.com/v2"

MODRINTH_PROJECT_TYPES = {
    "mod",
    "modpack",
    "resourcepack",
    "shader"
}

MODRINTH_ALL_PROJECT_TYPES = {
    "mod",
    "modpack",
    "resourcepack",
    "shader",
    "datapack",
    "plugin"
}

ProjectType = Literal[
    "mod",
    "modpack",
    "resourcepack",
    "shader"
]

AllProjectType = Literal[
    "mod",
    "modpack",
    "resourcepack",
    "shader",
    "datapack",
    "plugin"
]

CORE_LIB_UA = f"minecraft_core_lib/{__version__} ({PROJECT_URL})"


def _get_json(
        url: str,
        session: requests.Session | None,
        headers: dict | None,
        timeout: int,
        params: Mapping[str, str | int] | None = None,
        *,
        json_body: dict[str, str | list[str]] | None = None,
) -> Any:
    request_headers = CaseInsensitiveDict(headers or {})
    session_user_agent = session.headers.get("User-Agent") if session is not None else None

    # Set default user agent if custom one is not provided
    if not session_user_agent or session_user_agent == requests.utils.default_user_agent():
        request_headers.setdefault("User-Agent", CORE_LIB_UA)

    client = requests if session is None else session
    if json_body is None:
        response = client.get(url, params=params, headers=request_headers, timeout=timeout)
    else:
        response = client.post(url, params=params, json=json_body, headers=request_headers, timeout=timeout)
    response.raise_for_status()
    return response.json()


#
# Project Wrapper
#
def search_projects(
        query: str = "",
        facets: list[list[str]] | None = None,
        index: str = "relevance",
        offset: int = 0,
        limit: int = 10,
        api_endpoint: str = LABRINTH_API_V2,
        session: requests.Session | None = None,
        headers: dict | None = None,
        timeout: int = 15
) -> dict:
    """
    Search projects on Labrinth API.

    :param query: Keyword to search for.
    :param facets: Result filters in AND/OR groups.
    :param index: The sorting method used for search results.
    :param offset: The number of results to skip.
    :param limit: The maximum number of results to return.
    :param api_endpoint: The API endpoint to use.
    :param session: The session to use for the request.
    :param headers: The headers to use for the request. If the header is not provided or same as the "requests" package default
    header, use (core_lib) default headers instead. (See CORE_LIB_UA)
    :param timeout: The timeout for the request. (Ignored if a custom session is provided.)
    :return: Search results.

    :param timeout: The timeout for the request in seconds.
    :return: Search results.
    """
    url = f"{api_endpoint.rstrip('/')}/search"

    params: dict[str, str | int] = {
        "query": query,
        "index": index,
        "offset": offset,
        "limit": limit,
    }

    if facets is not None:
        params["facets"] = json.dumps(facets)

    return _get_json(url, session, headers, timeout, params)


def get_project(project_id_or_slug: str,
                api_endpoint: str = LABRINTH_API_V2,
                session: requests.Session | None = None,
                headers: dict | None = None,
                timeout: int = 15) -> dict:
    """
    Get project by id or slug.
    :param project_id_or_slug: The project ID or slug.
    :param api_endpoint: The API endpoint to use.
    :param session: The session to use for the request.
    :param headers: The headers to use for the request. If the header is not provided or same as the "requests" package default
    header, use (core_lib) default headers instead. (See CORE_LIB_UA)
    :param timeout: The timeout for the request in seconds.
    :return:
        project: Project data.
    """
    if not project_id_or_slug:
        raise ThirdPartyAPIInvalidParamException("Project id or slug is required.")

    url = f"{api_endpoint.rstrip('/')}/project/{quote(project_id_or_slug, safe='')}"
    return _get_json(url, session, headers, timeout)


def get_projects(project_ids: list[str],
                 api_endpoint: str = LABRINTH_API_V2,
                 session: requests.Session | None = None,
                 headers: dict | None = None,
                 timeout: int = 15) -> list[dict]:
    """
    Get multiple projects by ID or slug.
    :param project_ids: The list of project IDs or slugs to get.
    :param api_endpoint: The API endpoint to use.
    :param session: The session to use for the request.
    :param headers: The headers to use for the request. If the header is not provided or same as the "requests" package default
    header, use (core_lib) default headers instead. (See CORE_LIB_UA)
    :param timeout: The timeout for the request in seconds.
    :return:
        projects: List of project data for the matching projects.
    """
    if not project_ids:
        raise ThirdPartyAPIInvalidParamException("At least one project ID or slug is required.")

    url = f"{api_endpoint.rstrip('/')}/projects"
    return _get_json(url, session, headers, timeout, {"ids": json.dumps(project_ids)})


def get_dependencies(project_id_or_slug: str,
                     api_endpoint: str = LABRINTH_API_V2,
                     session: requests.Session | None = None,
                     headers: dict | None = None,
                     timeout: int = 15) -> dict:
    """
    Get project dependencies by project ID or slug.
    :param project_id_or_slug: The project ID or slug.
    :param api_endpoint: The API endpoint to use.
    :param session: The session to use for the request.
    :param headers: The headers to use for the request. If the header is not provided or same as the "requests" package default
    header, use (core_lib) default headers instead. (See CORE_LIB_UA)
    :param timeout: The timeout for the request in seconds.
    :return:
        data: Dictionary that contains two main keys: "projects" (Projects that the project depends upon)
         and "versions" (Versions that the project depends upon)
    """
    if not project_id_or_slug:
        raise ThirdPartyAPIInvalidParamException("Project ID or slug is required.")

    url = f"{api_endpoint.rstrip('/')}/project/{project_id_or_slug}/dependencies"
    return _get_json(url, session, headers, timeout)


#
# Project Versions Wrapper
#
def list_version(project_id_or_slug: str,
                 api_endpoint: str = LABRINTH_API_V2,
                 session: requests.Session | None = None,
                 headers: dict | None = None,
                 timeout: int = 15) -> list[dict]:
    """
    List project's versions
    :param project_id_or_slug:
    :param api_endpoint:
    :param session:
    :param headers:
    :param timeout:
    :return:
    """
    if not project_id_or_slug:
        raise ThirdPartyAPIInvalidParamException("Project ID or slug is required.")

    path = f"{api_endpoint.rstrip('/')}/project/{project_id_or_slug}/version"
    return _get_json(path, session, headers, timeout)


def get_specific_version(version_id: str,
                         api_endpoint: str = LABRINTH_API_V2,
                         session: requests.Session | None = None,
                         headers: dict | None = None,
                         timeout: int = 15) -> dict:
    """
    Get a specific version of the project
    :param version_id: Version ID (e.g. "yaoBL9D9" is referred to Sodium version 0.1.0). Version ID can be found in
     the project data.
    :param api_endpoint:
    :param session:
    :param headers:
    :param timeout:
    :return:
    """
    if not version_id:
        raise ThirdPartyAPIInvalidParamException("Version ID is required.")

    path = f"{api_endpoint.rstrip('/')}/version/{version_id}"
    return _get_json(path, session, headers, timeout)


def get_multiple_versions(version_ids: list[str],
                          api_endpoint: str = LABRINTH_API_V2,
                          session: requests.Session | None = None,
                          headers: dict | None = None,
                          timeout: int = 15) -> list[dict]:
    """
    Get multiple versions of the project
    :param version_ids:
    :param api_endpoint:
    :param session:
    :param headers:
    :param timeout:
    :return:
    """
    if not version_ids or any(not ver for ver in version_ids):
        raise ThirdPartyAPIInvalidParamException("Version ID is required. And it cannot be empty.")

    path = f"{api_endpoint.rstrip('/')}/versions"
    params = {"ids": json.dumps(version_ids)}

    return _get_json(path, session, headers, timeout, params=params)


#
# Version Files
#
def get_version_from_hash(file_hash: str,
                          algorithm: str = "sha1",
                          multiple: bool = True,
                          api_endpoint: str = LABRINTH_API_V2,
                          session: requests.Session | None = None,
                          headers: dict | None = None,
                          timeout: int = 15) -> dict:
    """
    Get version from file hash
    :param file_hash:
    :param algorithm:
    :param multiple:
    :param api_endpoint:
    :param session:
    :param headers:
    :param timeout:
    :return:
    """
    if not file_hash:
        raise ThirdPartyAPIInvalidParamException("File hash is required when getting version.")

    path = f"{api_endpoint.rstrip('/')}/version_file/{file_hash}"
    params = {"algorithm": algorithm, "multiple": str(multiple).lower()}
    return _get_json(path, session, headers, timeout, params)


def get_versions_from_hashes(file_hashes: list[str],
                             algorithm: str = "sha1",
                             api_endpoint: str = LABRINTH_API_V2,
                             session: requests.Session | None = None,
                             headers: dict | None = None,
                             timeout: int = 15) -> dict:
    """
    Get versions from multiple hashes
    :param file_hashes:
    :param algorithm:
    :param api_endpoint:
    :param session:
    :param headers:
    :param timeout:
    :return:
    """
    if not file_hashes or any(not ver for ver in file_hashes):
        raise ThirdPartyAPIInvalidParamException("File hash is required. And it cannot be empty.")

    path = f"{api_endpoint.rstrip('/')}/version_files"
    return _get_json(path, session, headers, timeout, json_body={"hashes": file_hashes, "algorithm": algorithm})


def check_update(file_hash: str,
                 algorithm: str = "sha1",
                 multiple: bool = True,
                 api_endpoint: str = LABRINTH_API_V2,
                 session: requests.Session | None = None,
                 headers: dict | None = None,
                 timeout: int = 15,
                 *,
                 loaders: list[str] | None = None,
                 game_versions: list[str] | None = None) -> dict:
    """
    Latest version of a project from a hash, loader(s), and game version(s)
    :param file_hash:
    :param algorithm:
    :param multiple:
    :param api_endpoint:
    :param session:
    :param headers:
    :param timeout:
    :return:
    """
    if not file_hash:
        raise ThirdPartyAPIInvalidParamException("File hash is required. And it cannot be empty.")

    path = f"{api_endpoint.rstrip('/')}/version_file/{file_hash}/update"
    return _get_json(
        path, session, headers, timeout,
        params={"algorithm": algorithm},
        json_body={"loaders": loaders or [], "game_versions": game_versions or []},
    )


def check_updates(file_hashes: list[str],
                  algorithm: str = "sha1",
                  api_endpoint: str = LABRINTH_API_V2,
                  session: requests.Session | None = None,
                  headers: dict | None = None,
                  timeout: int = 15,
                  *,
                  loaders: list[str] | None = None,
                  game_versions: list[str] | None = None) -> dict:
    """
    Latest versions of multiple projects from hashes, loader(s), and game version(s)
    :param file_hashes:
    :param algorithm:
    :param api_endpoint:
    :param session:
    :param headers:
    :param timeout:
    :return:
    """
    if not file_hashes or any(not ver for ver in file_hashes):
        raise ThirdPartyAPIInvalidParamException("File hash is required. And it cannot be empty.")

    path = f"{api_endpoint.rstrip('/')}/version_files/update"
    return _get_json(
        path, session, headers, timeout,
        json_body={
            "hashes": file_hashes,
            "algorithm": algorithm,
            "loaders": loaders or [],
            "game_versions": game_versions or [],
        },
    )


#
# Tags
#
def get_category(
        api_endpoint: str = LABRINTH_API_V2,
        session: requests.Session | None = None,
        headers: dict | None = None,
        timeout: int = 15
) -> list[dict]:
    """
    Get a list of categories
    :param api_endpoint:
    :param session:
    :param headers:
    :param timeout:
    :return:
    """
    path = f"{api_endpoint.rstrip('/')}/tag/category"
    return _get_json(path, session, headers, timeout)


def get_loaders(
        api_endpoint: str = LABRINTH_API_V2,
        session: requests.Session | None = None,
        headers: dict | None = None,
        timeout: int = 15
) -> list[dict]:
    """
    Gets a list of loaders, their icons, and supported project types
    :param api_endpoint:
    :param session:
    :param headers:
    :param timeout:
    :return:
    """
    path = f"{api_endpoint.rstrip('/')}/tag/loader"
    return _get_json(path, session, headers, timeout)


def get_game_versions(
        api_endpoint: str = LABRINTH_API_V2,
        session: requests.Session | None = None,
        headers: dict | None = None,
        timeout: int = 15
) -> list[dict]:
    """
    Gets a list of game versions and information about them
    :param api_endpoint:
    :param session:
    :param headers:
    :param timeout:
    :return:
    """
    path = f"{api_endpoint.rstrip('/')}/tag/game_version"
    return _get_json(path, session, headers, timeout)


#
# Users
#
def get_user(id_or_username: str,
             api_endpoint: str = LABRINTH_API_V2,
             session: requests.Session | None = None,
             headers: dict | None = None,
             timeout: int = 15
             ) -> dict:
    """
    Gets a user by their ID or username
    :param id_or_username:
    :param api_endpoint:
    :param session:
    :param headers:
    :param timeout:
    :return:
    """
    if not id_or_username:
        raise ThirdPartyAPIInvalidParamException("User ID or username cannot be empty")

    path = f"{api_endpoint.rstrip('/')}/user/{id_or_username}"
    return _get_json(path, session, headers, timeout)


def get_users(user_ids: list[str],
             api_endpoint: str = LABRINTH_API_V2,
             session: requests.Session | None = None,
             headers: dict | None = None,
             timeout: int = 15
             ) -> list[dict]:
    """
    Get a list of users by their IDs
    :param user_ids:
    :param api_endpoint:
    :param session:
    :param headers:
    :param timeout:
    :return:
    """
    if not user_ids or any(not user_id for user_id in user_ids):
        raise ThirdPartyAPIInvalidParamException("User IDs or usernames cannot be empty")

    path = f"{api_endpoint.rstrip('/')}/users"
    params = {"ids": json.dumps(user_ids)}
    return _get_json(path, session, headers, timeout, params=params)

def get_user_projects(user_id: str,
                      api_endpoint: str = LABRINTH_API_V2,
                      session: requests.Session | None = None,
                      headers: dict | None = None,
                      timeout: int = 15
                      ) -> list[dict]:
    """
    Get user's projects
    :param user_id:
    :param api_endpoint:
    :param session:
    :param headers:
    :param timeout:
    :return:
    """
    if not user_id:
        raise ThirdPartyAPIInvalidParamException("User ID cannot be empty")

    path = f"{api_endpoint.rstrip('/')}/user/{user_id}/projects"
    return _get_json(path, session, headers, timeout)


# Alternative names
get_project_versions = list_version
