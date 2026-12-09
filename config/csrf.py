import re

from django.conf import settings
from django.middleware.csrf import CsrfViewMiddleware
from rest_framework import exceptions
from rest_framework.authentication import SessionAuthentication


def is_trusted_origin_regex(origin):
    if not origin or '\n' in origin or '\r' in origin:
        return False
    return any(
        re.fullmatch(pattern, origin)
        for pattern in getattr(settings, 'CSRF_TRUSTED_ORIGIN_REGEXES', ())
    )


class TrustedOriginRegexCsrfMiddleware(CsrfViewMiddleware):
    def _origin_verified(self, request):
        if super()._origin_verified(request):
            return True
        return is_trusted_origin_regex(request.META.get('HTTP_ORIGIN', ''))


class _TrustedOriginRegexCSRFCheck(TrustedOriginRegexCsrfMiddleware):
    def _reject(self, request, reason):
        return reason


class TrustedOriginRegexSessionAuthentication(SessionAuthentication):
    def enforce_csrf(self, request):
        def dummy_get_response(request):  # pragma: no cover
            return None

        check = _TrustedOriginRegexCSRFCheck(dummy_get_response)
        check.process_request(request)
        reason = check.process_view(request, None, (), {})
        if reason:
            raise exceptions.PermissionDenied(f'CSRF Failed: {reason}')
