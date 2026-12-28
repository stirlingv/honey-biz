# Newsletter signup

The site collects the email list; a mailing service sends the newsletter.

## Where people sign up

- **Signup box above the footer on every page** (`templates/shop/_newsletter_signup.html`,
  rendered by `{% newsletter_signup %}` from `shop/templatetags/newsletter_tags.py`).
  Pages that override `{% block newsletter_band %}` with nothing hide it (the
  newsletter pages themselves).
- **`/newsletter/` page** (`newsletter_signup` view): email plus optional first name.
  Linkable from the Google Business Profile, Instagram, a market sign, etc.
- **Order form checkbox** "Email me about new gift jars…" (`OrderForm.newsletter_opt_in`),
  unchecked by default. It is not stored on the `Order`.

All signups go through `shop/services/newsletter.py:subscribe()`:

- Addresses are lowercased; one row per address (`NewsletterSubscriber.email` is unique).
- Signing up again while subscribed changes nothing and posts nothing. Signing up
  after unsubscribing re-activates the row.
- The thank-you page is the same either way, so the form can't be used to check
  who is on the list.
- Spam protection is the same honeypot + timing trap as every other form
  (`AntiSpamMixin`). There is no CAPTCHA.

## Slack

A new signup from the box or the page posts one short line to the orders channel
("📬 Newsletter signup: … N on the list now"). Visitor-typed text is escaped
(`slack_escape`). The message isn't linked to a record, so reactions on it do
nothing. Order-form opt-ins don't post, since the order alert just went out.

## Unsubscribing

- Every subscriber has a signed unsubscribe link:
  `newsletter.unsubscribe_path(email)` → `/newsletter/unsubscribe/<token>/`.
  The token is the address signed with `SECRET_KEY` (no expiry). Opening the link
  only asks to confirm; the button POSTs. Changing `SECRET_KEY` breaks old links.
- Unsubscribed people keep their row with `unsubscribed_at` set, so they are never
  exported again.
- In the admin: **Newsletter Subscribers → select → "Mark selected as unsubscribed"**
  for anyone who replies "remove me".

## Sending (not built into the site)

The site does not send bulk email. Default plan:

1. Admin → **Newsletter Subscribers** → select all → **"Export subscribed to CSV"**.
   Columns: Email, First Name, Source, Signed Up. Unsubscribed people are left out;
   formula-looking names are made safe for spreadsheets.
2. Import the CSV into a mailing service. Free tiers checked Dec 2026:
   MailerLite Free (up to 250 active subscribers, 2,500 emails a month, MailerLite
   logo in the footer) or Mailchimp Free (250 contacts, 500 emails a month).
3. Send from there. The service adds its own unsubscribe link and mailing address
   footer (both required by CAN-SPAM) and tracks its own unsubscribes; it won't
   re-add someone who unsubscribed there when you import again.

Before each send, export again and import only the new rows (sort by Signed Up).

Don't send the newsletter from a personal Gmail with everyone in BCC: there is no
unsubscribe handling, and Gmail may flag the account.

### Later options

- **Push signups to the mailing service automatically** with its API: needs an
  account and an API key in a Render env var. Then the service can also do double
  opt-in (a "confirm your email" message) for site signups.
- **Double opt-in from the site itself**: needs working SMTP on Render
  (`EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD`) and a confirmation email + link.
  Not built now because the site has no confirmed outbound mail setup.

Tests: `shop/tests/test_newsletter.py`.
