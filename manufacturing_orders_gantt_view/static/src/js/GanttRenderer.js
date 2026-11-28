/** @odoo-module */
import { Component, signal, useEffect, t, useProps } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
const { DateTime } = luxon;
const COLORS = [
    "#FF9C9C",
    "#F7C698",
    "#FDE388",
    "#BBD7F8",
    "#D9A8CC",
    "#F8D6C8",
    "#89E1DB",
    "#97A6F9",
    "#FF9ECC",
    "#B7EDBE",
    "#E6DBFC"
];

export class GanttRenderer extends Component {
    props = useProps({
        archInfo: t.object(),
        list: t.object(),
        editable: t.boolean().optional(),
        context: t.object().optional(),
        Compiler: t.any().optional(),
        readonly: t.any().optional(),
        openRecord: t.any().optional(),
        layoutChanged: t.any().optional(),
        noContentHelp: t.any().optional(),
    });

    setup() {
        this.archInfo = this.props.archInfo
        this.model = this.props.list.resModel
        this.default_group = this.archInfo.defaultGroup ? true : false
        this.options = {}
        this.state = { tasks: [], groups: [] };
        this.rootRenderer = signal(null);
        this.actionService = useService("action");
        this.orm = useService("orm");
        this.notification = useService("notification");
        useEffect(() => {
            this.props.list;
            if (this.rootRenderer()) {
                this.generateGantt();
            }
        });
        this.current_window = {
            start: DateTime.now().startOf("week"),
            end: DateTime.now().endOf("week"),
        };
        this.displayDate = this.current_window.start.toFormat('yyyy-MM-dd') + " - " + this.current_window.end.toFormat('yyyy-MM-dd');
    }
    /**
    *For generating the gantt
    */
    async generateGantt() {
        const date = DateTime.now();
        this.groups = this.props.list.groupBy;
        /**
        *Checking The GroupBy is applied once
        */
        if (this.groups.length > 1) {
            this.notification.add("Multiple Groups is not supported", { type: "danger", sticky: true })
        }
        var records = this.props.list.records;
        this.state.groups = []
        //Calling the 'CreateGroup()' method  for getting the groups
        this.CreateGroup(records);
        //Calling the 'CreateTasks()' method  for getting the tasks
        this.CreateTasks(records);
        // Getting the element that will display the Gantt view
        var container = this.rootRenderer().querySelector('#manufacturing_orders_gantt_view_widget');
        // Default: set the end and the start of the Gantt as the current week's start and end dates
        this.options.start = date.startOf("week").toISO();
        this.options.end = date.endOf("week").toISO();
        // Removing the zoomable function of the gantt
        this.options.zoomable = false
        // Adding the horizontalScroll function of the gantt
        this.options.horizontalScroll = true
        // Adding the verticalScroll function of the gantt
        this.options.verticalScroll = true;
        // Setting the timeline period on both side
        this.options.orientation = 'both';
        // Setting scale for the time axis.
        this.options.timeAxis = { scale: 'day', step: 1 };
        this.options.editable = {
            add: false, // add new items by double tapping
            updateTime: true, // drag items horizontally
            updateGroup: this.archInfo.isLocked !== 'True', // drag items from one group to another
            remove: this.archInfo.isLocked !== 'True' // delete an item by tapping the delete button top right
        }
        /**
        * Creating the task while double-tapping on an empty space
        */
        this.options.onAdd = async (item) => {
            let date = this.formatDateToString(item.start)
            this.actionService.doAction({
                type: 'ir.actions.act_window',
                name: "New",
                target: 'new',
                res_model: this.model,
                views: [[false, 'form']],
                context: {
                    'default_product_id': Number(item.group),
                    'default_date_start': date,
                    'default_date_finished': date
                }
            }, {
                onClose: () => {
                    this.env.searchModel._notify();
                }
            })
        };
        /**
        * Opening the Wizard of the current record while dbl clicking on the bar
        */
        this.options.onUpdate = async (item) => {
            this.actionService.doAction({
                type: 'ir.actions.act_window',
                name: item.content,
                target: 'new',
                res_id: Number(item.id),
                res_model: this.model,
                views: [[false, 'form']],
            }, {
                onClose: () => {
                    this.env.searchModel._notify();
                }
            })
        };
        /**
        * Changing the time and group of the task while dragging the bar
        */
        this.options.onMove = async (item, callback) => {
            if (this.archInfo.isLocked === 'True') {
                this.notification.add("Dragging is not allowed.", {
                    type: "warning",
                    sticky: false
                });
                callback(null);
                return;
            }
            const vals = {};
            if (this.archInfo.startDate) {
                vals[this.archInfo.startDate] = this.formatDateToString(item.start);
            }
            if (this.archInfo.endDate && item.end) {
                vals[this.archInfo.endDate] = this.formatDateToString(item.end);
            }
            if (this.is_grouped) {
                const groupField = this.groups[0] || this.archInfo.defaultGroup;
                if (groupField) {
                    vals[groupField] = item.group == 'x' ? false : item.group;
                }
            }
            if (!Object.keys(vals).length) {
                callback(null);
                return;
            }
            try {
                await this.orm.write(this.model, [Number(item.id)], vals);
                callback(item);
            } catch (error) {
                callback(null);
                throw error;
            }
        };
        /**
        * Unlink the task while clicking the delete button
        */
        this.options.onRemove = async (item, callback) => {
            try {
                await this.orm.unlink(this.model, [Number(item.id)]);
                callback(item);
                this.state.tasks = this.state.tasks.filter((t) => t.id !== item.id);
            } catch (error) {
                callback(null);
                throw error;
            }
        };
        var items = new vis.DataSet(this.state.tasks.map((t) => ({ ...t })));
        container.innerHTML = "";
        /**
        * Checking the attribute default_grop_by has a date field if true, displaying the warning.
        */
        if (this.default_group_is_date) {
            this.default_group = false
            this.default_group_is_date = false
            this.notification.add("Date field is not supported to the attribute 'default_group_by'", { type: "danger", sticky: true });
        };
        if (this.default_group || this.groups.length > 0) {
            // if the view is grouped passing the container, items, this.state.groups and  this.options as the arguments
            this.is_grouped = true;
            this.timeline = new vis.Timeline(container, items, this.state.groups, this.options);
        } else {
            // if the view is not grouped passing the container, items and  this.options as the arguments
            this.timeline = new vis.Timeline(container, items, this.options);
        }

        // Bind double-click event to open existing record or create a new order
        this.timeline.on('doubleClick', (props) => {
            if (props.what === 'item' && props.item != null) {
                const task = this.state.tasks.find((t) => t.id == props.item);
                this.openForm(Number(props.item), task?.content);
            } else if (props.what === 'background' || props.what === 'group-label') {
                const date = this.formatDateToString(props.time);
                const context = { default_date_start: date, default_date_finished: date };
                if (props.group) context.default_product_id = Number(props.group);
                this.openForm(false, "New", context);
            }
        });

        const viewSelector = this.rootRenderer().querySelector('.o_gantt_view_selector, #view-selector');
        if (viewSelector) {
            viewSelector.value = "Week";
        }
    }

