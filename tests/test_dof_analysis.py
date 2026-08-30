import importlib.util
from pathlib import Path
import unittest


MODULE_PATH = (
    Path(__file__).parents[1]
    / "dof_analysis.py"
)
SPEC = importlib.util.spec_from_file_location("dof_analysis", MODULE_PATH)
dof_analysis = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(dof_analysis)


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
        for name, value in properties.items():
            setattr(self, name, value)


class DegreeOfFreedomAnalysisTests(unittest.TestCase):
    def test_point_reports_position_without_claiming_axis(self):
        point = FakeEntity("SketchPoint")
        short, detail = dof_analysis.degree_of_freedom_hint(point)
        self.assertEqual("平面内位置", short)
        self.assertIn("未区分", detail)

    def test_line_uses_under_constrained_endpoint_state(self):
        start = FakeEntity("SketchPoint", fully_constrained=False)
        end = FakeEntity("SketchPoint", fully_constrained=True)
        line = FakeEntity(
            "SketchLine",
            startSketchPoint=start,
            endSketchPoint=end,
        )
        short, _ = dof_analysis.degree_of_freedom_hint(line)
        self.assertEqual("起点位置", short)

    def test_circle_with_constrained_center_infers_radius(self):
        center = FakeEntity("SketchPoint", fully_constrained=True)
        circle = FakeEntity("SketchCircle", centerSketchPoint=center)
        short, detail = dof_analysis.degree_of_freedom_hint(circle)
        self.assertEqual("半径", short)
        self.assertIn("推断", detail)

    def test_circle_with_free_center_does_not_claim_radius_is_free(self):
        center = FakeEntity("SketchPoint", fully_constrained=False)
        circle = FakeEntity("SketchCircle", centerSketchPoint=center)
        short, detail = dof_analysis.degree_of_freedom_hint(circle)
        self.assertIn("圆心位置", short)
        self.assertIn("半径状态待判定", short)
        self.assertIn("无法单独判断", detail)

    def test_constraint_summary_deduplicates_types(self):
        constraints = FakeCollection(
            [
                FakeEntity("CoincidentConstraint", fully_constrained=True),
                FakeEntity("CoincidentConstraint", fully_constrained=True),
                FakeEntity("HorizontalConstraint", fully_constrained=True),
            ]
        )
        line = FakeEntity("SketchLine", geometricConstraints=constraints)
        summary = dof_analysis.attached_constraint_summary(line)
        self.assertEqual("几何约束：重合、水平", summary)


if __name__ == "__main__":
    unittest.main()
