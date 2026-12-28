"""Send visitors and search engines to one canonical address.

The site answers on its Render address (``*.onrender.com``) and on
``www.bcapiaries.com`` as well as ``bcapiaries.com``. Search engines treat each
host as a separate copy of the site, which splits ranking between them. This
middleware permanently redirects page views on any other host to
``settings.CANONICAL_HOST``.

Only GET and HEAD are redirected: a 301 on a POST would drop the form body (and
break Slack's event callbacks if they still point at the Render address).
"""

from django.conf import settings
from django.http import HttpResponsePermanentRedirect

# Never redirected, whatever the host or method.
EXEMPT_PATH_PREFIXES = ('/slack/',)
# Local development and the Django test client.
LOCAL_HOSTS = {'localhost', '127.0.0.1', '[::1]', 'testserver'}


class CanonicalHostMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        redirect = self._redirect_for(request)
        if redirect is not None:
            return redirect
        return self.get_response(request)

    @staticmethod
    def _redirect_for(request):
        canonical = getattr(settings, 'CANONICAL_HOST', '')
        if not canonical or request.method not in ('GET', 'HEAD'):
            return None
        if request.path.startswith(EXEMPT_PATH_PREFIXES):
            return None
        host = request.get_host().split(':')[0].lower()
        if host == canonical or host in LOCAL_HOSTS:
            return None
        return HttpResponsePermanentRedirect(f'https://{canonical}{request.get_full_path()}')
