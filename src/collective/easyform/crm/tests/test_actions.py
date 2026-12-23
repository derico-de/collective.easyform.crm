"""Test the CRM action against a local HTTP server."""

import datetime
import threading
from contextlib import contextmanager
from email import message_from_bytes
from http.server import BaseHTTPRequestHandler
from http.server import HTTPServer

import pytest
import transaction
from plone import api
from plone.app.testing import setRoles
from plone.app.testing import SITE_OWNER_NAME
from plone.app.testing import SITE_OWNER_PASSWORD
from plone.app.testing import TEST_USER_ID
from plone.namedfile.file import NamedBlobFile
from plone.supermodel import loadString
from plone.testing.zope import Browser
from zope.component import getUtility
from zope.interface import Invalid

from collective.easyform.api import get_actions
from collective.easyform.api import set_actions
from collective.easyform.crm.interfaces import is_http_url
from collective.easyform.interfaces import IActionFactory


FIELDS_MODEL = """
<model xmlns="http://namespaces.plone.org/supermodel/schema"
       xmlns:easyform="http://namespaces.plone.org/supermodel/easyform">
  <schema>
    <field name="fullname" type="zope.schema.TextLine"><title>Name</title></field>
    <field name="newsletter" type="zope.schema.Bool">
      <title>Newsletter</title><required>False</required>
    </field>
    <field name="birthday" type="zope.schema.Date">
      <title>Birthday</title><required>False</required>
    </field>
    <field name="topics" type="zope.schema.Set">
      <title>Topics</title><required>False</required>
      <value_type type="zope.schema.Choice">
        <values><element>a</element><element>b</element></values>
      </value_type>
    </field>
    <field name="upload" type="plone.namedfile.field.NamedBlobFile">
      <title>Upload</title><required>False</required>
    </field>
    <field name="hint" type="collective.easyform.fields.Label">
      <title>Hint</title><required>False</required>
    </field>
    <field name="captcha" type="collective.easyform.fields.ReCaptcha">
      <title>Captcha</title><required>False</required>
    </field>
  </schema>
</model>
"""

SIMPLE_FIELDS_MODEL = """
<model xmlns="http://namespaces.plone.org/supermodel/schema">
  <schema>
    <field name="fullname" type="zope.schema.TextLine"><title>Name</title></field>
  </schema>
</model>
"""

ACTIONS_MODEL = """
<model xmlns="http://namespaces.plone.org/supermodel/schema">
  <schema>
    <field name="crm" type="collective.easyform.crm.actions.CRMAction">
      <title>CRM</title>
      {url}
    </field>
  </schema>
</model>
"""


def received_data(received):
    """Return the (name, value) pairs of a recorded multipart/form-data request."""
    header = f"Content-Type: {received['content_type']}\r\n\r\n".encode()
    message = message_from_bytes(header + received["body"])
    assert message.get_content_type() == "multipart/form-data"
    assert message.is_multipart()
    parts = message.get_payload()
    # A file name would make the CRM treat the value as an uploaded file.
    assert all(part.get_filename() is None for part in parts)
    return [
        (
            part.get_param("name", header="Content-Disposition"),
            part.get_payload(decode=True).decode("utf-8"),
        )
        for part in parts
    ]


class CRMServer(HTTPServer):
    """Record all requests and answer them with a configurable status."""

    def __init__(self):
        super().__init__(("127.0.0.1", 0), CRMRequestHandler)
        self.status = 200
        self.received = []

    def url(self, path):
        return f"http://127.0.0.1:{self.server_port}{path}"


class CRMRequestHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.received.append({
            "method": self.command,
            "path": self.path,
            "content_type": self.headers["Content-Type"],
            "body": body,
        })
        self.send_response(self.server.status)
        if 300 <= self.server.status < 400:
            self.send_header("Location", self.server.url("/moved"))
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_GET = do_POST

    def log_message(self, *args):
        pass


@pytest.fixture
def crm():
    server = CRMServer()
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
    thread.start()
    yield server
    server.shutdown()
    thread.join()
    server.server_close()


def create_form(portal, form_id, url, fields_model=FIELDS_MODEL):
    form = api.content.create(portal, "EasyForm", form_id, title=form_id)
    form.fields_model = fields_model
    form.actions_model = ACTIONS_MODEL.format(
        url=f"<form_action_url>{url}</form_action_url>" if url else ""
    )
    return form


def submit(form, data):
    return get_actions(form)["crm"].onSuccess(data, form.REQUEST)


