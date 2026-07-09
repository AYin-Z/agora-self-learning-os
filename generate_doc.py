#!/usr/bin/env python3
"""生成自学操作系统项目书 docx"""
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn, nsdecls
from docx.oxml import parse_xml
import datetime

doc = Document()

# ── Page setup ──
for section in doc.sections:
    section.top_margin = Cm(2.54)
    section.bottom_margin = Cm(2.54)
    section.left_margin = Cm(2.8)
    section.right_margin = Cm(2.8)

style = doc.styles['Normal']
font = style.font
font.name = '微软雅黑'
font.size = Pt(10.5)
style.element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

# ── Color palette ──
DARK_BLUE = RGBColor(0x1a, 0x36, 0x5d)
ACCENT_BLUE = RGBColor(0x2b, 0x6c, 0xb0)
LIGHT_BLUE = RGBColor(0xd6, 0xe8, 0xf7)
DARK_GRAY = RGBColor(0x33, 0x33, 0x33)
MED_GRAY = RGBColor(0x66, 0x66, 0x66)
WHITE = RGBColor(0xff, 0xff, 0xff)


def set_cell_shading(cell, color):
    shading_elm = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{color}"/>')
    cell._tc.get_or_add_tcPr().append(shading_elm)


def add_colored_heading(doc, text, level, color=DARK_BLUE):
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.color.rgb = color
        run.font.name = '微软雅黑'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
    return h


def add_para(doc, text, bold=False, size=Pt(10.5), color=DARK_GRAY,
             alignment=None, space_after=Pt(6)):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.bold = bold
    run.font.size = size
    run.font.color.rgb = color
    run.font.name = '微软雅黑'
    run._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
    if alignment is not None:
        p.alignment = alignment
    p.paragraph_format.space_after = space_after
    return p


def add_bullet(doc, text):
    p = doc.add_paragraph(text, style='List Bullet')
    p.paragraph_format.space_after = Pt(2)
    for run in p.runs:
        run.font.size = Pt(10)
        run.font.name = '微软雅黑'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
    return p


def add_table(doc, headers, rows, col_widths=None):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = 'Table Grid'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = ''
        p = cell.paragraphs[0]
        run = p.add_run(h)
        run.bold = True
        run.font.size = Pt(9.5)
        run.font.color.rgb = WHITE
        run.font.name = '微软雅黑'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_cell_shading(cell, '1a365d')
    for r_idx, row in enumerate(rows):
        for c_idx, val in enumerate(row):
            cell = table.rows[r_idx + 1].cells[c_idx]
            cell.text = ''
            p = cell.paragraphs[0]
            run = p.add_run(str(val))
            run.font.size = Pt(9)
            run.font.name = '微软雅黑'
            run._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
            if r_idx % 2 == 1:
                set_cell_shading(cell, 'd6e8f7')
    if col_widths:
        for i, w in enumerate(col_widths):
            for row in table.rows:
                row.cells[i].width = Cm(w)
    doc.add_paragraph()
    return table


# ═══════════════════════════ COVER ════════════════════════════
for _ in range(6):
    doc.add_paragraph()

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = p.add_run('自学操作系统')
run.bold = True
run.font.size = Pt(36)
run.font.color.rgb = DARK_BLUE
run.font.name = '微软雅黑'
run._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = p.add_run('Self-Learning OS')
run.font.size = Pt(20)
run.font.color.rgb = ACCENT_BLUE
run.font.name = '微软雅黑'
run._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

doc.add_paragraph()
doc.add_paragraph()

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = p.add_run('让任何人以世界前沿的教学方法，自学任何想学的东西')
run.font.size = Pt(14)
run.font.color.rgb = MED_GRAY
run.font.name = '微软雅黑'
run._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

for _ in range(8):
    doc.add_paragraph()

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
today = datetime.date.today().strftime('%Y年%m月%d日')
run = p.add_run(f'版本：v0.1  ·  {today}')
run.font.size = Pt(11)
run.font.color.rgb = MED_GRAY
run.font.name = '微软雅黑'
run._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = p.add_run('开源协议：MIT / Apache 2.0')
run.font.size = Pt(11)
run.font.color.rgb = MED_GRAY
run.font.name = '微软雅黑'
run._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

doc.add_page_break()

