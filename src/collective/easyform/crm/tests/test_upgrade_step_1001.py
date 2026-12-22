"""Tests for upgrade step 1000 -> 1001."""

import pytest
from plone.app.testing import setRoles
from plone.app.testing import TEST_USER_ID


PROFILE = "collective.easyform.crm:default"
PERMISSION = "collective.easyform.crm: Manage CRM Actions"


class TestUpgrade1001:
    """Test upgrade to version 1001."""

    @pytest.fixture(autouse=True)
    def _setup(self, integration):
        self.portal = integration["portal"]
        setRoles(self.portal, TEST_USER_ID, ["Manager"])

    def test_upgrade_sets_permission_roles(self):
        self.portal.manage_permission(PERMISSION, roles=[], acquire=1)
        setup_tool = self.portal.portal_setup
        setup_tool.setLastVersionForProfile(PROFILE, "1000")

        setup_tool.upgradeProfile(PROFILE, dest="1001")

        assert setup_tool.getLastVersionForProfile(PROFILE) == ("1001",)
        roles = {
            role["name"] for role in self.portal.rolesOfPermission(PERMISSION) if role["selected"]
        }
        assert roles == {"Manager", "Site Administrator"}

    def test_upgrade_profile_is_hidden(self):
        view = self.portal.restrictedTraverse("@@prefs_install_products_form")
        addons = view.get_addons()
        assert "collective.easyform.crm" in addons
        assert "collective.easyform.crm.upgrades" not in addons
