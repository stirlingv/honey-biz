"""Smoke tests: every public page renders without error."""

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from shop.models import Order, Product


class StaticPageSmokeTests(TestCase):
    def test_simple_get_pages_return_200(self):
        names = [
            "home", "about", "products", "order_honey", "order_success",
            "nuke_request", "nuke_success",
            "pollination_services", "pollination_success",
            "bee_removal", "bee_removal_success",
            "callback_request", "callback_success",
            "privacy_policy", "terms_of_service",
        ]
        for name in names:
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_home_shows_category_tiles_linking_to_shop(self):
        resp = self.client.get(reverse("home"))
        self.assertEqual(resp.status_code, 200)
        for label in ["Honey by the Jar", "Honeycomb", "Favor Jars"]:
            self.assertContains(resp, label)
        self.assertContains(resp, f'href="{reverse("products")}"')

    def test_home_hero_photo_also_renders_inline_for_mobile(self):
        # The wide market-stand photo is a full-bleed background on desktop but
        # is also rendered as a framed <img> (shown on mobile via CSS) so phones
        # get the whole photo instead of an awkward vertical crop.
        resp = self.client.get(reverse("home"))
        self.assertContains(resp, 'class="hero-photo-inline"')
        self.assertContains(resp, "images/live_photos/hero-honey-stand.jpg")

    def test_product_cards_offer_order_now_and_learn_more(self):
        # Seeded honey products give each card a primary order link and a
        # secondary details link.
        resp = self.client.get(reverse("products"))
        self.assertContains(resp, "Order Now")
        self.assertContains(resp, "Learn More")
        self.assertContains(resp, f'{reverse("order_honey")}?product=')

    def test_header_order_cta_routes_to_catalog(self):
        # The header "Order Now" sends cold-start visitors to the catalog (where
        # products have context + images) rather than a bare product picker.
        resp = self.client.get(reverse("home"))
        self.assertContains(resp, f'href="{reverse("products")}" class="btn-order"')

    def test_robots_txt(self):
        resp = self.client.get("/robots.txt")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "text/plain")
        self.assertIn("Sitemap:", resp.content.decode())

    def test_sitemap_xml(self):
        resp = self.client.get(reverse("sitemap"))
        self.assertEqual(resp.status_code, 200)

    def test_og_image_is_absolute_url(self):
        """Open Graph requires an absolute og:image URL or Facebook rejects it.

        The default is a real photo (the market-stand hero), not the app icon,
        so shared links get a proper preview image.
        """
        resp = self.client.get(reverse("home"))
        html = resp.content.decode()
        self.assertIn(
            '<meta property="og:image" content="http://testserver'
            '/static/images/live_photos/hero-honey-stand.jpg">',
            html,
        )

    def test_og_url_is_absolute_url(self):
        """og:url should be the absolute URL of the current page."""
        resp = self.client.get(reverse("home"))
        self.assertIn(
            '<meta property="og:url" content="http://testserver/">',
            resp.content.decode(),
        )


class DynamicPageSmokeTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(
            name="Test Honey", description="d", price=Decimal("10.00"), size="Pint",
        )
        self.order = Order.objects.create(
            first_name="A", last_name="B", email="a@b.com", phone="(850) 555-1234",
            address="1 St", city="Tallahassee", state="FL", zip_code="32301",
            product=self.product, quantity=1, total_price=Decimal("10.00"), status="pending",
        )

    def test_product_detail_renders(self):
        resp = self.client.get(reverse("product_detail", args=[self.product.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Test Honey")

    def test_missing_product_returns_404(self):
        self.assertEqual(self.client.get(reverse("product_detail", args=[999999])).status_code, 404)

    def test_order_details_are_not_public_by_order_number(self):
        # Order numbers count up, so a page keyed only by order number would let
        # anyone read every customer's name, address, email and phone. No such
        # page may exist.
        resp = self.client.get(f"/order/{self.order.pk}/status/")
        self.assertEqual(resp.status_code, 404)
        self.assertNotContains(resp, self.order.email, status_code=404)
