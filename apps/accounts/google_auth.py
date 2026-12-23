"""Sign in with Google (OpenID Connect, authorization-code flow).

Rules that keep it safe:
- It NEVER creates an account. The Google email must already belong to an active
  staff account the school created.
- Google must say the email is verified.
- A random 'state' and 'nonce' are checked, so a forged or replayed sign-in is refused.
- Students cannot use it. They keep their username and password.
"""
import logging
import secrets
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.contrib.auth import login
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.utils.crypto import constant_time_compare
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from apps.accounts.models import User

from .policy import GOOGLE_ROLES, google_enabled

from apps.accounts import api, google_auth

logger = logging.getLogger(__name__)

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
LOGIN_PAGE = "/app/login"
HOME_PAGE = "/app/"


def _fail(code):
    return HttpResponseRedirect(f"{LOGIN_PAGE}?{urlencode({'google_error': code})}")


def _redirect_uri(request):
    configured = getattr(settings, "GOOGLE_REDIRECT_URI", "")
    return configured or request.build_absolute_uri(reverse("accounts_api:google_callback"))


@never_cache
@require_GET
def google_start(request):
    if not google_enabled():
        return _fail("not_configured")
    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    request.session["google_state"] = state
    request.session["google_nonce"] = nonce
    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": _redirect_uri(request),
        "response_type": "code",
        "scope": "openid email",
        "state": state,
        "nonce": nonce,
        "prompt": "select_account",
    }
    return HttpResponseRedirect(f"{AUTH_URL}?{urlencode(params)}")


@never_cache
@require_GET
def google_callback(request):
    if not google_enabled():
        return _fail("not_configured")

    state = request.session.pop("google_state", None)
    nonce = request.session.pop("google_nonce", None)

    if request.GET.get("error"):
        return _fail("cancelled")
    if not state or not constant_time_compare(state, request.GET.get("state", "")):
        return _fail("state")
    code = request.GET.get("code", "")
    if not code:
        return _fail("failed")

    try:
        resp = requests.post(
            TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": _redirect_uri(request),
                "grant_type": "authorization_code",
            },
            timeout=10,
        )
        if resp.status_code != 200:
            logger.error("Google token error %s: %s", resp.status_code, resp.text)
        resp.raise_for_status()
        claims = id_token.verify_oauth2_token(
            resp.json()["id_token"], google_requests.Request(), settings.GOOGLE_CLIENT_ID
        )
    except Exception:
        logger.exception("Google sign-in: could not verify the token")
        return _fail("failed")

    if not nonce or claims.get("nonce") != nonce:
        return _fail("failed")
    if claims.get("email_verified") is not True:
        return _fail("unverified")

    email = (claims.get("email") or "").strip().lower()
    if not email:
        return _fail("failed")

    allowed_domain = getattr(settings, "GOOGLE_ALLOWED_DOMAIN", "")
    if allowed_domain and not email.endswith("@" + allowed_domain.lower()):
        return _fail("domain")

    matches = list(User.objects.filter(email__iexact=email)[:2])
    if not matches:
        logger.warning("Google sign-in refused: no account for %s", email)
        return _fail("no_account")
    if len(matches) > 1:
        logger.warning("Google sign-in refused: several accounts share %s", email)
        return _fail("duplicate")

    user = matches[0]
    if not user.is_active:
        return _fail("inactive")
    if user.role not in GOOGLE_ROLES:
        return _fail("not_staff")

    login(request, user, backend="apps.accounts.backends.GoogleBackend")
    logger.info("Google sign-in: %s (%s)", user.username, user.role)
    return HttpResponseRedirect(HOME_PAGE)
