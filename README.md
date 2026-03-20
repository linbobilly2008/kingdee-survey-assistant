# 金蝶问卷助手 (Kingdee Survey Assistant)

协助金蝶员工编写专业、规范的问卷，确保问卷符合金蝶品牌调性和调研专业标准。

---

## 功能介绍

本 Skill 为金蝶员工提供一套完整的问卷工作支持，覆盖从“怎么设计”到“怎么检查、怎么分析、怎么复用”的全流程。

### 能力总览

本 Skill 主要提供以下能力：

| 功能 | 说明 |
|------|------|
| **问卷设计指导** | 提供问卷结构、题目设计原则、题型选择和场景组合建议 |
| **题目优化建议** | 帮助改进现有题目的表述、选项、逻辑和题序 |
| **金蝶风格规范** | 确保问卷符合金蝶品牌调性、术语规范和内部表达习惯 |
| **问卷质量检查** | 从题干、选项、结构、逻辑四层检查问卷问题 |
| **现成问卷模板** | 提供可直接使用的标准模板 |
| **题目素材库** | 按场景分类的高质量题块，即拿即用 |
| **数据分析指南** | 提供回收数据分析方法、口径和报告写法 |
| **题目质量检测** | Python 脚本自动检测并支持批量扫描、结构化导出 |

### 这套 Skill 适合做什么

- 从零创建问卷
- 优化已有问卷
- 检查问卷质量
- 批量治理题库
- 复用题块和模板
- 分析问卷回收结果
- 生成可归档的检查报告

---

## 使用方法

### 安装

1. 下载本 Skill 文件夹
2. 将文件夹复制到当前宿主环境支持的 skills 目录中，确保 `SKILL.md` 可被加载。
3. 如果你的环境有固定的 skills 路径，请按该环境要求放置即可。

### 触发方式

在对话中提及以下关键词即可触发：
- "帮我设计一个问卷"
- "帮我优化这份问卷"
- "检查一下这个问卷"
- "问卷题目怎么写"
- "金蝶风格调研"
- "分析问卷数据"
- "批量检查题库"
- "导出检查报告"

### 推荐使用方式

#### 1. 从零创建问卷

1. 先明确调研目标、对象和场景。
2. 先看 `templates/README.md` 选模板。
3. 再去 `question-bank/README.md` 选题块补充。
4. 按 `reference.md` 和 `checklist.md` 进行结构与规范检查。
5. 如果需要，把结果导出成 `html`、`excel` 或 `word` 便于评审。

#### 2. 优化现有问卷

1. 将问卷内容保存为文本文件。
2. 运行 `python scripts/question_analyzer.py 问卷文件.txt`。
3. 根据检测报告逐条优化，先修严重问题，再修警告问题。
4. 参考 `examples.md` 中的案例改进表述。
5. 对照 `reference.md` 和 `checklist.md` 检查规范性。

#### 3. 批量检查题库

1. 直接对 `question-bank/` 目录运行脚本。
2. 优先查看“需要人工优化的题块”。
3. 先改高严重度题块，再改结构型提示较多的题块。
4. 检查完成后再导出最新报告留档。

#### 4. 分析回收数据

1. 先确认样本来源和字段口径。
2. 按 `data-analysis-guide.md` 做基础统计和交叉分析。
3. 结合问卷目的输出结论和行动建议。
4. 不要把样本反馈直接写成事实结论。

### 使用示例

**示例 1：创建新问卷**
```
用户：我要做一个客户满意度调研问卷，帮我设计一下
AI：好的，我来协助您设计这份问卷。首先，请确认几个信息：
1. 调研目标人群是？
2. 预计收集多少份样本？
3. 问卷预计时长？
...
```

**示例 2：优化现有问卷**
```
用户：帮我优化一下这份问卷 [粘贴问卷内容]
AI：好的，我来逐题分析并提出优化建议：

【第1题】
原题：您对我们的优质服务是否满意？
问题："优质服务"具有引导性，暗示服务很好
建议：改为"您对我们服务的满意度如何？"
...
```

