# coding: utf-8
# Part of Odoo. See LICENSE file for full copyright and licensing details.
import json
import logging
import pprint

from odoo import fields, models, api, _
from odoo.exceptions import ValidationError

from odoo.http import request
from . import yallapaypos_client

_logger = logging.getLogger(__name__)

class PosPaymentMethod(models.Model):
    _inherit = 'pos.payment.method'

    def _get_payment_terminal_selection(self):
        return super(PosPaymentMethod, self)._get_payment_terminal_selection() + [('pos_yallapay', 'YallaPay Payment Gateway')]

    pos_yallapay_api_key = fields.Char(string="API Key", help='As provided on YallaPay dashboard', copy=False)
    pos_yallapay_test_mode = fields.Boolean(string="Test Mode", help='Run transactions in the test environment.')
    pos_yallapay_terminal_identifier = fields.Char(string="Terminal ID", help='Terminal identifier, if applicable', copy=False)
    pos_yallapay_latest_response = fields.Char(help='Technical field used to buffer the latest asynchronous notification from YallaPay.', copy=False, groups='base.group_erp_manager')

    yallapay_invoice_id = ''
    yallapayPosClient = yallapaypos_client.YallapayPosClient

    def get_current_yallapay_payment_method(self):
        return request.env['pos.payment.method'].sudo().search(
            [
                ('use_payment_terminal', '=', 'pos_yallapay')
            ], limit=1)
    
    def get_yallapay_payment_method_by_id(self, payment_method_id):
        return request.env['pos.payment.method'].sudo().search(
            [
                ('id', '=', payment_method_id),
                ('use_payment_terminal', '=', 'pos_yallapay')
            ], limit=1)

    @api.constrains('pos_yallapay_terminal_identifier')
    def _check_pos_yallapay_terminal_identifier(self):
        for payment_method in self:
            if not payment_method.pos_yallapay_terminal_identifier:
                continue
            existing_payment_method = self.search([('id', '!=', payment_method.id),
                                                   ('pos_yallapay_terminal_identifier', '=', payment_method.pos_yallapay_terminal_identifier)],
                                                  limit=1)
            if existing_payment_method:
                raise ValidationError(_('Terminal %s is already used on payment method %s.')
                                      % (payment_method.pos_yallapay_terminal_identifier, existing_payment_method.display_name))

    def _is_write_forbidden(self, fields):
        whitelisted_fields = set(['pos_yallapay_latest_response', 'pos_yallapay_terminal_identifier'])
        return super(PosPaymentMethod, self)._is_write_forbidden(fields - whitelisted_fields)

    @api.model
    def get_latest_pos_yallapay_status(self, second, data):
        payment_method = self.get_yallapay_payment_method_by_id(data['payment_method_id'])

        latest_response = payment_method.sudo().pos_yallapay_latest_response
        if latest_response:
            try:
                response_data = json.loads(latest_response)
                # Check if this webhook notification matches the transaction we are currently waiting for
                webhook_ref = response_data.get('clientReferenceId') or response_data.get('reference') or response_data.get('orderId')
                if webhook_ref == data['yallapay_invoice_id']:
                    # It's a match! Clear it out so we don't process it twice
                    payment_method.sudo().pos_yallapay_latest_response = ''
                    return { 'response': response_data }
            except Exception:
                pass
                
            payment_method.sudo().pos_yallapay_latest_response = ''

        # If no webhook matched, poll the status natively from YallaPay API
        invoice = self.yallapayPosClient.getPaymentStatus(
            self.yallapayPosClient,
            payment_method,
            data['yallapay_invoice_id']
        )
        return { 'response': invoice }
    
    @api.model
    def delete_payment(self, second, data):

        payment_method = self.get_yallapay_payment_method_by_id(data['payment_method_id'])

        invoice = self.yallapayPosClient.deletePaymentRequest(
            self.yallapayPosClient,
            payment_method,
            data['yallapay_invoice_id']
        )
        return { 'response': invoice }

    @api.model
    def request_payment(self, second, data):
        '''Necessary because YallaPay's endpoints don't have CORS enabled. This is an
        @api.model function to avoid concurrent update errors. YallaPay's
        async endpoint can still take well over a second to complete a
        request. By using @api.model and passing in all data we need from
        the POS we avoid locking the pos_payment_method table. This way we
        avoid concurrent update errors when YallaPay calls us back on
        /yallapay/notification which will need to write on
        pos.payment.method.

        '''
        invoice = self.yallapayPosClient.createPaymentRequest(
            self.yallapayPosClient,
            self.get_yallapay_payment_method_by_id(data['payment_method_id']),
            json.loads(json.dumps(data))
        )
        return invoice

    @api.onchange('use_payment_terminal')
    def _onchange_use_payment_terminal(self):
        super(PosPaymentMethod, self)._onchange_use_payment_terminal()
        if self.use_payment_terminal != 'pos_yallapay':
            self.pos_yallapay_api_key = False
            self.pos_yallapay_terminal_identifier = False
 
