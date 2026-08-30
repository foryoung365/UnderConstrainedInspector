# UnderConstrainedInspector

[中文](#中文说明) · [English](#english)

An interactive Autodesk Fusion add-in for finding, locating, and highlighting under-constrained sketch entities.

用于查找、定位并高亮 Autodesk Fusion 草图中未完全约束元素的交互式检查插件。

![UnderConstrainedInspector handcuffs icon](Resources/Handcuffs/32x32.svg)

## 中文说明

UnderConstrainedInspector 用于扫描当前正在编辑的 Fusion 草图，列出 Fusion API 判定为未完全约束的曲线、草图点和文字。用户可以从交互式列表中选择对象，在画布中定位并高亮对应元素，同时查看已附着约束及保守的自由度线索。

插件只执行检查和选择，不会修改草图几何、尺寸或约束。

### 主要功能

- 扫描当前编辑草图中的曲线、草图点和文字。
- 仅列出 `isFullyConstrained == False` 的元素。
- 单击或勾选列表条目后，在 Fusion 画布中选择并高亮对应对象。
- 显示元素类型、可见性、附着的几何约束和尺寸约束。
- 针对点、直线、圆、圆弧和样条提供保守的自由度线索。
- 使用适配浅色和深色主题的手铐 SVG 工具栏图标。
- 全程只读，不会自动增加、删除或修改约束。

### 安装

1. 下载仓库 ZIP 文件并解压，确保插件目录名为 `UnderConstrainedInspector`。
2. 将完整目录复制到 Fusion 的附加模块目录：

   Windows：

   ```text
   %APPDATA%\Autodesk\Autodesk Fusion\API\AddIns\UnderConstrainedInspector
   ```

   macOS：

   ```text
   ~/Library/Application Support/Autodesk/Autodesk Fusion/API/AddIns/UnderConstrainedInspector
   ```

3. 启动 Fusion，按 `Shift+S` 打开“脚本和附加模块”。
4. 切换到“附加模块”页面，选择 `UnderConstrainedInspector`，然后选择“运行”。
5. 建议启用“启动时运行”。

Fusion 没有单独的本地插件“安装”按钮。也可以在“附加模块”页面使用绿色加号或文件夹按钮，直接选择解压后的完整插件目录。

### 使用

1. 打开一个 Fusion 设计。
2. 双击目标草图，进入草图编辑状态。
3. 选择带有手铐图标的“未完全约束检查器”。
4. 在列表中选择需要定位的元素。
5. 查看画布高亮结果及“元素详情”中的约束和自由度线索。
6. 修改草图约束后，关闭检查器并重新启动，以重新扫描当前状态。

### 自由度说明

Fusion 公共 API 能够报告元素是否完全约束，但不公开约束求解器内部的逐元素自由度向量或精确自由度数量。因此，本插件提供的是基于端点、圆心、控制点和附着约束的保守线索，不会把推断表述为精确求解结果。

### 已知限制

- 必须先进入草图编辑状态。
- 当前版本在命令启动时扫描；修改约束后需要重新运行检查器。
- 投影、参考或派生几何可能由 Fusion 标记为不可编辑。
- 当前版本已在 Windows 版 Fusion 2026 中完成运行验证；macOS 清单兼容，但尚未完成实际设备验证。

## English

UnderConstrainedInspector scans the sketch currently being edited in Autodesk Fusion and lists curves, sketch points, and text that the Fusion API reports as not fully constrained. Its interactive list lets you locate and highlight individual entities while reviewing attached constraints and conservative degree-of-freedom hints.

The add-in is read-only. It does not modify sketch geometry, dimensions, or constraints.

### Features

- Scans curves, sketch points, and text in the active edit sketch.
- Lists only entities where `isFullyConstrained == False`.
- Selects and highlights an entity in the Fusion canvas from the interactive list.
- Displays entity type, visibility, geometric constraints, and dimensional constraints.
- Provides conservative freedom hints for points, lines, circles, arcs, and splines.
- Includes handcuffs-themed SVG toolbar icons for light and dark Fusion themes.
- Never adds, removes, or changes sketch constraints.

### Installation

1. Download and extract the repository ZIP. Keep the folder name `UnderConstrainedInspector`.
2. Copy the complete folder into the Fusion add-ins directory:

   Windows:

   ```text
   %APPDATA%\Autodesk\Autodesk Fusion\API\AddIns\UnderConstrainedInspector
   ```

   macOS:

   ```text
   ~/Library/Application Support/Autodesk/Autodesk Fusion/API/AddIns/UnderConstrainedInspector
   ```

3. Start Fusion and press `Shift+S` to open **Scripts and Add-Ins**.
4. Open the **Add-Ins** tab, select `UnderConstrainedInspector`, and choose **Run**.
5. Enable **Run on Startup** if desired.

Fusion does not provide a separate “Install” button for local add-ins. You can also use the green plus or folder button on the Add-Ins tab and select the extracted add-in folder directly.

### Usage

1. Open a Fusion design.
2. Double-click a sketch to enter sketch edit mode.
3. Choose **Under-Constrained Inspector**, identified by the handcuffs icon.
4. Select an entity from the list.
5. Review the canvas highlight, attached constraints, and freedom hints.
6. After changing sketch constraints, close and reopen the inspector to rescan.

### Degree-of-freedom note

The public Fusion API reports whether an entity is fully constrained, but it does not expose the solver's exact per-entity degree-of-freedom vector or count. This add-in therefore presents conservative hints derived from public endpoint, center-point, control-point, and attached-constraint information.

### Limitations

- A sketch must already be open in edit mode.
- The current version scans when the command starts; reopen it after changing constraints.
- Projected, referenced, or derived geometry may be reported as non-editable by Fusion.
- Runtime validation has been completed on Fusion 2026 for Windows. The manifest supports macOS, but macOS has not yet been validated on a physical device.

## Development

Run the local test suite from the repository root:

```powershell
python -m unittest discover -s tests -v
```

The tests cover degree-of-freedom hinting, entity collection, list-selection routing, stale toolbar-control replacement, and SVG resource validation.

## License

Released under the [MIT License](LICENSE).
