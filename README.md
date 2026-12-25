# ZeroDawn（零启）群发助手

一个基于 `pyautogui` + `pyperclip` 的 **半自动微信群发工具**（Windows 桌面 GUI，Tkinter）。

它不追求全自动“机器人式”群发，而是把重复劳动交给工具、把最后把关留给你：
- **个人联系人**：工具自动定位微信窗口、点击搜索框、输入名称并回车打开聊天。
- **微信群**：搜索出候选群后，由你在微信搜索结果里手动点选目标群，避免误发到同名/相似群。
- **消息与图片**：支持文字 + 多张图片一起发送。
- **发送前人工核对**：每条消息粘贴到微信输入框后暂停，切回本窗口确认无误后才发送。
- **全程内嵌面板操作**：不弹一堆抢焦点的对话框，确认 / 跳过 / 停止都在主窗口内嵌面板完成，支持 `Enter` 确认、`Esc` 跳过。

<p align="center">
  <img src="assets/splash.png" alt="启动画面" width="420">
</p>

## ✨ 主要功能

- 自动检测并激活微信客户端窗口（兼容 `wechat.exe` / `weixin.exe`）。
- 双标签名单管理：**个人联系人** / **微信群**，支持从 `.txt` 文件导入（自动识别 `utf-8-sig` / `utf-8` / `gbk` 编码，忽略空行与 `#` 开头注释行）。
- 多选图片发送：调用 PowerShell 将图片文件放入剪贴板后粘贴到微信输入框。
- 自定义 **发送间隔** 与 **随机抖动秒数**，降低操作频率。
- 支持 **Enter** 或 **Ctrl+Enter** 发送按键模式切换。
- **坐标校准**：可校准微信顶部搜索框与消息输入框坐标；未校准则使用窗口相对位置自动估算。
- **窗口移动检测**：对比当前微信窗口位置/尺寸与校准时记录的位置，偏移超 15 像素时提醒重新校准，防止点错位置。
- 面板焦点状态实时提示（避免焦点还在微信时误按 Enter）、超时提醒。
- 位置配置自动保存到程序同目录 `config.json`。

## ⚠️ 重要提醒（请务必阅读）

1. 本工具不属于微信官方，自动化操作个人微信存在账号受限/封禁风险，请**低频、小批量、用于正当场景**，勿用于营销轰炸。
2. 每条发送前都会让你核对，请确认微信窗口中的聊天对象与消息内容。
3. **紧急停止**：把鼠标快速移到屏幕**左上角**触发 PyAutoGUI 安全保护（FailSafe），工具会立即停止当前任务。

## 🚀 快速开始

### 方式一：直接使用打包好的 exe

从仓库的 Releases（或自行打包）获取 `ZeroDawn群发助手.exe`，双击运行即可（确保 `assets` 目录与 exe 同级，或直接使用内置资源打包版）。

### 方式二：从源码运行

要求：**Windows 10/11 + Python 3.12**（其他 Python 3.10+ 版本一般也可运行）。

```bash
# 1. 克隆仓库
git clone https://github.com/yz-zz/ZeroDawn-wechat-sender.git
cd ZeroDawn-wechat-sender

# 2. 安装依赖
pip install -r requirements.txt

# 3. 运行
python wechat_mass_sender.py
```

运行前请先**打开并登录 PC 微信客户端**。

## 🛠 使用步骤

1. **确认微信状态**：主界面顶部显示“微信状态：已找到 ✓”即可（没找到就点“重新检测”）。
2. **（推荐）校准坐标**：
   - 点击“校准搜索框(个人用)” / “校准输入框”；
   - 3 秒内把鼠标移到微信对应位置的中央并保持不动。
3. **填写名单**：在“个人联系人”或“微信群”标签页粘贴名单（每行一个），或点“从文件导入”。
4. **填写内容**：在“要发送的内容”区输入文字，并可点“选择图片…”添加图片。
5. **调整设置**：设置每条间隔秒数、随机抖动秒数、发送按键（Enter / Ctrl+Enter）。
6. **开始发送**：点击“🚀 开始发送”，按主窗口底部“请操作”面板的提示逐条处理：
   - **个人联系人**：工具自动搜索并回车打开聊天 → 粘贴内容 → 切回本窗口按 `Enter` 发送（或点“发送”按钮）。
   - **微信群**：工具输入群名弹出搜索结果 → **你去微信搜索结果里用鼠标点开目标群** → 切回本窗口按 `Enter`（“已打开”）→ 核对内容后发送。
7. **中途停止**：点“停止”按钮（当前联系人处理完即停），或把鼠标甩到屏幕左上角紧急停止。

## 📦 自行打包为 exe

安装 PyInstaller：

```bash
pip install pyinstaller
```

运行打包脚本（Windows）：

```bat
build.bat
```

或直接执行命令：

```bash
pyinstaller --noconfirm --clean --onefile --windowed ^
  --name "ZeroDawn群发助手" ^
  --icon assets/icon.ico ^
  --add-data "assets;assets" ^
  wechat_mass_sender.py
```

打包产物在 `dist/ZeroDawn群发助手.exe`。单文件打包已将 `assets` 内嵌进 exe（代码中的 `resource_path()` 会自动读取 `sys._MEIPASS`）。

## 📂 项目结构

```text
ZeroDawn-wechat-sender/
├── wechat_mass_sender.py   # 主程序源码（单文件 GUI + 自动化控制）
├── requirements.txt        # Python 依赖
├── build.bat               # 一键 PyInstaller 打包脚本
├── assets/                 # 图标、Logo、启动画面等图片素材
└── README.md
```

## 开源许可

MIT License（见 [LICENSE](LICENSE)）。
