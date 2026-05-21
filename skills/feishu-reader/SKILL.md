---
name: feishu-reader
description: "飞书云盘内容读取器（v4）。优先使用 Open API 自动化读取（无需登录），回退到 Playwright 浏览器。支持文档、多维表格、Wiki、文件夹、文件。触发词：飞书、feishu、lark、云盘、云文档、多维表格、bitable、wiki、飞书文档、飞书表格、飞书文件夹。"
---

# Feishu Reader v4 — 飞书云盘内容读取器

两种读取方式，自动选择最优路径：

| 方式 | 优势 | 前提条件 |
|------|------|---------|
| **API 模式**（优先） | 全自动、无需登录、速度快 | 飞书应用需有 `drive:drive:readonly` 权限 |
| **浏览器模式**（回退） | 无权限限制 | 需用户在 Browser 标签页扫码登录一次 |

---

## Step 0: 判断读取方式

**每次任务开头必须执行：**

```bash
python /path/to/skill/scripts/feishu_drive_api.py check-permissions
```

- 如果输出 `✅ drive:drive scope is available` → 使用 **API 模式**（Step A）
- 如果输出 `❌ App missing drive scope` → 使用 **浏览器模式**（Step B）

---

## Step A: API 模式（全自动，无需登录）

### A1: 从 URL 自动读取

```bash
python /path/to/skill/scripts/feishu_drive_api.py from-url "<飞书URL>"
```

脚本会自动解析 URL 类型并执行对应操作：
- 文件夹 URL → 列出所有文件
- 文档 URL → 读取文档内容
- 文件 URL → 获取文件信息

### A2: 列出文件夹内容

```bash
python /path/to/skill/scripts/feishu_drive_api.py list-folder <folder_token>
```

返回 JSON 格式的文件列表，包含 token、name、type、url 等字段。

### A3: 读取文档内容

```bash
python /path/to/skill/scripts/feishu_drive_api.py read-doc <document_id>
```

### A4: 下载文件

```bash
python /path/to/skill/scripts/feishu_drive_api.py download <file_token> --output /tmp/filename
```

### A5: 处理文件夹中的素材

对于文件夹中的素材审核场景：

1. 先用 `list-folder` 获取文件列表
2. 对于文档类型（docx/doc）：用 `read-doc` 读取内容
3. 对于图片/视频文件：用 `download` 下载到本地，然后用 Read 工具查看图片 或分析视频截帧
4. 遍历所有文件，逐个审核

**示例流程：**
```bash
# 1. 列出文件夹
python /path/to/skill/scripts/feishu_drive_api.py list-folder SNJefNdg3lft1ad4DPMcZboDn5g

# 2. 对每个文件执行对应操作
# 文档 → read-doc
# 图片 → download + Read 查看
# 视频 → download + ffmpeg 截帧
```

---

## Step B: 浏览器模式（回退方案）

当 API 权限不可用时，使用 Playwright 浏览器直接打开飞书页面。

### B0: 启动浏览器 & 登录检查

1. **启动浏览器**：执行 `/home/user/.alice/start-chrome.sh`
2. **打开飞书链接**：用 `browser_navigate` 打开用户提供的飞书 URL
3. **检查登录状态**：用 `browser_snapshot` 检查页面
   - 如果页面 URL 包含 `/accounts/` 或 `/login` → **未登录**
   - 如果页面显示文档/表格/文件夹内容 → **已登录**，继续下一步

4. **如果未登录**：
   > 提示用户："请在 Browser 标签页中用飞书 App 扫码登录，登录完成后告诉我。"
   > 等待用户确认后，重新 `browser_navigate` 到目标 URL

### B1: 识别页面类型并提取内容

先用脚本解析 URL：
```bash
python /path/to/skill/scripts/parse_feishu_url.py "<飞书URL>"
```

| URL 路径 | 类型 | 提取流程 |
|---------|------|---------|
| `/docx/{id}` 或 `/docs/{id}` | 文档 | → 提取文档内容 |
| `/base/{id}` | 多维表格 | → 提取表格数据 |
| `/wiki/{id}` | Wiki 页面 | → 提取 Wiki 内容 |
| `/sheets/{id}` | 电子表格 | → 提取表格数据 |
| `/drive/folder/{id}` | 文件夹 | → 遍历文件列表 |
| `/file/{id}` | 文件 | → 获取文件信息 |

### 提取文档内容（docx / docs / wiki）

```
1. browser_navigate 打开文档 URL
2. browser_snapshot 确认文档内容已加载（能看到标题和正文）
3. 如果内容未完全加载，browser_wait_for 等待 3-5 秒
4. browser_evaluate 执行 JavaScript 提取内容：
```

