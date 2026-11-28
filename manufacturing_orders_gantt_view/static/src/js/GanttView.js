/** @odoo-module */
import { registry } from "@web/core/registry";
import { GanttRenderer } from "./GanttRenderer.js";
import { GanttController } from "./GanttController.js";
import { RelationalModel } from "@web/model/relational_model/relational_model";
import { visitXML } from "@web/core/utils/xml";
import { stringToOrderBy } from "@web/search/utils/order_by";
import { getActiveActions } from "@web/views/utils";
import { exprToBoolean } from "@web/core/utils/strings";
import { Field } from "@web/views/fields/field";
import { Widget } from "@web/views/widgets/widget";

export class GanttArchParser {
    parse(xmlDoc, models, modelName) {
        const fields = models[modelName];
        const fieldNodes = {};
        const widgetNodes = {};
        const fieldNextIds = {};
        let widgetNextId = 0;
        const creates = [];
        let handleField = null;
        let headerButtons = [];
        const activeFields = {};
        const columns = [];
        const groupBy = {
            buttons: {},
            fields: {},
        };
        let defaultOrder = stringToOrderBy(xmlDoc.getAttribute("default_order") || null);
        const jsClass = xmlDoc.getAttribute("js_class");
        let startDate = xmlDoc.getAttribute("date_start");
        let endDate = xmlDoc.getAttribute("date_stop") || xmlDoc.getAttribute("date_end");
        let Color = xmlDoc.getAttribute("color");
        let defaultGroup = xmlDoc.getAttribute("default_group_by") || xmlDoc.getAttribute("group_by");
        const activeActions = getActiveActions(xmlDoc);
        activeActions.archiveGroup = exprToBoolean(xmlDoc.getAttribute("archivable"), true);
        activeActions.createGroup = exprToBoolean(xmlDoc.getAttribute("group_create"), true);
        activeActions.deleteGroup = exprToBoolean(xmlDoc.getAttribute("group_delete"), true);
        activeActions.editGroup = exprToBoolean(xmlDoc.getAttribute("group_edit"), true);
        activeActions.quickCreate =
            activeActions.create && exprToBoolean(xmlDoc.getAttribute("quick_create"), true);
        let isLocked = xmlDoc.getAttribute("is_locked")
        visitXML(xmlDoc, (node) => {
            if (node.tagName === "field") {
                const fieldInfo = Field.parseFieldNode(node, models, modelName, "custom_gantt", jsClass);
                if (!(fieldInfo.name in fieldNextIds)) {
                    fieldNextIds[fieldInfo.name] = 0;
                }
                const fieldId = `${fieldInfo.name}_${fieldNextIds[fieldInfo.name]++}`;
                fieldNodes[fieldId] = fieldInfo;
                node.setAttribute("field_id", fieldId);
            } else if (node.tagName === "div" && node.classList.contains("oe_chatter")) {
                return false;
            } else if (node.tagName === "widget") {
                const widgetInfo = Widget.parseWidgetNode(node);
                const widgetId = `widget_${++widgetNextId}`;
                widgetNodes[widgetId] = widgetInfo;
                node.setAttribute("widget_id", widgetId);
            }
        });
        return {
            creates,
            handleField,
            headerButtons,
            fieldNodes,
            widgetNodes,
            activeFields,
            columns,
            groupBy,
            defaultOrder,
            activeActions,
            startDate,
            endDate,
            Color,
            defaultGroup,
            isLocked,
            modelName
        };
    }
}
export const GanttView = {
    type: "gantt",
    display_name: "Gantt",
    icon: "view_timeline",
    multiRecord: true,
    Controller: GanttController,
    Renderer: GanttRenderer,
    Model: RelationalModel,
    ArchParser: GanttArchParser,
    buttonTemplate: "web.ListView.Buttons",
    props: (genericProps, view) => {
        const { ArchParser } = view;
        const { arch, relatedModels, resModel } = genericProps;
        const archInfo = new ArchParser().parse(arch, relatedModels, resModel);
        return {
            ...genericProps,
            Model: view.Model,
            Renderer: view.Renderer,
            archInfo
        };
    },
};
registry.category("views").add("gantt", GanttView);
