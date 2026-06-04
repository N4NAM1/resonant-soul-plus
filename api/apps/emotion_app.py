#!/usr/bin/env python
# encoding: utf-8
"""
@author: Datawhale
@file: emotion_app.py
@time: 2025/7/21 14:56
@project: resonant-soul
@desc: 
"""
import json
from datetime import datetime

import matplotlib.pyplot as plt
from camel.agents import ChatAgent

from api.db.services.emotion_service import EmotionService
from api.settings import EMOTION_RECORDS


EMOTION_KEYWORDS = {
    '焦虑': ['焦虑', '紧张', '不安', '担心', '压力', '烦恼', '睡不着', '失眠'],
    '抑郁': ['抑郁', '难过', '消沉', '伤心', '悲伤', '失落', '无助', '绝望'],
    '愤怒': ['生气', '愤怒', '烦躁', '恼火', '不满', '讨厌'],
    '积极': ['开心', '快乐', '高兴', '兴奋', '满足', '轻松']
}

CRISIS_KEYWORDS = [
    '不想活', '想死', '自杀', '轻生', '结束生命', '伤害自己', '活不下去', '撑不住了'
]

ALLOWED_EMOTIONS = {'焦虑', '抑郁', '愤怒', '积极', '平静', '危机'}
ALLOWED_RISK_LEVELS = {'low', 'medium', 'high'}


def _analyze_emotion_by_rules(text):
    detected_emotions = []
    matched_keywords = []

    for emotion, keywords in EMOTION_KEYWORDS.items():
        matched = [keyword for keyword in keywords if keyword in text]
        if matched:
            detected_emotions.append(emotion)
            matched_keywords.extend(matched)

    crisis_keywords = [keyword for keyword in CRISIS_KEYWORDS if keyword in text]
    if crisis_keywords and '危机' not in detected_emotions:
        detected_emotions.append('危机')

    if crisis_keywords:
        risk_level = 'high'
        severity = 5
    elif any(emotion in detected_emotions for emotion in ['抑郁', '焦虑']) and len(matched_keywords) >= 2:
        risk_level = 'medium'
        severity = 4
    elif detected_emotions:
        risk_level = 'low'
        severity = 2
    else:
        risk_level = 'low'
        severity = 1

    if not detected_emotions:
        detected_emotions = ['平静']

    if crisis_keywords:
        reason = f"检测到高风险表达：{', '.join(crisis_keywords)}"
    elif matched_keywords:
        reason = f"检测到情绪关键词：{', '.join(matched_keywords)}"
    else:
        reason = "未检测到明显负向情绪关键词"

    return {
        'emotions': detected_emotions,
        'severity': severity,
        'risk_level': risk_level,
        'reason': reason,
        'matched_keywords': matched_keywords + crisis_keywords,
        'source': 'rules'
    }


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


def _normalize_emotion_detail(data, fallback):
    emotions = data.get('emotions', fallback['emotions'])
    if isinstance(emotions, str):
        emotions = [emotions]
    if not isinstance(emotions, list):
        emotions = fallback['emotions']

    emotions = [emotion for emotion in emotions if emotion in ALLOWED_EMOTIONS]
    if not emotions:
        emotions = fallback['emotions']

    risk_level = str(data.get('risk_level', fallback['risk_level'])).lower()
    if risk_level not in ALLOWED_RISK_LEVELS:
        risk_level = fallback['risk_level']

    try:
        severity = int(data.get('severity', fallback['severity']))
    except (TypeError, ValueError):
        severity = fallback['severity']
    severity = max(1, min(severity, 5))

    if risk_level == 'high' and '危机' not in emotions:
        emotions.append('危机')
    if '危机' in emotions:
        risk_level = 'high'
        severity = max(severity, 5)

    matched_keywords = data.get('matched_keywords', fallback.get('matched_keywords', []))
    if isinstance(matched_keywords, str):
        matched_keywords = [matched_keywords]
    if not isinstance(matched_keywords, list):
        matched_keywords = []

    reason = data.get('reason') or fallback['reason']

    return {
        'emotions': emotions,
        'severity': severity,
        'risk_level': risk_level,
        'reason': reason,
        'matched_keywords': matched_keywords,
        'source': 'llm'
    }