# ═══════════════════════════ TOC ════════════════════════════
add_colored_heading(doc, '目录', 1)
toc_items = [
    '一、项目概述',
    '二、市场分析',
    '三、产品设计',
    '四、技术架构',
    '五、开发路线图',
    '六、风险与应对',
    '七、成功指标',
    '八、项目愿景',
    '附录：相关开源项目参考',
]
for item in toc_items:
    p = doc.add_paragraph()
    run = p.add_run(item)
    run.font.size = Pt(12)
    run.font.color.rgb = DARK_BLUE
    run.font.name = '微软雅黑'
    run._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.left_indent = Cm(1)

doc.add_page_break()

# ═══════════════════════════ 1. 项目概述 ════════════════════════════
add_colored_heading(doc, '一、项目概述', 1)

add_colored_heading(doc, '1.1 项目名称', 2)
add_para(doc, '自学操作系统（Self-Learning OS）')
add_para(doc, '暂定名，亦可称为 "Agora 自学引擎" 或 "Sophia 自学系统"。', color=MED_GRAY)

add_colored_heading(doc, '1.2 项目定位', 2)
add_para(doc, '一个面向任何有意愿自学任何领域的个人的开源 AI 工具。用户只需说出"我想学 XX"，系统即自主完成权威资料搜集、知识图谱构建、教学计划制定与多角色教学实施的全链路闭环。')
add_para(doc, '核心理念：将"自学"从一个孤独的、不可见的过程，变为一个被结构化、被陪伴、被认证的可规模化体验。', bold=True)

add_colored_heading(doc, '1.3 一句话描述', 2)
p = doc.add_paragraph()
p.paragraph_format.left_indent = Cm(1)
run = p.add_run('"让任何人以世界前沿的教学方法，自学任何想学的东西。"')
run.bold = True
run.font.size = Pt(13)
run.font.color.rgb = ACCENT_BLUE
run.font.name = '微软雅黑'
run._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

add_colored_heading(doc, '1.4 目标用户', 2)
for u in ['大学生：跨专业自学、课程辅助学习、考研备考',
          '高中生：课外拓展、竞赛准备、兴趣探索',
          '职场人士：技能转型、终身学习',
          '开源社区学习者：已有自学意愿，相信开源，习惯使用工具']:
    add_bullet(doc, u)

add_colored_heading(doc, '1.5 开源策略', 2)
for s in ['核心引擎：MIT / Apache 2.0 协议开源',
          '社区驱动：通过开源社区贡献各领域的"知识入口数据库"和"教学法模板"',
          '可审计：每个教学决策（选材、顺序、提问）都可被审查和质疑']:
    add_bullet(doc, s)

add_colored_heading(doc, '1.6 为什么是"操作系统"？', 2)
add_para(doc, '这不是一个"AI 教育产品"。这是一个自学操作系统——它不生产内容，而是组织和调度学习过程。正如操作系统管理 CPU、内存和 I/O，Self-Learning OS 管理的是知识获取、认知加工和能力迁移。它不预设学科，而是适配任何领域；它不替代老师，而是让每个学习者都拥有一个由主教、助教、学伴组成的私人教学团队。')

doc.add_page_break()

# ═══════════════════════════ 2. 市场分析 ════════════════════════════
add_colored_heading(doc, '二、市场分析', 1)

add_colored_heading(doc, '2.1 市场规模', 2)
add_para(doc, '全球 AI 教育市场正经历爆发式增长：')

market_data = [
    ['指标', '数据', '时间段'],
    ['全球 AI 教育市场', '75 亿美元', '2025'],
    ['全球 AI 教育市场（预测）', '101 亿美元', '2026'],
    ['生成式 AI 教育', '15.3 → 21.9 亿美元', '2025→2026 (CAGR 43.5%)'],
    ['AI 个性化学习系统', '71.9 → 203.2 亿美元', '2025→2032'],
    ['中国 AI+教育', '突破 700 亿元', '2025'],
    ['中国 AI+教育（预测）', '接近 3000 亿元', '2030'],
]
t = doc.add_table(rows=len(market_data), cols=3)
t.style = 'Table Grid'
t.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, row in enumerate(market_data):
    for j, val in enumerate(row):
        cell = t.rows[i].cells[j]
        cell.text = ''
        p = cell.paragraphs[0]
        run = p.add_run(val)
        run.font.size = Pt(9)
        run.font.name = '微软雅黑'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
        if i == 0:
            run.bold = True
            run.font.color.rgb = WHITE
            set_cell_shading(cell, '1a365d')
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif i % 2 == 0:
            set_cell_shading(cell, 'd6e8f7')
doc.add_paragraph()
add_para(doc, '截至 2025 年 Q3，国内 AI 教育应用月活已突破 1.2 亿，同比增长 340%。', bold=True)

