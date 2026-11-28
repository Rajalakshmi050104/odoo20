.. |license| image:: https://img.shields.io/badge/license-LGPL--3-blue.svg
    :target: http://www.gnu.org/licenses/lgpl-3.0-standalone.html
    :alt: License: LGPL-3

.. |odoo| image:: https://img.shields.io/badge/Odoo-20.0-875A7B.svg
    :target: https://www.odoo.com
    :alt: Odoo 20.0

.. |maintainer| image:: https://img.shields.io/badge/maintainer-Cybrosys-875A7B.svg
    :target: https://cybrosys.com
    :alt: Maintainer: Cybrosys Techno Solutions

|license| |odoo| |maintainer|

Braintree Payment Gateway
=========================

Accept online payments seamlessly through the Braintree Drop-in UI in Odoo 20
Community and Enterprise editions.

Key Features
------------

* Braintree Drop-in payment modal with card and 3D Secure support.
* Two-factor email OTP verification before capturing transactions.
* Sandbox and Live mode switching directly from the Payment Provider form.
* Multi-currency support with per-currency Braintree merchant account mappings.

Installation
------------

Requires the external Python package ``braintree`` (``pip install braintree``).

Configuration
-------------

1. Obtain your Merchant ID, Public Key, and Private Key from your Braintree
   account (`https://www.braintreepayments.com/ <https://www.braintreepayments.com/>`__).
2. Navigate to Invoicing -> Configuration -> Payment Providers, open Braintree,
   and enter your credentials under the Configuration tab.
3. Publish the provider and toggle Live mode when ready for production.
4. Optionally enable Multi-Currency to map specific currencies to dedicated
   Braintree merchant account IDs.

Company
-------

* `Cybrosys Techno Solutions <https://cybrosys.com/>`__

License
-------

Lesser General Public License, Version 3 (LGPL v3).
(http://www.gnu.org/licenses/lgpl-3.0-standalone.html)

Contacts
--------

* Mail Contact : odoo@cybrosys.com
* Website : https://cybrosys.com

Maintainer
----------
.. image:: https://cybrosys.com/images/logo.png
   :target: https://cybrosys.com


This module is maintained by Cybrosys Technologies.

For support and more information, please visit `Our Website <https://cybrosys.com/>`__.

