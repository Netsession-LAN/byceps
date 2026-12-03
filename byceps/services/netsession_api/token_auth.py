"""
byceps.services.netsession_api.token_auth
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Token check for the read-only Netsession API (Screens and other clients).
Upstream's `api_token_required` does not look at token permissions, so
this one also requires `ns_api.read`: 401 without a valid token, 403
without the permission.
"""

from __future__ import annotations

from functools import wraps

from flask import abort, request
from werkzeug.datastructures import WWWAuthenticate

from byceps.services.authn.api import authn_api_service
from byceps.services.authz.models import PermissionID


READ_PERMISSION = PermissionID('ns_api.read')


def permission_token_required(permission: PermissionID):
    """401 without a valid bearer token, 403 without `permission`."""

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            api_token = _find_bearer_api_token()
            if api_token is None or api_token.suspended:
                abort(401, www_authenticate=WWWAuthenticate('Bearer'))
            if permission not in api_token.permissions:
                abort(403)
            return func(*args, **kwargs)

        return wrapper

    return decorator


def _find_bearer_api_token():
    authorization = request.authorization
    if authorization is None or authorization.type != 'bearer':
        return None
    token = authorization.token
    return authn_api_service.find_api_token_by_token(token) if token else None


read_token_required = permission_token_required(READ_PERMISSION)
