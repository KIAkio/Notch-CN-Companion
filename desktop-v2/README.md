# Notch CN Companion V2.4.1.1

Windows 桌面双语术语伴侣。它不修改 Notch 的安装文件。

## 功能
- Notch 专业术语库优先匹配；首次启动自动下载 ECDICT mini 英汉词库并建立本地 SQLite 索引，之后支持离线通用词典查询
- 离线读取仓库中的 CSV 专业术语库
- 中文/英文实时搜索、模块筛选、参数说明
- 鼠标悬停词条显示双语注释
- Live Hover：识别 Notch 窗口并恢复鼠标旁悬浮提示框；尝试通过 Windows UI Automation / pywinauto 读取鼠标指向控件的可访问名称和值，并匹配专业词库与 ECDICT。若控件不暴露可访问文本，提示暂不可读取；OCR 后备识别仍待开发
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
- 每次启动及手动点击检查更新时，读取 GitHub Raw 上的 VERSION 文件，并与本地 VERSION 比较；不再调用容易触发限流的 GitHub commits API。
- 旧版若没有 VERSION 文件，会将本地版本视为未知并执行一次完整更新，不会错误地把远程版本登记成本地版本。
- 发现远程版本号高于本地版本后，程序下载 GitHub 主分支 ZIP，由独立更新进程等待主程序退出，再替换 desktop-v2 程序文件及 docs/glossary 术语库并自动重启。
- 网络不可用或更新失败时，当前程序不会因此退出。
- VERSION 保存已安装版本；更新先在临时目录暂存并检查必要文件，再覆盖程序文件及术语库。更新结果写入 desktop-v2/update.log，用户数据目录不会被更新包覆盖。
- 当前 PyInstaller EXE 版尚未接入自动更新，请使用源码版启动以使用该功能。

## 打包为 EXE
双击 build_windows.bat。脚本会安装 PyInstaller 并生成 dist/NotchCNCompanion.exe。EXE 自动更新将在后续版本接入。

## 已知限制
- 当前版本仍是外置辅助工具，不会直接替换 Notch 界面文字。
- Live Hover 目前优先尝试 Windows UI Automation；Notch 使用自绘/图形界面控件时可能不暴露可访问文本，届时仍需 OCR 后备识别。当前版本尚未接入 OCR，因此不能保证每个鼠标位置都能识别文字。
- 启动脚本会尝试安装 pywinauto（及其依赖）以支持 UI Automation；若网络安装失败，悬浮窗定位仍可使用，但无法读取控件文字。
- 自动更新需要能够访问 GitHub。
- Notch 专业词条解释沿用仓库 V1.2 术语表，待后续按用户实际 Notch 版本继续校对。
- ECDICT 通用词库首次使用需要联网下载，文件保存在 desktop-v2/user_data/，不会随程序更新覆盖；数据来源及 MIT 许可见 THIRD_PARTY_NOTICES.md。

项目：https://github.com/KIAkio/Notch-CN-Companion


## V2.4.1 修复
- 修复首次读取到控件文本后，轮询逻辑又把悬浮窗内容覆盖回“正在读取”的问题。
- 匹配成功/失败均会显示明确结果，并同步更新状态栏。
- 提升悬浮窗层级，确保翻译结果显示在 Notch 窗口上方。