通用提取 JS：
```javascript
(() => {
  const r = { title: '', content: '', images: [], links: [] };
  r.title = (document.querySelector('[data-page-title]')
    || document.querySelector('.title-content')
    || document.querySelector('h1'))?.innerText?.trim() || document.title;
  const root = document.querySelector('.doc-content-container')
    || document.querySelector('[data-content-editable-root]')
    || document.querySelector('.bear-editor')
    || document.querySelector('[class*="doc-block"]')
    || document.querySelector('article');
  if (root) {
    const blocks = root.querySelectorAll('p, h1, h2, h3, h4, h5, h6, li, [class*="block"]');
    if (blocks.length > 0) {
      r.content = Array.from(blocks).map(b => b.innerText.trim()).filter(t => t).join('\n');
    } else {
      r.content = root.innerText.trim();
    }
    root.querySelectorAll('img[src]').forEach(img => {
      if (!img.src.includes('data:') && img.naturalWidth > 50) r.images.push(img.src);
    });
    root.querySelectorAll('a[href]').forEach(a => {
      const text = a.innerText.trim();
      if (text) r.links.push({ text, href: a.href });
    });
  }
  if (!r.content) {
    const c = document.body.cloneNode(true);
    c.querySelectorAll('nav,header,[class*=sidebar],[class*=toolbar],[class*=menu]').forEach(e=>e.remove());
    r.content = c.innerText.trim().substring(0, 50000);
  }
  return JSON.stringify(r);
})()
```

**⚠️ 如果 JS 提取结果为空：先用 `browser_snapshot` 查看可访问性树，从中直接提取文本。**

### 提取多维表格数据（bitable / sheets）

多维表格使用虚拟滚动，页面只渲染可见行。

**核心方法：用 `browser_snapshot` 提取**

```
1. browser_navigate 打开多维表格 URL
2. 等待 3-5 秒确保数据渲染
3. browser_snapshot 获取可访问性树 — 最可靠的提取方式
4. 从可访问性树中提取表头（columnheader）和数据行（row/gridcell）
```

**加载更多数据：**
```
循环：
  1. browser_snapshot → 记录当前可见行数
  2. browser_click 最后一行 → browser_press_key "PageDown"
  3. browser_snapshot → 检查新行数量
  4. 无新行 → 退出循环
```

### 遍历文件夹（drive/folder）

```
1. browser_navigate 打开文件夹 URL
2. browser_snapshot 检查页面
3. 等待文件列表加载
4. 滚动加载全部文件：
   - 每次滚动后 browser_snapshot 获取文件数量
   - 连续两次文件数量不变 → 已全部加载
5. 从可访问性树提取文件名和链接
6. 子文件夹需逐个 browser_click 递归遍历
```

### 获取文件信息（file）

```
1. browser_navigate 打开文件 URL
2. browser_snapshot 查看预览页
3. 图片/PDF 可用 browser_take_screenshot 截图查看
```

---

## 核心提取策略总结

**优先级：API 脚本 > `browser_snapshot` > `browser_evaluate` JS > `browser_take_screenshot`**

| 方法 | 适用场景 | 优势 | 劣势 |
|------|---------|------|------|
| API 脚本 | 所有类型 | 全自动、无需登录 | 需 drive 权限 |
| `browser_snapshot` | 所有类型 | 可靠、结构化 | 需登录 |
| `browser_evaluate` JS | 文档、文件夹 | 可精确提取 | DOM 变化可能失效 |
| `browser_take_screenshot` | 图片/PDF | 看到实际效果 | 不可提取文本 |

---

## 权限配置指南

如果 API 模式不可用（`check-permissions` 输出 ❌），需要在飞书开放平台添加权限：

1. 打开飞书开放平台控制台：`https://open.feishu.cn/app/<app_id>/auth`
2. 在「权限管理」中添加以下权限之一：
   - `drive:drive:readonly`（推荐，只读访问）
   - `drive:drive`（读写访问）
   - `space:document:retrieve`（文档检索）
3. 发布应用版本
4. 重新授权用户（如使用用户身份访问）

添加权限后，API 模式将自动生效，无需重启或修改任何代码。

---

## 注意事项

1. **API 模式优先** — 有权限时始终使用 API，速度快且全自动
2. **凭据自动检测** — 脚本自动从 lark-mcp 进程提取 app_id、app_secret、user_token
3. **虚拟滚动处理** — 多维表格和大文件夹使用虚拟滚动，需反复滚动+提取+合并
4. **先 snapshot 再 JS** — 不确定 DOM 结构时，先用 `browser_snapshot` 观察
5. **登录 session 持久有效** — Chrome 实例的飞书登录 session 在沙盒生命周期内持续有效
