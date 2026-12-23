"""EasyForm action that forwards submitted data to a CRM."""

from datetime import date
from datetime import datetime
from logging import getLogger

import requests
from plone.supermodel.exportimport import BaseHandler
from zope.interface import implementer
from zope.schema import getFieldsInOrder

from collective.easyform.actions import Action
from collective.easyform.actions import ActionFactory
from collective.easyform.api import get_context
from collective.easyform.api import get_schema
from collective.easyform.api import is_file_data
from collective.easyform.config import FORM_ERROR_MARKER
from collective.easyform.crm.i18n import _
from collective.easyform.crm.interfaces import ICRMAction
from collective.easyform.crm.interfaces import MANAGE_CRM_ACTIONS_PERMISSION
from collective.easyform.interfaces import IHCaptcha
from collective.easyform.interfaces import ILabel
from collective.easyform.interfaces import INorobotCaptcha
from collective.easyform.interfaces import IReCaptcha


logger = getLogger("collective.easyform.crm")

# Seconds to wait for the CRM to connect and between received bytes. The
# visitor's request blocks a Zope worker thread during this time.
TIMEOUT = 10

# Fields that carry no visitor input the CRM could use.
IGNORED_FIELDS = (ILabel, IReCaptcha, IHCaptcha, INorobotCaptcha)


@implementer(ICRMAction)
class CRMAction(Action):
    __doc__ = ICRMAction.__doc__

    def __init__(self, **kw):
        for name, field in ICRMAction.namesAndDescriptions():
            setattr(self, name, kw.pop(name, field.default))
        super().__init__(**kw)

    def serialize(self, field):
        """Return a string that is independent of Python and the site locale.

        Examples: True becomes "true" and date(2026, 1, 31) becomes "2026-01-31".
        """
        if field is None:
            return ""
        if isinstance(field, bool):
            return "true" if field else "false"
        if isinstance(field, (date, datetime)):
            return field.isoformat()
        return super().serialize(field)

    def get_payload(self, fields):
        """Return (name, value) pairs in form order.

        Multiple selections repeat the parameter like a browser does. For
        example, {"topics": ["a", "b"]} is sent as two parts named "topics".
        """
        payload = []
        for name, field in getFieldsInOrder(get_schema(get_context(self))):
            if name not in fields:
                continue
            if any(iface.providedBy(field) for iface in IGNORED_FIELDS):
                continue
            value = fields[name]
            values = value if isinstance(value, (list, tuple, set, frozenset)) else [value]
            for item in values:
                if is_file_data(item):
                    # The action forwards text values only.
                    logger.warning(
                        "CRM action %r does not send the uploaded file of field %r.",
                        self.__name__,
                        name,
                    )
                    continue
                payload.append((name, self.serialize(item)))
        return payload

    def send(self, payload):
        """Post the payload and raise a RequestException if it was not accepted."""
        response = requests.post(
            self.form_action_url,
            # The files argument makes requests send multipart/form-data and set
            # the matching boundary in the header. A file name of None marks the
            # part as a regular form field.
            files=[(name, (None, value)) for name, value in payload],
            timeout=TIMEOUT,
            # Form endpoints often answer with a redirect to a thank-you page.
            # That page is meant for browsers and must not be fetched.
            allow_redirects=False,
            # The body is not used, so do not download it.
            stream=True,
        )
        with response:
            response.raise_for_status()
            # Unlike 302 and 303, these codes mean that the data was not
            # processed and has to be posted to another URL.
            if response.status_code in {301, 307, 308}:
                raise requests.HTTPError(
                    f"{response.status_code} endpoint moved to {response.headers.get('Location')}",
                    response=response,
                )

    def onSuccess(self, fields, request):
        """Send the data and show a form error if the CRM did not accept it."""
        try:
            self.send(self.get_payload(fields))
        except requests.RequestException as error:
            # Do not log the payload, it contains personal data.
            logger.error(
                "CRM action %r of form %s failed: %s",
                self.__name__,
                "/".join(get_context(self).getPhysicalPath()),
                error,
            )
            return {
                FORM_ERROR_MARKER: _(
                    "error_crm_request_failed",
                    default="Your data could not be submitted. Please try again later.",
                )
            }


CRMActionFactory = ActionFactory(
    CRMAction,
    _("label_crm_action", default="Send to CRM"),
    MANAGE_CRM_ACTIONS_PERMISSION,
)

CRMActionHandler = BaseHandler(CRMAction)
