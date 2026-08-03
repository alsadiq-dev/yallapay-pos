# -*- coding: utf-8 -*-
import logging
import pprint
from odoo import models, fields, api, _
from . import yallapaypos_client
from . import pos_payment_method
import requests
from odoo.exceptions import UserError

class PosOrder(models.Model):
    _inherit = 'pos.order'

    yallapayPosClient = yallapaypos_client.YallapayPosClient
    posPaymentMethod = pos_payment_method.PosPaymentMethod

    @api.model
    def _payment_fields(self, order, ui_paymentline):
        fields = super(PosOrder, self)._payment_fields(order, ui_paymentline)
        payment = self.env['pos.payment']
        fields.update({
            'yallapay_paymentStatus': ui_paymentline.get('yallapay_paymentStatus'),
            'yallapay_paymentId': ui_paymentline.get('yallapay_paymentId'),
            'yallapay_paymentRequestId': ui_paymentline.get('yallapay_paymentRequestId'),
            'yallapay_paymentAmount': ui_paymentline.get('yallapay_paymentAmount'),
            'yallapay_paymentCurrency': ui_paymentline.get('yallapay_paymentCurrency'),
            'yallapay_paymentReference': ui_paymentline.get('yallapay_paymentReference'),
        })

        return fields
    
    def get_yallapay_payment_id(self, order_line_id):
        posOrderLine = self.env["pos.order.line"].search([('id', '=', order_line_id)], limit=1)
        order_id = posOrderLine.order_id.id
        posPayment = self.env["pos.payment"].search([('pos_order_id', '=', order_id)], limit=1)
        yallapay_payment_id = posPayment.yallapay_paymentId

        return yallapay_payment_id
    
    @api.model
    def refund_payment(self, data):
        
        payment_method = self.posPaymentMethod.get_yallapay_payment_method_by_id(self,data['payment_method_id'])
        order_line_id = data['order_line_id']

        yallapay_payment_id = self.get_yallapay_payment_id(order_line_id)

        if yallapay_payment_id != '':
            payload = {
                'payment_id': yallapay_payment_id,
                'amount': data['amount'] * -1,
            }

            logging.getLogger(__name__).info(
                "Refund payload for %s ", pprint.pformat(payload),
            )

            result = self.yallapayPosClient.refundPayment(
                self.yallapayPosClient,
                payment_method,
                payload
            )

            logging.getLogger(__name__).info(
                "Response for %s ", pprint.pformat(result),
            )

            if result.get('message') :
                return {'status':'error', 'message': result.get('message') }
            
            response = {
                'yallapay_refundId': result.get('id'),
                'yallapay_refundAmount': result.get('amount_refunded'),
                'yallapay_refundCurrency': result.get('currency')
            }

            dataUpdate = {
                'yallapay_refundId': result.get('id'),
                'yallapay_refundAmount': result.get('amount_refunded'),
                'yallapay_refundCurrency': result.get('currency')
            }
      
            self.env['pos.payment'].update(dataUpdate)

            return {'status':'success', 'response': response }
        
        return {'status':'error', 'message': 'YallaPay Payment Id not found for this order, try to refund from Backend or manually' }
    
