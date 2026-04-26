# crop-overlay

图片切割覆盖工具。从源图片框选区域，自动叠加到目标图片上，调整位置和大小后导出合成结果。

## 安装

需要 Python 3.14+，推荐使用 [uv](https://docs.astral.sh/uv/)：

```bash
uv sync
```

或直接用 pip：

```bash
pip install pillow
```

## 运行

```bash
uv run python main.py
```

## 使用方法

1. 点击 **加载源图片** 加载要切割的图片（左侧面板）
2. 点击 **加载目标图片** 加载要合成的目标图片（右侧面板）
3. 在左侧源图片上 **鼠标拖拽框选** 要切割的区域
4. 切块会自动出现在右侧目标图片上
5. 在右侧调整覆盖层位置和大小
6. 点击 **导出结果** 保存合成图片

### 操作说明

| 操作 | 作用 |
|------|------|
| 滚轮 | 缩放画布（左/右面板均可，以鼠标位置为锚点） |
| 拖拽覆盖层 | 移动切块位置 |
| 拖拽右下角手柄 | 缩放切块大小 |
| 重置按钮 | 恢复覆盖层到中心位置，画布缩放重置为 1:1 |

### 导出格式

- PNG（默认，支持透明通道）
- JPEG

## 打包为 exe

```bash
uv run pyinstaller --onefile --windowed --name crop_overlay main.py
```

打包后的单文件在 `dist/crop_overlay.exe`，双击即可运行，无需 Python 环境。

## 技术栈

- Python 3.14
- tkinter（GUI）
- Pillow（图像处理）
- PyInstaller（打包）
