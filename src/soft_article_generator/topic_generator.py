"""话题标题生成器 - 生成 SEO 友好的文章标题"""

from __future__ import annotations

from .ai_client import chat_completion
from .config import AIConfig

ARTICLE_TYPES = {
    "推荐文章": "软件/产品推荐类文章，自然地推荐产品",
    "教程文章": "教程/攻略类文章，教读者如何使用或完成某件事",
    "话题引入": "从某个热门话题或生活场景自然引出产品",
    "经验分享": "个人经验/心得分享类文章，以第一人称分享使用体验",
    "对比测评": "多款产品横向对比测评类文章",
    "盘点合集": "盘点/合集类文章，如\"xx款值得收藏的xxx\"",
}

SYSTEM_PROMPT = """\
你是一个资深的自媒体运营，擅长为各大平台创作标题。
你写的标题真实自然，绝对不会让人觉得是AI生成的。
你非常了解搜索引擎优化，知道如何在标题中自然嵌入关键词。"""

USER_PROMPT_TEMPLATE = """\
我需要你帮我想一些文章标题。

产品信息：
- 产品名称：{product_name}
- 产品描述：{product_description}
- 目标关键词：{keywords}

文章类型：{article_type}（{type_desc}）

要求：
1. 生成{count}个标题
2. 标题要自然真实，像真人想出来的
3. 关键词要自然地融入标题中，不要刻意堆砌
4. 不要使用"震惊"、"万万没想到"、"99%的人不知道"等夸张套路
5. 长度控制在15-35字
6. 每个标题风格要有变化，不要都是同一个模式
7. 可以参考这些风格但不要局限于此：
   - "手把手教你xxx"
   - "用了xx款app后，这几个我真的离不开了"
   - "玩了3年xxx，聊聊我的真实感受"
   - "xxx和xxx哪个好用？亲测对比给你看"
   - "周末在家无聊？试试这个有意思的xxx"
   - "朋友看到我在xxx，问我用的什么软件"

直接输出标题，每行一个。不要编号，不要额外说明。"""


def generate_topics(
    config: AIConfig,
    product_name: str,
    product_description: str,
    keywords: str,
    article_type: str = "推荐文章",
    count: int = 10,
) -> list[str]:
    """生成话题标题列表"""
    type_desc = ARTICLE_TYPES.get(article_type, "通用文章")

    prompt = USER_PROMPT_TEMPLATE.format(
        product_name=product_name,
        product_description=product_description,
        keywords=keywords,
        article_type=article_type,
        type_desc=type_desc,
        count=count,
    )

    result = chat_completion(config, SYSTEM_PROMPT, prompt, temperature=0.9)
    lines = [line.strip() for line in result.strip().splitlines() if line.strip()]
    # 去除可能的编号前缀
    cleaned: list[str] = []
    for line in lines:
        # 移除 "1. " "1、" "1) " 等编号
        for sep in [".", "、", ")", "）", ":"]:
            if len(line) > 2 and line[0].isdigit() and sep in line[:4]:
                line = line.split(sep, 1)[-1].strip()
                break
        if line:
            cleaned.append(line)
    return cleaned