    openForm(resId, name, context = {}) {
        this.actionService.doAction({
            type: 'ir.actions.act_window',
            name,
            target: 'new',
            res_id: resId || false,
            res_model: this.model,
            views: [[false, 'form']],
            context,
        }, {
            onClose: () => {
                this.env.searchModel._notify();
            }
        });
    }

    /**
    *For updating the items value while dragging the item
    */
    async UpdateItemOnDrag(item, group) {
        return this.orm.write(this.model, [Number(item.id)], {
            [this.archInfo.startDate]: this.formatDateToString(item.start),
            [this.archInfo.endDate]: this.formatDateToString(item.end),
            [group]: item.group == 'x' ? false : item.group
        });
    }
    /**
    * For getting the records in the current model and appending to the this.state.tasks
    */
    CreateTasks(records) {
        this.state.tasks = []
        records.forEach((rec) => {
            let vals = rec.data
            let randomColor = COLORS[rec.resId % 11];
            var _opacity = Math.round(Math.min(Math.max(0.5 || 1, 0), 1) * 255);
            let style = "background: repeating-linear-gradient(45deg, " + randomColor + _opacity.toString(16) + " 10px," + randomColor + " 20px)";
            let start_date = vals[this.archInfo.startDate];
            let end_date = vals[this.archInfo.endDate];
            let groupField = vals[this.archInfo.defaultGroup];
            let start = start_date ? this.formatDateTime(start_date) : null;
            let end = end_date ? this.formatDateTime(end_date) : null;
            let group;
            // For getting group id
            // if the default_group_by is applied
            if (this.default_group) {
                // Check group applied in controller
                if (this.groups.length > 0) {
                    var GroupField = vals[this.groups[0]]
                    if (Array.isArray(GroupField) && GroupField.length === 2) {
                        //If group by field is M2o field
                        group = GroupField[0]
                    } else if (GroupField && typeof GroupField === 'object' && GroupField.id) {
                        //If group by field is M2o field (object)
                        group = GroupField.id
                    } else if (typeof (GroupField) === 'string') {
                        //If group by field is Char field
                        group = this.state.groups.find(groupItem => groupItem.content === GroupField)?.id;
                    } else if (!GroupField) {
                        // If the record have false value in the grouped field
                        group = 'x'
                    }
                    // If the group is applied by adding default_group_by attribute
                } else {
                    if (Array.isArray(groupField) && groupField.length === 2) {
                        //If group by field is M2o field
                        group = groupField[0]
                    } else if (groupField && typeof groupField === 'object' && groupField.id) {
                        //If group by field is M2o field (object)
                        group = groupField.id
                    } else if (typeof (groupField) === 'string') {
                        //If group by field is Char field
                        group = this.state.groups.find(groupItem => groupItem.content === groupField)?.id;
                    } else if (!groupField) {
                        // If the record have false value in the grouped field
                        group = 'x'
                    }
                }
                // if the default_group_by is not applied
            } else if (this.groups.length > 0) {
                // Check group applied in controller
                var GroupField = vals[this.groups[0]]
                if (Array.isArray(GroupField) && GroupField.length === 2) {
                    //If group by field is M2o field
                    group = GroupField[0]
                } else if (GroupField && typeof GroupField === 'object' && GroupField.id) {
                    //If group by field is M2o field (object)
                    group = GroupField.id
                } else if (typeof (GroupField) === 'string') {
                    //If group by field is Char field
                    group = this.state.groups.find(groupItem => groupItem.content === GroupField)?.id;
                } else if (!GroupField) {
                    // If the record have false value in the grouped field
                    group = 'x'
                }
            };
            const found = this.state.tasks.some(item => item.id === rec.resId);
            let task = {
                style,
                content: vals.name,
                id: rec.resId,
                start,
                group,
            };
            if (start && !found) {
                if (end_date) {
                    task.end = end;
                } else {
                    // no end date on the record: draw a default 1-day bar so it can be selected and dragged
                    task.end = this.formatDateTime(DateTime.fromISO(start).plus({ days: 1 }));
                }
                this.state.tasks.push(task);
            }
        });
    }
    // Formats a DateTime object into a string representation in the format 'YYYY-MM-DDTHH:mm:ss'.
    formatDateTime(dateTime) {
        return dateTime.toFormat("yyyy-MM-dd'T'HH:mm:ss");
    }
    // For Generating the Groups
    CreateGroup(records) {
        this.state.groups = [];
        const processGroup = (groupField, isDefaultGroup = false) => {
            let obj = {
                content: '',
                style: 'min-width:200px;width: auto; justify-content:center; display:flex;min-height: 35px;'
            };
            if (Array.isArray(groupField) && groupField.length === 2) {
                obj.id = groupField[0];
                obj.content = groupField[1];
                const found = this.state.groups.some(item => item.id === obj.id && item.content === obj.content);
                // Preventing duplicate entries
                if (!found) {
                    this.state.groups.push(obj);
                };
            } else if (groupField && typeof groupField === 'object' && groupField.id) {
                obj.id = groupField.id;
                obj.content = groupField.displayName || groupField.display_name || groupField.id;
                const found = this.state.groups.some(item => item.id === obj.id);
                // Preventing duplicate entries
                if (!found) {
                    this.state.groups.push(obj);
                };
            } else if (typeof (groupField) === 'string') {
                obj.id = isDefaultGroup ? ++id : groupField;
                obj.content = groupField;
                const found = this.state.groups.some(item => item.content === obj.content);
                // Preventing duplicate entries
                if (!found) {
                    this.state.groups.push(obj);
                };
            }
        };
        let id = 0;
        if (this.groups.length > 0) {
            const groupBy = this.groups[0];
            // Check group applied in controller
            if (typeof groupBy === "string" && groupBy.includes(":")) {
                this.notification.add("Date is not supported", { type: "danger", sticky: true });
                this.groups = [];
                return;
            }
            records.forEach((rec) => {
                processGroup(rec.data[groupBy]);
            });
        } else if (this.default_group) { // if the default_group_by is applied
            records.forEach((rec) => {
                let vals = rec.data;
                let groupField = vals[this.archInfo.defaultGroup];
                if (groupField && groupField.c) {
                    // Checking whether the field is a date
                    this.default_group_is_date = true;
                } else {
                    processGroup(groupField, true);
                };
            });
        };
    }
    /**
    *Converting the local time to UTC formate for saving to database
    */
    formatDateToString(date) {
        return DateTime.fromJSDate(date, { zone: 'utc' }).toFormat('yyyy-MM-dd HH:mm:ss');
    }
    /**
    * Updating the view mode while switching and displaying the current period of date.
    */
    updateViewMode(mode, date = DateTime.now()) {
        let startDate = date.startOf(mode);
        let endDate = date.endOf(mode);
        const timeAxisConfig = {
            'Day': { scale: 'hour', step: 1 },
            'Year': { scale: 'month', step: 1 },
            'default': { scale: 'day', step: 1 }
        };
        this.current_window.start = startDate.toISO();
        this.current_window.end = endDate.toISO();
        this.timeline.setOptions({
            timeAxis: timeAxisConfig[mode] || timeAxisConfig['default']
        });
        const currentDateEl = this.rootRenderer().querySelector('.currentDate');
        if (currentDateEl) {
            currentDateEl.innerHTML = mode !== 'Day' ? `${startDate.toFormat('yyyy-MM-dd')} - ${endDate.toFormat('yyyy-MM-dd')}` : startDate.toFormat('yyyy-MM-dd');
        }
        this.timeline.setWindow(this.current_window);
    }
    /**
    *  Changing the view range and displaying period while clicking the navigate buttons
    */
    UpdateDateRange(value, mode) {
        const startDateTime = DateTime.fromISO(this.current_window.start);
        const nextDate = value ? startDateTime.plus({ [mode]: 1 }) : startDateTime.minus({ [mode]: 1 });
        this.updateViewMode(mode, nextDate);
    }
    today() {
        const viewSelector = this.rootRenderer().querySelector('.o_gantt_view_selector, #view-selector');
        if (viewSelector) {
            this.updateViewMode(viewSelector.value);
        }
    }
    prev() {
        const viewSelector = this.rootRenderer().querySelector('.o_gantt_view_selector, #view-selector');
        if (viewSelector) {
            this.UpdateDateRange(false, viewSelector.value);
        }
    }
    next() {
        const viewSelector = this.rootRenderer().querySelector('.o_gantt_view_selector, #view-selector');
        if (viewSelector) {
            this.UpdateDateRange(true, viewSelector.value);
        }
    }
}
GanttRenderer.template = 'manufacturing_orders_gantt_view.GanttRenderer'
