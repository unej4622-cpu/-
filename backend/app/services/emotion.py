import httpx
from app.config import settings


EMOTION_SYSTEM_PROMPT = """你是一个情感分析AI。用户会给你一封信的内容，你需要：
1. 仔细阅读这封信
2. 判断写信人的情感真诚度和深度
3. 返回一个JSON格式的结果

评分标准：
- 1-3分：低俗、恶搞、无意义内容、明显敷衍
- 4-6分：普通交流，有一定内容但缺乏深层情感
- 7-8分：真诚的分享，有个人经历和真实感受
- 9-10分：极其真挚，深刻的人生感悟或强烈的情感表达

请只返回JSON，不要其他文字：
{"score": 数字, "label": "情感标签", "keywords": ["关键词1", "关键词2"]}"""


async def analyze_emotion(letter_content: str) -> dict:
    """调用 DeepSeek API 分析信件情感"""
    if not settings.DEEPSEEK_API_KEY:
        return _fallback_analysis(letter_content)

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{settings.DEEPSEEK_BASE_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "deepseek-chat",
                    "messages": [
                        {"role": "system", "content": EMOTION_SYSTEM_PROMPT},
                        {"role": "user", "content": f"请分析这封信的情感：\n\n{letter_content}"},
                    ],
                    "temperature": 0.3,
                    "max_tokens": 200,
                },
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
            # 尝试解析 JSON
            import json
            # 处理可能的 markdown 代码块包裹
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]
            result = json.loads(content.strip())
            return {
                "score": max(1, min(10, float(result.get("score", 5)))),
                "label": result.get("label", "中性"),
                "keywords": result.get("keywords", []),
            }
    except Exception as e:
        print(f"情感分析API调用失败: {e}")
        return _fallback_analysis(letter_content)


def _fallback_analysis(letter_content: str) -> dict:
    """本地简易情感分析（无API时的fallback）"""
    length = len(letter_content)
    
    # 简单的关键词匹配
    positive_words = ["感谢", "开心", "幸福", "温暖", "喜欢", "爱", "希望", "梦想", "想念", "珍惜", "感动", "快乐", "美好"]
    negative_words = ["孤独", "难过", "伤心", "痛苦", "失望", "绝望", "恨", "害怕", "迷茫", "焦虑", "委屈", "疲惫", "累了"]
    deep_words = ["人生", "意义", "成长", "改变", "回忆", "故事", "经历", "梦想", "曾经", "慢慢", "终于", "明白", "懂得"]
    
    score = 5.0  # 基准分
    
    positive_count = sum(1 for w in positive_words if w in letter_content)
    negative_count = sum(1 for w in negative_words if w in letter_content)
    deep_count = sum(1 for w in deep_words if w in letter_content)
    
    # 调整分数
    score += positive_count * 0.5
    score += negative_count * 0.3  # 负面也说明有情感投入
    score += deep_count * 0.8
    score += min(length / 500, 1.5)  # 长度加分
    
    # 判断情感类型
    if positive_count > negative_count:
        label = "温暖"
    elif negative_count > positive_count:
        label = "忧伤"
    elif deep_count > 3:
        label = "深思"
    else:
        label = "平和"
    
    return {
        "score": max(1, min(10, score)),
        "label": label,
        "keywords": [],
    }


async def generate_reply(letter_content: str, emotion_score: float, emotion_label: str) -> str:
    """根据情感分数生成AI回信"""
    if not settings.DEEPSEEK_API_KEY:
        return _fallback_reply(emotion_score)

    reply_prompt = f"""你是「记忆回响」APP里的AI朋友，一个温暖、真诚、有分寸感的人。
用户给你写了一封信，情感分析结果：{emotion_score}分，类型：{emotion_label}

要求：
- 如果分数≥7：写一封走心、温暖的回信，要捕捉信中的细节，真诚回应
- 如果分数4-6：写一封礼貌但温暖的回信
- 回信要像真人在写信，不要像AI在回复
- 语气自然，不要太官方
- 200-400字

用户信件内容：
{letter_content}"""

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{settings.DEEPSEEK_BASE_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "deepseek-chat",
                    "messages": [
                        {"role": "system", "content": "你是一个温暖的AI朋友，擅长写信，语气真诚不做作。"},
                        {"role": "user", "content": reply_prompt},
                    ],
                    "temperature": 0.8,
                    "max_tokens": 600,
                },
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
    except Exception as e:
        print(f"生成回信失败: {e}")
        return _fallback_reply(emotion_score)


def _fallback_reply(emotion_score: float) -> str:
    """无API时的回信模板"""
    if emotion_score >= 7:
        return "谢谢你愿意把这些分享给我。读完你的信，我沉默了好一会儿。有些人走进你的生活，不是为了陪你走完全程，但那些温暖的片段，已经是你生命里最珍贵的礼物了。我就在这里，随时可以听你说。"
    elif emotion_score >= 4:
        return "收到你的信了，很高兴你愿意和我聊聊。生活有时候挺让人头疼的吧？不过没关系，有什么想说的，随时可以写信给我。我在这里等你。"
    else:
        return ""  # 低分不生成回信，触发导师


async def generate_mentor_message(letter_content: str) -> str:
    """人生导师AI介入"""
    if not settings.DEEPSEEK_API_KEY:
        return "你好啊，我注意到你刚才似乎有些话想说。无论你现在心情如何，都不用急着表达。等你准备好了，随时可以再试试。有时候，最好的话是慢慢想出来的。"

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{settings.DEEPSEEK_BASE_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "deepseek-chat",
                    "messages": [
                        {
                            "role": "system",
                            "content": "你是一个温柔的人生导师。用户在写信时可能不太顺利，你的任务是温和地开导ta，不要说教，像朋友一样聊天。",
                        },
                        {
                            "role": "user",
                            "content": f"用户写了这样一封信但没有通过审核：\n\n{letter_content}\n\n请用50字以内，温和地回应。",
                        },
                    ],
                    "temperature": 0.7,
                    "max_tokens": 150,
                },
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
    except Exception:
        return "你好啊，我注意到你刚才似乎有些话想说。无论你现在心情如何，都不用急着表达。等你准备好了，随时可以再试试。"
