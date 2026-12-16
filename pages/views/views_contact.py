import logging
from django.shortcuts import render
from django.contrib import messages
from django.core.cache import cache
from django.conf import settings
from django.utils.translation import gettext as _
from pages import alerts
from pages.ip import get_client_ip
from .common import get_common_context

logger = logging.getLogger(__name__)


def _get_client_ip(request):
    ip, _ = get_client_ip(request)
    return ip or '0.0.0.0'


def _is_rate_limited(request):
    window = getattr(settings, 'CONTACT_RATE_WINDOW', 600)
    limit = getattr(settings, 'CONTACT_RATE_LIMIT', 3)
    ip = _get_client_ip(request)
    session_key = request.session.session_key or 'anon'
    key = f'contact_rate:{ip}:{session_key}'
    try:
        count = cache.get(key) or 0
        if count >= limit:
            return True
        cache.set(key, count + 1, timeout=window)
    except Exception:
        # Fail CLOSED (#13): if the rate limit cannot be checked, deny the
        # request. Spam protection must not depend on cache availability.
        logger.warning('Rate limit cache unavailable — denying request (fail closed)', exc_info=True)
        return True
    return False


def _send_contact_notification(contact_msg, source_page=''):
    """Send the lead email. Returns ``True`` only when it was actually delivered.

    Every ``False`` return is a *lost lead* on the ephemeral /tmp DB, so both
    failure branches report to ``pages.alerts`` (structured log + streak
    counter + one operator alert at the threshold). ``source_page`` is the
    path of the form that produced the submission (never the query string:
    it can carry a product name but must stay free of anything PII-like).
    """
    notify_to = getattr(settings, 'CONTACT_NOTIFY_EMAIL', '')
    if not notify_to:
        if getattr(settings, 'IS_VERCEL', False):
            logger.error(
                'CONTACT_NOTIFY_EMAIL is not set on Vercel — contact submissions are '
                'saved to the ephemeral /tmp SQLite DB and will be LOST on redeploy. '
                'Configure CONTACT_NOTIFY_EMAIL + SMTP, or point DATABASE_URL at a '
                'persistent DB (Neon/Supabase).'
            )
        alerts.record_delivery_failure(
            source_page=source_page,
            product_name=contact_msg.subject,
            reason='notify_email_unset',
            email=contact_msg.email,
        )
        return False
    _about = (contact_msg.subject or '').strip()
    subject = (f'[Contact] {_about} - message from {contact_msg.name}'
               if _about else f'[Contact] New message from {contact_msg.name}')
    body_lines = [
        f'Name:    {contact_msg.name}',
        f'Email:   {contact_msg.email}',
        f'Phone:   {contact_msg.phone or "(not provided)"}',
        f'Product: {contact_msg.subject or "(not provided)"}',
        '',
        'Message:',
        contact_msg.message,
        '',
        f'Submitted at: {contact_msg.created_at:%Y-%m-%d %H:%M:%S}',
        f'Reply URL:    mailto:{contact_msg.email}',
    ]
    try:
        from django.core.mail import send_mail
        send_mail(
            subject=subject,
            message='\n'.join(body_lines),
            from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@solarone.com'),
            recipient_list=[notify_to],
            fail_silently=False,
        )
        alerts.record_delivery_success()
        return True
    except Exception as exc:
        logger.warning('Failed to send contact notification email', exc_info=True)
        # Reason is the exception TYPE only: SMTP messages can echo the
        # recipient address back into the log line.
        alerts.record_delivery_failure(
            source_page=source_page,
            product_name=contact_msg.subject,
            reason=type(exc).__name__,
            email=contact_msg.email,
        )
        return False


def contact(request):
    context = get_common_context()

    prefill_product = request.GET.get('product', '').strip()
    prefill_product_name = request.GET.get('product_name', '').strip()
    prefill_ref = request.GET.get('ref', '').strip()

    if prefill_product:
        context['prefill_product'] = prefill_product
        context['prefill_product_name'] = prefill_product_name
        context['prefill_ref'] = prefill_ref

    if request.method == 'POST':
        # Honeypot (#15): hidden field humans never fill in. If it arrives
        # filled, the submitter is a bot — silently drop the submission
        # but pretend success so bots don't probe further.
        # Analytics: this branch sets neither contact_submitted_success nor
        # contact_error_type, so neither GA4 contact event fires for a bot.
        if request.POST.get('company_website', '').strip():
            logger.info('Contact honeypot triggered — submission dropped (ip=%s)', _get_client_ip(request))
            messages.success(request, _('Your message has been sent successfully!'))
            return render(request, 'contact.html', context)

        if _is_rate_limited(request):
            # Drives the contact_submit_failure GA4 event (failure_type enum).
            context['contact_error_type'] = 'rate_limited'
            messages.error(
                request,
                _('Too many messages submitted recently. Please wait a few minutes before trying again.')
            )
            return render(request, 'contact.html', context)

        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        message = request.POST.get('message', '').strip()
        product_name = request.POST.get('product_name', '').strip()
        if name and email and message:
            try:
                from pages.models import ContactMessage
                contact_msg = ContactMessage.objects.create(
                    name=name, email=email, phone=phone, message=message,
                    subject=product_name,
                )
                notify_ok = _send_contact_notification(
                    contact_msg, source_page=request.path)
                if notify_ok:
                    messages.success(request, _('Your message has been sent successfully!'))
                    context['contact_submitted_success'] = True
                elif getattr(settings, 'IS_RUNTIME', False):
                    # Ephemeral /tmp DB + no email delivery => submission will be
                    # lost on the next redeploy. Be honest with the user instead of
                    # claiming success (incident 2026-09-13).
                    logger.error('Contact submission saved but NOT delivered (no notify email, ephemeral DB).')
                    context['contact_error_type'] = 'delivery'
                    messages.error(
                        request,
                        _('We could not deliver your message right now. '
                          'Please try again later or email us directly using the address on this site.'),
                    )
                else:
                    messages.success(request, _('Your message has been sent successfully!'))
                    context['contact_submitted_success'] = True
            except Exception:
                logger.warning('Failed to save contact message', exc_info=True)
                # The lead was neither stored durably nor mailed — same bucket as
                # a failed delivery for the contact_submit_failure event.
                context['contact_error_type'] = 'delivery'
                messages.error(request, _('Sorry, we could not save your message. Please try again.'))
        else:
            # Server-side validation mirror of the form's `required` attributes
            # (a client that skips them still reaches here). Reported as
            # failure_type=validation, not as a success.
            context['contact_error_type'] = 'validation'
            # The branch used to re-render with an empty status region, so a
            # no-JS / scripted POST looked like "submit did nothing". Name the
            # missing fields in the page's existing status area (server-rendered,
            # no JS): the labels are the form's own msgids, so the visitor sees
            # exactly which required field still needs input.
            missing = [
                label for value, label in (
                    (name, _('Name *')),
                    (email, _('Email *')),
                    (message, _('Message *')),
                ) if not value
            ]
            messages.error(
                request,
                _('Please fill in the required fields: %(fields)s.')
                % {'fields': ', '.join(missing)},
            )
    return render(request, 'contact.html', context)