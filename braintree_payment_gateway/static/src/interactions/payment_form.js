/* global braintree */

import { loadJS } from '@web/core/assets';
import { _t } from '@web/core/l10n/translation';
import { rpc, RPCError } from '@web/core/network/rpc';
import { patch } from '@web/core/utils/patch';
import { renderToString } from '@web/core/utils/render';

import { PaymentForm } from '@payment/interactions/payment_form';

patch(PaymentForm.prototype, {
    setup() {
        super.setup();
        this.braintreeInstance = null;
        this.braintreeModalEl = null;
        this.braintreeModalInstance = null;
        this.braintreeRedirecting = false;
    },

    /**
     * Configure direct payment flow when Braintree is selected.
     *
     * @override
     */
    async _prepareInlineForm(providerId, providerCode, paymentOptionId, paymentMethodCode, flow) {
        if (providerCode !== 'braintree') {
            await super._prepareInlineForm(...arguments);
            return;
        }
        if (flow === 'token') {
            return;
        }
        this._setPaymentFlow('direct');
    },

    /**
     * Handle direct payment initialization, OTP verification modal, and Drop-in UI.
     *
     * @override
     */
    async _processDirectFlow(providerCode, paymentOptionId, paymentMethodCode, processingValues) {
        if (providerCode !== 'braintree') {
            await super._processDirectFlow(...arguments);
            return;
        }

        const providerId =
            this.paymentContext.providerId ||
            this.paymentContext.provider_id ||
            processingValues.provider_id;
        this.braintreeTxRef = processingValues.reference;
        this.braintreeAccessToken = processingValues.access_token;
        this.braintreeAmount = isNaN(parseFloat(processingValues.amount))
            ? '0.00'
            : parseFloat(processingValues.amount).toFixed(2);
        this.braintreeCurrencyId = processingValues.currency_id || this.paymentContext.currencyId;
        this.braintreePartnerId = processingValues.partner_id || this.paymentContext.partnerId;
        this.braintreeProviderId = providerId;
        this.braintreeRedirecting = false;

        try {
            await loadJS('https://js.braintreegateway.com/web/dropin/1.45.1/js/dropin.min.js');

            const tokenResp = await this.waitFor(rpc('/payment/braintree/get_token', {
                provider_id: providerId,
                acquirer_id: providerId,
                currency_id: this.braintreeCurrencyId,
                reference: this.braintreeTxRef,
                access_token: this.braintreeAccessToken,
            }));

            if (!tokenResp || !tokenResp.status) {
                throw new Error(tokenResp?.error || _t('Cannot generate Braintree client token.'));
            }

            await this._renderBraintreeModal();

            const emailInput = this.braintreeModalEl?.querySelector('.o_braintree_email_input');
            if (emailInput && tokenResp.partner_email) {
                emailInput.value = tokenResp.partner_email;
            }

            await this._initDropin(tokenResp.token);
            this._bindBraintreeModalEvents();
        } catch (error) {
            this.braintreeModalInstance?.hide();
            const message =
                error instanceof RPCError
                    ? error.data?.message || error.message
                    : error?.message || _t('Unable to initialize Braintree payment.');
            this._displayErrorDialog(_t('Payment processing failed'), message);
            this._enableButton(true);
        }
    },

    /**
     * Render and open the Braintree checkout verification modal.
     */
    async _renderBraintreeModal() {
        const html = await renderToString('braintree_payment_gateway.dropin_ui', {});
        const wrap = document.createElement('div');
        wrap.innerHTML = html.trim();

        const modalEl = wrap.firstElementChild;
        document.body.appendChild(modalEl);

        const ModalComponent = window.bootstrap?.Modal || window.Modal;
        if (!ModalComponent) {
            modalEl.remove();
            throw new Error(_t('Bootstrap Modal component not found.'));
        }

        const modal = new ModalComponent(modalEl, {
            backdrop: 'static',
            keyboard: false,
        });

        modalEl.addEventListener('hidden.bs.modal', async () => {
            if (this.braintreeInstance?.teardown) {
                try {
                    await this.braintreeInstance.teardown();
                } catch {
                    // Ignore teardown errors while cleaning up closed modal.
                }
                this.braintreeInstance = null;
            }
            modalEl.remove();
            if (this.braintreeModalEl === modalEl) {
                this.braintreeModalEl = null;
                this.braintreeModalInstance = null;
            }
            if (!this.braintreeRedirecting) {
                this._enableButton(true);
            }
        });

        this.braintreeModalEl = modalEl;
        this.braintreeModalInstance = modal;
        modal.show();
    },

    /**
     * Bind click handlers to buttons inside the rendered Braintree modal.
     */
    _bindBraintreeModalEvents() {
        if (!this.braintreeModalEl) {
            return;
        }
        const requestOtpBtn = this.braintreeModalEl.querySelector('.o_braintree_request_otp_btn');
        const verifyOtpBtn = this.braintreeModalEl.querySelector('.o_braintree_verify_otp_btn');
        const resendOtpBtn = this.braintreeModalEl.querySelector('.o_braintree_resend_otp_btn');
        const payBtn = this.braintreeModalEl.querySelector('.o_braintree_pay_btn');

        requestOtpBtn?.addEventListener('click', (ev) => this._handleRequestOTP(ev));
        verifyOtpBtn?.addEventListener('click', (ev) => this._handleVerifyOTP(ev));
        resendOtpBtn?.addEventListener('click', (ev) => this._handleRequestOTP(ev));
        payBtn?.addEventListener('click', () => this._processDropin());
    },

    /**
     * Display or clear an inline alert inside the Braintree modal.
     *
     * @param {string} message
     */
    _setBraintreeModalError(message = '') {
        const alertEl = this.braintreeModalEl?.querySelector('.o_braintree_modal_alert');
        if (!alertEl) {
            return;
        }
        alertEl.textContent = message;
        alertEl.classList.toggle('d-none', !message);
    },

    /**
     * Initialize the Braintree Drop-in widget inside the modal container.
     *
     * @param {string} token
     */
    async _initDropin(token) {
        const container = this.braintreeModalEl?.querySelector('.o_braintree_dropin_container');
        if (!container) {
            throw new Error(_t('Braintree Drop-in container not found.'));
        }
        this.braintreeInstance = await braintree.dropin.create({
            authorization: token,
            container,
            threeDSecure: { amount: this.braintreeAmount },
        });
    },

    /**
     * Request a 6-digit verification OTP to be sent to the customer's email address.
     *
     * @param {Event} ev
     */
    async _handleRequestOTP(ev) {
        ev?.preventDefault();
        this._setBraintreeModalError('');

        const emailInput = this.braintreeModalEl?.querySelector('.o_braintree_email_input');
        const emailAddress = emailInput?.value.trim() || '';
        if (!emailAddress || !emailAddress.includes('@')) {
            this._setBraintreeModalError(_t('Please provide a valid email address to receive the OTP.'));
            emailInput?.focus();
            return;
        }

        const requestBtn = this.braintreeModalEl?.querySelector('.o_braintree_request_otp_btn');
        if (requestBtn) {
            requestBtn.disabled = true;
            requestBtn.replaceChildren();
            const spinner = document.createElement('i');
            spinner.className = 'fa fa-spinner fa-spin me-2';
            requestBtn.append(spinner, _t('Sending...'));
        }

        try {
            const resp = await rpc('/payment/braintree/send_otp', {
                reference: this.braintreeTxRef,
                email: emailAddress,
                access_token: this.braintreeAccessToken,
            });
            if (resp && resp.status) {
                this.braintreeModalEl?.querySelector('.o_braintree_otp_section')?.classList.remove('d-none');
                this.braintreeModalEl?.querySelector('.o_braintree_email_section')?.classList.add('d-none');
                requestBtn?.classList.add('d-none');
            } else {
                this._setBraintreeModalError(resp?.error || _t('Unable to send verification code.'));
                if (requestBtn) {
                    requestBtn.disabled = false;
                    requestBtn.textContent = _t('Confirm & Send OTP');
                }
            }
        } catch (error) {
            const message =
                error instanceof RPCError
                    ? error.data?.message || error.message
                    : _t('Could not reach the server to send the verification code.');
            this._setBraintreeModalError(message);
            if (requestBtn) {
                requestBtn.disabled = false;
                requestBtn.textContent = _t('Confirm & Send OTP');
            }
        }
    },

    /**
     * Validate the entered 6-digit OTP against the transaction record.
     *
     * @param {Event} ev
     */
    async _handleVerifyOTP(ev) {
        ev?.preventDefault();
        this._setBraintreeModalError('');

        const otpInput = this.braintreeModalEl?.querySelector('.o_braintree_otp_input');
        const otpError = this.braintreeModalEl?.querySelector('.o_braintree_otp_error');
        const verifyBtn = this.braintreeModalEl?.querySelector('.o_braintree_verify_otp_btn');
        const otpCode = otpInput?.value.trim() || '';

        otpError?.classList.add('d-none');
        if (!otpCode) {
            if (otpError) {
                otpError.textContent = _t('Please enter the 6-digit OTP code.');
                otpError.classList.remove('d-none');
            }
            otpInput?.focus();
            return;
        }

        if (verifyBtn) {
            verifyBtn.disabled = true;
            verifyBtn.replaceChildren();
            const spinner = document.createElement('i');
            spinner.className = 'fa fa-spinner fa-spin me-2';
            verifyBtn.append(spinner, _t('Verifying...'));
        }

        try {
            const resp = await rpc('/payment/braintree/verify_otp', {
                reference: this.braintreeTxRef,
                otp: otpCode,
                access_token: this.braintreeAccessToken,
            });
            if (resp && resp.status) {
                const section = this.braintreeModalEl?.querySelector('.o_braintree_otp_section');
                if (section) {
                    section.replaceChildren();
                    const successBox = document.createElement('div');
                    successBox.className = 'alert alert-success mt-2 mb-0';
                    const checkIcon = document.createElement('i');
                    checkIcon.className = 'fa fa-check-circle me-2';
                    successBox.append(checkIcon, _t('OTP verified. You may complete your payment.'));
                    section.appendChild(successBox);
                }
                this.braintreeModalEl?.querySelector('.o_braintree_pay_btn')?.classList.remove('d-none');
            } else {
                if (otpError) {
                    otpError.textContent = resp?.error || _t('Invalid OTP code.');
                    otpError.classList.remove('d-none');
                }
                if (verifyBtn) {
                    verifyBtn.disabled = false;
                    verifyBtn.textContent = _t('Verify OTP');
                }
            }
        } catch (error) {
            const message =
                error instanceof RPCError
                    ? error.data?.message || error.message
                    : _t('OTP verification failed due to a connection error.');
            this._setBraintreeModalError(message);
            if (verifyBtn) {
                verifyBtn.disabled = false;
                verifyBtn.textContent = _t('Verify OTP');
            }
        }
    },

    /**
     * Request payment method nonce from Braintree and capture payment in Odoo.
     */
    async _processDropin() {
        this._setBraintreeModalError('');
        const payBtn = this.braintreeModalEl?.querySelector('.o_braintree_pay_btn');

        const restorePayButton = () => {
            if (payBtn) {
                payBtn.disabled = false;
                payBtn.replaceChildren();
                const lockIcon = document.createElement('i');
                lockIcon.className = 'fa fa-lock me-2';
                payBtn.append(lockIcon, _t('Pay Now'));
            }
        };

        if (payBtn) {
            payBtn.disabled = true;
            payBtn.replaceChildren();
            const spinner = document.createElement('i');
            spinner.className = 'fa fa-spinner fa-spin me-2';
            payBtn.append(spinner, _t('Processing...'));
        }

        let payload;
        try {
            payload = await this.braintreeInstance.requestPaymentMethod({
                threeDSecure: { amount: this.braintreeAmount },
            });
        } catch (error) {
            this._setBraintreeModalError(error?.message || _t('Unable to process payment details.'));
            restorePayButton();
            return;
        }

        try {
            const resp = await rpc('/payment/braintree/process_payment', {
                payload,
                data: { reference: this.braintreeTxRef },
                access_token: this.braintreeAccessToken,
            });
            if (resp && resp.success) {
                this.braintreeRedirecting = true;
                window.location = resp.redirect_url || '/payment/status';
                return;
            }
            this._setBraintreeModalError(resp?.error || _t('Payment could not be completed.'));
            restorePayButton();
        } catch (error) {
            const message =
                error instanceof RPCError
                    ? error.data?.message || error.message
                    : _t('The server encountered an error while processing payment.');
            this._setBraintreeModalError(message);
            restorePayButton();
        }
    },
});