class TestCRMAction:
    @pytest.fixture(autouse=True)
    def _setup(self, integration):
        self.portal = integration["portal"]
        setRoles(self.portal, TEST_USER_ID, ["Manager"])

    def test_sends_multipart_data(self, crm):
        form = create_form(self.portal, "form", crm.url("/lead?campaign=1"))
        result = submit(
            form,
            {
                "topics": ["a", "b"],
                "fullname": "Jörg & Söhne",
                "newsletter": True,
                "birthday": datetime.date(2026, 1, 31),
            },
        )
        assert result is None
        (received,) = crm.received
        assert received["method"] == "POST"
        assert received["path"] == "/lead?campaign=1"
        assert received["content_type"].startswith("multipart/form-data; boundary=")
        assert received_data(received) == [
            ("fullname", "Jörg & Söhne"),
            ("newsletter", "true"),
            ("birthday", "2026-01-31"),
            ("topics", "a"),
            ("topics", "b"),
        ]

    def test_empty_values_are_sent(self, crm):
        form = create_form(self.portal, "form", crm.url("/"))
        submit(form, {"fullname": "Jo", "newsletter": False, "birthday": None})
        assert received_data(crm.received[0]) == [
            ("fullname", "Jo"),
            ("newsletter", "false"),
            ("birthday", ""),
        ]

    def test_files_labels_and_captchas_are_not_sent(self, crm):
        form = create_form(self.portal, "form", crm.url("/"))
        upload = NamedBlobFile(b"content", filename="a.txt")
        submit(form, {"fullname": "Jo", "upload": upload, "hint": None, "captcha": "x"})
        assert received_data(crm.received[0]) == [("fullname", "Jo")]

    def test_each_form_uses_its_own_url(self, crm):
        first = create_form(self.portal, "first", crm.url("/first"))
        second = create_form(self.portal, "second", crm.url("/second"))
        submit(first, {"fullname": "One"})
        submit(second, {"fullname": "Two"})
        assert [(r["path"], received_data(r)) for r in crm.received] == [
            ("/first", [("fullname", "One")]),
            ("/second", [("fullname", "Two")]),
        ]

    @pytest.mark.parametrize("status", [200, 204, 302, 303])
    def test_accepted_statuses(self, crm, status):
        crm.status = status
        form = create_form(self.portal, "form", crm.url("/"))
        assert submit(form, {"fullname": "Jo"}) is None
        assert len(crm.received) == 1

    @pytest.mark.parametrize("status", [301, 307, 308, 400, 500])
    def test_rejected_statuses(self, crm, status, caplog):
        crm.status = status
        form = create_form(self.portal, "form", crm.url("/"))
        assert "FORM_ERROR_MARKER" in submit(form, {"fullname": "Secret Name"})
        assert len(crm.received) == 1
        assert str(status) in caplog.text
        assert "Secret Name" not in caplog.text

    def test_unreachable_crm(self, crm):
        form = create_form(self.portal, "form", crm.url("/"))
        crm.server_close()
        assert "FORM_ERROR_MARKER" in submit(form, {"fullname": "Jo"})

    def test_missing_url(self):
        form = create_form(self.portal, "form", None)
        assert "FORM_ERROR_MARKER" in submit(form, {"fullname": "Jo"})

    def test_url_survives_serialization(self):
        form = create_form(self.portal, "form", "https://crm.example.com/lead?a=1")
        set_actions(form, get_actions(form))
        schema = loadString(form.actions_model).schema
        assert schema["crm"].form_action_url == "https://crm.example.com/lead?a=1"

    @pytest.mark.parametrize(
        "role,available",
        [("Manager", True), ("Site Administrator", True), ("Owner", False), ("Editor", False)],
    )
    def test_factory_permission(self, role, available):
        setRoles(self.portal, TEST_USER_ID, [role])
        factory = getUtility(IActionFactory, "collective.easyform.crm.actions.CRMAction")
        assert factory.available(self.portal) is available


@pytest.mark.parametrize("url", ["http://localhost:8000/x", "https://crm.example.com/lead?a=1"])
def test_valid_urls(url):
    assert is_http_url(url)


@pytest.mark.parametrize(
    "url", ["ftp://example.com", "file:///etc/passwd", "javascript:x", "https:///x", "http://[x"]
)
def test_invalid_urls(url):
    with pytest.raises(Invalid):
        is_http_url(url)


class TestBrowser:
    @pytest.fixture(autouse=True)
    def _setup(self, functional):
        self.app = functional["app"]
        self.portal = functional["portal"]
        setRoles(self.portal, TEST_USER_ID, ["Manager"])

    @contextmanager
    def browser(self, login=False):
        browser = Browser(self.app)
        browser.handleErrors = False
        if login:
            browser.addHeader("Authorization", f"Basic {SITE_OWNER_NAME}:{SITE_OWNER_PASSWORD}")
        yield browser

    def published_form(self, url):
        form = create_form(self.portal, "form", url, SIMPLE_FIELDS_MODEL)
        form.CSRFProtection = False
        form.thankstitle = "Thanks a lot"
        api.content.transition(form, "publish")
        transaction.commit()
        return form

    def test_visitor_submits_form(self, crm):
        form = self.published_form(crm.url("/lead"))
        with self.browser() as browser:
            browser.open(form.absolute_url())
            browser.getControl(name="form.widgets.fullname").value = "Jörg"
            browser.getControl(name="form.buttons.submit").click()
            assert "Thanks a lot" in browser.contents
        assert [received_data(r) for r in crm.received] == [[("fullname", "Jörg")]]

    def test_visitor_sees_error(self, crm):
        crm.status = 500
        form = self.published_form(crm.url("/lead"))
        with self.browser() as browser:
            browser.open(form.absolute_url())
            browser.getControl(name="form.widgets.fullname").value = "Jo"
            browser.getControl(name="form.buttons.submit").click()
            assert "Your data could not be submitted" in browser.contents
            assert "Thanks a lot" not in browser.contents

    def test_manager_adds_and_configures_action(self):
        form = self.published_form("https://crm.example.com/old")
        with self.browser(login=True) as browser:
            browser.open(form.absolute_url() + "/actions/@@add-action")
            browser.getControl("Title").value = "Second CRM"
            browser.getControl("Short Name").value = "second"
            browser.getControl("Action type").getControl("Send to CRM").selected = True
            browser.getControl("Add").click()
            browser.open(form.absolute_url() + "/actions/second")
            url = browser.getControl("Form action URL")
            url.value = "ftp://crm.example.com"
            browser.getControl("Save").click()
            assert "Please enter an absolute URL" in browser.contents
            browser.getControl("Form action URL").value = "https://crm.example.com/new"
            browser.getControl("Save").click()
        transaction.begin()
        actions = get_actions(form)
        assert actions["crm"].form_action_url == "https://crm.example.com/old"
        assert actions["second"].form_action_url == "https://crm.example.com/new"
