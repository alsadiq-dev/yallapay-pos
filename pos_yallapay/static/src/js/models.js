import { register_payment_method } from "@point_of_sale/app/services/pos_store";
import { PaymentPosYallapay } from "@pos_yallapay/js/payment_yallapay_pos";
import { PosPayment } from "@point_of_sale/app/models/pos_payment";
import { patch } from "@web/core/utils/patch";

register_payment_method("pos_yallapay", PaymentPosYallapay);

patch(PosPayment.prototype, {
    setup() {
        super.setup(...arguments);
        this.yallapayInvoiceId = this.yallapayInvoiceId || null
    },
      setYallapayInvoiceId (id) {
        this.yallapayInvoiceId = id
      },
      getYallapayInvoiceId () {
        return this.yallapayInvoiceId
      }
});