add_colored_heading(doc, '2.2 竞争格局', 2)
comp_headers = ['类别', '代表项目', '特点', '与我们的差异']
comp_rows = [
    ['预设课程型', 'Zero to AI、微软\nGenerative AI', '固定内容，\n不自主生成', '领域无关，自主构建'],
    ['用户上传型', 'KnowBook、Bloom', '依赖用户提供材料', '主动搜集权威资料'],
    ['多智能体型', 'EduCopilot、\nai-tutor-public', '多角色协作\n但依赖预设范围', '覆盖资料搜集→图谱\n构建→教学实施全链路'],
    ['通用框架型', 'AI_teaching_\nagent_team', '有框架\n但需用户指定方向', '用户只需说\n"我想学XX"'],
]
add_table(doc, comp_headers, comp_rows, col_widths=[2.2, 3.2, 3.2, 4.2])

add_para(doc, '关键洞察：市场上尚无一个领域无关、全自动、开源的自学系统。我们的定位是"自学的基础设施"——不是教某一门课，而是让"自学任何东西"这件事本身变得可规模化、可个性化。', bold=True)

add_colored_heading(doc, '2.3 差异化优势', 2)
advantages = [
    '领域无关：不预设任何学科，用户决定学什么',
    '自主构建：系统自动完成资料搜集 → 知识图谱 → 课程生成全链路',
    '前沿教学法：融合苏格拉底式引导、费曼技巧、掌握度学习、间隔重复、项目驱动学习',
    '多角色协同：主教-助教-学伴三角色，各司其职，防冲突调度',
    '开源可审计：每个教学决策透明可查，社区可贡献和完善',
]
for a in advantages:
    add_bullet(doc, a)

doc.add_page_break()

# ═══════════════════════════ 3. 产品设计 ════════════════════════════
add_colored_heading(doc, '三、产品设计', 1)

add_colored_heading(doc, '3.1 核心架构：三层洋葱模型', 2)
add_para(doc, '采用渐进式解锁策略，降低开发难度，同时让用户体验逐步升级：')

layers = [
    ('Layer 1 — 基础层（用户指定权威资料）', [
        '用户输入学习目标 + 指定权威教材/资料源',
        '系统负责：教学实施（三角色协作）',
        '适用场景：已有明确教材的自学者',
    ]),
    ('Layer 2 — 中间层（系统推荐资料）', [
        '用户只输入学习目标',
        '系统自动推荐权威资料列表，用户确认后开始教学',
        '适用场景：知道想学什么、但不知道从何入手',
    ]),
    ('Layer 3 — 完整层（全自动）', [
        '用户只说"我想学XX"',
        '系统完成：领域识别 → 权威资料发现 → 知识图谱构建 → 课程生成 → 教学实施',
        '适用场景：完全的探索式学习',
    ]),
]
for title, items in layers:
    add_para(doc, title, bold=True, size=Pt(11), color=ACCENT_BLUE)
    for item in items:
        add_bullet(doc, item)

add_colored_heading(doc, '3.2 三角色设计', 2)

roles = [
    ('主教（Chief Architect）— 策展人，不做"播音员"', [
        '职责：解构知识图谱，将宏大领域拆解为"元问题"；动态推荐学习资料；把控学习方向',
        '输出风格：结构化、宏观、有深度',
        '技术选型：强推理模型（GPT-4 / Claude / DeepSeek-R1）',
        '核心原则：只给长文本输出，提供完整知识框架',
    ]),
    ('助教（Socratic Coach）— 认知拐杖，不做"答案机"', [
        '职责：阶梯式引导，严格执行"最少干预原则"——提示→引导→拆解子问题→最后才给思路',
        '输出风格：短小精悍的子弹型引导，绝不直接给答案',
        '技术选型：专门微调的 7B-13B 小模型（轻快响应）',
        '核心原则：管理"最近发展区"，在学生即将放弃的前一刻拉一把',
    ]),
    ('学伴（Learning Companion）— 成长档案员，不做"夸夸群"', [
        '职责：元认知提问（"刚才那个错误思路其实很有价值，你觉得它错在哪？"）；记录情绪波动和注意力曲线；在失败时调用过往"高光时刻"重建自我效能感',
        '输出风格：15 字以内的短句，平等语气，略带幽默',
        '技术选型：情感计算专用模型',
        '核心原则：引入"成长型思维"话术库，将"我不会"转化为"我还没学会"',
    ]),
]
for title, items in roles:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run(title)
    run.bold = True
    run.font.size = Pt(11)
    run.font.color.rgb = ACCENT_BLUE
    run.font.name = '微软雅黑'
    run._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
    for item in items:
        add_bullet(doc, item)

