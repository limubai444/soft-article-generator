# 软文生成工具

AI 驱动的内容营销文章生成器。结合视觉 AI 和文本 AI，根据图片素材和文案要点自动生成自然、真实的营销软文。

## 功能特点

- **话题生成器**：输入产品信息和关键词，自动生成 SEO 友好的文章标题
- **智能图片分析**：通过视觉 AI 自动识别和描述图片内容
- **自然文章生成**：结合图片分析 + 文案素材，生成去 AI 味的自然文章
- **多格式导出**：支持 Markdown、纯文本、微信公众号格式
- **Markdown 实时预览**：生成后即时看到渲染效果和内嵌图片
- **智能图片排序**：AI 根据图片内容和叙事逻辑自动安排图片位置
- **七牛云图片上传**：复制 MD 时自动上传图片到七牛云 CDN，获取线上链接
- **产品配置持久化**：产品信息保存到本地，无需重复输入
- **桌面 GUI**：基于 CustomTkinter 的现代界面

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置 API

复制 `.env.example` 为 `.env`，填入你的 AI 服务 API 配置：

```bash
cp .env.example .env
```

编辑 `.env` 文件：

```env
# 视觉AI（用于图片分析，如阿里云通义千问 VL、OpenAI GPT-4o 等）
VISION_AI_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
VISION_AI_API_KEY=sk-your-key
VISION_AI_MODEL=qwen-vl-max

# 文本AI（用于文章生成，如 DeepSeek、通义千问等）
TEXT_AI_BASE_URL=https://api.deepseek.com/v1
TEXT_AI_API_KEY=sk-your-key
TEXT_AI_MODEL=deepseek-chat

# 七牛云（可选，用于图片上传）
QINIU_ACCESS_KEY=your-access-key
QINIU_SECRET_KEY=your-secret-key
QINIU_BUCKET=your-bucket-name
QINIU_DOMAIN=cdn.example.com
```

> 支持任何兼容 OpenAI API 格式的服务商。

### 3. 运行

```bash
python -m soft_article_generator
```

或者安装后运行：

```bash
pip install -e .
soft-article-generator
```

## 使用流程

### 话题生成

1. 在顶部输入产品名称、描述和关键词
2. 切换到「话题生成」标签页
3. 选择文章类型（推荐文章、教程文章、话题引入等）
4. 点击「生成话题标题」
5. 双击标题可自动填入文章生成页面

### 文章生成

1. 输入或选择文章标题
2. 选择图片素材（可选）
3. 输入文案素材/要点
4. 选择写作风格
5. 点击「生成文章」
6. 使用右侧按钮复制或保存生成的文章

### 导出格式

- **复制 MD**：适用于博客、GitHub、知乎等支持 Markdown 的平台
- **复制 MD（上传七牛）**：自动上传图片到七牛云 CDN，替换为线上链接后复制
- **复制（微信）**：适用于微信公众号，建议粘贴到 [mdnice](https://mdnice.com) 转换排版后再发布
- **复制纯文本**：适用于不支持富文本的平台
- **保存文件**：保存为 `.md` 文件

## 支持的 AI 服务

本工具使用 OpenAI 兼容 API，支持以下服务商（不限于）：

| 服务商 | 用途 | 模型示例 |
|--------|------|----------|
| 阿里云通义千问 | 视觉 + 文本 | qwen-vl-max, qwen-max |
| DeepSeek | 文本 | deepseek-chat |
| OpenAI | 视觉 + 文本 | gpt-4o, gpt-4o-mini |
| 智谱 AI | 视觉 + 文本 | glm-4v, glm-4 |

## 项目结构

```
src/soft_article_generator/
├── __init__.py          # 包初始化
├── __main__.py          # 入口点
├── config.py            # 配置管理（环境变量 + 产品配置持久化）
├── ai_client.py         # AI API 客户端封装
├── vision.py            # 视觉分析模块
├── topic_generator.py   # 话题标题生成器
├── article_generator.py # 文章生成模块（含去 AI 味提示词）
├── formatter.py         # 输出格式化
├── preview.py           # Markdown 渲染预览组件
├── qiniu_upload.py      # 七牛云图片上传
└── gui.py               # 桌面 GUI 界面
```

## 打包为可执行文件

如需打包为独立的 `.exe` / 可执行程序：

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name "软文生成工具" src/soft_article_generator/__main__.py
```

生成的可执行文件在 `dist/` 目录下。注意需要将 `.env` 文件放在可执行文件同目录下。

## 系统要求

- Python >= 3.10
- 支持 GUI 的操作系统（Windows / macOS / Linux）
- Linux 用户可能需要安装中文字体：`sudo apt install fonts-noto-cjk`

## License

MIT
