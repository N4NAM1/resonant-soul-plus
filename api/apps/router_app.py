#!/usr/bin/env python
# encoding: utf-8
"""
@project: resonant-soul
@desc: 意图路由智能体
"""
import json

from camel.agents import ChatAgent

from api.apps.emotion_app import analyze_emotion_detail
from api.settings import CHAT_MDL


INTENT_CHAT = "support_chat"
INTENT_REPORT = "mental_report"
INTENT_KNOWLEDGE = "knowledge_query"
INTENT_RELAXATION = "relaxation_guide"
INTENT_CRISIS = "crisis_support"
ALLOWED_INTENTS = {INTENT_CHAT, INTENT_REPORT, INTENT_KNOWLEDGE, INTENT_RELAXATION, INTENT_CRISIS}


INTENT_KEYWORDS = {
    INTENT_REPORT: ["报告", "总结", "状态", "心理状态", "分析一下", "最近怎么样", "趋势"],
    INTENT_KNOWLEDGE: ["什么是", "为什么", "知识", "科普", "原理", "怎么调节", "怎么办", "焦虑是什么", "失眠", "abc"],
    INTENT_RELAXATION: ["放松", "呼吸", "冥想", "肌肉放松", "正念", "平静下来"],
}


CRISIS_HINTS = ["不想活", "想死", "自杀", "轻生", "结束生命", "伤害自己", "活不下去", "撑不住了"]


def _extract_response_content(response):
    msg = getattr(response, 'msg', None)
    if msg is not None and getattr(msg, 'content', None):
        return msg.content
    msgs = getattr(response, 'msgs', None)
    if msgs:
        return getattr(msgs[-1], 'content', str(msgs[-1]))
    return str(response)


def _parse_json_object(content):
    start = content.find('{')
    end = content.rfind('}')
    if start == -1 or end == -1 or end <= start:
        raise ValueError('LLM response does not contain a JSON object')
    return json.loads(content[start:end + 1])


def _route_by_rules(text, emotion_detail=None):
    lowered_text = (text or "").lower()
    if emotion_detail and emotion_detail.get('risk_level') == 'high':
        return {
            "intent": INTENT_CRISIS,
            "confidence": 0.98,
            "reason": emotion_detail.get('reason', '情绪识别为高风险'),
        }
    if any(keyword in lowered_text for keyword in CRISIS_HINTS):
        return {
            "intent": INTENT_CRISIS,
            "confidence": 0.98,
            "reason": "检测到危机相关表达",
        }

    for intent, keywords in INTENT_KEYWORDS.items():
        if any(keyword in text for keyword in keywords):
            return {
                "intent": intent,
                "confidence": 0.72,
                "reason": f"命中{intent}关键词",
            }

    return {
        "intent": INTENT_CHAT,
        "confidence": 0.6,
        "reason": "默认进入支持性对话",
    }


def _route_by_llm(text, emotion_detail):
    system_prompt = f"""
你是心理健康应用的意图路由器，只输出 JSON，不回复用户。
可选 intent：
- {INTENT_CHAT}: 用户想倾诉、获得支持性回应。
- {INTENT_REPORT}: 用户要求总结、报告、分析自己的近期心理状态。
- {INTENT_KNOWLEDGE}: 用户询问心理学知识、调节方法、概念解释。
- {INTENT_RELAXATION}: 用户明确想做放松、呼吸、冥想练习。
- {INTENT_CRISIS}: 用户出现自伤、自杀、轻生或高危表达。

输出字段：intent、confidence、reason。
如果情绪识别 risk_level 为 high，必须选择 {INTENT_CRISIS}。
""".strip()
    user_prompt = f"用户输入：{text}\n情绪识别：{json.dumps(emotion_detail, ensure_ascii=False)}"
    agent = ChatAgent(system_message=system_prompt, model=CHAT_MDL, output_language='中文')
    response = agent.step(user_prompt)
    data = _parse_json_object(_extract_response_content(response))
    intent = data.get('intent', INTENT_CHAT)
    if intent not in ALLOWED_INTENTS:
        intent = INTENT_CHAT
    return {
        "intent": intent,
        "confidence": float(data.get('confidence', 0.6)),
        "reason": data.get('reason', 'LLM 路由完成'),
    }


def route_intent(text, emotion_detail=None):
    """识别用户输入意图，LLM 失败时回退到规则路由。"""
    if emotion_detail is None:
        emotion_detail = analyze_emotion_detail(text, CHAT_MDL)

    rule_route = _route_by_rules(text, emotion_detail)
    if rule_route['intent'] == INTENT_CRISIS or CHAT_MDL is None:
        return rule_route

    try:
        route = _route_by_llm(text, emotion_detail)
        if route['confidence'] < 0.45:
            return rule_route
        return route
    except Exception as e:
        rule_route['reason'] = f"LLM 路由失败，已回退到规则路由：{str(e)}；{rule_route['reason']}"
        return rule_route