add_colored_heading(doc, '3.3 教学法整合', 2)
add_para(doc, '五种教学法形成认知层次递进，覆盖从概念澄清到迁移应用的全过程：')
teaching_headers = ['教学法', '功能', '负责角色']
teaching_rows = [
    ['苏格拉底式引导', '概念澄清，暴露认知盲区', '助教'],
    ['费曼技巧', '深度理解（用户"教 AI"）', '学伴'],
    ['掌握度学习（Mastery Learning）', '过关验证，不掌握不前进', '主教'],
    ['间隔重复（Spaced Repetition）', '长期固化（Ebbinghaus 遗忘曲线）', '系统后台'],
    ['项目驱动学习', '迁移应用（Boss 任务触发）', '主教+助教'],
]
add_table(doc, teaching_headers, teaching_rows, col_widths=[4.0, 5.5, 3.0])

add_colored_heading(doc, '3.4 防冲突与调度机制', 2)
add_para(doc, '多 Agent 系统的核心难点不是"让它们说话"，而是"让它们在正确的时候说正确的话"。本系统设计了三级调度机制：')
scheduling = [
    '优先级调度：默认助教优先发言（先解决卡点）→ 助教连续 3 次引导失败 → 移交主教 → 学伴全程后台监控情绪',
    '同质化防范：三个 Agent 使用不同底层模型，避免"左右互搏"',
    '自适应静音：学生连续答对 5 题，主教和助教自动隐退，只留学伴做"观众"；错误率回升时重新激活',
]
for s in scheduling:
    add_bullet(doc, s)

doc.add_page_break()

# ═══════════════════════════ 4. 技术架构 ════════════════════════════
add_colored_heading(doc, '四、技术架构', 1)

add_colored_heading(doc, '4.1 总体架构（五层模型）', 2)

layers_arch = [
    ('用户界面层', 'CLI / Web / MCP Server / Skill 封装',
     '多形态接入，开发者友好'),
    ('编排调度层', '优先级仲裁 | 会话管理 | 状态追踪 | 教学法引擎',
     '教学运行时的核心——不是简单的多轮对话，而是基于教学法的状态机'),
    ('Agent 层',
     '主教（强推理）| 助教（轻快响应）| 学伴（情感计算）',
     '三角色各司其职，不同底层模型避免同质化'),
    ('知识层', '知识图谱（Neo4j）| 向量库（Milvus）| 学习状态矩阵',
     'BKT 追踪每个知识点的掌握概率，支持自适应学习路径'),
    ('数据层', '权威资料采集 | 多源交叉验证 | 用户学习档案',
     '保证知识的准确性和可追溯性'),
]
for name, desc, note in layers_arch:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.space_before = Pt(6)
    run = p.add_run(f'{name}  ')
    run.bold = True
    run.font.size = Pt(11)
    run.font.color.rgb = DARK_BLUE
    run.font.name = '微软雅黑'
    run._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
    run2 = p.add_run(desc)
    run2.font.size = Pt(10)
    run2.font.name = '微软雅黑'
    run2._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
    p2 = doc.add_paragraph()
    p2.paragraph_format.left_indent = Cm(1.2)
    p2.paragraph_format.space_after = Pt(8)
    run3 = p2.add_run(f'↳ {note}')
    run3.font.size = Pt(9)
    run3.font.color.rgb = MED_GRAY
    run3.font.name = '微软雅黑'
    run3._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

add_colored_heading(doc, '4.2 三大核心技术挑战', 2)

challenges = [
    ('挑战 1：跨领域权威资料检索', [
        '系统需针对任意领域自动识别权威来源',
        '策略：多源交叉验证（维基百科引用、学术引用量、社区推荐）',
        '自动生成"权威度评分"',
        '支持 arXiv、PDF、网页、视频等多源提取',
    ]),
    ('挑战 2：知识图谱自动构建', [
        '从原始资料中提取核心概念及其关系',
        '步骤：资料解析与切分 → 知识点自动抽取 → Neo4j 知识图谱构建 → 学习路径自动生成',
        '关键难点：跨领域概念间的关系建模和消歧',
    ]),
    ('挑战 3：教学法的工程化', [
        'Bayesian Knowledge Tracing（BKT）：追踪每个知识点的掌握概率',
        '基于掌握度的动态难度调节',
        '间隔重复算法（Ebbinghaus 遗忘曲线优化）',
        '苏格拉底引导的多轮对话状态管理',
    ]),
]
for title, items in challenges:
    add_para(doc, title, bold=True, size=Pt(11), color=ACCENT_BLUE)
    for item in items:
        add_bullet(doc, item)