def _analyze_emotion_by_llm(text, model, fallback):
    system_prompt = """
你是一个心理健康应用中的情绪识别器，只负责分类，不进行咨询回复。
请根据用户文本判断情绪和风险等级，并且只输出一个 JSON 对象，不要输出 Markdown 或额外解释。

字段要求：
- emotions: 字符串数组，只能从 ["焦虑", "抑郁", "愤怒", "积极", "平静", "危机"] 中选择 1 到 3 个。
- severity: 1 到 5 的整数，1 表示情绪平稳，5 表示强烈痛苦或危机。
- risk_level: 只能是 "low"、"medium"、"high"。
- reason: 用一句中文说明判断依据。
- matched_keywords: 字符串数组，列出原文中最关键的触发表达；如果没有，返回 []。

如果文本包含自伤、自杀、轻生、活不下去、强烈绝望等表达，risk_level 必须为 "high"，emotions 必须包含 "危机"。
""".strip()
    user_prompt = f"用户文本：{text}"
    agent = ChatAgent(system_message=system_prompt, model=model, output_language='中文')
    response = agent.step(user_prompt)
    data = _parse_json_object(_extract_response_content(response))
    return _normalize_emotion_detail(data, fallback)


def analyze_emotion_detail(text, model=None):
    """优先使用 LLM 做结构化情绪识别，失败时回退到规则识别。"""
    fallback = _analyze_emotion_by_rules(text)
    if model is None:
        return fallback

    try:
        return _analyze_emotion_by_llm(text, model, fallback)
    except Exception as e:
        fallback['reason'] = f"LLM 情绪识别失败，已回退到规则识别：{str(e)}；{fallback['reason']}"
        return fallback


def analyze_emotion(text, model=None):
    """分析用户情绪，兼容原有统计和存储逻辑。"""
    return analyze_emotion_detail(text, model)['emotions']


def save_emotion_record(emotion, user_input, user_id):
    """保存情绪记录"""
    record = {
        'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        'emotion': emotion,
    }
    EMOTION_RECORDS.append(record)
    record['user_input'] = user_input
    # 添加数据库存储
    EmotionService.save_emotion(emotion, user_input, user_id)


def generate_emotion_chart():
    """生成情绪趋势图表"""
    if not EMOTION_RECORDS:
        fig, ax = plt.subplots()
        ax.text(0.5, 0.5, 'No Emotion Data', ha='center', va='center')
        ax.set_axis_off()
        return fig

    emotion_en_map = {
        '焦虑': 'Anxiety',
        '抑郁': 'Depression',
        '愤怒': 'Anger',
        '积极': 'Positive',
        '平静': 'Calm',
        '危机': 'Crisis'
    }

    emotion_counts = {}
    for record in EMOTION_RECORDS:
        for emotion in record['emotion']:
            if emotion in emotion_counts:
                emotion_counts[emotion] += 1
            else:
                emotion_counts[emotion] = 1

    fig, ax = plt.subplots()
    labels = list(emotion_counts.keys())
    sizes = list(emotion_counts.values())
    labels_en = [emotion_en_map.get(label, label) for label in labels]

    colors = {
        '焦虑': 'orange',
        '抑郁': 'blue',
        '愤怒': 'red',
        '积极': 'green',
        '平静': 'gray',
        '危机': 'purple'
    }

    color_list = [colors.get(label, 'gray') for label in labels]
    ax.pie(sizes, labels=labels_en, autopct='%1.1f%%', colors=color_list)
    ax.set_title('Emotion Distribution')

    return fig


def get_all_emotion_records(user_id):
    """
    获取所有的情绪记录，并按照 date, content, emotions 的数组返回，数组里存放着每一个字典。
    """
    records = []
    # 获取所有情绪记录
    emotions = EmotionService.get_recent_all_emotions(user_id)
    for timestamp, emotion_json, user_input in emotions:
        emotions_list = json.loads(emotion_json)
        record = {
            "date": timestamp,
            "content": user_input,
            "emotions": emotions_list
        }
        records.append(record)
    return records
