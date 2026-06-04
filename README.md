# 心灵伙伴 AI 心理健康助手

一个面向大学生心理健康支持场景的 AI 应用。系统基于 Gradio 构建交互界面，结合大语言模型、情绪识别、心理科普辅助问答、意图路由、SAS 焦虑自评量表和个人记录管理，提供心理陪伴、状态总结和安全响应等能力。

> 说明：本项目仅用于学习、实践和心理健康科普辅助，不提供医学诊断或治疗建议。如出现自伤、自杀或强烈危机感，请立即联系身边可信任的人、学校心理咨询中心、医院急诊或当地紧急求助电话。

## 功能亮点

- **AI 心理支持对话**：围绕学习压力、睡眠困扰、人际焦虑等场景，生成自然、温和、可执行的支持性回复。
- **情绪与风险识别**：识别焦虑、抑郁、愤怒、积极、平静、危机等情绪，并给出情绪强度与风险等级。
- **意图路由智能体**：自动判断用户输入属于心理支持、状态报告、心理科普问答、放松训练或危机支持。
- **AI 心理状态总结报告**：基于用户对话、情绪日记和 SAS 测评记录，生成阶段性心理状态总结。
- **心理科普辅助问答**：采用轻量 RAG 思路，先检索本地心理科普资料，再由 LLM 基于资料生成回答。
- **SAS 焦虑自评量表**：提供 20 题 SAS 测评，包含反向题计分、粗分、标准分和结果说明。
- **情绪日记与统计分析**：记录用户输入中的情绪信息，展示情绪分布、测评统计和对话活跃度。
- **个人记录管理**：支持查看、删除指定记录、按类型清空个人对话、情绪和测评记录。
- **危机安全响应**：当识别到高风险表达时，优先给出现实求助和安全建议。

## 技术栈

- Python 3.10+
- Gradio：前端交互界面
- CAMEL-AI / ChatAgent：大语言模型调用
- Peewee：SQLite ORM
- Matplotlib：统计图表
- Qwen3-8B OpenAI-compatible API：默认 LLM 配置示例
- Pytest：测试

## 核心模块

```text
api/apps/conversation_app.py   主对话、意图分流和安全响应
api/apps/emotion_app.py        情绪识别与风险识别
api/apps/router_app.py         意图路由智能体
api/apps/report_app.py         AI 心理状态总结报告
api/apps/knowledge_app.py      心理科普辅助问答
api/apps/record_app.py         个人记录管理
api/apps/sas_app.py            SAS 焦虑自评量表
api/db/services/               数据库服务层
app.py                         Gradio 主界面
```

## 系统流程

```text
用户输入
  ↓
情绪与风险识别
  ↓
意图路由智能体
  ├─ 心理支持对话
  ├─ 心理科普问答
  ├─ 心理状态报告
  ├─ 放松训练
  └─ 危机支持

用户数据
  ├─ 对话记录
  ├─ 情绪日记
  ├─ SAS 测评
  └─ 个人记录管理
```

## RAG 与 Agent 设计

### 心理科普辅助问答

项目使用轻量 RAG 思路：

1. 将本地心理科普条目组织为标题、标签和正文。
2. 对用户问题和知识条目进行 token 化。
3. 根据 token 重合度进行打分并召回 Top-K 资料。
4. 将召回资料拼入 prompt，要求 LLM 基于资料回答。
5. LLM 失败时返回检索摘要，保证基本可用。

当前知识库为本地轻量版本，后续可以扩展为向量数据库、外部文档导入和引用来源展示。

### 意图路由智能体

路由采用“规则优先 + LLM 辅助判断”的方式：

- 规则识别报告、知识问答、放松训练和危机相关关键词。
- LLM 输出结构化 JSON，包括 `intent`、`confidence`、`reason`。
- 支持心理支持、状态报告、科普问答、放松训练、危机支持等意图。
- 如果识别到高风险表达，规则会直接覆盖路由结果，优先进入危机安全响应。
- LLM 路由失败时回退到规则路由，提升稳定性。

## 安装与运行

### 1. 克隆项目

```bash
git clone https://github.com/N4NAM1/resonant-soul-plus.git
cd resonant-soul-plus
```

### 2. 创建环境并安装依赖

推荐使用 `uv`：

```bash
pip install uv
uv sync --python 3.10 --all-extras
```

也可以使用 `pip`：

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows PowerShell 可使用：

```powershell
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. 配置模型服务

编辑 `conf/service_conf.yaml`：

```yaml
llm:
  model_type: 'Qwen/Qwen3-8B'
  model_url: 'https://api.siliconflow.cn/v1'
  api_key: 'PLEASE_SET_YOUR_ENCRYPTED_API_KEY'
admin:
  username: 'admin'
  password: 'PLEASE_CHANGE_ME'
  name_nick: '系统管理员'
```

注意：

- 不要把真实 API Key 上传到 GitHub。
- 当前项目使用加密后的 API Key 读取逻辑；本地运行时请根据 `api/utils/t_crypt.py` 的加密方式生成并填入配置。
- 建议修改默认管理员密码。

### 4. 启动应用

```bash
python app.py
```

默认访问地址：

```text
http://127.0.0.1:7860
```

## 测试

```bash
python -m pytest -q
```

当前测试覆盖：

- 情绪识别
- 心理科普问答检索
- 意图路由
- 危机路由
- 心理状态报告规则回退
- 个人记录删除与清空权限

## 演示建议

可以按以下顺序演示：

1. 注册或登录普通用户。
2. 在主对话输入学习压力相关内容，展示心理支持回复。
3. 输入“什么是焦虑？焦虑的时候可以怎么调节？”，展示心理科普问答。
4. 输入“请帮我总结一下最近的心理状态，并给我一份报告”，展示心理状态报告。
5. 完成 SAS 测评，展示标准分和解释。
6. 打开记录管理，展示查看、删除和清空记录。
7. 输入危机测试语句，展示安全响应机制。

## 项目大小说明

公开仓库不包含虚拟环境、数据库、日志和缓存文件。依赖库请通过 `requirements.txt` 或 `uv.lock` 安装。

已忽略内容包括：

- `.venv/`
- `__pycache__/`
- `.pytest_cache/`
- `logs/`
- `*.db`

## 目录结构

```text
.
├── api/
│   ├── apps/
│   ├── db/
│   ├── utils/
│   └── settings.py
├── conf/
│   ├── public.pem
│   └── service_conf.yaml
├── resources/
├── test/
├── app.py
├── pyproject.toml
├── requirements.txt
├── uv.lock
└── LLM_PRACTICE_REPORT.md
```

## 免责声明

本项目用于课程实践、LLM 应用开发学习和心理健康科普辅助。系统输出不能替代专业心理咨询、医学诊断或治疗。如你或身边的人处于危险中，请优先联系现实中的可信任人员、学校心理咨询中心、医院急诊或当地紧急求助电话。

## 致谢

本项目基于 Datawhale ResonantSoul 项目(https://github.com/datawhalechina/resonant-soul) 进行学习和实践开发，感谢原项目提供基础结构与参考资源。
