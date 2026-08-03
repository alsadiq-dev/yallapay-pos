# coding: utf-8
import logging
import pprint
import json
from odoo import fields, http
from odoo.http import request

_logger = logging.getLogger(__name__)

class PosYallapayController(http.Controller):
    _notification_url = '/payment/yallapay/webhook'
    _success_url = '/pos/yallapay/success'
    _fail_url = '/pos/yallapay/fail'

    @http.route(_notification_url, type='http', methods=['GET', 'POST'], auth='public', csrf=False)
    def notification(self, **kwargs):
        _logger.info("YallaPay webhook hit!")
        
        data = {}
        raw_bytes = b''
        received_signature = request.httprequest.headers.get('YallaPay-Signature')

        if request.httprequest.method == 'POST':
            raw_bytes = request.httprequest.get_data()
            raw_data = raw_bytes.decode('utf-8')
            _logger.info("YallaPay Raw POST Data: %s", raw_data)
            try:
                import json
                data = json.loads(raw_data)
            except Exception:
                data = dict(request.httprequest.form)
        else:
            data = dict(request.httprequest.args)
            
        _logger.info("YallaPay Parsed Data: %s", data)
            
        # 1. POS Logic
        try:
            payment_method = request.env['pos.payment.method'].sudo().search([('use_payment_terminal', '=', 'pos_yallapay')], limit=1)
            if payment_method and data:
                import json
                payment_method.pos_yallapay_latest_response = json.dumps(data)
        except Exception as e:
            _logger.warning("Error processing POS YallaPay webhook: %s", e)

        # 2. E-commerce / Website Payment Logic
        if data:
            try:
                tx_sudo = request.env['payment.transaction'].sudo()._search_by_reference('yallapay', data)
                self._verify_notification_signature(raw_bytes, received_signature, tx_sudo)
                tx_sudo._process('yallapay', data)
            except Exception as e:
                _logger.warning("Error processing E-commerce YallaPay webhook: %s", e)
            
        return request.make_response("OK", headers=[('Content-Type', 'text/plain')])

    @staticmethod
    def _verify_notification_signature(raw_bytes, received_signature, tx_sudo):
        import hmac
        from werkzeug.exceptions import Forbidden
        
        if not received_signature:
            _logger.warning("YallaPay: Received notification with missing signature header.")
            raise Forbidden()

        expected_signature = tx_sudo.provider_id._yallapay_calculate_signature(raw_bytes)
        if not hmac.compare_digest(received_signature, expected_signature):
            _logger.warning(f"YallaPay: Received notification with invalid signature. Received: {received_signature}, Expected: {expected_signature}")
            raise Forbidden()

    @http.route(_success_url, type='http', methods=['GET', 'POST'], auth='none', csrf=False)
    def yallapay_success(self, **data):
        _logger.info("Handling successful redirection from YallaPay with data:\n%s", pprint.pformat(data))
        
        html = """
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Payment Successful</title>
            <script src="https://cdn.tailwindcss.com"></script>
            <style>
                @keyframes scale-check {
                    0% { transform: scale(0); opacity: 0; }
                    50% { transform: scale(1.2); opacity: 1; }
                    100% { transform: scale(1); opacity: 1; }
                }
                .check-anim { animation: scale-check 0.6s cubic-bezier(0.175, 0.885, 0.32, 1.275) forwards; }
            </style>
        </head>
        <body class="bg-gradient-to-br from-green-50 to-green-100 min-h-screen flex items-center justify-center p-4">
            <div class="bg-white/80 backdrop-blur-lg border border-white p-10 rounded-3xl shadow-2xl max-w-md w-full text-center">
                <div class="w-24 h-24 bg-green-500 rounded-full flex items-center justify-center mx-auto mb-6 check-anim shadow-lg shadow-green-500/40">
                    <svg class="w-12 h-12 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="3" d="M5 13l4 4L19 7"></path></svg>
                </div>
                <h1 class="text-3xl font-extrabold text-gray-800 mb-2">Payment Successful!</h1>
                <p class="text-gray-600 mb-8 leading-relaxed">Thank you for your business. Your transaction has been securely processed and approved.</p>
                <a href="/payment/status" class="inline-block bg-green-600 hover:bg-green-700 text-white font-semibold py-3 px-8 rounded-full transition-all duration-300 transform hover:scale-105 shadow-md">
                    Return to Store
                </a>
            </div>
        </body>
        </html>
        """
        return request.make_response(html, headers=[('Content-Type', 'text/html')])

    @http.route(_fail_url, type='http', methods=['GET', 'POST'], auth='none', csrf=False)
    def yallapay_fail(self, **data):
        _logger.info("Handling failed redirection from YallaPay with data:\n%s", pprint.pformat(data))
        
        html = """
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Payment Failed</title>
            <script src="https://cdn.tailwindcss.com"></script>
            <style>
                @keyframes scale-cross {
                    0% { transform: scale(0) rotate(-45deg); opacity: 0; }
                    50% { transform: scale(1.2) rotate(10deg); opacity: 1; }
                    100% { transform: scale(1) rotate(0deg); opacity: 1; }
                }
                .cross-anim { animation: scale-cross 0.6s cubic-bezier(0.175, 0.885, 0.32, 1.275) forwards; }
            </style>
        </head>
        <body class="bg-gradient-to-br from-red-50 to-red-100 min-h-screen flex items-center justify-center p-4">
            <div class="bg-white/80 backdrop-blur-lg border border-white p-10 rounded-3xl shadow-2xl max-w-md w-full text-center">
                <div class="w-24 h-24 bg-red-500 rounded-full flex items-center justify-center mx-auto mb-6 cross-anim shadow-lg shadow-red-500/40">
                    <svg class="w-12 h-12 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="3" d="M6 18L18 6M6 6l12 12"></path></svg>
                </div>
                <h1 class="text-3xl font-extrabold text-gray-800 mb-2">Payment Failed</h1>
                <p class="text-gray-600 mb-8 leading-relaxed">Unfortunately, we could not process your transaction. Please check your details and try again.</p>
                <a href="/shop/payment" class="inline-block bg-red-600 hover:bg-red-700 text-white font-semibold py-3 px-8 rounded-full transition-all duration-300 transform hover:scale-105 shadow-md">
                    Try Again
                </a>
            </div>
        </body>
        </html>
        """
        return request.make_response(html, headers=[('Content-Type', 'text/html')])
