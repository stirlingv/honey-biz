"""One canonical address: redirects off other hosts, canonical tag, business details."""

from django.test import TestCase, override_settings
from django.urls import reverse

HOSTS = ['bcapiaries.com', 'www.bcapiaries.com', 'bcapiaries.onrender.com', 'testserver']


@override_settings(CANONICAL_HOST='bcapiaries.com', ALLOWED_HOSTS=HOSTS)
class CanonicalHostRedirectTests(TestCase):
    def test_render_address_redirects_permanently_with_path_and_query(self):
        resp = self.client.get('/products/?utm_source=x', HTTP_HOST='bcapiaries.onrender.com')
        self.assertEqual(resp.status_code, 301)
        self.assertEqual(resp['Location'], 'https://bcapiaries.com/products/?utm_source=x')

    def test_www_redirects_to_bare_domain(self):
        resp = self.client.get('/about/', HTTP_HOST='www.bcapiaries.com')
        self.assertEqual(resp.status_code, 301)
        self.assertEqual(resp['Location'], 'https://bcapiaries.com/about/')

    def test_canonical_host_is_served_normally(self):
        resp = self.client.get(reverse('home'), HTTP_HOST='bcapiaries.com')
        self.assertEqual(resp.status_code, 200)

    def test_post_on_other_host_is_not_redirected(self):
        # A 301 would drop the form body, so POSTs pass through untouched.
        resp = self.client.post(reverse('callback_request'), {}, HTTP_HOST='bcapiaries.onrender.com')
        self.assertNotEqual(resp.status_code, 301)

    def test_slack_paths_are_never_redirected(self):
        resp = self.client.get('/slack/events/', HTTP_HOST='bcapiaries.onrender.com')
        self.assertNotEqual(resp.status_code, 301)

    def test_canonical_tag_names_bcapiaries_even_on_render_host_page(self):
        resp = self.client.get(reverse('products'), HTTP_HOST='bcapiaries.com')
        self.assertContains(resp, '<link rel="canonical" href="https://bcapiaries.com/products/">', html=False)
        self.assertContains(resp, '<meta property="og:url" content="https://bcapiaries.com/products/">', html=False)
        self.assertContains(resp, '"url": "https://bcapiaries.com"')


@override_settings(CANONICAL_HOST='')
class NoCanonicalHostTests(TestCase):
    def test_no_redirect_and_tag_uses_request_host(self):
        resp = self.client.get(reverse('about'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, '<link rel="canonical" href="http://testserver/about/">', html=False)


class BusinessDetailsTests(TestCase):
    def test_structured_data_and_footer_name_havana(self):
        # Matches the town on the Google Business Profile.
        resp = self.client.get(reverse('home'))
        self.assertContains(resp, '"addressLocality": "Havana"')
        self.assertContains(resp, '"postalCode": "32333"')
        self.assertContains(resp, 'Locally owned and operated in Havana, FL')


class CanonicalHostSettingTests(TestCase):
    def test_empty_env_var_turns_it_off(self):
        from shop.tests.test_settings_storages import load_settings
        module = load_settings({'DEBUG': 'False', 'CANONICAL_HOST': ''})
        self.assertEqual(module.CANONICAL_HOST, '')

    def test_production_without_env_var_uses_bcapiaries(self):
        import os
        from unittest import mock

        from shop.tests.test_settings_storages import load_settings
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop('CANONICAL_HOST', None)
            module = load_settings({'DEBUG': 'False'})
        self.assertEqual(module.CANONICAL_HOST, 'bcapiaries.com')

    def test_debug_turns_it_off(self):
        import os
        from unittest import mock

        from shop.tests.test_settings_storages import load_settings
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop('CANONICAL_HOST', None)
            module = load_settings({'DEBUG': 'True'})
        self.assertEqual(module.CANONICAL_HOST, '')
