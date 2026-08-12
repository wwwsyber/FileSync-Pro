# FileSync Pro

> A lightweight, zero-dependency GUI tool for comparing and synchronizing folders.
> Powered by Python + Tkinter.

> 一款轻量级、零依赖的文件夹对比与同步 GUI 工具，基于 Python + Tkinter 构建。

---

## 📌 Background / 背景

This tool was built to solve a real pain point in AI-assisted development workflows: keeping an **AI working directory** (where the AI generates and iterates on code) in sync with a **separate runtime/test directory** (where the code is actually executed and validated).

The two directories must stay isolated — the AI workspace may contain scratch files, prompts, logs, or experimental artifacts that should never leak into the test environment, while the test environment may hold runtime data, configs, or build outputs that shouldn't pollute the AI workspace. Manually copying files back and forth is error-prone and tedious.

FileSync Pro fills this gap: it visually shows exactly what differs between the two folders, lets you review changes via a side-by-side diff, and selectively syncs only the files you choose — in either direction, or as a one-way mirror. No more blind `cp -r` or accidental overwrites.

本工具诞生于 AI 辅助开发工作流中的一个真实痛点：如何让 **AI 工作目录**（AI 生成和迭代代码的地方）与 **独立的运行/测试目录**（代码实际执行和验证的地方）保持同步。

两个目录必须保持隔离 —— AI 工作区可能包含草稿文件、提示词、日志或实验性产物，这些不应泄漏到测试环境中；而测试环境可能持有运行时数据、配置或构建产物，也不应污染 AI 工作区。手动来回拷贝文件既容易出错又枯燥乏味。

FileSync Pro 正是为此而生：它直观展示两个文件夹之间的差异，通过并排差异视图让你审阅改动，并按你选择的方向（左→右、右→左或单向镜像）选择性同步指定的文件。告别盲目的 `cp -r` 和意外的覆盖。

---

## ✨ Features / 功能特性

- 📂 **Folder Comparison / 文件夹对比** — Recursively scans two directories and identifies same, different, left-only, and right-only files via MD5 hashing.
  递归扫描两个目录，通过 MD5 哈希识别相同、不同、仅左侧、仅右侧的文件。

- 🎨 **Side-by-side Diff Viewer / 并排差异查看器** — Highlights added/removed/changed lines with line numbers and unified diff output.
  并排高亮显示新增/删除/修改行，附带行号与 unified diff 输出。

- 🔄 **One-click Sync / 一键同步** — Three sync modes: Left → Right, Right → Left, and Mirror (deletes extra files on the target side).
  三种同步模式：左→右、右→左、镜像（删除目标侧多余文件）。

- 🗂️ **Smart Filtering / 智能过滤** — Glob-pattern filter, hide identical files, hide directories, multi-column sortable tree view.
  支持 glob 过滤、隐藏相同项、隐藏目录、多列可排序树形视图。

- 🖱️ **Context Menu & Shortcuts / 右键菜单与快捷键** — Quick copy, open in Explorer, double-click preview, F5 refresh.
  快速复制、资源管理器打开、双击预览、F5 刷新。

- 🎨 **Modern Dark UI / 现代暗色主题** — Custom dark theme with high-DPI awareness for crisp rendering.
  自定义暗色主题，支持高 DPI 清晰渲染。

- ⚡ **Zero Dependencies / 零依赖** — Pure Python standard library (Tkinter, hashlib, difflib, shutil). No pip install required.
  纯 Python 标准库实现（Tkinter、hashlib、difflib、shutil），无需 pip 安装任何包。

- 💾 **Auto-save Config / 自动保存配置** — Remembers last paths, filters, sort order, and view preferences to `~/.filesync_pro.json`.
  自动记住上次路径、过滤器、排序与视图偏好到 `~/.filesync_pro.json`。

## 🚀 Quick Start / 快速开始

### Requirements / 环境要求

- Python 3.8+
- Tkinter (bundled with most Python installers; on Linux install `python3-tk`)

### Run / 运行

```bash
python filesync_pro.py
```

## 📖 Usage / 使用说明

1. Click **Browse** to select the left and right folders.
   点击「浏览」选择左右两侧文件夹。
2. Click **Start Compare** (or press F5) to scan.
   点击「开始对比」（或按 F5）开始扫描。
3. Double-click any file to view the side-by-side diff.
   双击任意文件查看并排差异。
4. Select items and click **Sync Selected** to choose a sync direction.
   选中文件后点击「同步选中」选择同步方向。

### Sync Modes / 同步模式

| Mode / 模式 | Description / 说明 |
| --- | --- |
| Left → Right / 左 → 右 | Copy left-side files to the right, overwriting targets. 将左侧文件复制到右侧，覆盖目标文件。 |
| Right → Left / 右 → 左 | Copy right-side files to the left, overwriting targets. 将右侧文件复制到左侧，覆盖目标文件。 |
| Mirror / 镜像 | Make the right side identical to the left; deletes extra files on the right. 使右侧与左侧完全一致，删除右侧多余文件。 |

## 🛠️ Tech Stack / 技术栈

- Python 3.8+
- Tkinter (GUI)
- hashlib (MD5 file hashing)
- difflib (unified diff)
- shutil (file copy)

## 📄 License / 许可证

MIT
