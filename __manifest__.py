{
    "name": "E-Invoice References per Contact (BT-10, BT-29)",
    "summary": "Buyer reference (BT-10) and supplier number at the customer (BT-29) "
    "per contact in ZUGFeRD, XRechnung and Peppol BIS 3 invoices",
    "version": "20.0.1.1.0",
    "category": "Accounting/Accounting",
    "author": "Milano Medien GmbH",
    "license": "LGPL-3",
    "depends": ["account_edi_ubl_cii"],
    "data": ["views/res_partner_views.xml"],
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
}
