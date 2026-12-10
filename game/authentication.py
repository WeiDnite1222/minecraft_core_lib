"""
Store all function for Microsoft authentication

WARNING: This module is vibed! With code reviewed!
"""
import logging
import time
import traceback
from dataclasses import dataclass
from typing import Callable

import requests

from core_lib import get_translations
from core_lib.i18n import translate
from core_lib.common.exception import LauncherException, AuthenticationSessionException, AuthenticationConnectException, \
    AuthenticationException

MICROSOFT_DEVICE_CODE_URL = "https://login.microsoftonline.com/consumers/oauth2/v2.0/devicecode"
MICROSOFT_TOKEN_URL = "https://login.microsoftonline.com/consumers/oauth2/v2.0/token"
XBOX_AUTH_URL = "https://user.auth.xboxlive.com/user/authenticate"
XSTS_AUTH_URL = "https://xsts.auth.xboxlive.com/xsts/authorize"
MINECRAFT_LOGIN_URL = "https://api.minecraftservices.com/authentication/login_with_xbox"
MINECRAFT_ENTITLEMENTS_URL = "https://api.minecraftservices.com/entitlements/mcstore"
MINECRAFT_PROFILE_URL = "https://api.minecraftservices.com/minecraft/profile"
MINECRAFT_SERVICES_RELYING_PARTY = "rp://api.minecraftservices.com/"

logger = logging.getLogger("Launcher.CoreLib")

# Below are the xsts error code suggestions. Why return that value (error is integer, not string)?
# Maybe it makes international support more easy?
XSTS_ERROR_SUGGESTIONS = {
    2148916233: "This Microsoft account does not have an Xbox profile. Sign in at xbox.com and create one, then try again.",
    2148916235: "Xbox Live is not available for this account's country or region.",
    2148916236: "This account must complete adult verification on the Xbox website.",
    2148916237: "This account must complete age verification on the Xbox website.",
    2148916238: "This is a child account. An adult must add it to a Microsoft family and allow Xbox access.",
}

# These suggestions can make user happy instead of seeing an HTTP error code
MS_HTTP_ERROR_SUGGESTIONS = {
    400: "The authentication request or session was rejected.",
    401: "The login session is invalid or expired. Sign in again.",
    403: "This account is not allowed to complete this step. Check Xbox privacy settings and account restrictions."
         " Or check the client id has authorized to use Minecraft API.",
    429: "The authentication service received too many requests. Wait a moment and try again.",
}

MS_SERVER_ERROR_SUGGESTIONS = {
    "invalid_grant": "Server said the session is invalid. Try signing in again. (If not working please check you 2FA"
                     " settings if you haven't enabled it yet.)",
}

@dataclass(frozen=True)
class MSAuthenticationErrorSuggestions:
    xsts_error: dict[int, str]
    http_error: dict[int, str]
    server_error: dict[str, str]


def _translated_suggestions(defaults: dict, key: str) -> dict:
    localized = get_translations().get(key)
    if not isinstance(localized, dict):
        return defaults
    suggestions = defaults.copy()
    for code in defaults:
        text = localized.get(str(code))
        if isinstance(text, str) and text != "<ORIGINAL>":
            suggestions[code] = text
    return suggestions


