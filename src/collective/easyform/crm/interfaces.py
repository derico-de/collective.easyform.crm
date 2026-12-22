"""Module where all interfaces, events and exceptions live."""

from urllib.parse import urlsplit

from plone.autoform import directives
from zope.interface import Invalid
from zope.publisher.interfaces.browser import IDefaultBrowserLayer
from zope.schema import URI

from collective.easyform.crm.i18n import _
from collective.easyform.interfaces import IAction


MANAGE_CRM_ACTIONS_PERMISSION = "collective.easyform.crm.ManageCRMActions"


class ICollectiveEasyformCrmLayer(IDefaultBrowserLayer):
    """Marker interface that defines a browser layer."""


def is_http_url(value):
    """Accept only absolute http and https URLs."""
    try:
        parts = urlsplit(value)
        valid = parts.scheme in {"http", "https"} and bool(parts.hostname)
    except ValueError:
        valid = False
    if not valid:
        raise Invalid(
            _(
                "error_form_action_url",
                default="Please enter an absolute URL starting with https:// or http://.",
            )
        )
    return True


class ICRMAction(IAction):
    """A form action that sends the submitted data to a CRM form endpoint."""

    directives.write_permission(form_action_url=MANAGE_CRM_ACTIONS_PERMISSION)
    form_action_url = URI(
        title=_("label_form_action_url", default="Form action URL"),
        description=_(
            "help_form_action_url",
            default="The CRM URL that receives the submitted data as a POST request. "
            "The short names of the form fields are used as parameter names.",
        ),
        required=True,
        constraint=is_http_url,
    )
