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
import base64
import binascii
import json
import logging
import requests
from werkzeug.exceptions import Forbidden

from odoo import http
from odoo.exceptions import AccessError, UserError
from odoo.http import Controller, request, Response
from odoo.tools import consteq

_logger = logging.getLogger(__name__)


class GoogleDriveController(Controller):
    """HTTP Controllers for handling OAuth callback and thumbnail proxying."""

    @http.route('/google_drive/oauth/callback', type='http', auth='user')
    def oauth_callback(self, code=None, state=None, error=None, **kwargs):
        """OAuth 2.0 redirect callback endpoint.

        Receives authorization code from Google OAuth 2.0 authorization server
        and exchanges it for access & refresh tokens.
        """
        if not request.env.user.has_group('base.group_system'):
            _logger.error("Google Drive OAuth: Non-system user attempting callback.")
            raise Forbidden()

        if error:
            return request.make_response(f"OAuth Error: {error}")
        if not code:
            return request.make_response("Authorization code missing.")
        if not state:
            return request.make_response("State parameter missing.")

        try:
            state_data = json.loads(state)
            account_id = int(state_data.get('id', 0))
            csrf_token = state_data.get('csrf_token')
        except (ValueError, TypeError, json.JSONDecodeError):
            return request.make_response("Invalid State parameter.")

        account = request.env["google.drive.account"].browse(account_id)
        if not account.exists():
            return request.make_response("Invalid Google Drive Account record ID.")

        if not csrf_token or not consteq(csrf_token, account._get_csrf_token()):
            _logger.error("Google Drive OAuth: CSRF token mismatch.")
            raise Forbidden()

        try:
            account.exchange_authorization_code(code)
        except (UserError, requests.exceptions.RequestException) as e:
            _logger.exception("Error during Google Drive OAuth exchange: %s", e)
            return request.make_response(f"Token exchange error: {e}")

        return request.redirect(f"/web#id={account.id}&model=google.drive.account&view_type=form")

    @http.route('/google_drive/thumbnail/<int:record_id>', type='http', auth='user')
    def google_drive_thumbnail(self, record_id, **kwargs):
        """Server-side proxy for streaming Google Drive file thumbnails safely.

        Fetches the thumbnail image using local binary data or active OAuth credentials
        and returns it to the user browser session with caching headers.
        """
        record = request.env['google.drive.attachment'].browse(record_id).exists()
        if not record:
            return request.not_found()

        try:
            record.check_access('read')
            if record.attachment_id:
                record.attachment_id.check_access('read')
        except AccessError:
            _logger.warning("Access denied to thumbnail for record %s by user %s", record_id, request.env.user.id)
            raise Forbidden()

        if record.thumbnail_data:
            try:
                raw_data = base64.b64decode(record.thumbnail_data)
                return Response(
                    raw_data,
                    status=200,
                    content_type='image/png',
                    headers={'Cache-Control': 'private, max-age=3600'}
                )
            except (binascii.Error, ValueError) as e:
                _logger.warning("Could not decode thumbnail_data for record %s: %s", record_id, e)

        if record.thumbnail_url:
            account = request.env['google.drive.account'].sudo().search(
                [('state', '=', 'connected')], limit=1
            )
            if account:
                try:
                    headers = account._get_headers()
                    resp = requests.get(
                        record.thumbnail_url,
                        headers=headers,
                        timeout=15,
                        allow_redirects=True,
                    )
                    if resp.status_code == 200 and resp.content:
                        content_type = resp.headers.get('Content-Type', 'image/jpeg')
                        return Response(
                            resp.content,
                            status=200,
                            content_type=content_type,
                            headers={'Cache-Control': 'private, max-age=3600'}
                        )
                except requests.exceptions.RequestException as exc:
                    _logger.warning("Failed to proxy Google Drive thumbnail for record %s: %s", record_id, exc)

        placeholder = base64.b64decode(
            'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII='
        )
        return Response(placeholder, status=200, content_type='image/png')
