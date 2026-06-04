#!/usr/bin/env python
# encoding: utf-8
"""
@author: Datawhale
@file: conversation_app.py
@time: 2025/7/21 15:20
@project: resonant-soul
@desc: 
"""
from camel.agents import ChatAgent

from api.apps.emotion_app import analyze_emotion_detail, save_emotion_record, generate_emotion_chart
from api.apps.knowledge_app import answer_with_knowledge
from api.apps.report_app import generate_mental_state_report
from api.apps.router_app import INTENT_CHAT, INTENT_CRISIS, INTENT_KNOWLEDGE, INTENT_RELAXATION, INTENT_REPORT, route_intent
from api.db.services.conversation_service import ConversationService
from api.settings import CHAT_MDL


def build_crisis_response():
    return """
我听到你现在可能正处在非常痛苦、很难独自承受的状态里。请先把安全放在第一位：如果你有伤害自己的冲动，尽快离开危险物品或危险地点，并马上联系身边可信任的人陪着你。

你可以立刻联系家人、朋友、辅导员、学校心理咨询中心，或前往最近医院急诊/拨打当地紧急求助电话。此刻不需要一个人硬撑，先让现实中的人来到你身边，比继续聊天更重要。
""".strip()


def build_relaxation_response():
    return """
我们先做一个很短的呼吸放松：

1. 找到一个相对安全、安静的位置，让脚掌踩稳地面。
2. 用鼻子缓慢吸气 4 秒，感受胸口或腹部轻轻展开。
3. 停留 2 秒，然后用嘴慢慢呼气 6 秒。
4. 重复 5 轮。如果中途不舒服，就恢复自然呼吸。

做完后，可以观察一下身体哪里比刚才松了一点点。哪怕只有一点，也算是身体正在回来。
""".strip()


def _append_history(history, user_input, response_content):
    safe_history = history or []
    return safe_history + [
        {"role": "user", "content": user_input},
        {"role": "assistant", "content": response_content}
    ]


def _save_and_return(user_id, user_input, response_content, history):
    ConversationService.save_conversation(user_input, response_content, user_id)
    return _append_history(history, user_input, response_content), generate_emotion_chart()


def _extract_response_content(response):
    msg = getattr(response, 'msg', None)
    if msg is not None and getattr(msg, 'content', None):
        return msg.content

    msgs = getattr(response, 'msgs', None)
    if msgs:
        return getattr(msgs[-1], 'content', str(msgs[-1]))

    return str(response)


def build_support_response(user_input, emotion_detail):
    """生成单轮支持性心理回复，不引入 CAMEL RolePlaying 的任务模板。"""
    if CHAT_MDL is None:
        return "我能感受到你现在不太轻松。可以先把最压着你的事情写下来，只选其中最小的一步开始，比如整理一个待办、给自己留出十分钟休息，或者先把今晚睡前要做的事减少一点。"

    system_prompt = """
你是“心灵伙伴”AI 心理健康助手，面向大学生提供温和、支持性、可执行的心理陪伴。
请遵守：
1. 直接用第一人称和用户对话，不要说“作为AI/作为心理咨询师”。
2. 不输出 Solution、Next request、Instruction、Input 等任务模板词。
3. 不做医学诊断，不承诺治疗效果。
4. 先共情确认，再给 2 到 3 条具体、低门槛建议。
5. 如果建议专业帮助，用温和表达。
6. 回复自然简洁，像真实倾听者，不要长篇说教。
""".strip()
    user_prompt = f"""
用户输入：{user_input}

情绪识别结果：
- 情绪：{emotion_detail['emotions']}
- 强度：{emotion_detail['severity']}/5
- 风险：{emotion_detail['risk_level']}
- 判断依据：{emotion_detail['reason']}

请只回复给用户看的内容。
""".strip()

    agent = ChatAgent(system_message=system_prompt, model=CHAT_MDL, output_language='中文')
    response = agent.step(user_prompt)
    response_content = _extract_response_content(response).strip()

    blocked_prefixes = ["Solution:", "Next request.", "Instruction:", "Input:"]
    for prefix in blocked_prefixes:
        response_content = response_content.replace(prefix, "")

    third_person_phrases = [
        "作为心理咨询师，",
        "作为一名心理咨询师，",
        "作为您的心理健康助手，",
        "作为一个AI助手，",
        "作为心灵伙伴，"
    ]
    for phrase in third_person_phrases:
        response_content = response_content.replace(phrase, "")

    return response_content.strip()


def process_user_input(current_user, user_input, history: list):
    user_id = current_user['id']
    """处理用户输入并返回响应"""
    if not user_input or not user_input.strip():
        return history or [], generate_emotion_chart()

    emotion_detail = analyze_emotion_detail(user_input, CHAT_MDL)
    emotions = emotion_detail['emotions']
    save_emotion_record(emotions, user_input, user_id)
    route = route_intent(user_input, emotion_detail)
    print(f"检测到的情绪: {emotion_detail}; 路由: {route}")

    if route['intent'] == INTENT_CRISIS:
        return _save_and_return(user_id, user_input, build_crisis_response(), history)

    if route['intent'] == INTENT_REPORT:
        return _save_and_return(user_id, user_input, generate_mental_state_report(current_user), history)

    if route['intent'] == INTENT_KNOWLEDGE:
        return _save_and_return(user_id, user_input, answer_with_knowledge(user_input), history)

    if route['intent'] == INTENT_RELAXATION:
        return _save_and_return(user_id, user_input, build_relaxation_response(), history)

    response_content = build_support_response(user_input, emotion_detail)
    return _save_and_return(user_id, user_input, response_content, history)
