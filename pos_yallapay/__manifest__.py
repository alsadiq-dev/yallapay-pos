# -*- coding: utf-8 -*-
{
    'name': "YallaPay Payment Gateway POS",
    'version': '19.0.1.0.0',
    'category': 'Sales/Point of Sale',
    'sequence': 351,
    'summary': "Accept instant YallaPay QR code payments on Odoo 19 Point of Sale (POS) registers.",
    'description': """
YallaPay POS Payment Terminal Plugin for Odoo 19
================================================
Bring fast, dynamic QR code payments to your retail store, supermarket, or restaurant POS registers.

Key Features:
-------------
* Dynamic order-specific QR code rendering on POS checkout screen & customer display
* Real-time cashier polling for instant payment authorization
* Custom receipt details printed automatically with YallaPay transaction references
* Support for multi-register retail stores & food courts
* Automated transaction validation & cash/card fallback options
    """,
    'author': "YallaPay Integration",
    'website': "https://yallapaysudan.com",
    'support': "support@yallapaysudan.com",
    'category': 'Sales/Point of Sale',
    'license': 'LGPL-3',
    'depends': ['point_of_sale'],
    'data': [
        'views/pos_payment_method_views.xml',
        'views/pos_payment.xml',
    ],
    'images': ['static/description/banner.png'],
    'application': True,
    'installable': True,
    'assets': {
        'point_of_sale._assets_pos': [
            'pos_yallapay/static/src/js/PaymentScreen.js',
            'pos_yallapay/static/src/js/payment_yallapay_pos.js',
            'pos_yallapay/static/src/js/models.js',
            'pos_yallapay/static/src/js/YallapayQrDialog.js',
            "pos_yallapay/static/src/xml/ReceiptScreen/OrderReceipt.xml",
            "pos_yallapay/static/src/xml/YallapayQrDialog.xml",
        ],
    }
}