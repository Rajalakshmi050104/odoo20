# -*- coding: utf-8 -*-
###############################################################################
#
# Cybrosys Technologies Pvt. Ltd.
#
# Copyright (C) 2025-TODAY Cybrosys Technologies(<https://www.cybrosys.com>)
# Author: Rajalakshmi S (odoo@cybrosys.com)
#
# You can modify it under the terms of the GNU LESSER
# GENERAL PUBLIC LICENSE (LGPL v3), Version 3.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU LESSER GENERAL PUBLIC LICENSE (LGPL v3) for more details.
#
# You should have received a copy of the GNU LESSER GENERAL PUBLIC LICENSE
# (LGPL v3) along with this program.
# If not, see <http://www.gnu.org/licenses/>.
#
###############################################################################
import logging

from odoo import fields, models

_logger = logging.getLogger(__name__)


class GoogleDriveAttachment(models.Model):
    """Model tracking Google Drive attachment sync status and thumbnails."""
    _name = 'google.drive.attachment'
    _description = 'Google Drive Attachment'
    _rec_name = 'attachment_id'

    attachment_id = fields.Many2one(
        comodel_name='ir.attachment',
        ondelete='cascade',
    )
    google_file_id = fields.Char()
    google_file_url = fields.Char()
    state = fields.Selection(
        selection=[
            ("pending", "Pending"),
            ("synced", "Synced"),
            ("failed", "Failed"),
        ],
        default="pending",
    )
    thumbnail_url = fields.Char()
    thumbnail_data = fields.Binary(attachment=True)

    def action_download_from_google(self):
        """Download file content from Google Drive and trigger browser file download."""
        self.ensure_one()
        if not self.google_file_id or not self.attachment_id:
            return False
        return self.attachment_id.action_download_from_google()
