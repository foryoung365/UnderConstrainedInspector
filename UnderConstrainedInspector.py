"""Fusion add-in: inspect and highlight under-constrained sketch entities."""

from __future__ import annotations

import os
import traceback

import adsk.core
import adsk.fusion

from . import dof_analysis


# Fusion command and toolbar identifiers accept a restricted identifier syntax.
# Keep these to ASCII letters, digits, and underscores; domain-style IDs with
# dots or hyphens are rejected by Fusion 2026 as "invalid id".
COMMAND_ID = "UnderConstrainedInspector_Command"
COMMAND_NAME = "未完全约束检查器"
COMMAND_DESCRIPTION = "列出当前编辑草图中未完全约束的元素，并定位和高亮所选对象。"
FALLBACK_PANEL_ID = "UnderConstrainedInspector_Panel"
RESOURCE_FOLDER = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "Resources",
    "Handcuffs",
)

_app: adsk.core.Application | None = None
_ui: adsk.core.UserInterface | None = None
_handlers: list[object] = []
_controls: list[adsk.core.CommandControl] = []
_custom_panels: list[adsk.core.ToolbarPanel] = []
_command_handler_groups: list[list[object]] = []


def _log(message: str) -> None:
    if _app:
        _app.log(f"[{COMMAND_NAME}] {message}")


def _active_sketch() -> adsk.fusion.Sketch | None:
    if not _app:
        return None
    try:
        return adsk.fusion.Sketch.cast(_app.activeEditObject)
    except Exception:
        return None


def _iter_collection(collection):
    for index in range(collection.count):
        yield collection.item(index)


def _entity_token(entity) -> str:
    try:
        return entity.entityToken
    except Exception:
        return ""


def _entity_is_visible(entity) -> bool:
    try:
        return bool(entity.isVisible)
    except Exception:
        return True


def _collect_under_constrained(sketch: adsk.fusion.Sketch) -> list[dict]:
    """Collect every public sketch-entity collection without mutating the sketch."""
    records: list[dict] = []
    collections = (
        ("曲线", sketch.sketchCurves),
        ("点", sketch.sketchPoints),
        ("文字", sketch.sketchTexts),
    )
    ordinal = 0
    for category, collection in collections:
        for entity in _iter_collection(collection):
            if not entity or not entity.isValid:
                continue
            if not dof_analysis.is_under_constrained(entity):
                continue
            ordinal += 1
            type_label = dof_analysis.type_label(entity)
            flags = dof_analysis.entity_flags(entity)
            short_dof, detail_dof = dof_analysis.degree_of_freedom_hint(entity)
            constraint_summary = dof_analysis.attached_constraint_summary(entity)
            display_name = f"{category} {ordinal} · {type_label}"
            if flags:
                display_name += " [" + "/".join(flags) + "]"
            records.append(
                {
                    "entity": entity,
                    "token": _entity_token(entity),
                    "category": category,
                    "type": type_label,
                    "name": display_name,
                    "dof": short_dof,
                    "detail": (
                        f"{display_name}\n"
                        f"Fusion 状态：未完全约束\n"
                        f"{detail_dof}\n"
                        f"{constraint_summary}\n"
                        "说明：自由度线索属于保守推断，不是 Fusion 求解器的精确自由度计数。"
                    ),
                    "visible": _entity_is_visible(entity),
                }
            )
    return records


