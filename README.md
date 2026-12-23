# collective.easyform.crm

Adds a **Send to CRM** action to
[collective.easyform](https://github.com/collective/collective.easyform). The
action sends the submitted form data to the form action URL of a CRM.

## Usage

1. Install the add-on in the Plone control panel.
2. Open a form and choose *Actions* > *Define form actions*.
3. Add an action of the type *Send to CRM*.
4. Open the settings of the action and enter the *Form action URL*.

The URL is stored per action, so every form can have its own URL. A form can
also have several CRM actions.

Adding the action and changing its URL requires the permission
`collective.easyform.crm: Manage CRM Actions`. Managers and Site Administrators
have it by default.

## What is sent

The Plone server sends a `POST` request with the content type
`multipart/form-data` in UTF-8. There is no field mapping: the
short names of the form fields are the parameter names, and the CRM does the
mapping.

| Value | Sent as |
| --- | --- |
| Yes/No | `true` or `false` |
| Date | `2026-01-31` |
| Date and time | `2026-01-31T14:30:00` |
| Multiple selection | repeated parameter: one `topics` part per value |
| Empty | `phone` part with an empty value |

Server-side fields are sent too, which is useful for constants such as a
campaign ID. Labels, captchas and uploaded files are not sent.

## Errors

The CRM accepts the data by answering with a 2xx status or with a 302 or 303
redirect, for example to a thank-you page. The redirect is not followed.

For any other answer, a connection error or a timeout of 10 seconds, the visitor
sees an error message and the details are logged. The submitted data is not
logged.

EasyForm runs actions in order and stops at the first error. Put the CRM action
first if the following actions, such as a mailer, should only run after the CRM
has accepted the data. Put it after *Save Data* to keep a copy of submissions
that the CRM rejected.

## Installation

Add `collective.easyform.crm` to the dependencies of your project.

`collective.easyform` is a regular Python package, so adding `src` to the Python
path does not make this add-on importable. Install a checkout with
`uv sync` or as an editable path source in `[tool.uv.sources]`.

## Development

```shell
uv sync --extra test
uv run pytest
```

## License

GPL-2.0-or-later
