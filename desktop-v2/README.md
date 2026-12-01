# Notch CN Companion V2.0

Windows 桌面双语术语伴侣。它不修改 Notch 的安装文件。

## 功能
- 离线读取仓库中的 CSV 术语库
- 中文/英文实时搜索、模块筛选、参数说明
- 窗口置顶
- 全局快捷键：优先 Ctrl + Shift + Space；若冲突则尝试 Ctrl + Alt + Space

## 运行
1. 安装 Python 3（Windows 安装时勾选 Add Python to PATH）。
2. 将整个仓库下载并解压。
3. 双击 run_windows.bat，或在项目根目录运行 python app.py。
4. 确保 CSV 位于 docs/glossary/ 目录。

## 打包为 EXE
双击 build_windows.bat。脚本会安装 PyInstaller 并生成 dist/NotchCNCompanion.exe。
首次打包需要联网下载 PyInstaller。最终 EXE 不修改 Notch 文件。

## 已知限制
- 当前版本是外置词典，不会直接替换 Notch 界面文字。
- 全局快捷键可能与 Windows 输入法或其他软件冲突；若 Ctrl+Shift+Space 被占用会尝试 Ctrl+Alt+Space。
- OCR、鼠标悬浮识别、自动更新尚未包含在 V2.0。
- 当前词条解释沿用仓库 V1.2 术语表，待后续按用户实际 Notch 版本继续校对。

项目：https://github.com/KIAkio/Notch-CN-Companion
