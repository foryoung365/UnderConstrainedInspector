"""Conservative degree-of-freedom hints for Fusion sketch entities.

Fusion exposes ``SketchEntity.isFullyConstrained`` but does not expose the
constraint solver's per-entity degree-of-freedom vector.  This module only
derives hints from public sub-entity state (for example, a line's endpoints or
a circle's center).  It deliberately avoids claiming an exact DOF count.
"""

from __future__ import annotations

from typing import Any, Iterable


TYPE_LABELS = {
    "SketchPoint": "点",
    "SketchLine": "直线",
    "SketchCircle": "圆",
    "SketchArc": "圆弧",
    "SketchEllipticalArc": "椭圆弧",
    "SketchEllipse": "椭圆",
    "SketchFittedSpline": "拟合样条",
    "SketchControlPointSpline": "控制点样条",
    "SketchConicCurve": "圆锥曲线",
    "SketchFixedSpline": "固定样条",
    "SketchText": "文字",
}


CONSTRAINT_LABELS = {
    "CoincidentConstraint": "重合",
    "CollinearConstraint": "共线",
    "ConcentricConstraint": "同心",
    "EqualConstraint": "相等",
    "HorizontalConstraint": "水平",
    "HorizontalPointsConstraint": "水平点",
    "MidPointConstraint": "中点",
    "OffsetConstraint": "偏移",
    "ParallelConstraint": "平行",
    "PerpendicularConstraint": "垂直",
    "SmoothConstraint": "曲率连续",
    "SymmetryConstraint": "对称",
    "TangentConstraint": "相切",
    "VerticalConstraint": "竖直",
    "VerticalPointsConstraint": "竖直点",
}


DIMENSION_LABELS = {
    "SketchAngularDimension": "角度尺寸",
    "SketchConcentricCircleDimension": "同心圆尺寸",
    "SketchDiameterDimension": "直径尺寸",
    "SketchDistanceBetweenLineAndPlanarSurfaceDimension": "线面距离",
    "SketchDistanceBetweenPointAndSurfaceDimension": "点面距离",
    "SketchDistanceDimension": "距离尺寸",
    "SketchEllipseMajorRadiusDimension": "椭圆长半径",
    "SketchEllipseMinorRadiusDimension": "椭圆短半径",
    "SketchLinearDiameterDimension": "线性直径",
    "SketchOffsetCurvesDimension": "偏移尺寸",
    "SketchRadialDimension": "半径尺寸",
}


def api_type_name(obj: Any) -> str:
    """Return the final component of an Autodesk API object type string."""
    object_type = getattr(obj, "objectType", "") or ""
    return object_type.rsplit("::", 1)[-1] or type(obj).__name__


def type_label(obj: Any) -> str:
    return TYPE_LABELS.get(api_type_name(obj), api_type_name(obj))


def is_under_constrained(obj: Any) -> bool:
    """Return True only when Fusion explicitly reports an entity as not full."""
    try:
        return not bool(obj.isFullyConstrained)
    except Exception:
        return False


def _safe_get(obj: Any, name: str) -> Any:
    try:
        return getattr(obj, name, None)
    except Exception:
        return None


def _point_hint(obj: Any, property_name: str, label: str) -> str | None:
    point = _safe_get(obj, property_name)
    return label if point is not None and is_under_constrained(point) else None


def _iter_collection(collection: Any) -> Iterable[Any]:
    if collection is None:
        return
    try:
        for index in range(collection.count):
            yield collection.item(index)
    except Exception:
        return


def _spline_point_hints(entity: Any) -> list[str]:
    hints: list[str] = []
    for property_name, label in (
        ("fitPoints", "拟合点位置"),
        ("controlPoints", "控制点位置"),
    ):
        collection = _safe_get(entity, property_name)
        under_count = sum(1 for point in _iter_collection(collection) if is_under_constrained(point))
        if under_count:
            hints.append(f"{label}（{under_count} 个未完全约束）")
    return hints


