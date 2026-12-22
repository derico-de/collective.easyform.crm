"""Add permission to manage CRM actions."""

import logging


logger = logging.getLogger(__name__)


def upgrade(context):
    """Reimport the rolemap to set the default roles of the new permission."""
    logger.info("Running upgrade step: Add permission to manage CRM actions")
    context.runImportStepFromProfile(
        "profile-collective.easyform.crm:default", "rolemap", run_dependencies=False
    )
