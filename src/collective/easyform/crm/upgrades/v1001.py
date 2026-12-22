"""Add permission to manage CRM actions."""
import logging

from .base import reload_gs_profile

logger = logging.getLogger(__name__)


def upgrade(context):
    """Reimport the rolemap

    Upgrade from profile version 1000 to 1001.
    """
    logger.info("Running upgrade step: Add permission to manage CRM actions")
    reload_gs_profile(context)
