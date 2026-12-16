"""Operator alerting for contact-form delivery failures (2026-12-16).

Why this exists: on Vercel the DB is ephemeral (/tmp SQLite, wiped on every
redeploy), so the notification email is the ONLY durable copy of a lead. When
SMTP breaks, ``_send_contact_notification`` returns ``False``, the visitor sees
an honest error — and the lead is gone with nobody at SolarOne aware. This
module turns that silent loss into:

  * one structured ``logger.error`` line per failed delivery, and
  * one operator alert once a *consecutive*-failure streak crosses
    ``CONTACT_ALERT_FAILURE_THRESHOLD`` (default 3).

Channels:
  * ``ALERT_WEBHOOK_URL`` (optional) — JSON POST, 5s timeout. Deliberately NOT
    email: the thing that broke must not be the alarm path.
  * unset => log-only degradation (documented in
    docs/observability-runbook.md).

Privacy: visitor addresses never appear in logs or in the payload — only the
domain and a short SHA-256 prefix (see :func:`email_fingerprint`).

Counter scope: Django's configured cache, which is LocMem on Vercel — one
counter per serverless instance, reset by a cold start. That is enough to
suppress duplicate alerts for one bad streak; it is NOT a distributed failure
detector (same caveat as the admin-login throttle).
"""
import hashlib
import json
import logging
import os
import urllib.request

from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

# Consecutive-failure streak. 24h TTL: a failure last week is not "consecutive".
FAILURE_STREAK_KEY = 'contact_notify_failure_streak'
FAILURE_STREAK_TTL = 86400

ALERT_KIND = 'contact_delivery_failure'


def email_fingerprint(email):
    """Return ``(domain, sha256_prefix)`` for *email* — never the address.

    The domain is what an operator needs to recognise the lead's origin; the
    hash lets two failures for the same sender be correlated without writing
    the address to a third-party log store.
    """
    value = (email or '').strip().lower()
    if '@' not in value:
        return '', ''
    domain = value.rsplit('@', 1)[1]
    return domain, hashlib.sha256(value.encode('utf-8')).hexdigest()[:12]


def _bump_failure_streak():
    """Increment and return the consecutive-failure counter (0 if cache is down)."""
    try:
        streak = (cache.get(FAILURE_STREAK_KEY) or 0) + 1
        cache.set(FAILURE_STREAK_KEY, streak, timeout=FAILURE_STREAK_TTL)
        return streak
    except Exception:
        logger.warning('contact failure counter unavailable (cache error)', exc_info=True)
        return 0


def build_alert_payload(*, streak, threshold, reason, source_page, product_name,
                        email_domain, email_hash):
    """Assemble the alert body. Contains no visitor PII (domain + hash only)."""
    return {
        'kind': ALERT_KIND,
        'streak': streak,
        'threshold': threshold,
        'reason': reason,
        'source_page': source_page or '',
        'product': product_name or '',
        'email_domain': email_domain,
        'email_hash': email_hash,
        # Preview vs production alerts are otherwise indistinguishable.
        'environment': (os.environ.get('VERCEL_ENV')
                        or os.environ.get('DJANGO_ENV') or ''),
        'release': getattr(settings, 'APP_VERSION', ''),
    }


def send_alert(payload):
    """POST *payload* as JSON to ``ALERT_WEBHOOK_URL``.

    Returns ``True`` only when a webhook accepted it. With no webhook
    configured it degrades to a single log line (never raises): alerting is
    best-effort and must not break the request that triggered it.
    """
    url = (getattr(settings, 'ALERT_WEBHOOK_URL', '') or '').strip()
    if not url:
        logger.error(
            'alert.not_sent reason=no_webhook_configured kind=%s '
            '(configure ALERT_WEBHOOK_URL to receive operator alerts)',
            payload.get('kind'))
        return False
    timeout = getattr(settings, 'ALERT_WEBHOOK_TIMEOUT', 5)
    body = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode('utf-8')
    req = urllib.request.Request(
        url,
        data=body,
        method='POST',
        headers={
            'Content-Type': 'application/json; charset=utf-8',
            'User-Agent': 'SolarOne-Alert/1.0',
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            logger.info('alert.delivered kind=%s status=%s',
                        payload.get('kind'), getattr(resp, 'status', '?'))
            return True
    except Exception:
        # A dead webhook must not mask the original SMTP failure.
        logger.warning('alert.webhook_failed kind=%s', payload.get('kind'),
                       exc_info=True)
        return False


def record_delivery_failure(*, source_page, product_name, reason, email):
    """Log one failed delivery, advance the streak, alert once at the threshold.

    *reason* is a short machine-readable string (exception class name, or
    ``notify_email_unset`` when the channel was never configured). Returns the
    new streak length (0 when the cache is unavailable).
    """
    threshold = int(getattr(settings, 'CONTACT_ALERT_FAILURE_THRESHOLD', 3) or 3)
    email_domain, email_hash = email_fingerprint(email)
    streak = _bump_failure_streak()
    logger.error(
        'contact.delivery_failed reason=%s source_page=%s product=%s '
        'email_domain=%s email_hash=%s streak=%s threshold=%s',
        reason or 'unknown', source_page or '-', product_name or '-',
        email_domain or '-', email_hash or '-', streak, threshold,
    )
    # Only the crossing of the threshold alerts: a 12-hour SMTP outage produces
    # one alert per streak, not one per visitor.
    if streak and streak == threshold:
        send_alert(build_alert_payload(
            streak=streak,
            threshold=threshold,
            reason=reason or 'unknown',
            source_page=source_page,
            product_name=product_name,
            email_domain=email_domain,
            email_hash=email_hash,
        ))
    return streak


def record_delivery_success():
    """Clear the streak after a delivered message. Never raises."""
    try:
        if cache.get(FAILURE_STREAK_KEY):
            cache.delete(FAILURE_STREAK_KEY)
    except Exception:
        logger.warning('contact failure counter reset failed (cache error)', exc_info=True)
