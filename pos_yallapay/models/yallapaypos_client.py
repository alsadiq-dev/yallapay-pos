# -*- coding: utf-8 -*-

import logging
import pprint

import json
import requests
from datetime import datetime

from werkzeug import urls

from odoo.http import request
from odoo import models, fields
from . import error_handler
from odoo.exceptions import UserError

from odoo.addons.pos_yallapay.controllers.main import PosYallapayController

_logger = logging.getLogger(__name__)

YALLAPAY_BASE_URL = 'https://gateway.yallapaysudan.com/api/v1'
YALLAPAY_SANDBOX_URL = 'https://gateway-dev.yallapaysudan.com/api/v1'

class YallapayPosClient():

    errorHandler = error_handler.ErrorHandler()

    def getApiURL(self, payment_method):
        ctx_key = payment_method.pos_yallapay_test_mode
        ctx_value = YALLAPAY_SANDBOX_URL if ctx_key else YALLAPAY_BASE_URL

        return ctx_value

    def getDomain(self, payment_method):
        ctx_key = payment_method.pos_yallapay_test_mode
        ctx_value = 'gateway-dev.yallapaysudan.com' if ctx_key else 'gateway.yallapaysudan.com'

        return ctx_value
    
    def getApiDomain(self, payment_method):
        ctx_key = payment_method.pos_yallapay_test_mode
        ctx_value = 'gateway-dev.yallapaysudan.com' if ctx_key else 'gateway.yallapaysudan.com'

        return ctx_value
    
    def isEmptyString(self, str):
        return not (str and str.strip())
    
    def getCustomerName(self, customer_name):
        customerName = 'NA'
        if customer_name and not self.isEmptyString(self, customer_name):
            customerName = customer_name
        return customerName
    
    def getCustomerEmail(self, customer_email):
        customerEmail = 'na@notapplicable.com'
        if customer_email and not self.isEmptyString(self, customer_email):
            customerEmail = customer_email
        return customerEmail

    def createPaymentRequest(self, payment_method, data):
        headers = {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + str(payment_method.pos_yallapay_api_key or ''),
        }

        endpoint = '/gateway/generatePaymentLink'
        
        url = self.getApiURL(self, payment_method)+endpoint
        
        base_url = payment_method.get_base_url()
        if base_url.startswith('http://'):
            base_url = base_url.replace('http://', 'https://')
            
        # Strip local port from domain to prevent connection timeouts on Ngrok/HTTPS tunnels
        import urllib.parse
        parsed = urllib.parse.urlparse(base_url)
        if parsed.port and parsed.hostname != 'localhost' and parsed.hostname != '127.0.0.1':
            base_url = f"{parsed.scheme}://{parsed.hostname}"
            
        success_url = urls.url_join(
            base_url, f'{PosYallapayController._success_url}'
        )

        fail_url = urls.url_join(
            base_url, f'{PosYallapayController._fail_url}'
        )

        webhook_url = urls.url_join(
            base_url, f'{PosYallapayController._notification_url}'
        ) 

        method = 'POST'
        endpoint = ''
        
        import re
        safe_description = re.sub(r'[^a-zA-Z0-9 ]', '', data['referenceId'])

        payload = {
            'clientReferenceId': data['referenceId'],
            'amount': data['amount'],
            'paymentSuccessfulRedirectUrl': success_url,
            'paymentFailedRedirectUrl': fail_url,
            'description': 'POS Payment ' + (safe_description or 'Order'),
        }

        terminal_id = payment_method.pos_yallapay_terminal_identifier

        if not self.isEmptyString(self, terminal_id):
            payload.update({'terminal_id': terminal_id})

        _logger.info(
            "CreatePaymentRequest Payload for %s :",
            pprint.pformat(payload),
        )
 
        try:
            if method == 'GET':
                res = requests.get(url, params=payload, headers=headers, timeout=10)
            else:
                res = requests.post(url, json=dict(payload), headers=headers, timeout=10)
                _logger.info(
                    "Response for %s :\n%s",
                    endpoint, pprint.pformat(payload),
                )
        except requests.exceptions.RequestException as err:
            return self.errorHandler.handleError('createPaymentRequest', err)
        
        response = json.loads(res.text)
                
        response['domain'] = self.getDomain(self, payment_method)
        response['api_domain'] = self.getApiDomain(self, payment_method)
        
        _logger.info(
                    "Response for %s :\n%s",
                    endpoint, pprint.pformat(response),
                )

        return response

    def getPaymentStatus(self, payment_method, payment_request_id):
        headers = {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + str(payment_method.pos_yallapay_api_key or ''),
        }
        
        endpoint = '/gateway/getPaymentStatus'
        
        url = self.getApiURL(self, payment_method)+endpoint
  
        from datetime import datetime
        payload = {
            'clientReferenceId': payment_request_id,
            'transactionDate': datetime.now().strftime('%Y-%m-%d')
        }

        try:
            res = requests.post(url, json=payload, headers=headers, timeout=10)
        except requests.exceptions.RequestException as err:
            return self.errorHandler.handleError('getPaymentStatus', err)

        response = json.loads(res.text)
        return response
    
    def deletePaymentRequest(self, payment_method, payment_request_id):
        headers = {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + str(payment_method.pos_yallapay_api_key or ''),
        }
       
        endpoint = '/gateway/cancelPayment'
        
        url = self.getApiURL(self, payment_method)+endpoint

        _logger.info(
            "DeletePaymentRequest URL for %s :",
            pprint.pformat(url),
        )
  
        try:
            res = requests.post(url, json={'clientReferenceId': payment_request_id}, headers=headers, timeout=10)
        except requests.exceptions.RequestException as err:
            return self.errorHandler.handleError('deletePaymentRequest', err)

        response = json.loads(res.text)

        _logger.info(
            "DeletePaymentRequest Response for %s :\n%s",
            endpoint, pprint.pformat(response),
        )
        
        return response

    def refundPayment(self, payment_method, payload):
        headers = {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + str(payment_method.pos_yallapay_api_key or ''),
        }
        
        endpoint = '/refund'
        
        url = self.getApiURL(self, payment_method)+endpoint

        try:
            res = requests.post(url, json=dict(payload), headers=headers, timeout=10)
        except requests.exceptions.RequestException as err:
            raise UserError('Refund Failed. ' + err)

        response = json.loads(res.text)

        return response
        
    
