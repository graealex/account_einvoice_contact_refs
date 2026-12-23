# E-Invoice References per Contact (BT-10, BT-29)

Odoo 20.0 Community module. It lets every contact of a customer carry its own
buyer reference (BT-10) and its own supplier number (BT-29), and writes both
into ZUGFeRD / Factur-X, XRechnung and Peppol BIS 3 invoices.

Technical name: `account_einvoice_contact_refs`
Depends on: `account_edi_ubl_cii`
License: LGPL-3

## Why

Large customers often consist of one legal entity with one VAT number, but
several business units that each demand their own values in the e-invoice:

- a routing value in BT-10 ("Käuferreferenz"), named in the purchase order,
- the number under which the unit lists you as a supplier (BT-29).

Standard Odoo 20 knows one value per company for BT-10 in ZUGFeRD and has no
field at all for BT-29. The usual workaround is to duplicate the customer as
several companies. This module removes the need for that.

## What it does

For customer invoices and credit notes:

| Business term | Contact field | CII (ZUGFeRD / Factur-X) | UBL (XRechnung, Peppol BIS 3) |
|---|---|---|---|
| BT-10 Buyer reference | Reference (`ref`) | `ram:BuyerReference` | `cbc:BuyerReference` |
| BT-29 Seller identifier | Supplier Number at Customer (`x_supplier_number`) | `ram:SellerTradeParty/ram:ID` | `cac:AccountingSupplierParty/cac:Party/cac:PartyIdentification/cbc:ID` |

Both fields are on the contact form, tab "Sales & Purchase".

### Lookup

Both values are read from the invoice contact first. If the field is empty
there, the parent contact is used, and so on, up to the top-level company of
the contact.

### Invoice address of customers with several units

Odoo proposes as invoice address the first contact of type "Invoice Address"
that it finds anywhere below the company. If the invoice addresses of a
customer carry different BT-10 / BT-29 values, an order for the company itself,
or for a contact that is not below a unit, would be invoiced to whichever unit
sorts first.

For such customers the module only accepts an invoice address that carries the
same BT-10 / BT-29 values as the contact the order is placed on:

| Order placed on | Invoice address |
|---|---|
| A unit, or a contact below a unit | That unit |
| The company, or a contact directly below it | An invoice address without unit values (the company's own one) |
| No invoice address matches | The contact itself. A unit is never guessed. |

Customers whose invoice addresses all carry the same values are not affected.

### Unchanged Odoo behaviour

- XRechnung: a Leitweg-ID on the company (routing scheme 0204) is written as
  BT-10 and has priority. Without any value, "N/A" is written.
- ZUGFeRD and Peppol BIS 3: without any value, BT-10 is left out.
- BT-29 is left out when no supplier number is found.
- A buyer reference typed on the invoice itself (field `buyer_reference` of
  `l10n_fr_facturx_chorus_pro`, if installed) has priority in ZUGFeRD.

## Example

One customer, one VAT number, two units and a purchasing contact:

```
Example AG                      (company, both fields empty)
├── Invoice address             (type Invoice Address, both fields empty)
├── Unit North                  (type Invoice Address, Reference 4711, Supplier No. 80001)
│   └── Jane Doe                (contact)
├── Unit South                  (type Invoice Address, Reference 4712, Supplier No. 80002)
└── John Smith, Purchasing      (contact)
```

| Order placed on | Invoice address | BT-10 | BT-29 |
|---|---|---|---|
| Unit North | Unit North | 4711 | 80001 |
| Jane Doe | Unit North | 4711 | 80001 |
| Unit South | Unit South | 4712 | 80002 |
| John Smith | Invoice address of Example AG | none | none |

John Smith buys for both units. On his orders the invoice address is set by
hand to the unit named in the purchase order.

## Installation

1. Put this repository into a directory that is on the Odoo addons path. The
   folder must be named `account_einvoice_contact_refs`.
2. Restart Odoo if the addons directory was empty or not on the addons path
   when Odoo started.
3. Apps > Update Apps List.
4. Remove the "Apps" filter, search for `account_einvoice_contact_refs` and
   activate the module.

After an update of the Python files, restart Odoo and upgrade the module.

## The field x_supplier_number

The module declares `x_supplier_number` on contacts. The `x_` prefix is kept on
purpose: if a field of that name was created by hand before (Settings >
Technical > Fields), the module takes it over. Column and values stay as they
are.

A hand-made contact form extension that does nothing but show this field is
archived on installation, because the module shows the field itself.

**Uninstalling the module deletes the field and all supplier numbers.**
"Reference" values are not affected.

## Limitations

- Only the default export path is covered. If the system parameter
  `account_edi_ubl_cii.use_new_dict_to_xml_helpers` is set to False, the
  legacy path is used and the module has no effect.
- National UBL variants that override the buyer reference themselves may
  replace the value.
- The printed invoice layout is not changed.
- In XRechnung and Peppol BIS 3, Odoo itself also writes the company's
  "Reference" as buyer identifier (BT-46). The module does not change that.

## Tests

The module ships automated tests (`tests/`). Run them with:

```
odoo-bin -d <database> -i account_einvoice_contact_refs --test-enable --test-tags /account_einvoice_contact_refs --stop-after-init
```

Beyond these, the generated files were checked against the CEN EN 16931
validation artefacts (CII and UBL) and the Factur-X schema, with no finding
caused by the module.

## Languages

English and German (`i18n/de.po`).

## Changelog

### 20.0.1.1.0

- Invoice address rule for customers whose invoice addresses carry different
  BT-10 / BT-29 values.

### 20.0.1.0.0

- BT-10 and BT-29 per contact in ZUGFeRD / Factur-X, XRechnung and Peppol
  BIS 3.
- Takeover of a hand-made field `x_supplier_number`.

## License

Copyright 2026 Milano Medien GmbH

Licensed under the GNU Lesser General Public License, version 3 (LGPL-3). See
[LICENSE](LICENSE).
