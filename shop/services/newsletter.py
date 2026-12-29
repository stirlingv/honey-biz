"""Newsletter signup list.

The site collects who wants the family's newsletter (signup box on every page,
the /newsletter/ page, and an opt-in checkbox on the order form). Sending is
done from a mailing service the family imports the list into; see
``docs/newsletter.md``.
"""

from django.core import signing
from django.urls import reverse
from django.utils import timezone

from shop.models import NewsletterSubscriber

from . import notifications

# Unsubscribe links carry the address signed with SECRET_KEY, so nobody can
# unsubscribe someone else by guessing. No expiry: a link in an old newsletter
# must keep working.
_UNSUBSCRIBE_SALT = 'shop.newsletter.unsubscribe'


def subscribe(email, first_name='', source='footer', notify=True):
    """Add (or re-add) an address to the list.

    Returns ``(subscriber, changed)``. ``changed`` is False when the address
    was already subscribed, so repeat submissions don't spam Slack. A person
    who had unsubscribed and signs up again is re-activated.
    """
    email = (email or '').strip().lower()
    first_name = (first_name or '').strip()
    subscriber, created = NewsletterSubscriber.objects.get_or_create(
        email=email,
        defaults={'first_name': first_name, 'source': source},
    )
    resubscribed = False
    if not created:
        update_fields = []
        if subscriber.unsubscribed_at is not None:
            subscriber.unsubscribed_at = None
            update_fields.append('unsubscribed_at')
            resubscribed = True
        if first_name and not subscriber.first_name:
            subscriber.first_name = first_name
            update_fields.append('first_name')
        if update_fields:
            subscriber.save(update_fields=update_fields)

    changed = created or resubscribed
    if changed and notify:
        notifications.notify_new_newsletter_subscriber(subscriber, resubscribed=resubscribed)
    return subscriber, changed


def unsubscribe_token(email):
    return signing.dumps(email.strip().lower(), salt=_UNSUBSCRIBE_SALT)


def email_from_token(token):
    """The address a token was made for, or None if it is not a valid token."""
    try:
        return signing.loads(token, salt=_UNSUBSCRIBE_SALT)
    except signing.BadSignature:
        return None


def unsubscribe_path(email):
    return reverse('newsletter_unsubscribe', args=[unsubscribe_token(email)])


def unsubscribe(email):
    """Mark the address unsubscribed. Returns True if it was on the list."""
    updated = NewsletterSubscriber.objects.filter(
        email=email.strip().lower(), unsubscribed_at__isnull=True,
    ).update(unsubscribed_at=timezone.now())
    return bool(updated)
