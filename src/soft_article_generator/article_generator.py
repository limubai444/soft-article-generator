"""文章生成模块 - 结合视觉分析和文案素材生成自然软文"""

from __future__ import annotations

from .ai_client import chat_completion
from .config import AIConfig
from .memory import build_memory_prompt

ARTICLE_STYLES = {
    "自然随笔": "像写日记或朋友圈一样随意自然",
    "产品体验": "以真实用户的角度分享使用体验",
    "教程分享": "手把手教别人怎么做，语气亲切",
    "故事引入": "用一个小故事或场景引出主题",
    "对比评测": "客观但带有个人偏好地对比不同产品",
}

SYSTEM_PROMPT = """\
你是一个有多年写作经验的自媒体博主。你的文章风格真实、自然、有温度，\
读起来就像朋友在聊天一样。你从不写那种一看就是AI生成的套路文章。

你的写作特点：
- 有自己独特的语气和个性
- 会用口语化的表达，偶尔带点方言或网络用语
- 段落长短不一，有时候一句话就是一段
- 会加入自己的真实感受，包括吐槽
- 绝不用套话和废话
- 文章有起伏，不是平铺直叙"""

USER_PROMPT_TEMPLATE = """\
帮我写一篇文章，素材如下：

## 文章标题
{title}

## 写作风格
{style}（{style_desc}）

{image_section}

## 文案素材/要点
{copy_materials}

## 产品信息（需要在文章中自然提及）
- 产品名称：{product_name}
- 产品描述：{product_description}

---

## 写作规则

### 必须做到
1. 用第一人称"我"来写，像在跟朋友分享
2. 开头要有吸引力，可以用一个场景、问题或者小故事开始
3. 段落长短错落，有的段落就一两句话，制造节奏感
4. 自然地提到产品，千万别像广告，要像是"哦对了我用的是xxx"这种感觉
5. 可以加入一些个人感受，比如"说实话一开始我也没抱太大期望"
6. 适当用一些口语化表达，比如"真的绝了"、"我直接惊了"、"怎么说呢"
7. 结尾要自然收束，别搞总结陈词那一套
8. 每张图片在文中用 `![](图片N)` 标记位置，N是图片序号（从1开始）
9. 图片不必按编号顺序出现，根据内容和叙事逻辑安排最佳位置
10. 在放图片之前，用一两句话自然引出，比如"效果大概是这样的"、"给你们看看我做的"
11. 全文800-1500字

### 绝对不能出现的表达（这些是AI味道的来源）
- 开头禁用："在当今"、"随着xxx的发展"、"众所周知"、"在这个xxx的时代"
- 过渡禁用："首先...其次...再次...最后"、"不仅...而且"、"值得一提的是"
- 结尾禁用："总之"、"综上所述"、"总的来说"、"希望这篇文章能够"
- 推荐禁用："如果你也xxx，那么xxx绝对是你的不二选择"
- 描述禁用："无论是A还是B，都能C"、"不得不说"
- 修饰禁用：不要连续使用三个以上形容词
- 结构禁用：不要每段开头都是类似的句式
- 标点禁用：不要过度使用感叹号（全文最多3-4个）

### 自然感技巧
- 可以有一些"不完美"的表达，比如话说到一半转话题
- 偶尔用设问句自问自答
- 加入一些小细节让文章更真实（时间、地点、场景）
- 可以轻微吐槽产品的不足，反而更真实
- 语气可以有起伏，有的地方兴奋，有的地方平淡

请直接输出文章内容（Markdown格式），不要输出任何前言、说明或额外标注。"""

IMAGE_SECTION_TEMPLATE = """\
## 图片内容（视觉AI分析结果）
{descriptions}

### 图片使用规则
1. 你需要根据每张图片的内容，判断它们在文章中最合适的出现位置
2. 图片顺序不必按照编号顺序，应该按照叙事逻辑和文章节奏来安排
3. 在引用图片时，先用一两句话自然地引出图片内容，再放置图片标记
4. 如果某张图片展示了操作步骤或效果对比，要配合文字解说
5. 不要把所有图片集中在一起，要分散在文章各处"""


def _build_image_section(image_descriptions: list[dict[str, str]]) -> str:
    if not image_descriptions:
        return ""
    lines: list[str] = []
    for i, item in enumerate(image_descriptions, 1):
        lines.append(f"### 图片{i}\n{item['description']}")
    descriptions = "\n\n".join(lines)
    return IMAGE_SECTION_TEMPLATE.format(descriptions=descriptions)


def generate_article(
    config: AIConfig,
    title: str,
    style: str,
    copy_materials: str,
    product_name: str,
    product_description: str,
    image_descriptions: list[dict[str, str]] | None = None,
) -> str:
    """生成软文

    Args:
        config: 文本 AI 配置
        title: 文章标题
        style: 文章风格
        copy_materials: 用户提供的文案素材
        product_name: 产品名称
        product_description: 产品描述
        image_descriptions: 视觉AI分析后的图片描述列表

    Returns:
        生成的文章（Markdown 格式）
    """
    style_desc = ARTICLE_STYLES.get(style, "自然真实")
    image_section = _build_image_section(image_descriptions or [])

    # 构建历史记忆段落
    memory_section = build_memory_prompt()

    prompt = USER_PROMPT_TEMPLATE.format(
        title=title,
        style=style,
        style_desc=style_desc,
        image_section=image_section,
        copy_materials=copy_materials,
        product_name=product_name,
        product_description=product_description,
    )

    if memory_section:
        prompt = prompt + "\n\n" + memory_section

    article = chat_completion(
        config,
        SYSTEM_PROMPT,
        prompt,
        temperature=0.85,
        max_tokens=4096,
    )

    # 后处理：确保文章以标题开头
    if not article.startswith("#"):
        article = f"# {title}\n\n{article}"

    return article
