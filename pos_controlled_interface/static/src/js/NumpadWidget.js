/** @odoo-module */
import { _t } from "@web/core/l10n/translation";
import { ProductScreen } from "@point_of_sale/app/screens/product_screen/product_screen";
import { patch } from "@web/core/utils/patch";
import {
    BACKSPACE,
    getButtons,
    DEFAULT_LAST_ROW,
    SWITCHSIGN,
} from "@point_of_sale/app/components/numpad/numpad";
console.log("ProductScreen")
patch(ProductScreen.prototype, {
    getNumpadButtons() {
        const colorClassMap = {
            [this.env.services.localization.decimalPoint]: "o_colorlist_item_numpad_color_6",
            Backspace: "o_colorlist_item_numpad_color_1",
            "-": "o_colorlist_item_numpad_color_3",
        };

        const order = this.currentOrder;
        const defaultLastRowValues =
            DEFAULT_LAST_ROW.map((button) => button.value) + [BACKSPACE.value];

        return getButtons(DEFAULT_LAST_ROW, [
            {
                value: "quantity",
                text: _t("Qty"),
                disabled:
                    order?.getSelectedOrderline()?.isServiceFeeLine() &&
                    order?.preset_id?.service_fee_type === "percent",
            },
            {
                value: "discount",
                text: _t("%"),
                disabled:
                    !this.pos.config.manual_discount ||
                    !this.pos.accessRight.disableLinediscount ||
                    order?.getSelectedOrderline()?.isServiceFeeLine() || this.pos.config.control_discount,
            },
            {
                value: "price",
                text: _t("Price"),
                disabled: !this.pos.accessRight.disablePriceButton || this.pos.config.control_price,
            },
            {
                ...BACKSPACE,
                disabled:
                    !this.pos.accessRight.disableBackSpaceButton &&
                    !order.getSelectedOrderline()?.isDirty(),
            },
        ]).map((button) => ({
            ...button,
            disabled:
                button.disabled ||
                (button.value === SWITCHSIGN.value && !this.pos.accessRight.canSwitchSign) ||
                (order?.getSelectedOrderline()?.isServiceFeeLine() &&
                    order?.preset_id?.service_fee_type === "percent"),
            class: `
                ${defaultLastRowValues.includes(button.value) ? "" : ""}
                ${colorClassMap[button.value] || ""}
                ${this.pos.numpadMode === button.value ? "active" : ""}
                ${button.value === "quantity" ? "numpad-qty rounded-0" : ""}
                ${button.value === "price" ? "numpad-price rounded-0" : ""}
                ${button.value === "discount" ? "numpad-discount rounded-0" : ""}
            `,
        }));
    }
})
