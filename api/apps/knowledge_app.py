#!/usr/bin/env python
# encoding: utf-8
"""
@project: resonant-soul
@desc: RAG 心理知识库
"""
import math
import re
from collections import Counter

from camel.agents import ChatAgent

from api.settings import CHAT_MDL


KNOWLEDGE_BASE = [
    {
        "title": "焦虑的日常调节",
        "tags": ["焦虑", "压力", "呼吸", "睡眠"],
        "content": "焦虑常伴随担心、心跳加快、肌肉紧绷和睡眠困难。可以先做缓慢呼吸、减少咖啡因、拆分任务，并记录担心是否有证据支持。若焦虑持续影响学习、睡眠或饮食，建议联系学校心理咨询中心或专业人员。"
    },
    {
        "title": "情绪低落与自我照顾",
        "tags": ["抑郁", "低落", "无助", "支持"],
        "content": "情绪低落时，人容易减少活动和社交，从而进一步失去能量。可以从低门槛行动开始，例如洗漱、晒太阳、短距离散步、给可信任的人发一条消息。若出现自伤、自杀想法，应立即联系现实中的支持者和专业机构。"
    },
    {
        "title": "压力事件的 ABC 记录法",
        "tags": ["认知", "压力", "记录", "调节"],
        "content": "ABC 记录法包含 A 事件、B 想法、C 情绪和行为。写下触发事件、脑中自动想法、情绪强度和采取的行动，再尝试寻找更平衡的解释。它适合用于复盘学习、人际和自我评价压力。"
    },
    {
        "title": "睡眠困难的行为建议",
        "tags": ["睡眠", "失眠", "作息", "放松"],
        "content": "睡眠困难时可保持固定起床时间，睡前减少屏幕刺激，避免在床上长时间刷手机。若躺下后长时间无法入睡，可以离床做安静活动，困了再回床。持续严重失眠需要寻求专业帮助。"
    },
    {
        "title": "人际冲突后的稳定方法",
        "tags": ["人际", "愤怒", "沟通", "边界"],
        "content": "人际冲突后先让身体降温，例如喝水、深呼吸、离开争执现场。沟通时使用“我感到...因为...我希望...”的表达，避免贴标签和翻旧账。必要时可以设定边界，给彼此冷静时间。"
    },
    {
        "title": "危机安全计划",
        "tags": ["危机", "自伤", "自杀", "安全"],
        "content": "当出现自伤或自杀冲动时，优先远离危险物品和地点，联系身边可信任的人陪伴，并尽快联系学校心理中心、医院急诊或当地紧急求助电话。危机时不要独自承受，也不要只依赖线上聊天。"
    }
]


TOKEN_PATTERN = re.compile(r"[\u4e00-\u9fff]|[a-zA-Z0-9]+")


def _tokenize(text):
    return TOKEN_PATTERN.findall((text or "").lower())


def _score_document(query_tokens, document):
    doc_text = f"{document['title']} {' '.join(document['tags'])} {document['content']}"
    doc_tokens = _tokenize(doc_text)
    if not query_tokens or not doc_tokens:
        return 0

    query_counter = Counter(query_tokens)
    doc_counter = Counter(doc_tokens)
    overlap = sum(min(query_counter[token], doc_counter[token]) for token in query_counter)
    return overlap / math.sqrt(len(doc_tokens))


def retrieve_knowledge(query, top_k=3):
    """从本地心理知识库中检索相关条目。"""
    query_tokens = _tokenize(query)
    ranked = sorted(
        KNOWLEDGE_BASE,
        key=lambda document: _score_document(query_tokens, document),
        reverse=True
    )
    return ranked[:top_k]


def _format_sources(documents):
    lines = []
    for index, document in enumerate(documents, 1):
        lines.append(f"[{index}] {document['title']}：{document['content']}")
    return "\n".join(lines)


def answer_with_knowledge(query):
    """基于知识库回答心理科普问题。"""
    if not query or not query.strip():
        return "请输入想查询的心理知识问题。"

    documents = retrieve_knowledge(query)
    sources = _format_sources(documents)

    if CHAT_MDL is None:
        return f"## 知识库回答\n\n{documents[0]['content']}\n\n### 参考条目\n{sources}"

    system_prompt = """
你是心理健康知识库问答助手。请只基于给定资料回答用户问题。
要求：
1. 输出中文 Markdown。
2. 先给简明回答，再给 2 到 4 条可执行建议。
3. 不做诊断，不承诺治疗效果。
4. 涉及自伤、自杀、危机时，优先给现实求助和安全建议。
5. 末尾列出参考条目标题。
""".strip()
    user_prompt = f"用户问题：{query}\n\n知识库资料：\n{sources}"

    try:
        agent = ChatAgent(system_message=system_prompt, model=CHAT_MDL, output_language='中文')
        response = agent.step(user_prompt)
        msg = getattr(response, 'msg', None)
        if msg is not None and getattr(msg, 'content', None):
            return msg.content
        return str(response)
    except Exception as e:
        return f"## 知识库回答\n\n{documents[0]['content']}\n\n### 参考条目\n{sources}\n\n> AI 知识库回答失败，已返回检索摘要：{str(e)}"
