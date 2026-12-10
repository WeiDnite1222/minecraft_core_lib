import json
import logging

import requests

from core_lib.i18n import translate
from core_lib.common.exception import VersionManifestFetchException, VersionDataKeyNotFoundException, \
    VersionManifestException, LoaderUnsupportedSpecificVersion

logger = logging.getLogger("Launcher.CoreLib")

FABRIC_META_VERSION_ENDPOINT_V2 = "https://meta.fabricmc.net/v2/versions"
FABRIC_META_LOADER_VERSION_ENDPOINT_V2 = "https://meta.fabricmc.net/v2/versions/loader/{}/"
FABRIC_META_LOADER_MANIFEST_ENDPOINT_V2 = "https://meta.fabricmc.net/v2/versions/loader/{}/{}/profile/json"
FABRIC_MAVEN_URL = "https://maven.fabricmc.net/"

def get_full_version_string(version: str, loader_version: str, loader_name="fabric") -> str:
    return f"{loader_name}-loader-{loader_version}-{version}"

def fetch_fabric_versions(version_manifest_url: str=FABRIC_META_VERSION_ENDPOINT_V2, timeout: int=5) -> list[dict]:
    try:
        r = requests.get(version_manifest_url, timeout=timeout)
        r.raise_for_status()
    except requests.exceptions.Timeout:
        raise VersionManifestFetchException(
            translate(
                "Timeout while fetch from {version_manifest_url}",
                version_manifest_url=version_manifest_url,
            )
        )
    except requests.exceptions.ConnectionError as e:
        raise VersionManifestFetchException(
            translate(
                "Connection error while fetch from {version_manifest_url}: {e}",
                version_manifest_url=version_manifest_url, e=e,
            )
        )
    except requests.exceptions.HTTPError as e:
        raise VersionManifestFetchException(
            translate(
                "HTTP error while fetch from {version_manifest_url}: HTTP Status: {status_code}",
                version_manifest_url=version_manifest_url, status_code=e.response.status_code,
            )
        )
    except Exception as e:
        raise VersionManifestFetchException(
            translate(
                "Unknown error while fetch from {version_manifest_url}: {e}",
                version_manifest_url=version_manifest_url, e=e,
            )
        )

    try:
        data = r.json()
    except json.decoder.JSONDecodeError as e:
        raise VersionManifestFetchException(
            translate(
                "JSON decode error while fetch from {version_manifest_url}: {e}",
                version_manifest_url=version_manifest_url, e=e,
            )
        )

    # /versions returns an object; /versions/game returns the array directly.
    versions = data.get("game") if isinstance(data, dict) else data

    if (not isinstance(versions, list) or not versions
            or any(not isinstance(item, dict)
                   or not isinstance(item.get("version"), str)
                   or not item["version"] for item in versions)):
        raise VersionManifestFetchException(
            translate(
                "Game version list is missing, empty or invalid in {version_manifest_url}",
                version_manifest_url=version_manifest_url,
            )
        )

    return versions

def is_version_supported_and_stable(fabric_version_list: list[dict], target_version: str) -> tuple[bool, bool | None]:
    if not fabric_version_list:
        raise VersionManifestException(
            translate("Provided fabric version list is empty.")
        )

    for version in fabric_version_list:
        if version["version"] == target_version:
            is_stable = version.get("stable", None)
            return True, is_stable

    return False, None

def get_version_support_loader_list(target_version: str, loader_version_url: str=FABRIC_META_LOADER_VERSION_ENDPOINT_V2, timeout: int=5, *, loader_name: str="fabric")\
        -> list[dict]:
    try:
        r = requests.get(loader_version_url.format(target_version), timeout=timeout)
        r.raise_for_status()
    except requests.exceptions.Timeout:
        raise VersionManifestFetchException(
            translate("Timeout while fetch from {loader_version_url}", loader_version_url=loader_version_url)
        )
    except requests.exceptions.ConnectionError as e:
        raise VersionManifestFetchException(
            translate(
                "Connection error while fetch from {loader_version_url}: {e}",
                loader_version_url=loader_version_url, e=e,
            )
        )
    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 404 or e.response.status_code == 400:
            raise LoaderUnsupportedSpecificVersion(loader_name, target_version) from e
        else:
            raise VersionManifestFetchException(
                translate(
                    "HTTP error while fetch from {loader_version_url}: HTTP Status: {status_code}",
                    loader_version_url=loader_version_url, status_code=e.response.status_code,
                )
            )
    except Exception as e:
        raise VersionManifestFetchException(
            translate(
                "Unknown error while fetch from {loader_version_url}: {e}",
                loader_version_url=loader_version_url, e=e,
            )
        )

    try:
        versions = r.json()
    except json.decoder.JSONDecodeError as e:
        raise VersionManifestFetchException(
            translate(
                "JSON decode error while fetch from {loader_version_url}: {e}",
                loader_version_url=loader_version_url, e=e,
            )
        )

    if not isinstance(versions, list):
        raise VersionManifestFetchException(
            translate(
                "Invalid loader version list in {loader_version_url}",
                loader_version_url=loader_version_url,
            )
        )

    loaders = []

    for version in versions:
        loader = version.get("loader") if isinstance(version, dict) else None
        if not isinstance(loader, dict) or not isinstance(loader.get("version"), str) or not loader["version"]:
            logger.warning(translate("Found corrupted or unsupported loader manifest"))
            continue

        loaders.append(loader)

    if not loaders:
        raise LoaderUnsupportedSpecificVersion(loader_name, target_version)

    return loaders

def get_loader_manifest_from_loader_data(target_version: str, loader_data: dict,
                                             loader_manifest_url: str=FABRIC_META_LOADER_MANIFEST_ENDPOINT_V2) -> dict:
    loader_ver = loader_data.get("version", None)
    if not loader_ver:
        raise VersionDataKeyNotFoundException(
            translate(
                "Version key not found in loader manifest {loader_manifest_url}",
                loader_manifest_url=loader_manifest_url,
            )
        )

    # Create url
    url = loader_manifest_url.format(target_version, loader_ver)
    logger.debug(translate("Full manifest url: {url}", url=url))

    try:
        r = requests.get(url, timeout=5)
        r.raise_for_status()
    except requests.exceptions.Timeout:
        raise VersionManifestFetchException(
            translate("Timeout while fetch from {url}", url=url)
        )
    except requests.exceptions.ConnectionError as e:
        raise VersionManifestFetchException(
            translate("Connection error while fetch from {url}: {e}", url=url, e=e)
        )
    except requests.exceptions.HTTPError as e:
        raise VersionManifestFetchException(
            translate(
                "HTTP error while fetch from {url}: {status_code}",
                url=url, status_code=e.response.status_code,
            )
        )
    except Exception as e:
        raise VersionManifestFetchException(
            translate("Unknown error while fetch from {url}: {e}", url=url, e=e)
        )

    # We don't need verify data, fabric didn't provide manifest hash.
    try:
        return r.json()
    except json.decoder.JSONDecodeError as e:
        raise VersionManifestFetchException(
            translate("JSON decode error while fetch from {url}: {e}", url=url, e=e)
        )
    except Exception as e:
        raise VersionManifestFetchException(
            translate("Unknown error while fetch from {url}: {e}", url=url, e=e)
        )

