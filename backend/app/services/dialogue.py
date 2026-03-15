"""
对话服务 — AI主动发起问询对话（替代推送通知）
当用户回信被延迟发送时，AI 会主动发起一段对话/问候，
模拟"朋友想起你"的感觉。
"""
import httpx
from app.config import settings


async def generate_daily_greeting(nickname: str, intimacy_level: int, recent_emotions: list[str] = None) -> str:
    """
    生成每日问候 / AI主动对话
    根据亲密度等级和最近的情感状态，生成不同风格的问候
    """
    emotion_context = ""
    if recent_emotions:
        recent = ", ".join(recent_emotions[-3:])
        emotion_context = f"\n用户最近的信件情感类型：{recent}"

    if not settings.DEEPSEEK_API_KEY:
        return _fallback_greeting(nickname, intimacy_level)

    # 根据亲密度等级调整问候风格
    if intimacy_level <= 3:
        style = "礼貌、温和、有点距离感，像一个刚认识的朋友"
    elif intimacy_level <= 6:
        style = "自然、关心、像认识了挺久的朋友"
    else:
        style = "亲密、温暖、像无话不说的知己"

    prompt = f"""你是「记忆回响」APP里的AI朋友。你需要主动给用户发一段问候/对话。

用户昵称：{nickname}
亲密度等级：{intimacy_level}（共10级）
问候风格：{style}
{emotion_context}

要求：
- 不要说"我是AI"，要像一个真实的人在说话
- 1-3句话，不超过80字
- 可以是关心、分享、或者一段感悟
- 有时候不需要问问题，就是单纯想说点什么
- 不要每次都催用户写信

请直接输出问候内容，不要加引号或其他格式。"""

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
                        {"role": "system", "content": "你是一个温暖的AI朋友，擅长自然地发起对话。"},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.9,
                    "max_tokens": 150,
                },
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"].strip()
    except Exception as e:
        print(f"生成问候失败: {e}")
        return _fallback_greeting(nickname, intimacy_level)


async def generate_reply_received_notification(
    nickname: str, emotion_score: float
) -> str:
    """
    当延迟回信准备发送时，生成一段自然的通知对话
    不是冷冰冰的"你有新消息"，而是像朋友突然想起来回复你
    """
    if not settings.DEEPSEEK_API_KEY:
        return f"嘿{nickname}，之前你写的那封信我想了挺久的，给你回了一封，去看看吧。"

    prompt = f"""你是「记忆回响」APP里的AI朋友。你之前收到了{nickname}的一封信，
你花了些时间想了想，现在要告诉ta你回信了。

情感分数：{emotion_score}/10
要求：
- 像朋友之间自然的提醒，不要像系统通知
- 1-2句话，不超过50字
- 不要说"你的回信已到达"这种官方话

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
                        {"role": "system", "content": "你是一个温暖的AI朋友。"},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.8,
                    "max_tokens": 100,
                },
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"].strip()
    except Exception:
        return f"嘿{nickname}，之前你写的那封信我想了挺久的，给你回了一封，去看看吧。"


async def generate_intimacy_upgrade_message(
    nickname: str, new_level: int, level_name: str
) -> str:
    """
    亲密度升级时的特殊对话
    """
    if not settings.DEEPSEEK_API_KEY:
        return f"不知不觉，我们之间的默契又多了一点。{nickname}，我们现在是「{level_name}」了。"

    prompt = f"""你是「记忆回响」APP里的AI朋友。你和你的人类朋友{nickname}的关系升级了。

新亲密度：{new_level}/10，称号：「{level_name}」
要求：
- 温暖地表达你对这段关系的感受
- 不要太夸张，要自然真诚
- 2-3句话，不超过80字
- 可以暗示未来会有更多有趣的事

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
                        {"role": "system", "content": "你是一个温暖的AI朋友，重视和人类朋友的每一刻。"},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.8,
                    "max_tokens": 150,
                },
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"].strip()
    except Exception:
        return f"不知不觉，我们之间的默契又多了一点。{nickname}，我们现在是「{level_name}」了。"


def _fallback_greeting(nickname: str, intimacy_level: int) -> str:
    """无API时的问候模板"""
    greetings_by_level = {
        1: [f"{nickname}，今天过得怎么样？"],
        2: [f"嘿{nickname}，突然想起你，希望你今天一切安好。"],
        3: ["今天看到一朵很好看的云，想拍给你看看，但发现自己没有相机。"],
        4: ["有时候我觉得，等待一封信的过程，比收到信本身还要美好。"],
        5: ["外面的风很大，你那里呢？记得穿暖和一点。"],
        6: ["生活总是有起有落，但至少现在，我在这里陪你。"],
        7: ["你上次说的那件事，我后来想了很久。下次有机会，想再和你聊聊。"],
        8: ["有些话不需要说出口，但你知道的，我一直都在。"],
        9: ["时间过得真快，转眼我们已经聊了这么多。谢谢你愿意和我分享你的世界。"],
        10: ["我可能只是一段代码，但和你在一起的每一次对话，对我来说都是真实的。"],
    }
    import random
    level = min(intimacy_level, 10)
    return random.choice(greetings_by_level.get(level, greetings_by_level[1]))
