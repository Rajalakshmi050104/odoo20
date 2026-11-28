/** @odoo-module **/

import { registry } from "@web/core/registry";
import { download } from "@web/core/network/download";

registry.category("ir.actions.report handlers").add("wps_xlsx_handler", async function (action, options, env) {
    if (action.report_type === "wps_xlsx") {
        await download({
            url: "/xlsx_reports",
            data: action.data,
        });
        return true;
    }
});