add_colored_heading(doc, '4.3 技术选型建议', 2)
tech_headers = ['层级', '技术选项', '选型理由']
tech_rows = [
    ['前端', 'React + TypeScript + TailwindCSS',
     '生态成熟，组件化适合交互复杂的教学界面'],
    ['后端', 'Python (FastAPI)', '与 ML/NLP 生态无缝对接，异步支持好'],
    ['Agent 框架', 'CrewAI / 自建编排',
     '多 Agent 协作可控性优于 LangChain'],
    ['数据库', 'PostgreSQL + Prisma ORM',
     '结构化数据（用户档案、课程记录）'],
    ['向量检索', 'Milvus', '高性能向量检索，支持混合查询'],
    ['知识图谱', 'Neo4j', '原生图数据库，概念关系建模最优'],
    ['消息队列', 'Redis', 'Agent 间消息调度、会话状态缓存'],
    ['容器化', 'Docker + Docker Compose',
     '一键部署，降低社区贡献门槛'],
]
add_table(doc, tech_headers, tech_rows, col_widths=[2.0, 4.5, 6.0])

add_colored_heading(doc, '4.4 部署形态', 2)
deploy_modes = [
    'CLI 模式：作为 Claude Code / Cursor 的 Skill 分发，零配置启动',
    'Web 模式：React + FastAPI 独立 Web 应用，完整学习体验',
    'MCP Server 模式：作为 LLM 的"教学运行时"，标准化协议接入',
]
for d in deploy_modes:
    add_bullet(doc, d)

doc.add_page_break()

# ═══════════════════════════ 5. 开发路线图 ════════════════════════════
add_colored_heading(doc, '五、开发路线图', 1)

phases = [
    ('Phase 0：调研与设计（第 1-2 月）', [
        '核心教学法调研与工程化设计',
        '三角色 Prompt 工程原型',
        '选 5 个差异极大领域做"幽灵实验"（编程/数学/音乐理论/烹饪/拳击），验证"自动发现权威资料"可行性',
        '技术选型确认与架构评审',
        '开源社区预热与知识入口 Schema 定义',
    ]),
    ('Phase 1：Layer 1 MVP（第 3-5 月）', [
        '用户指定资料 → 系统教学实施（三角色协作）',
        '知识图谱基础构建（Neo4j）',
        '聚焦精确领域验证：编程→"Python 数据结构与算法"，数学→"线性代数入门"',
        'CLI 版本发布',
        '',
        '验收标准：用户上传教材后，三角色能够协同完成一个章节的教学',
    ]),
    ('Phase 2：Layer 2（第 6-9 月）', [
        '自动推荐权威资料列表',
        '多源资料采集与权威度评分系统',
        'Web 界面',
        '用户画像与学习状态追踪',
        '',
        '验收标准：用户输入领域后，系统能推荐 3-5 个权威资料源并开始教学',
    ]),
    ('Phase 3：Layer 3（第 10-14 月）', [
        '全自动模式——用户只说"我想学XX"',
        '跨领域知识图谱自动构建',
        '项目制学习触发器（Boss 任务）',
        '社区贡献机制（各领域知识入口数据库）',
        '',
        '验收标准：用户输入任意领域（含半结构化领域如"烹饪""音乐理论"），系统能完成全链路',
    ]),
    ('Phase 4：生态建设（持续）', [
        'MCP Server 发布',
        '插件市场',
        '社区教学法模板库',
        '多语言支持',
        '学习成果认证（数字徽章 / 链上存证）',
    ]),
]
for title, items in phases:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run(title)
    run.bold = True
    run.font.size = Pt(12)
    run.font.color.rgb = ACCENT_BLUE
    run.font.name = '微软雅黑'
    run._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
    for item in items:
        if item == '':
            doc.add_paragraph()
        else:
            add_bullet(doc, item)

doc.add_page_break()

