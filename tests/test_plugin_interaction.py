"""Interaction tests using a small in-memory stand-in for Fusion's adsk module."""

from __future__ import annotations

import importlib
from pathlib import Path
import sys
import types
import unittest


class _EventHandler:
    def __init__(self):
        pass


def _install_adsk_stubs() -> None:
    adsk = types.ModuleType("adsk")
    core = types.ModuleType("adsk.core")
    fusion = types.ModuleType("adsk.fusion")
    core.InputChangedEventHandler = _EventHandler
    core.CommandEventHandler = _EventHandler
    core.CommandCreatedEventHandler = _EventHandler

    class Sketch:
        @staticmethod
        def cast(value):
            return value

    fusion.Sketch = Sketch
    adsk.core = core
    adsk.fusion = fusion
    sys.modules["adsk"] = adsk
    sys.modules["adsk.core"] = core
    sys.modules["adsk.fusion"] = fusion


_install_adsk_stubs()
REPOSITORY_ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT.parent))
plugin = importlib.import_module(
    "UnderConstrainedInspector.UnderConstrainedInspector"
)


class FakeCollection:
    def __init__(self, values):
        self._values = values
        self.count = len(values)

    def item(self, index):
        return self._values[index]


class FakeEntity:
    def __init__(self, object_type, fully_constrained=False, **properties):
        self.objectType = f"adsk::fusion::{object_type}"
        self.isFullyConstrained = fully_constrained
        self.isValid = True
        self.entityToken = f"token-{id(self)}"
        self.isVisible = True
        for name, value in properties.items():
            setattr(self, name, value)


class FakeSketch:
    def __init__(self, curves=(), points=(), texts=()):
        self.sketchCurves = FakeCollection(list(curves))
        self.sketchPoints = FakeCollection(list(points))
        self.sketchTexts = FakeCollection(list(texts))


class FakeCheck:
    def __init__(self):
        self.value = False


class FakeSelectionInput:
    def __init__(self, accept=True):
        self.accept = accept
        self.clear_count = 0
        self.added = []

    def clearSelection(self):
        self.clear_count += 1

    def addSelection(self, entity):
        self.added.append(entity)
        return self.accept


class FakeActiveSelections(FakeSelectionInput):
    def clear(self):
        self.clear_count += 1

    def add(self, entity):
        self.added.append(entity)
        return self.accept


class FakeTable:
    def __init__(self):
        self.selectedRow = -1


class FakeDetail:
    def __init__(self):
        self.text = ""


class FakeToolbarControl:
    def __init__(self):
        self.isValid = True
        self.isPromoted = False
        self.delete_count = 0

    def deleteMe(self):
        self.delete_count += 1
        self.isValid = False


class FakeToolbarControls:
    def __init__(self, existing):
        self.existing = existing
        self.added_definitions = []
        self.created = []

    def itemById(self, _command_id):
        return self.existing

    def addCommand(self, command_definition):
        self.added_definitions.append(command_definition)
        control = FakeToolbarControl()
        self.created.append(control)
        return control


class FakeToolbarPanels:
    def __init__(self, panels):
        self.panels = panels

    def itemById(self, panel_id):
        return self.panels.get(panel_id)


class PluginInteractionTests(unittest.TestCase):
    def tearDown(self):
        plugin._ui = None

    def test_scan_lists_only_under_constrained_curves_points_and_texts(self):
        under_line = FakeEntity("SketchLine")
        full_circle = FakeEntity("SketchCircle", fully_constrained=True)
        under_point = FakeEntity("SketchPoint")
        under_text = FakeEntity("SketchText")
        sketch = FakeSketch(
            curves=(under_line, full_circle),
            points=(under_point,),
            texts=(under_text,),
        )

        records = plugin._collect_under_constrained(sketch)

        self.assertEqual(3, len(records))
        self.assertEqual(
            [under_line, under_point, under_text],
            [record["entity"] for record in records],
        )
        self.assertEqual(["曲线", "点", "文字"], [r["category"] for r in records])

    def test_select_record_adds_exact_entity_to_command_selection(self):
        entity = FakeEntity("SketchPoint")
        selection = FakeSelectionInput(accept=True)
        checks = [FakeCheck(), FakeCheck()]
        table = FakeTable()
        detail = FakeDetail()
        session = plugin._InspectorSession.__new__(plugin._InspectorSession)
        session.records = [
            {
                "entity": entity,
                "detail": "点 1",
                "visible": True,
            }
        ]
        session._row_checks = checks
        session.selection_input = selection
        session.table = table
        session.detail_input = detail
        session._selecting = False

        session.select_record(0)

        self.assertEqual(1, selection.clear_count)
        self.assertEqual([entity], selection.added)
        self.assertTrue(checks[0].value)
        self.assertFalse(checks[1].value)
        self.assertEqual(1, table.selectedRow)
        self.assertIn("已在画布中选中并高亮", detail.text)

    def test_select_record_falls_back_to_active_selection_set(self):
        entity = FakeEntity("SketchText")
        command_selection = FakeSelectionInput(accept=False)
        active_selection = FakeActiveSelections(accept=True)
        plugin._ui = types.SimpleNamespace(activeSelections=active_selection)
        detail = FakeDetail()
        session = plugin._InspectorSession.__new__(plugin._InspectorSession)
        session.records = [
            {
                "entity": entity,
                "detail": "文字 1",
                "visible": True,
            }
        ]
        session._row_checks = [FakeCheck()]
        session.selection_input = command_selection
        session.table = FakeTable()
        session.detail_input = detail
        session._selecting = False

        session.select_record(0)

        self.assertEqual([entity], command_selection.added)
        self.assertEqual([entity], active_selection.added)
        self.assertIn("已在画布中选中并高亮", detail.text)

    def test_pick_event_routes_row_index_to_selection(self):
        selected_indexes = []
        session = types.SimpleNamespace(
            select_record=selected_indexes.append,
            table=None,
        )
        handler = plugin._InputChangedHandler(session)
        changed = types.SimpleNamespace(id="pick_4", value=True)

        handler.notify(types.SimpleNamespace(input=changed))

        self.assertEqual([4], selected_indexes)

    def test_toolbar_registration_replaces_stale_controls(self):
        stale_controls = [FakeToolbarControl(), FakeToolbarControl()]
        panel_controls = [
            FakeToolbarControls(stale_controls[0]),
            FakeToolbarControls(stale_controls[1]),
        ]
        panels = {
            "SketchConstraintsPanel": types.SimpleNamespace(
                controls=panel_controls[0]
            ),
            "SolidScriptsAddinsPanel": types.SimpleNamespace(
                controls=panel_controls[1]
            ),
        }
        workspace = types.SimpleNamespace(
            toolbarPanels=FakeToolbarPanels(panels)
        )
        plugin._ui = types.SimpleNamespace(
            workspaces=types.SimpleNamespace(
                itemById=lambda _workspace_id: workspace
            )
        )
        plugin._controls.clear()
        command_definition = object()

        plugin._add_toolbar_controls(command_definition)

        self.assertEqual([1, 1], [c.delete_count for c in stale_controls])
        self.assertEqual(
            [[command_definition], [command_definition]],
            [c.added_definitions for c in panel_controls],
        )


if __name__ == "__main__":
    unittest.main()
