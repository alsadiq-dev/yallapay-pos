# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from urllib.parse import urljoin
import requests
from requests.exceptions import ReadTimeout
from odoo.exceptions import UserError
import logging
import json

_logger = logging.getLogger(__name__)


class PosPayment(models.Model):
    _inherit = 'pos.payment'

    yallapay_paymentStatus = fields.Char('YallaPay Payment Status')
    yallapay_paymentId = fields.Char('YallaPay Payment ID')
    yallapay_paymentRequestId = fields.Char('YallaPay Payment Request ID')
    yallapay_paymentAmount = fields.Char('YallaPay Payment Amount')
    yallapay_paymentCurrency = fields.Char('YallaPay Payment Currency')
    yallapay_paymentReference = fields.Char('YallaPay Payment Reference')
    yallapay_refundId = fields.Char('YallaPay Payment Refund ID')
    yallapay_refundAmount = fields.Char('YallaPay Payment Refund Amount')
    yallapay_refundCurrency = fields.Char('YallaPay Payment Refund Currency')
    
    def _export_for_ui(self, payment):
        data = super(PosPayment, self)._export_for_ui(payment)
        data.update({
            'yallapay_paymentStatus': payment.yallapay_paymentStatus,
            'yallapay_paymentId': payment.yallapay_paymentId,
            'yallapay_paymentRequestId': payment.yallapay_paymentRequestId,
            'yallapay_paymentAmount': payment.yallapay_paymentAmount,
            'yallapay_paymentCurrency': payment.yallapay_paymentCurrency,
            'yallapay_paymentReference': payment.yallapay_paymentReference,

            'yallapay_refundId': payment.yallapay_refundId,
            'yallapay_refundAmount': payment.yallapay_refundAmount,
            'yallapay_refundCurrency': payment.yallapay_refundCurrency,
        })
        return data
       