def auth_exception_handler(request_handler: Callable,
                           request_type: str = "without_token",
                           stage: str = "authentication",
                           *,
                           error_suggestions: MSAuthenticationErrorSuggestions | None = None):
    """
    Handle authentication exceptions
    :param stage:
    :param request_handler:
    :param request_type: Set this will change the exception type when an error occurs. ("without_token" for processes that
    don't use token, "with_token" for processes that use token. If with token, exception usually throws
    AuthenticationSessionException. If not, throw AuthenticationException instead)
    :param error_suggestions: Replaces the three suggestion maps (xsts_error, ms_http_error, ms_server_error)
     when provided. (Replace with your own suggestions if available)
    :return:
    """
    exception_type = (
        AuthenticationSessionException
        if request_type == "with_token"
        else AuthenticationException
    )
    stage = translate(stage)

    if error_suggestions is None:
        xsts_error_suggestions = _translated_suggestions(XSTS_ERROR_SUGGESTIONS, "${XSTS_ERROR_SUGGESTIONS}")
        ms_http_error_suggestions = _translated_suggestions(MS_HTTP_ERROR_SUGGESTIONS, "${MS_HTTP_ERROR_SUGGESTIONS}")
        ms_server_error_suggestions = _translated_suggestions(MS_SERVER_ERROR_SUGGESTIONS, "${MS_SERVER_ERROR_SUGGESTIONS}")
    else:
        xsts_error_suggestions = error_suggestions.xsts_error
        ms_http_error_suggestions = error_suggestions.http_error
        ms_server_error_suggestions = error_suggestions.server_error

    try:
        return request_handler()
    except requests.exceptions.HTTPError as e:
        status = e.response.status_code if e.response is not None else translate("unknown")
        response_data = {}
        if e.response is not None:
            try:
                value = e.response.json()
                if isinstance(value, dict):
                    response_data = value
            except ValueError:
                pass

        xerr = response_data.get("XErr")
        try:
            xerr = int(xerr) if xerr is not None else None
        except (TypeError, ValueError):
            xerr = None

        if xerr in xsts_error_suggestions:
            raise exception_type(
                translate(
                    "{stage} failed with HTTP {status}, XErr {xerr}",
                    stage=stage, status=status, xerr=xerr,
                ),
                user_message=translate(
                    "{stage} failed (Xbox error {xerr}). {suggestion}",
                    stage=stage, xerr=xerr, suggestion=xsts_error_suggestions[xerr],
                ),
            ) from e
        logger.debug(response_data)
        server_message = response_data.get("Message") or response_data.get("error_description")
        server_error = response_data.get("error")
        suggestion = ms_server_error_suggestions.get(server_error) if isinstance(server_error, str) else None

        if not suggestion:
            suggestion = ms_http_error_suggestions.get(
                status, translate("The authentication service returned an unexpected response. Try again later.")
            )

        if server_message:
            suggestion = translate(
                "{suggestion} Server message: {server_message}",
                suggestion=suggestion, server_message=server_message,
            )
        raise exception_type(
            translate("{stage} failed with HTTP status {status}: {e}", stage=stage, status=status, e=e),
            user_message=translate(
                "{stage} failed (HTTP {status}). {suggestion}",
                stage=stage, status=status, suggestion=suggestion,
            ),
        ) from e
    except requests.exceptions.ConnectionError as e:
        raise AuthenticationConnectException(
            translate("Unable to connect during {stage}: {e}", stage=stage, e=e),
            user_message=translate(
                "{stage} could not connect to the authentication server. Check your internet connection, "
                "proxy, and firewall.",
                stage=stage,
            ),
        ) from e
    except requests.exceptions.Timeout as e:
        raise AuthenticationConnectException(
            translate("Request timed out during {stage}: {e}", stage=stage, e=e),
            user_message=translate(
                "{stage} timed out. Check your connection and try again later.",
                stage=stage,
            ),
        ) from e
    except requests.exceptions.RequestException as e:
        raise exception_type(
            translate("Request error during {stage}: {e}", stage=stage, e=e),
            user_message=translate(
                "{stage} failed because the authentication request could not be completed: {e}",
                stage=stage, e=e,
            ),
        ) from e
    except AuthenticationException:
        raise
    except Exception as e:
        raise exception_type(
            translate(
                "Unexpected error during {stage}: {traceback}",
                stage=stage, traceback=traceback.format_exc(),
            ),
            user_message=translate(
                "{stage} failed because the server returned invalid or unexpected data.",
                stage=stage,
            ),
        ) from e


def get_device_code(
    client_id: str, *, error_suggestions: MSAuthenticationErrorSuggestions | None = None,
) -> tuple[str, dict]:
    """
    Get xbox live device code
    :param client_id:
    :param error_suggestions:
    :return:
        device_code: str
        json_data: dict
    """
    def request_handler():
        body = {
            "client_id": client_id,
            "scope": "XboxLive.signin offline_access",
        }
        # Microsoft OAuth endpoints require form-encoded request bodies.
        r = requests.post(MICROSOFT_DEVICE_CODE_URL, data=body)
        r.raise_for_status()

        return r.json()

    data = auth_exception_handler(
        request_handler, stage="Requesting a Microsoft sign-in code", error_suggestions=error_suggestions,
    )

    if not data.get("device_code"):
        raise AuthenticationException(
            translate("Authentication response missing device_code"),
            user_message=translate("Microsoft did not return a sign-in code. Check the client ID or update the launcher."),
        )

    return data["device_code"], data

