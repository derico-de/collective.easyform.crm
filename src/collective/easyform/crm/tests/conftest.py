"""Pytest configuration for collective.easyform.crm tests."""
from pytest_plone import fixtures_factory

from collective.easyform.crm.testing import FUNCTIONAL_TESTING
from collective.easyform.crm.testing import INTEGRATION_TESTING


globals().update(
    fixtures_factory(
        (
            (INTEGRATION_TESTING, "integration"),
            (FUNCTIONAL_TESTING, "functional"),
        )
    )
)
