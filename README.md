# CRM action for EasyForm

EasyForm action that sends submitted form data to a CRM form endpoint

## Features

- Compatible with Plone 6.0+

## Installation

Add `collective.easyform.crm` to your project's dependencies:

```python
# In your pyproject.toml
dependencies = [
    "collective.easyform.crm",
    # ...
]
```

Then activate the addon in your Plone site's control panel or via GenericSetup.

## Development

### Setup

```bash
# Clone the repository
git clone https://github.com/collective/collective.easyform.crm.git
cd collective.easyform.crm

# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install in development mode
pip install -e ".[test]"
```

### Running Tests

```bash
pytest
```

### Running Tests with Coverage

```bash
pytest --cov=collective.easyform.crm --cov-report=html
```

## License

GPL-2.0-or-later

## Author

MrTango <md@derico.de>
