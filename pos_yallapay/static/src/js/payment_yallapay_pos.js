import { _t } from "@web/core/l10n/translation";
import { PaymentInterface } from "@point_of_sale/app/utils/payment/payment_interface";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { YallapayQrDialog } from "./YallapayQrDialog";

const paymentStatus = {
    PENDING: 'pending',
    RETRY: 'retry',
    WAITING: 'waiting',
    FORCE_DONE: 'force_done'
}

export class PaymentPosYallapay extends PaymentInterface {
    sendPaymentRequest(cid) {
        super.sendPaymentRequest(cid);
        this._reset_state()

        return this._yallapay_pay(cid)
    }

    sendPaymentCancel(order, cid) {
        super.sendPaymentCancel(order, cid);
        return this._yallapay_cancel();
    }

    _reset_state () {
      this.was_cancelled = false
      this.last_diagnosis_service_id = false
      this.remaining_polls = 2
      clearTimeout(this.polling)
    }

    async _yallapay_pay (cid) {

      const self = this

      const order = this.pos.getOrder()

      const paymentLine = this.get_selected_payment()

      if (order.isRefund) {
        paymentLine.setPaymentStatus('waiting');
        const refunded_orderline = order.lines[0].refunded_orderline_id;

        const dataInput = {
          'order_line_id':refunded_orderline.id,
          'amount': paymentLine.amount,
          'payment_method_id': this.payment_method_id.id
        };

        return await self.env.services.orm.silent
          .call("pos.order", 'refund_payment', [dataInput])
          .catch(function(err) {
            self._show_error(_t(err.message))
          })
          .then(function (result) {
            if (result.status == 'success') {
              if (paymentLine) {
                paymentLine['yallapay_refundId'] = result.response.yallapay_refundId;
                paymentLine['yallapay_refundAmount'] = result.response.yallapay_refundAmount;
                paymentLine['yallapay_refundCurrency'] = result.response.yallapay_refundCurrency;
                
                paymentLine.setPaymentStatus('done')
              }
              return Promise.resolve(true);
            } else {
              self._show_error(
                _t(result.message)
              )
              return Promise.resolve()
            }
        });

      } else {
          if (paymentLine && paymentLine.amount <= 0) {
            this._show_error(
              _t('Cannot process transaction with zero or negative amount.')
            )
            return Promise.resolve()
          }

          const orderId = String(order.name || order.uuid || "POS").replace(/[^a-zA-Z0-9]/g, "").toUpperCase() + "-" + new Date().getTime().toString();
          const receipt_data = {
              amount: paymentLine.amount,
              currency: this.pos.currency.name,
              customer_name:this.pos.company.name,
              customer_email:this.pos.company.email,
              referenceId:orderId,
              payment_method_id: this.payment_method_id.id
          };

          return this._call_yallapay(receipt_data).then(function (data) {
            return self._yallapay_handle_response(data, orderId)
          })
      }
    }

    get_selected_payment () {
      const paymentLine = this.pos.getOrder().getSelectedPaymentline();
      if (paymentLine && paymentLine.payment_method_id.use_payment_terminal === 'pos_yallapay') {
        return paymentLine
      }
      return false
    }

    _call_yallapay(dataInput) {
      return this.env.services.orm.silent
            .call("pos.payment.method", 'request_payment', [[this.payment_method_id.id], dataInput])
            .catch(this._handle_odoo_connection_failure.bind(this));
    }

    _yallapay_cancel() {
        const self = this
        const paymentLine = this.get_selected_payment()

        const order = this.pos.getOrder()

        if (order.isRefund) {
          return Promise.resolve(true);
        }

        const dataInput = {
          yallapay_invoice_id: paymentLine.getYallapayInvoiceId(),
          payment_method_id: this.payment_method_id.id
        };

        return this.env.services.orm.silent
            .call("pos.payment.method", 'delete_payment', [[this.payment_method_id.id], dataInput])
            .catch(this._handle_odoo_connection_failure_delete.bind(this))
            .then(function (result) {
                const invoice = result.response

                if (invoice.success) {
                } else {
                  self._show_error(invoice.message)
                  return Promise.resolve(false);
                }

                return Promise.resolve(true);
            })
    }

    _handle_odoo_connection_failure_delete (data) {
      // handle timeout
      const paymentLine = this.get_selected_payment()
      if (paymentLine) {
        paymentLine.setPaymentStatus(paymentStatus.RETRY)
      }

      this._show_error(_t('Could not connect to the Odoo server, please check your internet connection and try again.'))
      return Promise.reject(data) // prevent subsequent onFullFilled's from being called
    }

    _handle_odoo_connection_failure (data) {
      // handle timeout
      const paymentLine = this.get_selected_payment()
      if (paymentLine) {
        paymentLine.setPaymentStatus(paymentStatus.RETRY)
      }

      this._show_error(_t('Could not connect to the Odoo server, please check your internet connection and try again.'))
      return Promise.reject(data) // prevent subsequent onFullFilled's from being called
    }

