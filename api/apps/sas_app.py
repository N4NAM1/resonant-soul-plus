#!/usr/bin/env python
# encoding: utf-8
"""
@author: Datawhale
@file: sas_app.py
@time: 2025/7/21 15:16
@project: resonant-soul
@desc: 
"""
from api.db.services.assessment_service import AssessmentService


SAS_QUESTION_COUNT = 20
SAS_REVERSE_QUESTION_NUMBERS = {5, 9, 13, 17, 19}


def calculate_sas_raw_score(answers):
    """计算SAS粗分，反向题按5-原分计分。"""
    if len(answers) != SAS_QUESTION_COUNT:
        raise ValueError(f"SAS量表应包含{SAS_QUESTION_COUNT}题，当前收到{len(answers)}题")

    raw_score = 0
    for index, answer in enumerate(answers, 1):
        score = int(answer)
        if score < 1 or score > 4:
            raise ValueError("SAS每题分值必须在1到4之间")
        if index in SAS_REVERSE_QUESTION_NUMBERS:
            score = 5 - score
        raw_score += score
    return raw_score


def calculate_sas_score(answers):
    """计算SAS标准分。"""
    raw_score = calculate_sas_raw_score(answers)
    standard_score = int(raw_score * 1.25)
    return standard_score


def get_sas_result(score):
    """解释SAS得分"""
    if score < 50:
        return "焦虑水平在正常范围内"
    elif score < 60:
        return "轻度焦虑"
    elif score < 70:
        return "中度焦虑"
    else:
        return "重度焦虑"


def process_sas_scores(user_id, *scores):
    """处理SAS评估分数"""
    try:
        raw_score = calculate_sas_raw_score(scores)
        total_score = int(raw_score * 1.25)
        result = get_sas_result(total_score)
    except ValueError as e:
        return f"评估提交失败：{str(e)}"

    if user_id is not None:
        AssessmentService.save_assessment(user_id, list(scores), total_score, result)

        detailed_result = f"""
    评估完成！</br>
    </br>
    SAS粗分: {raw_score}</br>
    SAS标准分: {total_score}</br>
    评估结果: {result}</br>
    </br>
    计分说明：</br>
    - SAS量表共20题，每题1-4分</br>
    - 第5、9、13、17、19题为反向计分题</br>
    - 标准分 = 粗分 × 1.25 后取整数</br>
    </br>
    参考说明：</br>
    - 50分以下：焦虑水平在正常范围内</br>
    - 50-59分：轻度焦虑</br>
    - 60-69分：中度焦虑</br>
    - 70分以上：重度焦虑</br>
    </br>
    注意：本测评仅供参考，如有需要请咨询专业心理医生。
        """
        return detailed_result
    return "请先登录后再提交评估"
