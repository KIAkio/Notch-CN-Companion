# Notch CN Companion V2.1

Windows 桌面双语术语伴侣。它不修改 Notch 的安装文件。

## 功能
- 离线读取仓库中的 CSV 术语库
- 中文/英文实时搜索、模块筛选、参数说明
- 鼠标悬停词条显示双语注释
- 第一阶段 Live Hover：识别鼠标是否位于 Notch.exe 主窗口，并显示不抢焦点、鼠标穿透的悬浮提示框（当前为识别链路测试提示，尚未读取实际英文控件文字）
- 窗口置顶
- 全局快捷键：优先 Ctrl + Shift + Space；若冲突则尝试 Ctrl + Alt + Space
- 启动时自动检查 GitHub 最新提交；发现更新后自动下载、替换并重启
- 窗口内「检查更新」按钮，可手动检查并安装最新版本

## 运行
1. 安装 Python 3.12（Windows 安装时勾选 Add Python to PATH，并确保安装 Tcl/Tk）。
2. 将整个仓库 ZIP 下载并解压。
3. 双击 run_windows.bat。
4. 确保 CSV 位于仓库的 docs/glossary/ 目录。

## 自动更新说明
- 自动更新适用于通过 run_windows.bat 启动的源码版。
- 首次启动会记录当前 GitHub 提交作为基准；以后每次启动会检查是否有新提交。
- 发现新提交后，程序下载 GitHub 主分支 ZIP，由独立更新进程等待主程序退出，再替换 desktop-v2 程序文件及 docs/glossary 术语库并自动重启。
- 网络不可用或更新失败时，当前程序不会因此退出。
- .update_state 保存已应用的提交标识；用户数据目录和该状态文件不会被更新包覆盖。
- 当前 PyInstaller EXE 版尚未接入自动更新，请使用源码版启动以使用该功能。

## 打包为 EXE
双击 build_windows.bat。脚本会安装 PyInstaller 并生成 dist/NotchCNCompanion.exe。EXE 自动更新将在后续版本接入。

## 已知限制
- 当前版本仍是外置辅助工具，不会直接替换 Notch 界面文字。
- Live Hover 第一阶段只完成 Notch 窗口检测和悬浮层定位；第二阶段才接入 Windows UI Automation/OCR 读取真实英文，再匹配术语库。
- 自动更新需要能够访问 GitHub。
- 当前词条解释沿用仓库 V1.2 术语表，待后续按用户实际 Notch 版本继续校对。

项目：https://github.com/KIAkio/Notch-CN-Companion
