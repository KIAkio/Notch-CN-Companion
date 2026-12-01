# Notch CN Companion

Notch Builder 2026.2 的中英双语辅助词库项目。

## 当前内容

- `docs/glossary/Notch_CN_Companion_Glossary_V1.2.csv`：Phase 01 V1.2 术语表，包含 147 条术语，可用 Excel、WPS 或其他表格软件打开和编辑。
- `dictionary/Notch_CN_Companion_Dictionary_V1.html`：可在浏览器本地打开的双语词典，支持中英文搜索、模块筛选和词条说明。

## 使用说明

1. 下载 HTML 文件并用浏览器打开即可使用词典。
2. 下载 CSV 文件可在 Excel 或 WPS 中查看、筛选和维护术语表。
3. 被截断或尚未核验的界面标签会在词条说明中保留待核验提示；具体名称与行为以用户安装的 Notch 2026.2 Build 和实际界面为准。

## 项目范围

本项目提供外置双语学习辅助资料，不会修改 Notch Builder 原生界面或程序文件。

## 版本记录

- Phase 01 / V1.2：整理核心界面、节点系统、通用参数及 Spot Light 属性面板术语；词典包含 147 条术语。


## Windows 桌面伴侣 V2.0

桌面程序源代码位于 [desktop-v2](desktop-v2/)：

- [运行说明](desktop-v2/README.md)
- [程序入口](desktop-v2/app.py)
- [直接运行脚本](desktop-v2/run_windows.bat)
- [Windows EXE 打包脚本](desktop-v2/build_windows.bat)

下载整个仓库 ZIP 并解压后，双击 `desktop-v2/run_windows.bat` 即可启动（需要安装 Python 3）。如需独立 EXE，双击 `desktop-v2/build_windows.bat` 进行本机打包。
