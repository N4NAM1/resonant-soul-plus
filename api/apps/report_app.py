#!/usr/bin/env python
# encoding: utf-8
"""
@project: resonant-soul-plus
@desc: AI 心理状态总结报告
"""
import json
from collections import Counter

from camel.agents import ChatAgent

from api.db.services.assessment_service import AssessmentService
from api.db.services.conversation_service import ConversationService
from api.db.services.emotion_service import EmotionService
from api.settings import CHAT_MDL


REPORT_EMPTY_TEXT = "请先登录，并完成一些对话或测评后再生成心理状态总结报告。"


def _format_emotion_records(records):
    if not records:
        return "暂无情绪记录"

    lines = []
    for timestamp, emotion_json, user_input in records[:20]:
        lines.append(f"- {timestamp} | 情绪={emotion_json} | 内容={user_input}")
    return "\n".join(lines)


def _format_conversations(conversations):
    if not conversations:
        return "暂无对话记录"

    lines = []
    for timestamp, user_input, ai_response in conversations[-12:]:
        lines.append(f"- {timestamp}\n  用户：{user_input}\n  助手：{ai_response[:160]}")
    return "\n".join(lines)


def _format_assessments(assessments):
    if not assessments:
        return "暂无 SAS 测评记录"

    lines = []
    for timestamp, _scores, total_score, result in assessments[:8]:
        lines.append(f"- {timestamp} | SAS标准分={total_score} | 结果={result}")
    return "\n".join(lines)


def _build_rule_based_report(emotion_records, conversations, assessments):
    emotion_counter = Counter()
    for _timestamp, emotion_json, _user_input in emotion_records:
        try:
            emotions = json.loads(emotion_json)
        except (TypeError, json.JSONDecodeError):
            emotions = [item.strip(' []\"') for item in str(emotion_json).split(',') if item.strip()]
        for emotion in emotions:
            if emotion:
                emotion_counter[emotion] += 1

    common_emotions = "、".join([emotion for emotion, _count in emotion_counter.most_common(3)]) or "暂未形成稳定情绪趋势"
    latest_assessment = assessments[0] if assessments else None
    assessment_text = f"最近一次 SAS 标准分为 {latest_assessment[2]}，结果为{latest_assessment[3]}。" if latest_assessment else "暂无 SAS 测评记录。"

    return f"""
## AI 心理状态总结报告

### 当前状态概览
最近记录中较常出现的情绪为：{common_emotions}。{assessment_text}

### 主要观察
- 已记录对话 {len(conversations)} 条，情绪记录 {len(emotion_records)} 条，SAS 测评 {len(assessments)} 次。
- 如果近期负向情绪频繁出现，可以优先关注睡眠、学习压力、人际支持和身体紧张感。
- 如果出现自伤、自杀或强烈绝望想法，请立即联系身边可信任的人或线下专业机构。

### 建议行动
- 每天用 1 到 2 句话记录触发情绪的事件、身体反应和当时做法。
- 选择一个最小可执行行动，例如散步 10 分钟、整理一个待办、联系一位朋友。
- 若焦虑或低落持续影响学习、睡眠或饮食，建议预约学校心理咨询中心或专业心理服务。

### 说明
本报告由系统基于应用内记录生成，仅用于自我觉察和支持，不替代医学诊断或治疗。
""".strip()


def _generate_report_with_llm(emotion_records, conversations, assessments):
    system_prompt = """
你是心理健康应用中的心理状态总结助手。请基于用户在应用内的记录生成中文报告。
要求：
1. 不做医学诊断，不使用确定性病名。
2. 优先总结情绪趋势、压力线索、风险信号、保护因素和可执行建议。
3. 如果看到危机、自伤、自杀线索，必须把安全建议放在最前面。
4. 输出 Markdown，包含：当前状态概览、情绪与压力线索、风险与保护因素、下一步建议、免责声明。
5. 语气温和、尊重、具体。
""".strip()

    user_prompt = f"""
情绪记录：
{_format_emotion_records(emotion_records)}

对话记录：
{_format_conversations(conversations)}

SAS测评记录：
{_format_assessments(assessments)}
""".strip()

    agent = ChatAgent(system_message=system_prompt, model=CHAT_MDL, output_language='中文')
    response = agent.step(user_prompt)
    msg = getattr(response, 'msg', None)
    if msg is not None and getattr(msg, 'content', None):
        return msg.content
    return str(response)


def generate_mental_state_report(current_user):
    """生成用户心理状态总结报告。"""
    if not current_user or current_user.get('id') is None:
        return REPORT_EMPTY_TEXT

    user_id = current_user['id']
    emotion_records = EmotionService.get_recent_all_emotions(user_id)
    conversations = ConversationService.get_user_recent_conversations(user_id, limit=20)
    assessments = AssessmentService.get_assessment_history(user_id)

    if not emotion_records and not conversations and not assessments:
        return REPORT_EMPTY_TEXT

    if CHAT_MDL is None:
        return _build_rule_based_report(emotion_records, conversations, assessments)

    try:
        return _generate_report_with_llm(emotion_records, conversations, assessments)
    except Exception as e:
        fallback_report = _build_rule_based_report(emotion_records, conversations, assessments)
        return f"{fallback_report}\n\n> AI 生成报告失败，已使用规则摘要：{str(e)}"