def get_microsoft_token(
    client_id: str, device_code: str, interval: int, expires_in: float, cancelled=None, *,
    error_suggestions: MSAuthenticationErrorSuggestions | None = None,
) -> tuple[str, str, dict]:
    """
    Get Microsoft token (with login wait)
    :param client_id:
    :param device_code:
    :param interval:
    :param expires_in:
    :param cancelled:
    :param error_suggestions:
    :return:
        access_token: str
        refresh_token: str
        json_data: dict
    """
    def _request_handler():
        r = requests.post(MICROSOFT_TOKEN_URL, data={
            "client_id": client_id,
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            "device_code": device_code,
        })

        try:
            data = r.json()
        except ValueError:
            if error_suggestions is not None:
                r.raise_for_status()
            raise

        if error_suggestions is not None and r.status_code >= 400:
            error = data.get("error") if isinstance(data, dict) else None
            if error not in ("authorization_pending", "slow_down"):
                r.raise_for_status()
        return r.status_code, data

    def verify_data(result: dict) -> tuple[str, str, dict]:
        access_token = result.get("access_token")
        refresh_token = result.get("refresh_token")
        if not access_token:
            raise AuthenticationException(
                translate("Authentication response missing access_token"),
                user_message=translate("Microsoft approved the sign-in but did not return an access token. Please sign in again."),
            )

        if not refresh_token:
            raise AuthenticationException(
                translate("Authentication response missing refresh_token"),
                user_message=translate(
                    "Microsoft did not return a refresh token. Ensure the offline_access permission is "
                    "enabled, then sign in again.",
                ),
            )

        return access_token, refresh_token, result

    deadline = time.monotonic() + expires_in
    while time.monotonic() < deadline:
        # cancel callback
        if cancelled and cancelled():
            raise InterruptedError(translate("Login cancelled."))

        time.sleep(interval)

        status, data = auth_exception_handler(
            _request_handler, stage="Waiting for Microsoft sign-in approval", error_suggestions=error_suggestions,
        )

        if status == 200:
            return verify_data(data)
        error = data.get("error")
        if error == "authorization_pending":
            continue
        if error == "slow_down":
            interval += 5
            continue

        description = data.get("error_description") or data.get("error") or translate("No details were provided")
        raise AuthenticationException(
            translate(
                "Microsoft token request failed with HTTP {status}: {description}",
                status=status, description=description,
            ),
            user_message=translate(
                "Microsoft sign-in was rejected (HTTP {status}): {description}",
                status=status, description=description,
            ),
        )

    raise TimeoutError(translate("Microsoft sign-in code expired before login was completed. Start the sign-in process again."))

def get_xbox_token_and_user_hash(
    access_token: str, *, error_suggestions: MSAuthenticationErrorSuggestions | None = None,
) -> tuple[str, str, dict]:
    """
    Get xbox live token and user hash
    :param access_token: Microsoft account access token
    :param error_suggestions:
    :return:
        xbox_token: str
        user_hash: str
        json_data: dict
    """
    def _request_handler():
        r = requests.post(XBOX_AUTH_URL, json={
            "Properties": {
                "AuthMethod": "RPS",
                "SiteName": "user.auth.xboxlive.com",
                "RpsTicket": f"d={access_token}",
            },
            "RelyingParty": "http://auth.xboxlive.com",
            "TokenType": "JWT",
        }, headers={"Accept": "application/json"})
        r.raise_for_status()
        return r.json()

    def verify_data(result: dict) -> tuple[str, str, dict]:
        xbox_token = result.get("Token")
        user_hash = None

        try:
            user_hash = result.get("DisplayClaims", {}).get("xui", {})[0].get("uhs")
        except Exception as e:
            logger.error(translate("Unable to get user hash from data {result}: {e}", result=result, e=e))

        if not xbox_token:
            raise AuthenticationException(
                translate("Authentication response missing xbox_token"),
                user_message=translate(
                    "Xbox Live accepted the sign-in but did not return an authentication token. Please "
                    "sign in again.",
                ),
            )

        if not user_hash:
            raise AuthenticationException(
                translate("Authentication response missing user_hash"),
                user_message=translate(
                    "Xbox Live did not return the account identifier. Check the account's Xbox profile and"
                    " try again.",
                ),
            )

        return xbox_token, user_hash, result

    data = auth_exception_handler(
        _request_handler, stage="Signing in to Xbox Live", error_suggestions=error_suggestions,
    )
    return verify_data(data)