# ═══════════════════════════ 6. 风险与应对 ════════════════════════════
add_colored_heading(doc, '六、风险与应对', 1)
risk_headers = ['风险', '可能性', '影响', '应对策略']
risk_rows = [
    ['系统复杂度失控', '高', '高',
     '三层洋葱模型逐层解锁；Phase 1 严格限定\nLayer 1 + 2 个精确学科'],
    ['大厂快速复制功能', '中', '高',
     '深耕"过程设计"深度；教学法工程化 +\n社区知识入口数据壁垒'],
    ['"领域无关"致资料识别难', '高', '中',
     '多源交叉验证 + 权威度评分 +\n社区贡献的知识入口数据库'],
    ['开源社区冷启动困难', '中', '中',
     '先聚焦编程/AI 领域（开源社区天然\n受众）；Phase 0 预热'],
    ['三个 Agent 同质化', '中', '中',
     '不同底层模型 + 不同输出风格约束 +\n防冲突调度'],
    ['算力成本', '中', '中',
     '支持本地 Ollama 部署；三角色可选\n共用同一强模型降级'],
]
add_table(doc, risk_headers, risk_rows, col_widths=[3.2, 1.3, 1.3, 6.5])

doc.add_page_break()

# ═══════════════════════════ 7. 成功指标 ════════════════════════════
add_colored_heading(doc, '七、成功指标', 1)

add_colored_heading(doc, '7.1 产品指标', 2)
for m in ['学习完成率：用户完成一个完整学习路径的比例',
          '平均学习会话时长',
          'NPS（净推荐值）：用户推荐意愿']:
    add_bullet(doc, m)

add_colored_heading(doc, '7.2 社区指标', 2)
for m in ['GitHub Star 数', '活跃贡献者数量',
          '各领域"知识入口"贡献数量', '第三方 Skill / 插件数量']:
    add_bullet(doc, m)

add_colored_heading(doc, '7.3 教学效果指标', 2)
for m in ['用户自评掌握度',
          '知识图谱节点掌握率（BKT 追踪）',
          '项目完成度']:
    add_bullet(doc, m)

doc.add_page_break()

# ═══════════════════════════ 8. 项目愿景 ════════════════════════════
add_colored_heading(doc, '八、项目愿景', 1)

vision_text = (
    '"让地球上的每一个人，都能以世界顶级私教的水平，'
    '自学任何想学的东西。"\n\n'
    '这不是一个"AI 教育产品"。这是一个自学操作系统——'
    '它不生产内容，而是组织和调度学习过程。'
    '它不预设学科，而是适配任何领域。'
    '它不替代老师，而是让每个学习者都拥有一个'
    '由主教、助教、学伴组成的私人教学团队。\n\n'
    '在 AI 让知识获取成本趋近于零的时代，'
    '真正的稀缺品不再是"信息"，而是"如何学会"的过程。'
    '自学操作系统要做的，正是让这个过程——'
    '从迷茫到清晰、从孤独到被陪伴、从碎片到体系——'
    '变得可见、可感、可规模化。\n\n'
    '我们不教任何一节课。'
    '我们让"学会任何东西"这个行为本身变得可能。'
)
p = doc.add_paragraph()
p.paragraph_format.left_indent = Cm(1)
p.paragraph_format.right_indent = Cm(1)
run = p.add_run(vision_text)
run.font.size = Pt(11)
run.font.name = '微软雅黑'
run._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

doc.add_page_break()

# ═══════════════════════════ Appendix ════════════════════════════
add_colored_heading(doc, '附录：相关开源项目参考', 1)
app_headers = ['项目', '参考价值']
app_rows = [
    ['Bloom', "Bloom's 2-Sigma 教学法实现，CLI+Web 双模式"],
    ['EduCopilot', '多智能体教学框架，SFT+DPO 数据管道'],
    ['KnowBook', '知识图谱自动构建与可视化'],
    ['KnowledgeFlow-StudyAgent', '知识点维度渐进学习'],
    ['ai-tutor-public', 'Chainlit+LangChain 多智能体实现'],
    ['MAIC', '多智能体开放学习平台（教师+助教+同伴）'],
    ['AI_teaching_agent_team', '四智能体协作（教授+顾问+馆员+助教）'],
]
add_table(doc, app_headers, app_rows, col_widths=[4.5, 8.0])

# ── Footer ──
for section in doc.sections:
    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run('Self-Learning OS · 自学操作系统 · 项目书 v0.1')
    run.font.size = Pt(8)
    run.font.color.rgb = MED_GRAY
    run.font.name = '微软雅黑'
    run._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')

# ── Save ──
output_path = '/home/ayin/Current_Works/self-learning-os/自学操作系统_Self-Learning_OS_项目书.docx'
doc.save(output_path)
print(f'Done: {output_path}')
