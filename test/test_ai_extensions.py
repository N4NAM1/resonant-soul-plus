#!/usr/bin/env python
# encoding: utf-8
"""
@project: resonant-soul
@desc: RAG 知识库和意图路由测试
"""
from datetime import datetime
from uuid import uuid4

from api.apps.knowledge_app import answer_with_knowledge, retrieve_knowledge
from api.apps.record_app import RECORD_TYPE_ALL, RECORD_TYPE_CONVERSATION, clear_records, delete_record, get_record_management_rows
from api.apps.report_app import _build_rule_based_report
from api.apps.router_app import INTENT_CRISIS, INTENT_KNOWLEDGE, INTENT_REPORT, route_intent
from api.db.db_models import Assessment, Conversation, Emotion, User


def test_retrieve_knowledge_returns_relevant_document():
    documents = retrieve_knowledge("焦虑睡不着怎么办")
    assert documents
    assert any("焦虑" in document["title"] or "焦虑" in document["content"] for document in documents)


def test_answer_with_knowledge_handles_empty_query():
    assert answer_with_knowledge("") == "请输入想查询的心理知识问题。"


def test_route_intent_report_by_rules():
    route = route_intent("帮我生成一份最近心理状态总结报告", {"risk_level": "low", "reason": "测试"})
    assert route["intent"] == INTENT_REPORT


def test_route_intent_knowledge_by_rules():
    route = route_intent("什么是焦虑，我该怎么调节", {"risk_level": "low", "reason": "测试"})
    assert route["intent"] == INTENT_KNOWLEDGE


def test_route_intent_crisis_by_emotion_detail():
    route = route_intent("我撑不住了", {"risk_level": "high", "reason": "测试高风险"})
    assert route["intent"] == INTENT_CRISIS


def test_rule_based_report_contains_summary_sections():
    report = _build_rule_based_report(
        [("2026-06-04 10:00:00", '["焦虑"]', "最近压力很大")],
        [("2026-06-04 10:01:00", "最近压力很大", "听起来你很不容易")],
        [("2026-06-04 10:02:00", [1] * 20, 55, "轻度焦虑")]
    )
    assert "AI 心理状态总结报告" in report
    assert "轻度焦虑" in report


def test_delete_record_only_deletes_current_user_record():
    username_prefix = f"test_record_{uuid4().hex}"
    user = User.create(username=f"{username_prefix}_owner", name_nick="owner", password="test", status=True)
    other_user = User.create(username=f"{username_prefix}_other", name_nick="other", password="test", status=True)
    owner_conversation = Conversation.create(
        timestamp=datetime.now(),
        user_input="owner input",
        ai_response="owner response",
        user_id=user.id
    )
    other_conversation = Conversation.create(
        timestamp=datetime.now(),
        user_input="other input",
        ai_response="other response",
        user_id=other_user.id
    )

    try:
        status, rows = delete_record({"id": user.id}, RECORD_TYPE_CONVERSATION, other_conversation.id)
        assert status == "未找到属于当前用户的对应记录"
        assert Conversation.select().where(Conversation.id == other_conversation.id).exists()
        assert any(row[1] == owner_conversation.id for row in rows)

        status, rows = delete_record({"id": user.id}, RECORD_TYPE_CONVERSATION, owner_conversation.id)
        assert f"已删除{RECORD_TYPE_CONVERSATION}" in status
        assert not Conversation.select().where(Conversation.id == owner_conversation.id).exists()
        assert not any(row[1] == owner_conversation.id for row in rows)
    finally:
        Conversation.delete().where(Conversation.user_id.in_([user.id, other_user.id])).execute()
        user.delete_instance()
        other_user.delete_instance()


def test_clear_records_clears_current_user_records():
    username_prefix = f"test_clear_{uuid4().hex}"
    user = User.create(username=f"{username_prefix}_owner", name_nick="owner", password="test", status=True)
    other_user = User.create(username=f"{username_prefix}_other", name_nick="other", password="test", status=True)

    Conversation.create(timestamp=datetime.now(), user_input="input", ai_response="response", user_id=user.id)
    Emotion.create(timestamp=datetime.now(), emotions='["焦虑"]', user_input="emotion", user_id=user.id)
    Assessment.create(timestamp=datetime.now(), scores="[1, 2, 3]", total_score=50, result="轻度焦虑", user_id=user.id)
    other_conversation = Conversation.create(
        timestamp=datetime.now(),
        user_input="other input",
        ai_response="other response",
        user_id=other_user.id
    )

    try:
        rows = get_record_management_rows({"id": user.id})
        assert len(rows) == 3

        status, rows = clear_records({"id": user.id}, RECORD_TYPE_ALL)
        assert "已清除 3 条" in status
        assert rows == []
        assert Conversation.select().where(Conversation.id == other_conversation.id).exists()
    finally:
        Conversation.delete().where(Conversation.user_id.in_([user.id, other_user.id])).execute()
        Emotion.delete().where(Emotion.user_id.in_([user.id, other_user.id])).execute()
        Assessment.delete().where(Assessment.user_id.in_([user.id, other_user.id])).execute()
        user.delete_instance()
        other_user.delete_instance()