**示例 3：质量检查**
```
用户：帮我检查一下这份问卷的质量
AI：好的，我将从以下维度进行检查：
□ 题干
□ 选项
□ 结构
□ 逻辑
□ 品牌一致性
□ 用户体验

检查结果：
...
```

**示例 4：使用题目检测脚本**
```bash
# 进入脚本目录
cd scripts

# 运行检测（使用示例题目）
python question_analyzer.py

# 检测自定义问卷文件
python question_analyzer.py my_survey.txt

# 批量检查整个题库
python question_analyzer.py ../question-bank --format text

# 导出结构化报告
python question_analyzer.py ../question-bank --format json --output report.json
python question_analyzer.py ../question-bank --format html --output report.html
python question_analyzer.py ../question-bank --format excel --output report.xlsx
python question_analyzer.py ../question-bank --format word --output report.docx
```

脚本说明：
- 支持直接读取文本文件或目录。
- 目录模式会批量扫描所有题块并汇总需要复核的文件。
- 支持 `text`、`json`、`html`、`excel`、`word` 导出。
- 建议每题使用独立的 `### Q...` 或 `### 功能...` 标题。
- 题干和选项一起提供时，检测效果最好。

---

## 文件说明

```
kingdee-survey-assistant/
├── SKILL.md                          # 核心配置文件（AI 使用）
├── README.md                         # 本文件（用户使用）
├── reference.md                      # 问卷设计规范参考
├── examples.md                       # 题目优化示例
├── checklist.md                      # 问卷质量检查清单
├── data-analysis-guide.md            # 数据分析指南
├── kingdee-specific.md               # 金蝶专属内容（产品线、术语、场景）
├── research-methodology.md           # 用户洞察研究方法论
├── templates/                        # 问卷模板库
│   ├── satisfaction-survey.md        # 客户满意度调研模板
│   ├── nps-survey.md                 # NPS净推荐值模板
│   ├── product-concept-test.md       # 产品概念测试模板
│   ├── brand-awareness-survey.md     # 品牌认知调研模板
│   └── event-feedback-survey.md      # 活动反馈调研模板
├── question-bank/                    # 题目素材库
│   ├── product-usage.md              # 产品类题块总览
│   ├── product-recognition-selection-block.md # 产品认知与选型题块
│   ├── product-usage-intensity-block.md       # 产品使用强度题块
│   ├── product-value-need-block.md            # 产品价值与需求题块
│   ├── product-recommendation-block.md        # 产品推荐题块
│   ├── service-evaluation.md         # 服务类题块总览
│   ├── service-channel-block.md              # 服务渠道题块
│   ├── service-response-block.md             # 服务响应题块
│   ├── service-quality-block.md              # 服务质量题块
│   ├── service-implementation-block.md       # 服务实施题块
│   ├── service-improvement-block.md          # 服务改进题块
│   ├── internal-research.md          # 内部调研题块总览
│   ├── internal-org-role-block.md    # 内部组织与岗位题块
│   ├── internal-platform-usage-block.md # 内部平台使用题块
│   ├── internal-platform-satisfaction-block.md # 内部平台满意度题块
│   ├── internal-work-satisfaction-block.md # 内部工作满意度题块
│   ├── internal-manager-block.md     # 开发经理人题块
│   ├── internal-customization-block.md # 定制开发体验题块
│   ├── nps-followup-block.md         # NPS追因题块
│   ├── kano-question-block.md        # Kano题块
│   ├── recruit-screening-block.md    # 招募筛选题块
│   ├── interface-acceptance-block.md  # 界面接受度题块
│   ├── usability-testing-block.md     # 可用性测试题块
│   ├── product-ops-diagnostic-block.md # 产品运营诊断题块
│   └── README.md                     # 题库索引
└── scripts/                          # 实用脚本
    └── question_analyzer.py          # 题目质量检测器
```

### 各文件用途