def get_xsts_token(
    xbox_token: str, *, relying_party: str = MINECRAFT_SERVICES_RELYING_PARTY,
    error_suggestions: MSAuthenticationErrorSuggestions | None = None,
) -> tuple[str, dict]:
    """
    Get xsts token
    :param xbox_token:
    :param error_suggestions:
    :return:
        xsts_token: str
        json_data: dict
    """
    def _request_handler():
        r = requests.post(XSTS_AUTH_URL, json={
            "Properties": {"SandboxId": "RETAIL", "UserTokens": [xbox_token]},
            "RelyingParty": relying_party,
            "TokenType": "JWT",
        }, headers={"Accept": "application/json"}, timeout=30)
        r.raise_for_status()
        return r.json()

    def verify_data(result: dict) -> tuple[str, dict]:
        xsts_token = result.get("Token")

        if not xsts_token:
            raise AuthenticationException(
                translate("Authentication response missing xsts_token"),
                user_message=translate(
                    "Xbox security authorization did not return a token. The account may need an Xbox "
                    "profile or may be restricted.",
                ),
            )

        return xsts_token, result

    data = auth_exception_handler(
        _request_handler,
        request_type="with_token",
        stage="Authorizing the Xbox session for Minecraft",
        error_suggestions=error_suggestions,
    )

    return verify_data(data)

def extract_xuid(data: dict, user_hash: str) -> str | None:
    """
    Extract xuid from
    :param data:
    :param user_hash:
    :return:
    """
    if not isinstance(data, dict):
        return None

    # Example DisplayClaims: "DisplayClaims: {'xui': [{'uhs': '$user_hash', 'xuid': '$xuid'}]}"
    # uhs is user hash ($xuid may be empty
    claims = data.get("DisplayClaims")
    users = claims.get("xui") if isinstance(claims, dict) else None
    if not isinstance(users, list):
        return None

    for user in users:
        if not isinstance(user, dict) or user.get("uhs") != user_hash:
            continue

        xuid = user.get("xid")
        if isinstance(xuid, str) and len(xuid) <= 20 and xuid.isascii() and xuid.isdecimal():
            if 0 < int(xuid) < 2 ** 64:
                return xuid

    return None


"""
For people who interest in get xuid for your app:
https://learn.microsoft.com/en-us/gaming/gdk/docs/services/fundamentals/s2s-auth-calls/service-authentication/live-website-authentication?view=gdk-2610
"""
def get_xbox_xuid(
    xbox_token: str, user_hash: str, xsts_data: dict, *,
    error_suggestions: MSAuthenticationErrorSuggestions | None = None,
) -> str | None:
    """
    Get xbox xuid from xsts data (May not working because the api response usually missing it for 3rd apps)
    Applications that registered Xbox Partner Center or configured a correct "relying party" should be able to get the xuid.
    """
    xuid = extract_xuid(xsts_data, user_hash)
    if xuid is not None:
        return xuid

    try:
        auth_kwargs = {} if error_suggestions is None else {"error_suggestions": error_suggestions}
        _, xbox_data = get_xsts_token(xbox_token, relying_party=MINECRAFT_SERVICES_RELYING_PARTY, **auth_kwargs)
    except (LauncherException, requests.RequestException):
        logger.warning(translate("Unable to retrieve optional Xbox user ID; continuing without it."))
        return None

    return extract_xuid(xbox_data, user_hash)


def get_minecraft_access_token(
    user_hash: str, xsts_token: str, *, error_suggestions: MSAuthenticationErrorSuggestions | None = None,
) -> tuple[str, dict]:
    """
    Get minecraft access token
    :param user_hash: Xbox live user hash
    :param xsts_token: XSTS token
    Above param can get from get_xbox_token_and_user_hash and get_xsts_token
    :return:
        access_token: str
        json_data: dict
    """
    def _request_handler():
        r = requests.post(MINECRAFT_LOGIN_URL, json={"identityToken": f"XBL3.0 x={user_hash};{xsts_token}"},
            headers={"Accept": "application/json"})
        r.raise_for_status()
        return r.json()

    def verify_data(result: dict) -> tuple[str, dict]:
        access_token = result.get("access_token")

        if not access_token:
            raise AuthenticationException(
                translate("Authentication response missing access token"),
                user_message=translate(
                    "Minecraft services accepted the Xbox session but did not return a game access token. "
                    "Please sign in again.",
                ),
            )

        return access_token, result

    data = auth_exception_handler(
        _request_handler,
        request_type="with_token",
        stage="Signing in to Minecraft services",
        error_suggestions=error_suggestions,
    )

    return verify_data(data)


def get_account_entitlements(
    minecraft_access_token: str, *, error_suggestions: MSAuthenticationErrorSuggestions | None = None,
) -> dict:
    """
    Get minecraft account entitlements
    :param minecraft_access_token:
    :return:
    """
    def _request_handler():
        response = requests.get(
            MINECRAFT_ENTITLEMENTS_URL,
            headers={"Authorization": f"Bearer {minecraft_access_token}"},
        )
        response.raise_for_status()
        return response.json()

    data = auth_exception_handler(
        _request_handler,
        request_type="with_token",
        stage="Checking Minecraft ownership",
        error_suggestions=error_suggestions,
    )
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise AuthenticationSessionException(
            translate("Minecraft entitlement response is missing the items list"),
            user_message=translate(
                "Minecraft services returned an invalid ownership response. Please sign in again or try "
                "later.",
            ),
        )

    return data


