import { Dialog } from "@web/core/dialog/dialog";
import { Component } from "@odoo/owl";

export class YallapayQrDialog extends Component {
    static template = "pos_yallapay.YallapayQrDialog";
    static components = { Dialog };

    get qrcodeUrl() {
        return `https://api.qrserver.com/v1/create-qr-code/?size=300x300&data=${encodeURIComponent(this.props.url)}`;
    }
}