| 文件/目录 | 用途 |
|-----------|------|
| `SKILL.md` | AI 的核心指导文件，包含工作流程和触发规则 |
| `reference.md` | 详细的问卷设计规范，包括题目类型、品牌语言规范等 |
| `examples.md` | 具体的优化案例，展示常见问题及改进方法 |
| `checklist.md` | 完整的质量检查清单，用于问卷发布前的最终检查 |
| `data-analysis-guide.md` | 问卷数据分析完整指南，从清洗到报告撰写 |
| `kingdee-specific.md` | 金蝶产品线、术语规范、调研场景等专属内容 |
| `research-methodology.md` | 用户洞察研究方法论，基于金蝶内部白皮书 |
| `templates/` | 可直接使用的专业问卷模板（5个模板） |
| `templates/README.md` | 模板库索引与使用建议 |
| `question-bank/` | 按场景分类的高质量题目素材与专项题块 |
| `question-bank/README.md` | 题库索引与组合建议 |
| `question-bank/product-usage.md` | 产品类题块总览 |
| `question-bank/product-recognition-selection-block.md` | 产品认知与选型题块 |
| `question-bank/product-usage-intensity-block.md` | 产品使用强度题块 |
| `question-bank/product-value-need-block.md` | 产品价值与需求题块 |
| `question-bank/product-recommendation-block.md` | 产品推荐题块 |
| `question-bank/service-evaluation.md` | 服务类题块总览 |
| `question-bank/service-channel-block.md` | 服务渠道题块 |
| `question-bank/service-response-block.md` | 服务响应题块 |
| `question-bank/service-quality-block.md` | 服务质量题块 |
| `question-bank/service-implementation-block.md` | 服务实施题块 |
| `question-bank/service-improvement-block.md` | 服务改进题块 |
| `question-bank/internal-research.md` | 内部调研题块总览 |
| `question-bank/internal-org-role-block.md` | 内部组织、部门、岗位、管理层级 |
| `question-bank/internal-platform-usage-block.md` | 工作方向、业务领域、平台使用情况 |
| `question-bank/internal-platform-satisfaction-block.md` | 平台总体满意度、能力评价、功能匹配度 |
| `question-bank/internal-work-satisfaction-block.md` | 工作环境、团队协作、工具支持、培训发展 |
| `question-bank/internal-manager-block.md` | 项目挑战、平台支持需求、竞争力评价 |
| `question-bank/internal-customization-block.md` | 定制项目类型、痛点、工具需求 |
| `question-bank/nps-followup-block.md` | NPS 追因题块 |
| `question-bank/kano-question-block.md` | Kano 题块 |
| `question-bank/recruit-screening-block.md` | 招募筛选题块 |
| `question-bank/interface-acceptance-block.md` | 界面接受度题块 |
| `question-bank/usability-testing-block.md` | 可用性测试题块 |
| `question-bank/product-ops-diagnostic-block.md` | 产品运营诊断题块 |
| `scripts/question_analyzer.py` | 自动检测题目质量的 Python 脚本 |

---

## 快速开始

### 场景 1：从零创建问卷

1. 打开 `templates/` 目录，选择合适的模板
2. 先读 `templates/README.md` 选模板分层
3. 复制模板内容，根据实际情况修改
4. 从 `question-bank/` 挑选补充题目，必要时先看 `question-bank/README.md`
5. 使用 `scripts/question_analyzer.py` 检测题目质量
6. 用 `checklist.md` 进行最终检查

### 场景 2：优化现有问卷

1. 将问卷内容保存为文本文件
2. 运行 `python scripts/question_analyzer.py 问卷文件.txt`
3. 根据检测报告逐条优化
4. 参考 `examples.md` 中的案例改进表述
5. 对照 `reference.md` 检查规范性

### 场景 3：分析回收数据

1. 参考 `data-analysis-guide.md` 进行数据清洗
2. 按照指南进行统计分析
3. 使用推荐的图表类型可视化数据
4. 按照报告模板撰写分析结论

---

## 核心规范速览

- 品牌语言、题目设计和问卷结构的完整规则，请见 `reference.md` 与 `checklist.md`。

### 企业版默认输出

如果用户没有特别要求，助手会优先输出：

1. 可直接使用的问卷草稿
2. 关键风险提醒
3. 发布前检查建议
4. 若适用，分析或研究建议
5. 如用户需要，可继续导出为 `json`、`html`、`excel` 或 `word`

### 四层质检说明

`question_analyzer.py` 会按四层检查问卷：