class _InspectorSession:
    def __init__(self, command: adsk.core.Command, sketch: adsk.fusion.Sketch):
        self.command = command
        self.sketch = sketch
        self.records = _collect_under_constrained(sketch)
        self.table: adsk.core.TableCommandInput | None = None
        self.selection_input: adsk.core.SelectionCommandInput | None = None
        self.detail_input: adsk.core.TextBoxCommandInput | None = None
        self._row_checks: list[adsk.core.BoolValueCommandInput] = []
        self._selecting = False
        self._build_ui()

    def _build_ui(self) -> None:
        inputs = self.command.commandInputs
        status = "已完全约束" if self.sketch.isFullyConstrained else "存在未完全约束元素"
        summary = (
            f"草图：{self.sketch.name}<br>"
            f"状态：{status}<br>"
            f"扫描结果：{len(self.records)} 个未完全约束元素。"
        )
        summary_input = inputs.addTextBoxCommandInput("summary", "扫描摘要", summary, 3, True)
        summary_input.isFullWidth = True

        if not self.records:
            empty = inputs.addTextBoxCommandInput(
                "empty",
                "结果",
                "当前草图没有由 Fusion API 报告为未完全约束的元素。",
                2,
                True,
            )
            empty.isFullWidth = True
            return

        self.table = inputs.addTableCommandInput(
            "entityTable", "未完全约束元素", 4, "1:3:6:8"
        )
        # Fusion validates each assignment immediately. Its default maximum is
        # four rows, so the maximum must be raised before a six-row minimum.
        self.table.maximumVisibleRows = min(12, max(6, len(self.records)))
        self.table.minimumVisibleRows = min(6, len(self.records))
        self.table.hasGrid = True

        headers = ("选取", "类型", "元素", "自由度线索")
        for column, text in enumerate(headers):
            header = inputs.addStringValueInput(f"header_{column}", "", text)
            header.isReadOnly = True
            self.table.addCommandInput(header, 0, column)

        for record_index, record in enumerate(self.records):
            row = record_index + 1
            check = inputs.addBoolValueInput(
                f"pick_{record_index}", "", True, "", False
            )
            self._row_checks.append(check)
            self.table.addCommandInput(check, row, 0)

            values = (record["type"], record["name"], record["dof"])
            for offset, value in enumerate(values, start=1):
                cell = inputs.addStringValueInput(
                    f"cell_{record_index}_{offset}", "", value
                )
                cell.isReadOnly = True
                self.table.addCommandInput(cell, row, offset)

        self.selection_input = inputs.addSelectionInput(
            "locatedEntity", "画布高亮", "从上方列表勾选一个元素"
        )
        self.selection_input.addSelectionFilter("SketchCurves")
        self.selection_input.addSelectionFilter("SketchPoints")
        self.selection_input.addSelectionFilter("Texts")
        self.selection_input.setSelectionLimits(0, 1)

        self.detail_input = inputs.addTextBoxCommandInput(
            "details",
            "元素详情",
            "请在表格第一列勾选一个元素。",
            7,
            True,
        )
        self.detail_input.isFullWidth = True

        note = inputs.addTextBoxCommandInput(
            "apiNote",
            "API 限制",
            (
                "Fusion 公共 API 可以准确报告每个元素是否完全约束，但不公开求解器的逐元素 "
                "X/Y/旋转自由度向量。插件显示的是基于端点、圆心及控制点状态的保守线索。"
            ),
            4,
            True,
        )
        note.isFullWidth = True

    def select_record(self, record_index: int) -> None:
        if self._selecting:
            return
        if record_index < 0 or record_index >= len(self.records):
            return
        self._selecting = True
        try:
            record = self.records[record_index]
            entity = record["entity"]
            if not entity or not entity.isValid:
                if self.detail_input:
                    self.detail_input.text = "该元素已经失效。请关闭检查器后重新运行扫描。"
                return

            for index, check in enumerate(self._row_checks):
                check.value = index == record_index

            selected = False
            if self.selection_input:
                self.selection_input.clearSelection()
                selected = bool(self.selection_input.addSelection(entity))

            # Fallback for entity types a SelectionCommandInput filter cannot accept.
            if not selected and _ui:
                try:
                    _ui.activeSelections.clear()
                    selected = bool(_ui.activeSelections.add(entity))
                except Exception:
                    selected = False

            if self.table:
                self.table.selectedRow = record_index + 1
            if self.detail_input:
                visibility = "可见" if record["visible"] else "当前不可见"
                selection_status = "已在画布中选中并高亮" if selected else "未能加入当前选择集"
                self.detail_input.text = (
                    f"{record['detail']}\n可见性：{visibility}\n定位结果：{selection_status}"
                )
        finally:
            self._selecting = False


class _InputChangedHandler(adsk.core.InputChangedEventHandler):
    def __init__(self, session: _InspectorSession):
        super().__init__()
        self.session = session

    def notify(self, args: adsk.core.InputChangedEventArgs):
        try:
            changed = args.input
            if changed.id.startswith("pick_") and changed.value:
                self.session.select_record(int(changed.id.split("_", 1)[1]))
                return

            if changed.id == "entityTable" and self.session.table:
                row = self.session.table.selectedRow
                if row > 0:
                    self.session.select_record(row - 1)
        except Exception:
            _log("处理列表选择失败：\n" + traceback.format_exc())


class _DestroyHandler(adsk.core.CommandEventHandler):
    def __init__(self, handler_group: list[object]):
        super().__init__()
        self.handler_group = handler_group

    def notify(self, args: adsk.core.CommandEventArgs):
        for handler in list(self.handler_group):
            if handler in _handlers:
                _handlers.remove(handler)
        if self.handler_group in _command_handler_groups:
            _command_handler_groups.remove(self.handler_group)
        self.handler_group.clear()