def degree_of_freedom_hint(entity: Any) -> tuple[str, str]:
    """Return a short and detailed conservative DOF description."""
    entity_type = api_type_name(entity)
    hints: list[str] = []
    inference = ""

    if entity_type == "SketchPoint":
        hints.append("平面内位置")
        inference = "公开 API 未区分该点剩余的是 X、Y，还是两个方向。"
    elif entity_type == "SketchLine":
        for property_name, label in (
            ("startSketchPoint", "起点位置"),
            ("endSketchPoint", "终点位置"),
        ):
            hint = _point_hint(entity, property_name, label)
            if hint:
                hints.append(hint)
        if not hints:
            hints.append("长度或方向")
            inference = "两个端点均未报告位置自由度，剩余状态按直线参数推断。"
        else:
            inference = "由起点、终点的约束状态推断；无法进一步拆分 X/Y、长度和角度。"
    elif entity_type == "SketchCircle":
        center_hint = _point_hint(entity, "centerSketchPoint", "圆心位置")
        if center_hint:
            hints.append(center_hint)
            hints.append("半径状态待判定")
            inference = "圆心仍可移动时，公开 API 无法单独判断半径是否还可变化。"
        else:
            hints.append("半径")
            inference = "圆心已完全约束而圆仍未完全约束，据此推断剩余项为半径。"
    elif entity_type in {"SketchArc", "SketchEllipticalArc"}:
        for property_name, label in (
            ("centerSketchPoint", "圆心位置"),
            ("startSketchPoint", "起点位置"),
            ("endSketchPoint", "终点位置"),
        ):
            hint = _point_hint(entity, property_name, label)
            if hint:
                hints.append(hint)
        if not hints:
            hints.append("半径或端点角度")
        inference = "由圆心和端点状态推断；精确的半径、起始角和扫掠角自由度未由 API 公开。"
    elif "Spline" in entity_type:
        hints.extend(_spline_point_hints(entity))
        if not hints:
            hints.append("样条控制形状或位置")
        inference = "依据公开的拟合点或控制点状态汇总，未计算求解器内部自由度数量。"
    elif entity_type in {"SketchEllipse", "SketchConicCurve"}:
        center_hint = _point_hint(entity, "centerSketchPoint", "中心位置")
        if center_hint:
            hints.append(center_hint)
        hints.append("轴长、方向或曲线形状")
        inference = "公开 API 未提供这些参数各自的约束状态。"
    elif entity_type == "SketchText":
        hints.append("文字框位置、方向或尺寸")
        inference = "Fusion 仅报告文字元素整体未完全约束。"
    else:
        hints.append("几何位置、尺寸或方向")
        inference = "此元素类型没有可公开读取的逐参数自由度。"

    short = "；".join(hints)
    detail = f"自由度线索：{short}。{inference}"
    return short, detail


def _attached_items(entity: Any, property_name: str, labels: dict[str, str]) -> list[str]:
    values: list[str] = []
    seen: set[str] = set()
    for item in _iter_collection(_safe_get(entity, property_name)):
        name = api_type_name(item)
        label = labels.get(name, name)
        if label not in seen:
            seen.add(label)
            values.append(label)
    return values


def attached_constraint_summary(entity: Any) -> str:
    constraints = _attached_items(entity, "geometricConstraints", CONSTRAINT_LABELS)
    dimensions = _attached_items(entity, "sketchDimensions", DIMENSION_LABELS)
    sections: list[str] = []
    if constraints:
        sections.append("几何约束：" + "、".join(constraints))
    if dimensions:
        sections.append("尺寸约束：" + "、".join(dimensions))
    return "；".join(sections) if sections else "未读取到直接附着的约束或尺寸"


def entity_flags(entity: Any) -> list[str]:
    flags: list[str] = []
    for property_name, label in (
        ("isConstruction", "构造"),
        ("isReference", "参考"),
        ("isLinked", "投影/链接"),
        ("isFixed", "固定"),
    ):
        try:
            if bool(getattr(entity, property_name)):
                flags.append(label)
        except Exception:
            continue
    return flags
