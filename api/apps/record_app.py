#!/usr/bin/env python
# encoding: utf-8
"""
@project: resonant-soul
@desc: 个人记录管理
"""
import json

from api.db.services.assessment_service import AssessmentService
from api.db.services.conversation_service import ConversationService
from api.db.services.emotion_service import EmotionService


RECORD_TYPE_CONVERSATION = "对话记录"
RECORD_TYPE_EMOTION = "情绪记录"
RECORD_TYPE_ASSESSMENT = "测评记录"
RECORD_TYPE_ALL = "全部记录"
RECORD_TYPES = [RECORD_TYPE_CONVERSATION, RECORD_TYPE_EMOTION, RECORD_TYPE_ASSESSMENT, RECORD_TYPE_ALL]


def _get_user_id(current_user):
    if not current_user:
        return None
    return current_user.get('id')


def _shorten(text, max_length=80):
    text = str(text or "")
    if len(text) <= max_length:
        return text
    return f"{text[:max_length]}..."


def _format_emotions(emotion_json):
    try:
        emotions = json.loads(emotion_json)
    except (TypeError, json.JSONDecodeError):
        emotions = [str(emotion_json)]
    return "、".join(emotions)


def get_record_management_rows(current_user):
    """获取当前用户可管理记录。"""
    user_id = _get_user_id(current_user)
    if user_id is None:
        return []

    rows = []

    for record_id, timestamp, user_input, ai_response in ConversationService.get_user_conversation_records(user_id):
        rows.append([
            RECORD_TYPE_CONVERSATION,
            record_id,
            timestamp,
            _shorten(user_input),
            _shorten(ai_response)
        ])

    for record_id, timestamp, emotion_json, user_input in EmotionService.get_user_emotion_records_with_ids(user_id):
        rows.append([
            RECORD_TYPE_EMOTION,
            record_id,
            timestamp,
            _shorten(user_input),
            _format_emotions(emotion_json)
        ])

    for record_id, timestamp, _scores, total_score, result in AssessmentService.get_assessment_records_with_ids(user_id):
        rows.append([
            RECORD_TYPE_ASSESSMENT,
            record_id,
            timestamp,
            f"SAS标准分：{total_score}",
            result
        ])

    return rows


def delete_record(current_user, record_type, record_id):
    """按记录类型和记录ID删除当前用户的一条记录。"""
    user_id = _get_user_id(current_user)
    if user_id is None:
        return "请先登录", []
    if record_type == RECORD_TYPE_ALL:
        return "按ID删除时请选择具体记录类型", get_record_management_rows(current_user)
    if record_id in (None, ""):
        return "请输入要删除的记录ID", get_record_management_rows(current_user)

    try:
        record_id = int(record_id)
    except (TypeError, ValueError):
        return "记录ID必须是数字", get_record_management_rows(current_user)

    if record_type == RECORD_TYPE_CONVERSATION:
        deleted_count = ConversationService.delete_user_conversation(user_id, record_id)
    elif record_type == RECORD_TYPE_EMOTION:
        deleted_count = EmotionService.delete_user_emotion(user_id, record_id)
    elif record_type == RECORD_TYPE_ASSESSMENT:
        deleted_count = AssessmentService.delete_user_assessment(user_id, record_id)
    else:
        return "请选择有效的记录类型", get_record_management_rows(current_user)

    if deleted_count:
        return f"已删除{record_type} ID={record_id}", get_record_management_rows(current_user)
    return "未找到属于当前用户的对应记录", get_record_management_rows(current_user)


def clear_records(current_user, record_type):
    """按类型清空当前用户记录。"""
    user_id = _get_user_id(current_user)
    if user_id is None:
        return "请先登录", []

    if record_type == RECORD_TYPE_CONVERSATION:
        deleted_count = ConversationService.clear_user_conversations(user_id)
    elif record_type == RECORD_TYPE_EMOTION:
        deleted_count = EmotionService.clear_user_emotions(user_id)
    elif record_type == RECORD_TYPE_ASSESSMENT:
        deleted_count = AssessmentService.clear_user_assessments(user_id)
    elif record_type == RECORD_TYPE_ALL:
        deleted_count = (
            ConversationService.clear_user_conversations(user_id)
            + EmotionService.clear_user_emotions(user_id)
            + AssessmentService.clear_user_assessments(user_id)
        )
    else:
        return "请选择有效的记录类型", get_record_management_rows(current_user)

    return f"已清除 {deleted_count} 条{record_type}", get_record_management_rows(current_user)