class _CommandCreatedHandler(adsk.core.CommandCreatedEventHandler):
    def notify(self, args: adsk.core.CommandCreatedEventArgs):
        try:
            sketch = _active_sketch()
            if not sketch:
                if _ui:
                    _ui.messageBox(
                        "请先双击一个草图进入编辑状态，再启动“未完全约束检查器”。",
                        COMMAND_NAME,
                    )
                return

            command = args.command
            command.isRepeatable = True
            session = _InspectorSession(command, sketch)
            handler_group: list[object] = []
            _command_handler_groups.append(handler_group)

            input_handler = _InputChangedHandler(session)
            command.inputChanged.add(input_handler)
            _handlers.append(input_handler)
            handler_group.append(input_handler)

            destroy_handler = _DestroyHandler(handler_group)
            command.destroy.add(destroy_handler)
            _handlers.append(destroy_handler)
            handler_group.append(destroy_handler)
        except Exception:
            message = "创建检查器界面失败：\n" + traceback.format_exc()
            _log(message)
            if _ui:
                _ui.messageBox(message, COMMAND_NAME)


def _add_toolbar_controls(command_definition: adsk.core.CommandDefinition) -> None:
    """Add the command to sketch constraints and the add-ins panel when present."""
    if not _ui:
        return
    workspace = _ui.workspaces.itemById("FusionSolidEnvironment")
    if not workspace:
        return

    for panel_id in ("SketchConstraintsPanel", "SolidScriptsAddinsPanel"):
        panel = workspace.toolbarPanels.itemById(panel_id)
        if not panel:
            continue
        existing = panel.controls.itemById(COMMAND_ID)
        # A previous interpreter context can disappear without Fusion removing
        # its toolbar control. Such a control remains visible but points at a
        # dead command definition, so always bind a fresh control here.
        if existing:
            existing.deleteMe()
        control = panel.controls.addCommand(command_definition)
        control.isPromoted = True
        _controls.append(control)

    # UI panel identifiers can differ between Fusion releases. Ensure there is
    # always at least one reachable button if neither standard panel is present.
    if not _controls:
        panel = workspace.toolbarPanels.itemById(FALLBACK_PANEL_ID)
        if not panel:
            panel = workspace.toolbarPanels.add(FALLBACK_PANEL_ID, "草图检查")
            _custom_panels.append(panel)
        existing = panel.controls.itemById(COMMAND_ID)
        if existing:
            existing.deleteMe()
        control = panel.controls.addCommand(command_definition)
        control.isPromoted = True
        _controls.append(control)


def _delete_stale_registration() -> None:
    """Remove UI objects left by an add-in context that is no longer running."""
    if not _ui:
        return
    workspace = _ui.workspaces.itemById("FusionSolidEnvironment")
    if workspace:
        for panel_id in (
            "SketchConstraintsPanel",
            "SolidScriptsAddinsPanel",
            FALLBACK_PANEL_ID,
        ):
            panel = workspace.toolbarPanels.itemById(panel_id)
            if not panel:
                continue
            control = panel.controls.itemById(COMMAND_ID)
            if control:
                control.deleteMe()
    _controls.clear()

    command_definition = _ui.commandDefinitions.itemById(COMMAND_ID)
    if command_definition:
        command_definition.deleteMe()


def run(context):
    global _app, _ui
    try:
        _app = adsk.core.Application.get()
        _ui = _app.userInterface

        _delete_stale_registration()
        command_definition = _ui.commandDefinitions.addButtonDefinition(
            COMMAND_ID,
            COMMAND_NAME,
            COMMAND_DESCRIPTION,
            RESOURCE_FOLDER,
        )

        created_handler = _CommandCreatedHandler()
        command_definition.commandCreated.add(created_handler)
        _handlers.append(created_handler)
        _add_toolbar_controls(command_definition)
        _log("插件已经加载。")

        # When the user clicks Run while already editing a sketch, open the
        # inspector immediately. The toolbar button remains available later.
        if _active_sketch():
            command_definition.execute()
    except Exception:
        message = "加载插件失败：\n" + traceback.format_exc()
        _log(message)
        if _ui:
            _ui.messageBox(message, COMMAND_NAME)


def stop(context):
    global _app, _ui
    try:
        for control in list(_controls):
            if control and control.isValid:
                control.deleteMe()
        _controls.clear()

        for panel in list(_custom_panels):
            if panel and panel.isValid:
                panel.deleteMe()
        _custom_panels.clear()

        if _ui:
            command_definition = _ui.commandDefinitions.itemById(COMMAND_ID)
            if command_definition:
                command_definition.deleteMe()
        _handlers.clear()
        _command_handler_groups.clear()
        _log("插件已经卸载。")
    except Exception:
        _log("卸载插件失败：\n" + traceback.format_exc())
    finally:
        _ui = None
        _app = None
