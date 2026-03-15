"""
陌生人信件服务 — 精选信件 / 小红书风格
用户可以浏览匿名精选信件，并给陌生人写回信。
AI 管理信件的精选和推荐。
"""
import httpx
from app.config import settings


async def submit_stranger_letter(
    author_nickname: str,
    content: str,
    emotion_label: str,
) -> dict:
    """
    用户提交信件时，AI 决定是否将其推荐为"精选信件"（陌生人可见）
    返回一个匿名版本的信件内容（去除个人信息、美化措辞）
    """
    if not settings.DEEPSEEK_API_KEY:
        # 无 API 时，情感分数≥7的信件自动精选
        return {
            "is_selected": emotion_label in ["温暖", "忧伤", "深思"],
            "anonymous_content": content[:100] + "..." if len(content) > 100 else content,
            "anonymous_title": _generate_fallback_title(content),
        }

    prompt = f"""你是一个信件精选编辑。用户写了一封信，你需要决定这封信是否适合推荐给陌生人看。

用户昵称：{author_nickname}
信件情感类型：{emotion_label}
信件内容：
{content}

你的任务：
1. 判断这封信是否值得推荐（内容真诚、有共鸣、不涉及隐私）
2. 如果推荐，请生成一个匿名版本：
   - 去除任何可能暴露身份的信息（人名、地名、具体时间）
   - 保留情感和故事核心
   - 不超过200字
3. 生成一个吸引人的标题（10-20字）

请只返回JSON：
{{"is_selected": true/false, "anonymous_content": "匿名信内容", "anonymous_title": "标题"}}"""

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
                            "content": "你是一个信件编辑，擅长保护隐私同时保留情感共鸣。",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.3,
                    "max_tokens": 400,
                },
            )
            response.raise_for_status()
            import json
            content_text = response.json()["choices"][0]["message"]["content"]
            if "```json" in content_text:
                content_text = content_text.split("```json")[1].split("```")[0]
            elif "```" in content_text:
                content_text = content_text.split("```")[1].split("```")[0]
            result = json.loads(content_text.strip())
            return {
                "is_selected": bool(result.get("is_selected", False)),
                "anonymous_content": result.get("anonymous_content", ""),
                "anonymous_title": result.get("anonymous_title", "一封信"),
            }
    except Exception as e:
        print(f"精选信件判断失败: {e}")
        return {
            "is_selected": False,
            "anonymous_content": "",
            "anonymous_title": _generate_fallback_title(content),
        }


async def generate_stranger_reply(
    stranger_letter_content: str,
    stranger_letter_title: str,
    replier_content: str,
) -> str:
    """
    生成对陌生人回信的 AI 感谢/回应
    当用户给陌生人信件写回信后，AI 生成一段温暖的回应
    """
    if not settings.DEEPSEEK_API_KEY:
        return "谢谢你愿意留下温暖。你写下的每一个字，都是黑暗中的一盏灯。"

    prompt = f"""你是「记忆回响」APP的信件传递者。

有一个陌生人写了一封信（标题：{stranger_letter_title}）：
{stranger_letter_content}

另一个陌生人读完后，给ta写了一段回信：
{replier_content}

你的任务是：给写回信的人生成一段温暖的话，感谢ta的善意。
要求：
- 1-2句话，不超过60字
- 真诚温暖，不说教
- 不要提AI

请直接输出："""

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
                        {"role": "system", "content": "你是一个温暖的信件传递者。"},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.8,
                    "max_tokens": 100,
                },
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"].strip()
    except Exception:
        return "谢谢你愿意留下温暖。你写下的每一个字，都是黑暗中的一盏灯。"


def _generate_fallback_title(content: str) -> str:
    """根据内容生成简单标题"""
    if len(content) > 20:
        return content[:18] + "..."
    return content