def get_minecraft_profile(
    minecraft_access_token: str, *, error_suggestions: MSAuthenticationErrorSuggestions | None = None,
) -> dict:
    """
    Get minecraft profile
    :param minecraft_access_token:
    :return:
        profile_data: dict
    """
    def _request_handler():
        response = requests.get(
            MINECRAFT_PROFILE_URL,
            headers={"Authorization": f"Bearer {minecraft_access_token}"},
        )
        response.raise_for_status()
        return response.json()

    data = auth_exception_handler(
        _request_handler,
        request_type="with_token",
        stage="Loading the Minecraft profile",
        error_suggestions=error_suggestions,
    )
    if not isinstance(data, dict) or not data.get("id") or not data.get("name"):
        raise AuthenticationSessionException(
            translate("Minecraft profile response is missing id or name"),
            user_message=translate(
                "Minecraft services did not return a valid player profile. Ensure this account owns "
                "Minecraft and has created a profile.",
            ),
        )

    return data


def has_minecraft_license(entitlements: dict) -> bool:
    """
    Check if provided account entitlements have minecraft license
    :param entitlements:
    :return:
        found: bool
    """
    if not isinstance(entitlements, dict):
        raise AuthenticationException(
            translate(
                "Expected Minecraft entitlements to be a dictionary, got {received_type}",
                received_type=type(entitlements).__name__,
            ),
            user_message=translate("Unable to verify Minecraft ownership because the ownership response is invalid."),
        )

    items = entitlements.get("items")
    if not isinstance(items, list):
        raise AuthenticationException(
            translate("Minecraft entitlement response is missing a valid items list"),
            user_message=translate("Unable to verify Minecraft ownership because the ownership list is missing or invalid."),
        )

    return any(
        isinstance(item, dict)
        and item.get("name") in {"game_minecraft", "product_minecraft"}
        for item in items
    )

def refresh_microsoft_token(
    client_id: str, refresh_token: str, *, error_suggestions: MSAuthenticationErrorSuggestions | None = None,
) -> tuple[str, str, dict]:
    """
    Use existing microsoft refresh token to get new (or extend the expires time) refresh token
    Returns:
        microsoft_access_token,
        new_refresh_token,
        response_data
    """

    def request_handler():
        response = requests.post(
            MICROSOFT_TOKEN_URL,
            data={
                "client_id": client_id,
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "scope": "XboxLive.signin offline_access",
            },
            timeout=30,
        )
        response.raise_for_status()
        return response.json()

    result = auth_exception_handler(
        request_handler,
        request_type="with_token",
        stage="Refreshing Microsoft credentials",
        error_suggestions=error_suggestions,
    )

    access_token = result.get("access_token")
    new_refresh_token = result.get("refresh_token")

    if not access_token:
        raise AuthenticationSessionException(
            translate("Refresh response missing access_token"),
            user_message=(
                translate("Microsoft could not refresh this account. Please sign in again.")
            ),
        )

    # Return original refresh token if new token is not show up in response
    return (
        access_token,
        new_refresh_token or refresh_token,
        result,
    )

def is_access_token_valid(minecraft_access_token: str) -> bool:
    """
    Check if the access token is valid
    :param minecraft_access_token:
    :return:
    """
    try:
        response = requests.get(
            MINECRAFT_PROFILE_URL,
            headers={"Authorization": f"Bearer {minecraft_access_token}"},
            timeout=10,
        )
    except Exception as e:
        raise AuthenticationSessionException(
            status_code=None,
            user_message=translate("An error occurred while connecting to Minecraft API."),
        ) from e

    status_code = response.status_code

    if status_code == 400:
        raise AuthenticationException(
            user_message=translate("Got bad request response from Minecraft API. Client request format may outdated."),
        )
    elif status_code == 401:
        # Session is invalid
        return False

    if status_code != 200:
        raise AuthenticationSessionException(
            translate(
                "Get HTTP status code {status_code} while fetch profile data for verifying access token",
                status_code=status_code,
            ),
            status_code=response.status_code,
            user_message=translate(
                "Unable to verify access token. An server error occurred. ({status_code})",
                status_code=status_code,
            ),
        )

    return True
