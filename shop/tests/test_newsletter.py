"""Newsletter signup: the box on every page, the /newsletter/ page, the
order-form opt-in, unsubscribe links, the Slack note and the admin CSV export."""

import time
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core import signing
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from shop.forms import _TIMESTAMP_SALT
from shop.models import NewsletterSubscriber, Product
from shop.services import newsletter
from shop.services.notifications import slack_escape

POST_MESSAGE = "shop.services.notifications.post_message"


def _token(age_seconds=60):
    return signing.dumps(time.time() - age_seconds, salt=_TIMESTAMP_SALT)


class SignupBoxTests(TestCase):
    def test_box_shows_on_every_page_and_posts_to_newsletter(self):
        for name in ["home", "products", "about", "callback_request"]:
            with self.subTest(page=name):
                resp = self.client.get(reverse(name))
                self.assertContains(resp, 'class="newsletter-band"')
                self.assertContains(resp, f'action="{reverse("newsletter_signup")}"')
                self.assertContains(resp, 'name="website"')  # honeypot rendered
                self.assertContains(resp, 'value="footer"')

    def test_newsletter_pages_hide_the_duplicate_box(self):
        for url in [reverse("newsletter_signup"), reverse("newsletter_thanks")]:
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 200)
                self.assertNotContains(resp, 'class="newsletter-band"')

    def test_privacy_policy_mentions_newsletter(self):
        self.assertContains(self.client.get(reverse("privacy_policy")), "newsletter")