- **题干**：引导性词汇、双重问题、否定表述、模糊词、长度、标点、专业术语
- **选项**：重复、重叠、缺“其他”说明、选项过多、选项过长、多选题选项过少
- **结构**：题型与结构是否匹配、量表是否完整、矩阵题是否需要单独标注
- **逻辑**：跳转提示、重复题目、题量偏大、开放题偏多、量表口径不一致

### 批量扫描适用场景

- 想先看看整个题库哪里需要人工优化
- 想做版本治理和题块收口
- 想把题库导出为可审阅的报告
- 想在正式发布前做一次整体体检

### 使用边界

- 它擅长标准化问卷、题库治理和质检，不替代最终研究判断。
- 它能给出分析和优化建议，但不会替代统计口径确认。
- 对于涉及敏感信息、法务审批或跨部门协调的场景，仍需人工把关。
- 对特别发散、完全探索式的问题，建议先让助手给出初版框架，再由人补充。

---

## 问卷模板速览

### 客户满意度调研模板
- **题数**：20-25题
- **时长**：5-8分钟
- **适用**：年度客户满意度调研、产品体验调研
- **包含**：产品满意度、服务满意度、NPS、改进建议

### NPS 净推荐值模板
- **题数**：3-6题
- **时长**：1-2分钟
- **适用**：快速评估客户忠诚度、产品健康度检查
- **包含**：NPS核心题、驱动因素分析、分类反馈

### 产品概念测试模板
- **题数**：8-12题
- **时长**：3-5分钟
- **适用**：新产品规划、功能概念验证
- **包含**：兴趣度、独特性、期望值、可信度

### 品牌认知调研模板
- **题数**：15-20题
- **时长**：5-8分钟
- **适用**：品牌健康度检查、市场活动效果评估
- **包含**：知名度、熟悉度、区分度、形象、忠诚度

### 活动反馈调研模板
- **题数**：10-15题
- **时长**：3-5分钟
- **适用**：大会/论坛参会体验、培训活动满意度
- **包含**：参会信息、满意度评价、产品兴趣、开放反馈

---

## 题目素材库速览

### 产品使用类
- 产品认知与选择
- 使用强度与场景
- 价值与需求
- 推荐与口碑
 
### 服务评价类
- 服务接触与渠道
- 服务响应与效率
- 服务质量与专业性
- 实施服务专项
- 服务改进
 
### 内部调研类
- 组织与岗位信息
- 工作方向与领域
- 平台使用情况
- 平台满意度评价
- 内部工作满意度
- 开发经理人调研
- 定制开发体验

### 专项方法块
- NPS追因
- Kano
- 招募筛选
- 界面接受度
- 可用性测试
- 产品运营诊断

---

## 题目质量检测功能

检测器可自动识别以下问题：

| 问题类型 | 示例 | 检测能力 |
|----------|------|----------|
| 引导性词汇 | "优质服务"、"领先水平" | ✅ 自动检测 |
| 双重问题 | "功能和价格是否满意" | ✅ 自动检测 |
| 否定表述 | "是否不满意" | ✅ 自动检测 |
| 模糊词汇 | "经常"、"偶尔" | ✅ 自动检测 |
| 专业术语 | ERP、SaaS、API | ✅ 自动检测 |
| 选项问题 | “其他”未注明、选项重复、选项过多 | ✅ 自动检测 |
| 标点符号 | 中英文混用、缺少问号 | ✅ 自动检测 |

**运行示例**：
```
检测题目总数: 5
严重问题: 1 题
警告: 0 题
轻微问题: 2 题
良好: 2 题

【第 1 题】
题目: 您对我们的优质服务是否满意？
状态: 严重
建议: 使用中性表述，如将'优质服务'改为'服务'
```

---

## 贡献与反馈

如果您在使用过程中有任何建议或发现需要改进的地方，欢迎通过以下方式反馈：

- 提交 Issue
- 提交 Pull Request
- 联系用户体验部：林波

---

## 许可证

MIT License

---

## 维护者

金蝶软件（中国）有限公司

---

**祝您使用愉快，编写出专业的金蝶风格问卷！**
