"""The newsletter signup box shown above the footer on every page."""

from django import template

from shop.forms import NewsletterSignupForm

register = template.Library()


@register.inclusion_tag('shop/_newsletter_signup.html', takes_context=True)
def newsletter_signup(context):
    return {
        'form': NewsletterSignupForm(initial={'source': 'footer'}, auto_id='newsletter_%s'),
        'csrf_token': context.get('csrf_token'),
    }