class SignupTests(TestCase):
    url = "newsletter_signup"

    def _payload(self, **o):
        data = dict(email="Bee.Fan@Example.COM", first_name="Pat", source="footer", loaded_at=_token())
        data.update(o)
        return data

    @patch(POST_MESSAGE)
    def test_genuine_signup_saves_and_notifies_once(self, post):
        resp = self.client.post(reverse(self.url), self._payload())
        self.assertRedirects(resp, reverse("newsletter_thanks"))
        sub = NewsletterSubscriber.objects.get()
        self.assertEqual(sub.email, "bee.fan@example.com")
        self.assertEqual(sub.first_name, "Pat")
        self.assertEqual(sub.source, "footer")
        self.assertTrue(sub.is_active)
        post.assert_called_once()
        text = post.call_args[0][0]
        self.assertIn("bee.fan@example.com", text)
        self.assertIn("1 on the list now", text)

    @patch(POST_MESSAGE)
    def test_repeat_signup_adds_nothing_and_stays_quiet(self, post):
        self.client.post(reverse(self.url), self._payload())
        resp = self.client.post(reverse(self.url), self._payload(email="bee.fan@example.com"))
        self.assertRedirects(resp, reverse("newsletter_thanks"))
        self.assertEqual(NewsletterSubscriber.objects.count(), 1)
        post.assert_called_once()

    @patch(POST_MESSAGE)
    def test_signup_after_unsubscribing_rejoins(self, post):
        NewsletterSubscriber.objects.create(email="bee.fan@example.com", unsubscribed_at=timezone.now())
        self.client.post(reverse(self.url), self._payload())
        sub = NewsletterSubscriber.objects.get()
        self.assertTrue(sub.is_active)
        self.assertEqual(sub.first_name, "Pat")
        self.assertIn("rejoined", post.call_args[0][0])

    @patch(POST_MESSAGE)
    def test_unknown_source_counts_as_newsletter_page(self, post):
        self.client.post(reverse(self.url), self._payload(source="hacked"))
        self.assertEqual(NewsletterSubscriber.objects.get().source, "page")

    @patch(POST_MESSAGE)
    def test_honeypot_rejected(self, post):
        resp = self.client.post(reverse(self.url), self._payload(website="http://spam.example"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(NewsletterSubscriber.objects.count(), 0)
        post.assert_not_called()

    @patch(POST_MESSAGE)
    def test_instant_submission_rejected(self, post):
        resp = self.client.post(reverse(self.url), self._payload(loaded_at=_token(0)))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(NewsletterSubscriber.objects.count(), 0)
        post.assert_not_called()

    @patch(POST_MESSAGE)
    def test_bad_email_shows_error(self, post):
        resp = self.client.post(reverse(self.url), self._payload(email="not-an-email"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "valid email")
        self.assertEqual(NewsletterSubscriber.objects.count(), 0)
        post.assert_not_called()


class SlackNoteTests(TestCase):
    def test_escape_neutralizes_slack_markup(self):
        self.assertEqual(slack_escape("<!channel> & <http://x|y>"), "&lt;!channel&gt; &amp; &lt;http://x|y&gt;")

    @patch(POST_MESSAGE)
    def test_name_typed_by_visitor_is_escaped(self, post):
        newsletter.subscribe("a@example.com", "<!channel>", source="page")
        text = post.call_args[0][0]
        self.assertNotIn("<!channel>", text)
        self.assertIn("&lt;!channel&gt;", text)


class UnsubscribeTests(TestCase):
    def setUp(self):
        self.sub = NewsletterSubscriber.objects.create(email="leaving@example.com")
        self.url = newsletter.unsubscribe_path("leaving@example.com")

    def test_link_opening_only_asks_to_confirm(self):
        resp = self.client.get(self.url)
        self.assertContains(resp, "Unsubscribe from our newsletter?")
        self.assertContains(resp, 'name="robots" content="noindex"')
        self.sub.refresh_from_db()
        self.assertTrue(self.sub.is_active)

    def test_confirming_unsubscribes(self):
        resp = self.client.post(self.url)
        self.assertContains(resp, "You're unsubscribed")
        self.sub.refresh_from_db()
        self.assertFalse(self.sub.is_active)

    def test_tampered_link_does_nothing(self):
        bad = reverse("newsletter_unsubscribe", args=["leaving@example.com:forged"])
        resp = self.client.post(bad)
        self.assertContains(resp, "didn't work")
        self.sub.refresh_from_db()
        self.assertTrue(self.sub.is_active)

    def test_link_for_unknown_address_still_says_done(self):
        resp = self.client.post(newsletter.unsubscribe_path("nobody@example.com"))
        self.assertContains(resp, "You're unsubscribed")

    def test_token_round_trips_case_insensitively(self):
        token = newsletter.unsubscribe_token("Leaving@Example.com")
        self.assertEqual(newsletter.email_from_token(token), "leaving@example.com")


class OrderOptInTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(
            name="Wildflower Honey", description="raw", price=Decimal("17.00"),
            size="Pint", category="honey",
        )

    def _payload(self, **o):
        data = dict(
            first_name="Jane", last_name="Doe", email="Jane@Example.COM",
            phone="850-555-1234", address="1 Honey Ln", city="Tallahassee",
            state="FL", zip_code="32301", product=self.product.pk, quantity=2, notes="",
        )
        data.update(o)
        return data

    def test_order_form_shows_unchecked_opt_in(self):
        resp = self.client.get(reverse("order_honey"))
        self.assertContains(resp, 'name="newsletter_opt_in"')
        self.assertNotContains(resp, 'name="newsletter_opt_in" checked')

    @patch(POST_MESSAGE)
    @patch("shop.views.notify_new_order")
    def test_ticked_box_adds_customer_without_extra_slack_post(self, notify, post):
        resp = self.client.post(reverse("order_honey"), self._payload(newsletter_opt_in="on"))
        self.assertRedirects(resp, reverse("order_success"))
        sub = NewsletterSubscriber.objects.get()
        self.assertEqual((sub.email, sub.first_name, sub.source), ("jane@example.com", "Jane", "order"))
        post.assert_not_called()

    @patch("shop.views.notify_new_order")
    def test_unticked_box_adds_nobody(self, notify):
        self.client.post(reverse("order_honey"), self._payload())
        self.assertEqual(NewsletterSubscriber.objects.count(), 0)

    @patch("shop.views.notify_new_order")
    def test_signup_failure_never_breaks_the_order(self, notify):
        with patch("shop.views.newsletter.subscribe", side_effect=RuntimeError("boom")):
            resp = self.client.post(reverse("order_honey"), self._payload(newsletter_opt_in="on"))
        self.assertRedirects(resp, reverse("order_success"))
        notify.assert_called_once()


class AdminExportTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("mom", "mom@example.com", "pw")
        self.client.force_login(self.admin)
        NewsletterSubscriber.objects.create(email="keep@example.com", first_name="Kim", source="page")
        NewsletterSubscriber.objects.create(email="formula@example.com", first_name="=HYPERLINK(1)")
        NewsletterSubscriber.objects.create(email="gone@example.com", unsubscribed_at=timezone.now())

    def _run(self, action):
        ids = list(NewsletterSubscriber.objects.values_list("pk", flat=True))
        return self.client.post(
            reverse("admin:shop_newslettersubscriber_changelist"),
            {"action": action, "_selected_action": ids},
        )

    def test_changelist_loads(self):
        resp = self.client.get(reverse("admin:shop_newslettersubscriber_changelist"))
        self.assertEqual(resp.status_code, 200)

    def test_export_skips_unsubscribed_and_guards_formulas(self):
        resp = self._run("export_csv")
        self.assertEqual(resp["Content-Type"], "text/csv")
        body = resp.content.decode()
        self.assertTrue(body.startswith("Email,First Name,Source,Signed Up"))
        self.assertIn("keep@example.com,Kim,Newsletter page", body)
        self.assertIn("'=HYPERLINK(1)", body)
        self.assertNotIn("gone@example.com", body)

    def test_mark_unsubscribed(self):
        self._run("mark_unsubscribed")
        self.assertEqual(NewsletterSubscriber.objects.filter(unsubscribed_at__isnull=True).count(), 0)