    _yallapay_handle_response (response, orderId) {
        const self = this
        const paymentLine = this.get_selected_payment()

        if (response.message) {
            let errorMessage = _t(response.message)
            this._show_error(
              _t('System Error'),
              errorMessage
            )
            if (paymentLine) {
              paymentLine.setPaymentStatus(paymentStatus.FORCE_DONE)
            }
            return Promise.resolve()
        } else if (response.paymentUrl) {
            // YallaPay only returns paymentUrl, we use the passed unique orderId for polling
            const invoiceId = orderId;
                            
          if (paymentLine) {
            paymentLine.setYallapayInvoiceId(invoiceId)
            paymentLine.setPaymentStatus(paymentStatus.WAITING)
          }

          this.yallapayDialogCloseFn = this.env.services.dialog.add(YallapayQrDialog, {
               url: response.paymentUrl
          });

          return this.start_get_status_polling()
      }
    }

    start_get_status_polling () {
      const self = this
      const res = new Promise(function (resolve, reject) {
        clearTimeout(self.polling)
        self._poll_for_response(resolve, reject)
        self.polling = setInterval(function () {
          self._poll_for_response(resolve, reject)
        }, 5500)
      })

      // make sure to stop polling when we're done
      res.finally(function () {
        self._reset_state()
      })

      Promise.resolve()
      return res
    }

    _poll_for_response (resolve, reject) {
      const self = this
      if (this.was_cancelled) {
        resolve(false)
        return Promise.resolve()
      }

      const order = this.pos.getOrder()
      const paymentLine = this.get_selected_payment()

      // If the payment line dont have yallapay invoice then stop polling retry.
      if (!paymentLine|| paymentLine.getYallapayInvoiceId() == null) {
        resolve(false)
        return Promise.resolve()
      }

      const dataInput = {
        sale_id: this._yallapay_get_sale_id(),
        transaction_id: order.uuid || order.name,
        terminal_id: this.payment_method_id.pos_yallapay_terminal_identifier,
        requested_amount: paymentLine.amount,
        yallapay_invoice_id: paymentLine.getYallapayInvoiceId(),
        payment_method_id: this.payment_method_id.id
      };

      return this.env.services.orm.silent
        .call("pos.payment.method", 'get_latest_pos_yallapay_status', [[this.payment_method_id.id], dataInput])
        .catch(this._handle_odoo_connection_failure.bind(this))
        .then(function (result) {
          self.remaining_polls = 2
          const invoice = result.response

          const status = invoice.status || invoice.responseStatus;
          if (invoice.id === paymentLine.getYallapayInvoiceId() || invoice.clientReferenceId === paymentLine.getYallapayInvoiceId()) {
            self._update_payment_status(invoice, resolve, reject)
          } else {
            if (status) {
              if (String(status).toLowerCase() === 'failed' || String(status).toLowerCase() === 'error') {
                 // For immediate "Payment not found" errors, just continue polling
                 if (invoice.responseMessage && invoice.responseMessage.includes('not found')) {
                     return Promise.resolve();
                 }
              }
              self._update_payment_status(invoice, resolve, reject)
            } else {
               // Return cleanly without Unhandled Rejection
               return Promise.resolve()
            }
          }
      })
    }

    _yallapay_get_sale_id () {
      const config = this.pos.config
      return _t('%s (ID: %s)', config.display_name, config.id)
    }

    _update_payment_status (invoice, resolve, reject) {
      const status = (invoice.status || invoice.responseStatus || invoice.responseMessage || invoice.paymentStatus || '').toLowerCase();

      if (status === 'completed' || status === 'paid' || status === 'success' || status === 'done' || status === 'successful') {
        
        if (this.yallapayDialogCloseFn) {
            this.yallapayDialogCloseFn();
            this.yallapayDialogCloseFn = null;
        }

        const paymentLine = this.get_selected_payment()
        if (paymentLine) {

          paymentLine['yallapay_paymentRequestId'] = invoice.id || invoice.clientReferenceId;
          paymentLine['yallapay_paymentReference'] = invoice.reference || invoice.clientReferenceId;
          paymentLine['yallapay_paymentStatus'] = invoice.status || invoice.responseStatus;
          paymentLine['yallapay_paymentAmount'] = invoice.amount;
          paymentLine['yallapay_paymentCurrency'] = invoice.currency;
          paymentLine['yallapay_paymentId'] = invoice.payment_id || (invoice.payments && invoice.payments[0] ? invoice.payments[0].id : invoice.id);

          paymentLine.setPaymentStatus('done')
  
        }
        resolve(true)
      } else if (status === 'failed' || status === 'error' || status === 'declined') {
         const paymentLine = this.get_selected_payment()
        if (paymentLine) {
          paymentLine.setPaymentStatus(paymentStatus.RETRY)
        }
        resolve(false)
      } else if (status === 'canceled' || status === 'cancelled' || status === 'expired') {
        const paymentLine = this.get_selected_payment()
        if (paymentLine) {
          paymentLine.setPaymentStatus(paymentStatus.RETRY)
        }
        resolve(false)
      }
    }

    _show_error (error_msg, title) {
        this.env.services.dialog.add(AlertDialog, {
            title: title || _t("YallaPay Pos Error"),
            body: error_msg,
        });
    }
}
