#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
金蝶问卷题目质量检测器
自动检测题目中的常见问题，提供优化建议
"""

import argparse
from collections import Counter
import html
import json
import re
import sys
from pathlib import Path
from typing import List, Dict, Optional
from zipfile import ZipFile, ZIP_DEFLATED
from datetime import datetime
from xml.sax.saxutils import escape as xml_escape

class QuestionAnalyzer:
    """问卷题目质量分析器"""
    
    def __init__(self):
        # 引导性词汇
        self.biased_words = [
            '优质', '优秀', '卓越', '领先', '一流', '顶级', '最好',
            '明显', '显然', '众所周知', '毫无疑问',
            '难道你不觉得', '你不认为', '你也同意'
        ]
        
        # 否定词（容易造成误解）
        self.negative_words = [
            '不', '没', '无', '非', '勿', '别'
        ]
        
        # 模糊词汇
        self.vague_words = [
            '经常', '偶尔', '有时', '很少', '很多', '一些',
            '大概', '可能', '也许', '差不多'
        ]
        
        # 双重问题标志词
        self.double_question_indicators = [
            '和', '与', '及', '以及', '还有', '同时', '并且'
        ]
        
        # 专业术语（需要解释）
        self.technical_terms = [
            'ERP', 'SaaS', 'PaaS', 'API', 'CRM', 'OA', 'BI',
            'KPI', 'ROI', 'SLA', 'BPM', 'MES', 'WMS'
        ]

        # 逻辑提示词
        self.logic_cues = [
            '如果', '若', '当', '则', '仅对', '仅适用于', '满足以下条件',
            '跳至', '跳到', '转到', '继续', '否则', '不适用时', '仅在'
        ]
        
        # 问题列表
        self.issues: List[Dict] = []
        self.batch_issues: List[Dict] = []
        self.layer_order = ['题干', '选项', '结构', '逻辑']
        self.summary_status_order = ['critical', 'warning', 'minor', 'good']
    
    def analyze(self, question_text: str, question_type: str = "single") -> Dict:
        """
        分析单个题目
        
        Args:
            question_text: 题目文本
            question_type: 题目类型 (single/multiple/scale/open)
        
        Returns:
            分析结果字典
        """
        question_type = (question_type or "single").lower()
        self.issues = []

        if question_type == "logic":
            self._check_logic(question_text, question_type)
            self._annotate_layers(self.issues)
            return {
                "question": question_text,
                "type": question_type,
                "issues": self.issues,
                "issue_count": len(self.issues),
                "severity": self._calculate_severity(),
                "suggestions": self._generate_suggestions(),
                "layer_summary": self._count_layers(self.issues)
            }
        
        # 执行各项检测
        self._check_bias(question_text)
        self._check_double_question(question_text)
        self._check_negative(question_text)
        self._check_vague(question_text)
        self._check_technical_terms(question_text)
        self._check_options(question_text)
        self._check_question_structure(question_text, question_type)
        self._check_logic(question_text, question_type)
        self._check_length(question_text)
        self._check_punctuation(question_text)
        self._annotate_layers(self.issues)

        return {
            "question": question_text,
            "type": question_type,
            "issues": self.issues,
            "issue_count": len(self.issues),
            "severity": self._calculate_severity(),
            "suggestions": self._generate_suggestions(),
            "layer_summary": self._count_layers(self.issues)
        }

    def _normalize_text(self, text: str) -> str:
        """用于重复检测的归一化文本"""
        return re.sub(r'\s+', '', re.sub(r'[，。！？；：,.!?;:、（）()【】\[\]\'"“”‘’]', '', text)).lower()

    def _extract_question_stem(self, text: str) -> str:
        """提取题干核心文本，尽量去掉编号和选项行"""
        for line in (line.strip() for line in text.splitlines()):
            if not line:
                continue
            if re.match(r'^[□☐○◯▪▫•\-*]\s*', line):
                continue
            line = re.sub(r'^\s*(?:Q\d+|\d+)[\.、)]\s*', '', line)
            if line:
                return line
        return text.strip().splitlines()[0] if text.strip() else ""

    def _extract_question_number(self, text: str):
        """提取题号，失败则返回 None"""
        for line in (line.strip() for line in text.splitlines()):
            if not line:
                continue
            match = re.match(r'^\s*(?:Q)?(\d+)[\.、)]\s*', line, re.I)
            if match:
                return int(match.group(1))
        return None

    def _looks_like_matrix(self, text: str) -> bool:
        """粗略识别矩阵题"""
        matrix_lines = 0
        for line in text.splitlines():
            if len(re.findall(r'[□☐○◯]', line)) >= 3:
                matrix_lines += 1
        return matrix_lines >= 2

    def _looks_like_scale(self, text: str) -> bool:
        """粗略识别量表题"""
        return bool(
            re.search(r'0\s*[—-].*10', text, re.S)
            or re.search(r'1\s*[—-]\s*5', text)
            or '非常不同意' in text
            or '非常满意' in text
            or '非常不满意' in text
        )

    def _extract_scale_signature(self, text: str):
        """提取量表口径签名，用于批量一致性检查"""
        signatures = []
        if re.search(r'0\s*[—-]\s*10', text):
            signatures.append('nps_0_10')
        if re.search(r'1\s*[—-]\s*5', text):
            signatures.append('five_point_numeric')

        scale_words = []
        for words in (
            ('非常满意', '满意', '一般', '不满意', '非常不满意'),
            ('非常同意', '同意', '一般', '不同意', '非常不同意'),
            ('非常重要', '重要', '一般', '不重要', '非常不重要'),
            ('总是', '经常', '有时', '很少', '从不'),
        ):
            if all(word in text for word in words):
                scale_words.append(' / '.join(words))

        if scale_words:
            signatures.extend(scale_words)

        return tuple(dict.fromkeys(signatures)) if signatures else None

    def _add_issue(self, issue_type: str, severity: str, message: str, suggestion: str, **kwargs):
        """统一写入问题记录"""
        issue = {
            "type": issue_type,
            "severity": severity,
            "message": message,
            "suggestion": suggestion
        }
        issue.update(kwargs)
        self.issues.append(issue)

    def _issue_layer(self, issue_type: str) -> str:
        """按问题类型判断所属层级"""
        stem_types = {
            '引导性词汇', '否定表述', '模糊表述', '专业术语', '双重问题',
            '题目过长', '题目过短', '缺少标点', '标点混用'
        }
        option_types = {
            '选项重复', '其他选项未说明', '其他选项位置不当', '选项可能重叠',
            '选项过多', '多选题选项过少', '选项过长', '多选提示不清晰'
        }
        structure_types = {
            '题型与结构不匹配', '题型标注建议'
        }
        logic_types = {
            '条件逻辑提示', '重复题目', '题量偏大', '开放题偏多', '矩阵题偏多'
        }
        if issue_type in stem_types:
            return '题干'
        if issue_type in option_types:
            return '选项'
        if issue_type in structure_types:
            return '结构'
        if issue_type in logic_types:
            return '逻辑'
        return '逻辑'

    def _annotate_layers(self, issues: List[Dict]):
        """为每条问题补充分层标签"""
        for issue in issues:
            issue.setdefault("layer", self._issue_layer(issue.get("type", "")))

    def _count_layers(self, issues: List[Dict]) -> Dict[str, int]:
        """统计各层问题数量"""
        counter = Counter(issue.get("layer", "逻辑") for issue in issues)
        return {layer: counter.get(layer, 0) for layer in self.layer_order}

    def _summarize_results(self, results: List[Dict]) -> Dict:
        """汇总整份问卷或题块的分析结果"""
        severity_counts = Counter(result["severity"] for result in results)
        type_counts = Counter(result["type"] for result in results)
        layer_counts = Counter()
        for result in results:
            layer_counts.update(result.get("layer_summary", {}))

        all_issues = [issue for result in results for issue in result.get("issues", [])]
        issue_type_counts = Counter(issue["type"] for issue in all_issues)
        layer_issue_counts = Counter(issue.get("layer", "逻辑") for issue in all_issues)

        return {
            "total_questions": len(results),
            "severity_counts": {level: severity_counts.get(level, 0) for level in self.summary_status_order},
            "question_type_counts": {qtype: type_counts.get(qtype, 0) for qtype in ("single", "multiple", "scale", "open", "logic")},
            "layer_counts": {layer: layer_counts.get(layer, 0) for layer in self.layer_order},
            "issue_type_counts": dict(issue_type_counts.most_common()),
            "issue_layer_counts": {layer: layer_issue_counts.get(layer, 0) for layer in self.layer_order},
            "batch_issues": self.batch_issues,
            "action_items": self._build_action_items(results, limit=12),
            "needs_review": bool(severity_counts.get("critical") or severity_counts.get("warning") or self.batch_issues),
        }

    def build_report_data(self, results: List[Dict], source_name: str = "", source_path: str = "", scope_type: str = "file") -> Dict:
        """构建可导出的结构化报告数据"""
        return {
            "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "source_name": source_name,
            "source_path": source_path,
            "scope_type": scope_type,
            "summary": self._summarize_results(results),
            "results": results,
        }
    
    def _check_bias(self, text: str):
        """检测引导性词汇"""
        for word in self.biased_words:
            if word in text:
                self._add_issue(
                    "引导性词汇",
                    "high",
                    f"检测到引导性词汇'{word}'，可能影响受访者客观性",
                    "使用中性表述，如将'优质服务'改为'服务'",
                    word=word
                )
    
    def _check_double_question(self, text: str):
        """检测双重问题"""
        # 检测问号数量
        question_marks = text.count('？') + text.count('?')
        if question_marks > 1:
            self._add_issue(
                "双重问题",
                "high",
                f"题目包含{question_marks}个疑问，可能是双重问题",
                "将题目拆分为两个独立的问题"
            )
        
        # 检测连接词
        for conn in self.double_question_indicators:
            pattern = f"[^，。,.]{{0,10}}{conn}[^，。,.]{{0,10}}"
            if re.search(pattern, text) and ('是否' in text or '有没有' in text or '吗' in text):
                self._add_issue(
                    "双重问题",
                    "medium",
                    f"检测到连接词'{conn}'，可能同时询问两个维度",
                    "检查是否一题多问，必要时拆分",
                    word=conn
                )
                break
    
    def _check_negative(self, text: str):
        """检测否定表述"""
        # 检测"是否不"类双重否定
        if re.search(r'是否.*不', text) or re.search(r'有没有.*不', text):
            self._add_issue(
                "否定表述",
                "medium",
                "题目包含否定词，容易造成理解困难",
                "改为肯定表述，如'您是否满意？'而非'您是否不满意？'"
            )
    
    def _check_vague(self, text: str):
        """检测模糊词汇"""
        found_vague = []
        for word in self.vague_words:
            if word in text:
                found_vague.append(word)
        
        if found_vague:
            self._add_issue(
                "模糊表述",
                "medium",
                f"检测到模糊词汇：{', '.join(found_vague)}",
                "使用具体量化表述，如'每天使用'替代'经常使用'",
                words=found_vague
            )
    
    def _check_technical_terms(self, text: str):
        """检测专业术语"""
        found_terms = []
        for term in self.technical_terms:
            if term in text.upper():
                found_terms.append(term)
        
        if found_terms:
            self._add_issue(
                "专业术语",
                "low",
                f"检测到专业术语：{', '.join(found_terms)}",
                "确保目标受访者理解这些术语，或添加解释说明",
                terms=found_terms
            )

    def _extract_options(self, text: str) -> List[str]:
        """提取题目中的选项行"""
        options = []
        for line in text.splitlines():
            stripped = line.strip()
            if re.match(r'^[□☐○◯▪▫•\-*]\s*', stripped):
                options.append(re.sub(r'^[□☐○◯▪▫•\-*]\s*', '', stripped))
        return options

    def _check_options(self, text: str):
        """检测选项质量"""
        options = self._extract_options(text)
        if not options:
            return

        normalized = [opt.strip() for opt in options if opt.strip()]
        compact = [self._normalize_text(opt) for opt in normalized]

        duplicates = sorted({opt for opt in normalized if normalized.count(opt) > 1})
        if duplicates:
            self._add_issue(
                "选项重复",
                "medium",
                f"检测到重复选项：{', '.join(duplicates)}",
                "删除重复选项，或重新整理选项文案",
                options=duplicates
            )

        if any("其他" in opt for opt in normalized):
            if not any("请注明" in opt or "填写" in opt or "____" in opt for opt in normalized):
                self._add_issue(
                    "其他选项未说明",
                    "medium",
                    "检测到“其他”选项，但未说明需要填写内容",
                    "改为“其他（请注明）________”"
                )

        if any("其他" in opt for opt in normalized):
            other_index = next((i for i, opt in enumerate(normalized) if "其他" in opt), None)
            if other_index is not None and other_index != len(normalized) - 1:
                self._add_issue(
                    "其他选项位置不当",
                    "low",
                    "“其他”选项通常应放在最后，便于受访者浏览",
                    "将“其他（请注明）________”放到选项最后"
                )

        if len(set(compact)) != len(compact):
            # 已由精确重复检测覆盖，这里只处理更宽松的同义/包含关系
            pass

        overlapping_pairs = []
        for i, left in enumerate(compact):
            for j, right in enumerate(compact):
                if i >= j:
                    continue
                if not left or not right or left == right:
                    continue
                if left in right or right in left:
                    overlapping_pairs.append((normalized[i], normalized[j]))

        if overlapping_pairs and not self._looks_like_scale(text) and not self._looks_like_matrix(text) and '可多选' not in text:
            sample_left, sample_right = overlapping_pairs[0]
            self._add_issue(
                "选项可能重叠",
                "low",
                f"选项'{sample_left}'与'{sample_right}'存在包含关系，可能造成分类重叠",
                "检查选项是否需要重新分组，或改为更明确的互斥表述"
            )

        if len(normalized) > 10:
            self._add_issue(
                "选项过多",
                "low",
                f"当前题目包含 {len(normalized)} 个选项，可能增加选择负担",
                "考虑合并相近选项，或拆分为多题",
                count=len(normalized)
            )

        if '可多选' in text and len(normalized) == 1:
            self._add_issue(
                "多选题选项过少",
                "low",
                "题目标注为可多选，但选项数量过少",
                "确认是否应调整为单选题，或补充更多候选项"
            )

        if any(len(opt) > 25 for opt in normalized):
            self._add_issue(
                "选项过长",
                "low",
                "存在较长选项，可能增加阅读负担",
                "考虑拆分长选项或进一步精简选项表述"
            )

    def _check_question_structure(self, text: str, question_type: str):
        """检测题目结构与题型是否匹配"""
        options = self._extract_options(text)
        has_options = bool(options)
        is_matrix = self._looks_like_matrix(text)
        is_scale = self._looks_like_scale(text)
        has_open_cue = any(token in text for token in ('填写', '请描述', '请说明', '建议', '开放题'))

        if question_type == 'open':
            if has_options or is_matrix or is_scale:
                self._add_issue(
                    "题型与结构不匹配",
                    "medium",
                    "开放题不应包含选项或量表结构",
                    "去掉选项或将题型改为选择题/量表题"
                )
            return

        if question_type in ('single', 'multiple'):
            if not has_options and not is_matrix and not is_scale and not has_open_cue:
                self._add_issue(
                    "题型与结构不匹配",
                    "medium",
                    "选择题未检测到明确选项",
                    "补充完整选项，或重新标注为开放题/量表题"
                )

            if question_type == 'multiple' and len(options) < 2 and not is_matrix:
                self._add_issue(
                    "多选题选项过少",
                    "low",
                    "多选题选项数量偏少",
                    "确认是否改为单选，或补充更多可选项"
                )

        if question_type == 'scale':
            if not is_scale and not is_matrix:
                self._add_issue(
                    "题型与结构不匹配",
                    "medium",
                    "量表题未检测到明显量表结构",
                    "补充量表刻度，或将题型调整为单选/多选"
                )

        if is_matrix and question_type in ('single', 'multiple'):
            self._add_issue(
                "题型标注建议",
                "low",
                "该题看起来更像矩阵题，建议单独标注",
                "如是矩阵题，请在题型标注中单独注明，以便批量校验"
            )

    def _check_logic(self, text: str, question_type: str):
        """检测逻辑与跳转提示"""
        found_cues = [cue for cue in self.logic_cues if cue in text]
        if found_cues:
            self._add_issue(
                "条件逻辑提示",
                "low",
                f"检测到逻辑提示词：{', '.join(sorted(set(found_cues)))}",
                "确认问卷系统中已配置对应的跳转、分支或筛选逻辑",
                cues=sorted(set(found_cues))
            )

        if question_type in ('single', 'multiple') and ('跳至' in text or '跳到' in text or '转到' in text):
            self._add_issue(
                "条件逻辑提示",
                "low",
                "题目中包含明确跳转指令，建议核对跳转目标和逻辑条件",
                "确认跳转编号、条件和目标题号一致"
            )
    
    def _check_length(self, text: str):
        """检测题目长度"""
        length = len(text)
        if length > 100:
            self._add_issue(
                "题目过长",
                "low",
                f"题目长度达{length}字，可能增加阅读负担",
                "简化表述，控制在50字以内",
                length=length
            )
        elif length < 10:
            self._add_issue(
                "题目过短",
                "low",
                f"题目仅{length}字，可能表述不完整",
                "补充必要信息，确保题意清晰",
                length=length
            )
    
    def _check_punctuation(self, text: str):
        """检测标点符号"""
        clean_text = re.sub(r'(?m)^\s*(?:Q\d+|\d+)[\.、)]\s*', '', text)

        # 检测中英文标点混用
        if re.search(r'[，。！？；：]', clean_text) and re.search(r'[,.!?;:]', clean_text):
            self._add_issue(
                "标点混用",
                "low",
                "中英文标点符号混用",
                "统一使用中文标点符号"
            )
        
        # 检测缺少问号
        if '吗' in clean_text or '是否' in clean_text or '什么' in clean_text or '哪些' in clean_text:
            if '？' not in clean_text and '?' not in clean_text:
                self._add_issue(
                    "缺少标点",
                    "low",
                    "疑问句缺少问号",
                    "在句末添加问号"
                )

        # 检测“可多选”但未标明说明
        if '可多选' in clean_text and '（可多选' not in clean_text and '(可多选' not in clean_text:
            self._add_issue(
                "多选提示不清晰",
                "low",
                "题目提到多选，但提示方式不够醒目",
                "将“可多选”放在题目末尾并加括号提示"
            )
    
    def _calculate_severity(self) -> str:
        """计算整体严重程度"""
        if not self.issues:
            return "good"
        
        high_count = sum(1 for i in self.issues if i["severity"] == "high")
        medium_count = sum(1 for i in self.issues if i["severity"] == "medium")
        
        if high_count > 0:
            return "critical"
        elif medium_count > 1:
            return "warning"
        else:
            return "minor"
    
    def _generate_suggestions(self) -> List[str]:
        """生成改进建议摘要"""
        suggestions = []
        for issue in self.issues:
            if issue["severity"] in ["high", "medium"]:
                suggestions.append(issue["suggestion"])
        return list(set(suggestions))  # 去重
    
    def analyze_batch(self, questions: List[Dict]) -> List[Dict]:
        """
        批量分析多个题目
        
        Args:
            questions: 题目列表，每个元素为{"text": "题目", "type": "类型"}
        
        Returns:
            分析结果列表
        """
        self.batch_issues = []
        results = []
        for idx, q in enumerate(questions, 1):
            result = self.analyze(q.get("text", ""), q.get("type", "single"))
            result["index"] = idx
            result["question_number"] = self._extract_question_number(q.get("text", ""))
            result["scale_signature"] = self._extract_scale_signature(q.get("text", ""))
            results.append(result)
        self._check_batch_consistency(results)
        return results

    def _check_batch_consistency(self, results: List[Dict]):
        """检查一组题目内部的一致性"""
        stem_map: Dict[str, List[int]] = {}
        numeric_sequence: List[tuple] = []
        scale_signatures = []
        for result in results:
            stem = self._normalize_text(self._extract_question_stem(result["question"]))
            if not stem:
                continue
            stem_map.setdefault(stem, []).append(result["index"])
            if result.get("question_number") is not None:
                numeric_sequence.append((result["index"], result["question_number"]))
            if result.get("scale_signature"):
                scale_signatures.append((result["index"], result["scale_signature"]))

        duplicate_groups = [indexes for indexes in stem_map.values() if len(indexes) > 1]
        if duplicate_groups:
            flattened = sorted({idx for group in duplicate_groups for idx in group})
            self.batch_issues.append({
                "type": "重复题目",
                "severity": "medium",
                "layer": "逻辑",
                "message": f"检测到重复或高度相似题目，涉及题号: {', '.join(map(str, flattened))}",
                "suggestion": "检查是否存在重复提问，或将相似题目合并为一个模块"
            })

        if len(results) > 40:
            self.batch_issues.append({
                "type": "题量偏大",
                "severity": "low",
                "layer": "逻辑",
                "message": f"当前分析到 {len(results)} 题，问卷可能偏长",
                "suggestion": "考虑合并相近模块，或将长问卷拆成多个阶段"
            })

        open_count = sum(1 for r in results if r.get("type") == "open")
        matrix_count = sum(1 for r in results if any(issue.get("type") == "题型标注建议" for issue in r.get("issues", [])))
        if len(results) >= 10 and open_count / max(len(results), 1) > 0.35:
            self.batch_issues.append({
                "type": "开放题偏多",
                "severity": "low",
                "layer": "结构",
                "message": f"开放题占比约 {open_count}/{len(results)}，可能增加作答负担",
                "suggestion": "考虑将部分开放题改为选择题或量表题"
            })

        if matrix_count >= 3:
            self.batch_issues.append({
                "type": "矩阵题偏多",
                "severity": "low",
                "layer": "结构",
                "message": f"检测到 {matrix_count} 题可能属于矩阵题，可能提升作答复杂度",
                "suggestion": "评估是否能拆分矩阵题，降低受访者填写压力"
            })

        number_values = [num for _, num in numeric_sequence]
        if len(number_values) >= 2:
            if len(set(number_values)) < len(number_values):
                dup_nums = sorted({num for num in number_values if number_values.count(num) > 1})
                self.batch_issues.append({
                    "type": "题号重复",
                    "severity": "medium",
                    "layer": "逻辑",
                    "message": f"检测到重复题号: {', '.join(map(str, dup_nums))}",
                    "suggestion": "检查题号是否重复或复制题目后未重新编号"
                })

            order_numbers = [num for _, num in numeric_sequence]
            if any(curr < prev for prev, curr in zip(order_numbers, order_numbers[1:])):
                self.batch_issues.append({
                    "type": "题序异常",
                    "severity": "medium",
                    "layer": "逻辑",
                    "message": "题号顺序出现倒序或交叉，可能影响答题路径",
                    "suggestion": "检查题号是否按顺序排列，必要时重新编排题序"
                })

            gaps = [b - a for a, b in zip(order_numbers, order_numbers[1:]) if b - a > 1]
            if gaps and len(order_numbers) >= 4:
                self.batch_issues.append({
                    "type": "题号缺口",
                    "severity": "low",
                    "layer": "逻辑",
                    "message": f"题号存在跳号情况，最大跳号为 {max(gaps)}",
                    "suggestion": "确认是否有遗漏题目，或跳号是否为刻意保留"
                })

        distinct_signatures = sorted({sig for _, sigs in scale_signatures for sig in sigs})
        if len(distinct_signatures) > 1:
            self.batch_issues.append({
                "type": "量表口径不一致",
                "severity": "low",
                "layer": "结构",
                "message": f"检测到多种量表口径: {', '.join(distinct_signatures)}",
                "suggestion": "尽量统一同一问卷内的量表口径，或为不同模块明确说明"
            })

        self._annotate_layers(self.batch_issues)
    
    def generate_report(self, results: List[Dict]) -> str:
        """
        生成分析报告
        
        Args:
            results: 批量分析结果
        
        Returns:
            格式化的报告文本
        """
        report = []
        report.append("=" * 60)
        report.append("问卷题目质量检测报告")
        report.append("=" * 60)
        report.append("")
        
        # 统计信息
        total = len(results)
        critical = sum(1 for r in results if r["severity"] == "critical")
        warning = sum(1 for r in results if r["severity"] == "warning")
        minor = sum(1 for r in results if r["severity"] == "minor")
        good = sum(1 for r in results if r["severity"] == "good")
        
        report.append(f"检测题目总数: {total}")
        report.append(f"严重问题: {critical} 题")
        report.append(f"警告: {warning} 题")
        report.append(f"轻微问题: {minor} 题")
        report.append(f"良好: {good} 题")
        report.append("")

        layer_counts = Counter()
        type_counts = Counter(result["type"] for result in results)
        for result in results:
            layer_counts.update(result.get("layer_summary", {}))

        report.append("题型分布:")
        for qtype in ("single", "multiple", "scale", "open", "logic"):
            report.append(f"  {qtype}: {type_counts.get(qtype, 0)}")
        report.append("")

        report.append("四层问题分布:")
        for layer in self.layer_order:
            report.append(f"  {layer}: {layer_counts.get(layer, 0)}")
        report.append("")

        if self.batch_issues:
            report.append("整体问题:")
            for issue in self.batch_issues:
                report.append(f"  [{self._severity_to_chinese(issue['severity'])}] {issue['type']}")
                report.append(f"    {issue['message']}")
                report.append(f"    建议: {issue['suggestion']}")
            report.append("")

        actionable = self._build_action_items(results)
        if actionable:
            report.append("优先整改清单:")
            for item in actionable:
                title = f"第{item['index']}题" if item["index"] else "全局"
                report.append(f"  - {title} [{item['layer']}/{self._severity_to_chinese(item['severity'])}] {item['type']}")
                report.append(f"    {item['suggestion']}")
            report.append("")
        
        # 详细结果
        for i, result in enumerate(results, 1):
            report.append(f"-" * 60)
            report.append(f"【第 {i} 题】")
            report.append(f"题目: {result['question']}")
            report.append(f"状态: {self._severity_to_chinese(result['severity'])}")
            
            if result["issues"]:
                report.append("")
                report.append("发现问题:")
                grouped: Dict[str, List[Dict]] = {layer: [] for layer in self.layer_order}
                for issue in result["issues"]:
                    grouped.setdefault(issue.get("layer", "逻辑"), []).append(issue)

                for layer in self.layer_order:
                    if not grouped.get(layer):
                        continue
                    report.append(f"  {layer}:")
                    for issue in grouped[layer]:
                        report.append(f"    [{self._severity_to_chinese(issue['severity'])}] {issue['type']}")
                        report.append(f"      {issue['message']}")
                        report.append(f"      建议: {issue['suggestion']}")
            else:
                report.append("✓ 题目质量良好")
            
            report.append("")
        
        report.append("=" * 60)
        report.append("检测完成")
        report.append("=" * 60)
        
        return "\n".join(report)

    def _build_action_items(self, results: List[Dict], limit: int = 10) -> List[Dict]:
        """生成优先整改清单"""
        severity_rank = {"high": 0, "medium": 1, "low": 2}
        items: List[Dict] = []
        for result in results:
            for issue in result.get("issues", []):
                if issue.get("severity") not in ("high", "medium"):
                    continue
                items.append({
                    "index": result.get("index", 0),
                    "layer": issue.get("layer", "逻辑"),
                    "severity": issue.get("severity", "low"),
                    "type": issue.get("type", "未知问题"),
                    "suggestion": issue.get("suggestion", "")
                })

        for issue in self.batch_issues:
            if issue.get("severity") in ("high", "medium"):
                items.append({
                    "index": 0,
                    "layer": issue.get("layer", "逻辑"),
                    "severity": issue.get("severity", "low"),
                    "type": issue.get("type", "未知问题"),
                    "suggestion": issue.get("suggestion", "")
                })

        items.sort(key=lambda item: (severity_rank.get(item["severity"], 9), item["index"] or 999, item["layer"]))
        return items[:limit]
    
    def _severity_to_chinese(self, severity: str) -> str:
        """严重程度转中文"""
        mapping = {
            "critical": "严重",
            "warning": "警告",
            "minor": "轻微",
            "good": "良好"
        }
        return mapping.get(severity, severity)


def _safe_filename(name: str) -> str:
    """生成适合导出文件的基础文件名"""
    cleaned = re.sub(r'[\\/:*?"<>|]+', '-', name).strip("-_. ")
    return cleaned or "question-report"


def _normalize_path_label(path: Path) -> str:
    """将路径转换为便于展示的标签"""
    return str(path.resolve()) if path.exists() else str(path)


def build_workspace_report(root_path: Path, file_reports: List[Dict]) -> Dict:
    """汇总目录级报告数据"""
    summary_counter = Counter()
    layer_counter = Counter()
    type_counter = Counter()
    issue_type_counter = Counter()
    files_needing_review = []
    total_questions = 0

    for file_report in file_reports:
        summary = file_report["summary"]
        total_questions += summary["total_questions"]
        summary_counter.update(summary["severity_counts"])
        layer_counter.update(summary["layer_counts"])
        type_counter.update(summary["question_type_counts"])
        issue_type_counter.update(summary["issue_type_counts"])
        if summary["needs_review"]:
            files_needing_review.append(file_report)

    aggregated_summary = {
        "total_questions": total_questions,
        "file_count": len(file_reports),
        "severity_counts": {k: summary_counter.get(k, 0) for k in ("critical", "warning", "minor", "good")},
        "question_type_counts": {k: type_counter.get(k, 0) for k in ("single", "multiple", "scale", "open", "logic")},
        "layer_counts": {k: layer_counter.get(k, 0) for k in ("题干", "选项", "结构", "逻辑")},
        "issue_type_counts": dict(issue_type_counter.most_common()),
        "needs_review_files": len(files_needing_review),
        "review_files": sorted(
            files_needing_review,
            key=lambda item: (
                -item["summary"]["severity_counts"].get("critical", 0),
                -item["summary"]["severity_counts"].get("warning", 0),
                -sum(item["summary"]["severity_counts"].values()),
                item["relative_path"],
            ),
        ),
    }

    return {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "source_name": root_path.name,
        "source_path": _normalize_path_label(root_path),
        "scope_type": "directory",
        "summary": aggregated_summary,
        "files": file_reports,
    }


def build_file_report(analyzer: QuestionAnalyzer, path: Path, root: Optional[Path] = None) -> Dict:
    """分析单个文件并返回结构化报告"""
    text = path.read_text(encoding="utf-8")
    questions = parse_questions_from_text(text)
    results = analyzer.analyze_batch(questions)
    relative_path = path.relative_to(root).as_posix() if root and path.is_relative_to(root) else path.name
    return {
        "source_name": path.name,
        "source_path": _normalize_path_label(path),
        "relative_path": relative_path,
        "question_count": len(results),
        "summary": analyzer._summarize_results(results),
        "results": results,
        "text_report": analyzer.generate_report(results),
    }


def analyze_path(analyzer: QuestionAnalyzer, target: Path, recursive: bool = True) -> Dict:
    """分析文件或目录"""
    if target.is_file():
        return analyzer.build_report_data(
            analyzer.analyze_batch(parse_questions_from_text(target.read_text(encoding="utf-8"))),
            source_name=target.name,
            source_path=_normalize_path_label(target),
            scope_type="file",
        )

    if not target.is_dir():
        raise FileNotFoundError(f"路径不存在或不可访问: {target}")

    md_files = sorted(
        p for p in target.rglob("*.md")
        if p.is_file() and p.name.lower() != "readme.md"
    ) if recursive else sorted(
        p for p in target.glob("*.md")
        if p.is_file() and p.name.lower() != "readme.md"
    )

    file_reports = []
    for path in md_files:
        try:
            file_reports.append(build_file_report(analyzer, path, root=target))
        except Exception as exc:
            file_reports.append({
                "source_name": path.name,
                "source_path": _normalize_path_label(path),
                "relative_path": path.relative_to(target).as_posix() if path.is_relative_to(target) else path.name,
                "question_count": 0,
                "summary": {
                    "total_questions": 0,
                    "severity_counts": {"critical": 0, "warning": 0, "minor": 0, "good": 0},
                    "question_type_counts": {"single": 0, "multiple": 0, "scale": 0, "open": 0, "logic": 0},
                    "layer_counts": {"题干": 0, "选项": 0, "结构": 0, "逻辑": 0},
                    "issue_type_counts": {},
                    "issue_layer_counts": {"题干": 0, "选项": 0, "结构": 0, "逻辑": 0},
                    "batch_issues": [],
                    "action_items": [],
                    "needs_review": True,
                },
                "results": [],
                "error": str(exc),
                "text_report": f"分析失败: {exc}",
            })

    return build_workspace_report(target, file_reports)


def export_json_report(report_data: Dict, output_path: Path) -> Path:
    output_path.write_text(json.dumps(report_data, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_path


def _render_html_summary(report_data: Dict) -> str:
    summary = report_data.get("summary", {})
    files = report_data.get("files")
    is_directory = report_data.get("scope_type") == "directory" and isinstance(files, list)
    generated_at = html.escape(report_data.get("generated_at", ""))
    source_name = html.escape(report_data.get("source_name", "question-report"))
    source_path = html.escape(report_data.get("source_path", ""))

    cards = []
    cards.append(("问题数", str(summary.get("total_questions", 0))))
    if is_directory:
        cards.append(("文件数", str(summary.get("file_count", len(files)))))
        cards.append(("需复核文件", str(summary.get("needs_review_files", 0))))
    sev = summary.get("severity_counts", {})
    cards.append(("严重", str(sev.get("critical", 0))))
    cards.append(("警告", str(sev.get("warning", 0))))
    cards.append(("轻微", str(sev.get("minor", 0))))
    cards.append(("良好", str(sev.get("good", 0))))

    card_html = "\n".join(
        f"<div class='card'><div class='card-label'>{html.escape(label)}</div><div class='card-value'>{html.escape(value)}</div></div>"
        for label, value in cards
    )

    issue_rows = []
    for issue_type, count in list(summary.get("issue_type_counts", {}).items())[:15]:
        issue_rows.append(f"<tr><td>{html.escape(str(issue_type))}</td><td>{html.escape(str(count))}</td></tr>")
    if not issue_rows:
        issue_rows.append("<tr><td colspan='2' class='muted'>无</td></tr>")

    review_blocks = []
    if is_directory:
        for file_report in summary.get("review_files", [])[:20]:
            file_summary = file_report["summary"]
            sev_counts = file_summary["severity_counts"]
            review_blocks.append(
                "<div class='file-card'>"
                f"<h3>{html.escape(file_report['relative_path'])}</h3>"
                f"<p>题目数: {file_summary['total_questions']} | 严重: {sev_counts.get('critical', 0)} | 警告: {sev_counts.get('warning', 0)} | 轻微: {sev_counts.get('minor', 0)}</p>"
                f"<p class='muted'>{html.escape(', '.join(item['type'] for item in file_summary.get('action_items', [])[:5]) or '无显著问题')}</p>"
                "</div>"
            )
        if not review_blocks:
            review_blocks.append("<p class='muted'>没有需要重点复核的题块。</p>")
    else:
        for result in report_data.get("results", []):
            issue_lines = []
            for issue in result.get("issues", []):
                issue_lines.append(
                    f"<li><strong>{html.escape(issue.get('layer', '逻辑'))} / {html.escape(issue.get('type', ''))}</strong>: "
                    f"{html.escape(issue.get('message', ''))}<br><span class='muted'>建议: {html.escape(issue.get('suggestion', ''))}</span></li>"
                )
            issue_html = ''.join(issue_lines) if issue_lines else '<li class="muted">无问题</li>'
            review_blocks.append(
                f"<div class='file-card'><h3>第 {result.get('index', '')} 题</h3>"
                f"<p>{html.escape(result.get('question', ''))}</p>"
                f"<ul>{issue_html}</ul></div>"
            )

    return f"""
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{source_name}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif; margin: 0; padding: 32px; background: #f6f7fb; color: #1f2937; }}
    h1, h2, h3 {{ margin-top: 0; }}
    .meta {{ color: #6b7280; margin-bottom: 20px; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 12px; margin: 20px 0 24px; }}
    .card, .file-card {{ background: #fff; border: 1px solid #e5e7eb; border-radius: 14px; padding: 16px; box-shadow: 0 1px 2px rgba(0,0,0,.03); }}
    .card-label {{ font-size: 12px; color: #6b7280; text-transform: uppercase; letter-spacing: .03em; }}
    .card-value {{ font-size: 28px; font-weight: 700; margin-top: 6px; }}
    .section {{ margin-top: 24px; }}
    table {{ width: 100%; border-collapse: collapse; background: #fff; border-radius: 14px; overflow: hidden; }}
    th, td {{ padding: 10px 12px; border-bottom: 1px solid #e5e7eb; text-align: left; }}
    th {{ background: #f9fafb; }}
    .muted {{ color: #6b7280; }}
    .file-card + .file-card {{ margin-top: 12px; }}
    ul {{ margin: 0; padding-left: 20px; }}
  </style>
</head>
<body>
  <h1>{source_name}</h1>
  <div class="meta">路径: {source_path}<br>生成时间: {generated_at}</div>
  <div class="grid">{card_html}</div>
  <div class="section">
    <h2>问题类型概览</h2>
    <table>
      <thead><tr><th>问题类型</th><th>数量</th></tr></thead>
      <tbody>{''.join(issue_rows)}</tbody>
    </table>
  </div>
  <div class="section">
    <h2>{'需要人工优化的题块' if is_directory else '题目整改建议'}</h2>
    {''.join(review_blocks)}
  </div>
</body>
</html>
"""


def export_html_report(report_data: Dict, output_path: Path) -> Path:
    output_path.write_text(_render_html_summary(report_data), encoding="utf-8")
    return output_path


def export_excel_report(report_data: Dict, output_path: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment

    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"

    title_font = Font(bold=True)
    header_fill = PatternFill("solid", fgColor="E5E7EB")
    wrap = Alignment(wrap_text=True, vertical="top")

    summary = report_data.get("summary", {})
    is_directory = report_data.get("scope_type") == "directory"

    ws["A1"] = report_data.get("source_name", "question-report")
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = "路径"
    ws["B2"] = report_data.get("source_path", "")
    ws["A3"] = "生成时间"
    ws["B3"] = report_data.get("generated_at", "")
    ws["A4"] = "范围"
    ws["B4"] = report_data.get("scope_type", "")

    start_row = 6
    ws.cell(start_row, 1, "汇总指标").font = title_font
    ws.cell(start_row + 1, 1, "指标").font = title_font
    ws.cell(start_row + 1, 2, "值").font = title_font
    summary_rows = [
        ("总题数", summary.get("total_questions", 0)),
        ("严重", summary.get("severity_counts", {}).get("critical", 0)),
        ("警告", summary.get("severity_counts", {}).get("warning", 0)),
        ("轻微", summary.get("severity_counts", {}).get("minor", 0)),
        ("良好", summary.get("severity_counts", {}).get("good", 0)),
    ]
    if is_directory:
        summary_rows.insert(1, ("文件数", summary.get("file_count", 0)))
        summary_rows.insert(2, ("需复核文件", summary.get("needs_review_files", 0)))
    for idx, (k, v) in enumerate(summary_rows, start=start_row + 2):
        ws.cell(idx, 1, k)
        ws.cell(idx, 2, v)

    issue_row = start_row + len(summary_rows) + 5
    ws.cell(issue_row, 1, "问题类型分布").font = title_font
    ws.cell(issue_row + 1, 1, "问题类型").font = title_font
    ws.cell(issue_row + 1, 2, "次数").font = title_font
    for idx, (k, v) in enumerate(summary.get("issue_type_counts", {}).items(), start=issue_row + 2):
        ws.cell(idx, 1, k)
        ws.cell(idx, 2, v)

    if is_directory:
        file_ws = wb.create_sheet("Files")
        headers = ["文件", "题目数", "严重", "警告", "轻微", "良好", "需要复核", "主要问题"]
        for col, header in enumerate(headers, start=1):
            cell = file_ws.cell(1, col, header)
            cell.font = title_font
            cell.fill = header_fill
        for row_idx, file_report in enumerate(summary.get("review_files", []) + [f for f in report_data.get("files", []) if f not in summary.get("review_files", [])], start=2):
            sev = file_report["summary"]["severity_counts"]
            file_ws.cell(row_idx, 1, file_report["relative_path"])
            file_ws.cell(row_idx, 2, file_report["summary"]["total_questions"])
            file_ws.cell(row_idx, 3, sev.get("critical", 0))
            file_ws.cell(row_idx, 4, sev.get("warning", 0))
            file_ws.cell(row_idx, 5, sev.get("minor", 0))
            file_ws.cell(row_idx, 6, sev.get("good", 0))
            file_ws.cell(row_idx, 7, "是" if file_report["summary"]["needs_review"] else "否")
            file_ws.cell(row_idx, 8, "；".join(issue["type"] for issue in file_report["summary"].get("action_items", [])[:5]))
            for col in range(1, 9):
                file_ws.cell(row_idx, col).alignment = wrap

        issues_ws = wb.create_sheet("Issues")
        issues_headers = ["文件", "题号", "层级", "严重度", "问题类型", "问题描述", "建议"]
        for col, header in enumerate(issues_headers, start=1):
            cell = issues_ws.cell(1, col, header)
            cell.font = title_font
            cell.fill = header_fill
        row = 2
        for file_report in report_data.get("files", []):
            for result in file_report.get("results", []):
                for issue in result.get("issues", []):
                    issues_ws.cell(row, 1, file_report["relative_path"])
                    issues_ws.cell(row, 2, result.get("question_number") or result.get("index"))
                    issues_ws.cell(row, 3, issue.get("layer", "逻辑"))
                    issues_ws.cell(row, 4, issue.get("severity"))
                    issues_ws.cell(row, 5, issue.get("type"))
                    issues_ws.cell(row, 6, issue.get("message"))
                    issues_ws.cell(row, 7, issue.get("suggestion"))
                    for col in range(1, 8):
                        issues_ws.cell(row, col).alignment = wrap
                    row += 1

    for sheet in wb.worksheets:
        for column_cells in sheet.columns:
            max_length = 0
            column_letter = column_cells[0].column_letter
            for cell in column_cells:
                try:
                    value = str(cell.value) if cell.value is not None else ""
                    max_length = max(max_length, len(value))
                except Exception:
                    pass
            sheet.column_dimensions[column_letter].width = min(max_length + 2, 60)

    wb.save(output_path)
    return output_path


def _docx_paragraph_xml(text: str, bold: bool = False, heading: bool = False) -> str:
    """生成一个最小的 Word 段落 XML"""
    if text == "":
        return "<w:p/>"
    style = "Heading1" if heading else None
    props = ""
    if style:
        props = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>'
    run_props = "<w:rPr><w:b/></w:rPr>" if bold or heading else ""
    return (
        "<w:p>"
        f"{props}"
        "<w:r>"
        f"{run_props}"
        f"<w:t xml:space=\"preserve\">{xml_escape(text)}</w:t>"
        "</w:r>"
        "</w:p>"
    )


def _build_docx_document_xml(report_data: Dict) -> str:
    """构建 docx 正文 XML"""
    summary = report_data.get("summary", {})
    is_directory = report_data.get("scope_type") == "directory"
    lines = [
        _docx_paragraph_xml(report_data.get("source_name", "question-report"), bold=True, heading=True),
        _docx_paragraph_xml(f"路径: {report_data.get('source_path', '')}"),
        _docx_paragraph_xml(f"生成时间: {report_data.get('generated_at', '')}"),
        _docx_paragraph_xml(""),
        _docx_paragraph_xml("汇总", bold=True),
        _docx_paragraph_xml(f"总题数: {summary.get('total_questions', 0)}"),
        _docx_paragraph_xml(f"严重: {summary.get('severity_counts', {}).get('critical', 0)}"),
        _docx_paragraph_xml(f"警告: {summary.get('severity_counts', {}).get('warning', 0)}"),
        _docx_paragraph_xml(f"轻微: {summary.get('severity_counts', {}).get('minor', 0)}"),
        _docx_paragraph_xml(f"良好: {summary.get('severity_counts', {}).get('good', 0)}"),
    ]

    if is_directory:
        lines.insert(5, _docx_paragraph_xml(f"文件数: {summary.get('file_count', 0)}"))
        lines.insert(6, _docx_paragraph_xml(f"需复核文件: {summary.get('needs_review_files', 0)}"))
        lines.append(_docx_paragraph_xml(""))
        lines.append(_docx_paragraph_xml("需要人工优化的题块", bold=True))
        for file_report in summary.get("review_files", [])[:30]:
            sev = file_report["summary"]["severity_counts"]
            lines.append(_docx_paragraph_xml(
                f"{file_report['relative_path']} | 题目数 {file_report['summary']['total_questions']} | "
                f"严重 {sev.get('critical', 0)} | 警告 {sev.get('warning', 0)} | 轻微 {sev.get('minor', 0)}"
            ))
    else:
        lines.append(_docx_paragraph_xml(""))
        lines.append(_docx_paragraph_xml("优先整改清单", bold=True))
        for item in summary.get("action_items", [])[:20]:
            title = f"第{item['index']}题" if item["index"] else "全局"
            lines.append(_docx_paragraph_xml(f"{title} [{item['layer']}/{item['severity']}] {item['type']}"))
            lines.append(_docx_paragraph_xml(f"建议: {item['suggestion']}"))

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:wpc="http://schemas.microsoft.com/office/word/2010/wordprocessingCanvas" '
        'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
        'xmlns:o="urn:schemas-microsoft-com:office:office" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
        'xmlns:v="urn:schemas-microsoft-com:vml" '
        'xmlns:wp14="http://schemas.microsoft.com/office/word/2010/wordprocessingDrawing" '
        'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
        'xmlns:w10="urn:schemas-microsoft-com:office:word" '
        'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" '
        'xmlns:wpg="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup" '
        'xmlns:wpi="http://schemas.microsoft.com/office/word/2010/wordprocessingInk" '
        'xmlns:wne="http://schemas.microsoft.com/office/word/2006/wordml" '
        'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" '
        'mc:Ignorable="w14 wp14">'
        '<w:body>'
        + "".join(lines)
        + '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr>'
        '</w:body></w:document>'
    )


def export_docx_report(report_data: Dict, output_path: Path) -> Path:
    """生成最小可用的 docx 报告"""
    with ZipFile(output_path, "w", ZIP_DEFLATED) as zf:
        zf.writestr(
            "[Content_Types].xml",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>""",
        )
        zf.writestr(
            "_rels/.rels",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>""",
        )
        zf.writestr(
            "word/_rels/document.xml.rels",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"></Relationships>""",
        )
        zf.writestr(
            "word/styles.xml",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading1">
    <w:name w:val="heading 1"/>
    <w:qFormat/>
    <w:rPr><w:b/><w:sz w:val="32"/></w:rPr>
  </w:style>
</w:styles>""",
        )
        zf.writestr("word/document.xml", _build_docx_document_xml(report_data))
    return output_path


def export_report(report_data: Dict, output_path: Path, fmt: str) -> Path:
    fmt = fmt.lower()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "json":
        return export_json_report(report_data, output_path)
    if fmt == "html":
        return export_html_report(report_data, output_path)
    if fmt in ("xlsx", "excel"):
        return export_excel_report(report_data, output_path)
    if fmt in ("docx", "word"):
        return export_docx_report(report_data, output_path)
    if fmt == "text":
        output_path.write_text(report_data.get("text_report", ""), encoding="utf-8")
        return output_path
    raise ValueError(f"不支持的导出格式: {fmt}")


def main():
    """命令行入口"""
    analyzer = QuestionAnalyzer()

    parser = argparse.ArgumentParser(description="金蝶问卷题目质量检测器")
    parser.add_argument("path", nargs="?", help="包含问卷题目的文本文件或目录")
    parser.add_argument("--format", choices=["text", "json", "html", "word", "docx", "excel", "xlsx"], default="text", help="导出格式")
    parser.add_argument("--output", help="导出文件路径。目录模式下请指定汇总文件路径")
    parser.add_argument("--no-recursive", action="store_true", help="目录模式下不递归扫描子目录")
    args = parser.parse_args()

    print("金蝶问卷题目质量检测器")
    print("=" * 60)
    print()

    if args.path:
        target = Path(args.path).expanduser()
        if not target.exists():
            print(f"路径不存在: {target}")
            sys.exit(1)

        report_data = analyze_path(analyzer, target, recursive=not args.no_recursive)
        text_report = analyzer.generate_report(report_data["results"]) if report_data.get("scope_type") == "file" else None
        if text_report:
            report_data["text_report"] = text_report
        else:
            report_data["text_report"] = render_workspace_text_report(report_data)

        if args.format == "text" and not args.output:
            print(report_data["text_report"])
        else:
            output = Path(args.output).expanduser() if args.output else default_output_path(target, args.format)
            saved = export_report(report_data, output, args.format)
            print(f"已导出: {saved}")
    else:
        sample_questions = [
            {"text": "您对我们的优质服务是否满意？", "type": "single"},
            {"text": "您对金蝶产品的功能和价格是否满意？", "type": "single"},
            {"text": "您是否不满意我们的响应速度？", "type": "single"},
            {"text": "您使用金蝶产品的频率如何？", "type": "single"},
            {"text": "您对金蝶云·星空的整体体验如何？", "type": "scale"},
        ]

        results = analyzer.analyze_batch(sample_questions)
        print(analyzer.generate_report(results))

        print()
        print("使用说明:")
        print("1. 将问卷题目保存为文本文件")
        print("2. 运行: python question_analyzer.py <题目文件或目录>")
        print("3. 可加 --format json|html|word|excel 和 --output 指定导出文件")
        print("4. 查看检测报告并优化题目")


def parse_questions_from_text(text: str) -> List[Dict]:
    """从文本中尽量解析出题目块"""
    blocks = [block.strip() for block in re.split(r"\n\s*\n", text.strip()) if block.strip()]
    questions: List[Dict] = []
    logic_markers = ('如果', '若', '当', '则', '仅对', '仅适用于', '满足以下条件', '跳至', '跳到', '转到', '否则')

    for block in blocks:
        if not re.search(r'^###\s*(?:Q\d+|功能)', block, re.M):
            continue

        if any(marker in block for marker in logic_markers) and not re.search(r'[？?]', block) and not re.search(r'^[□☐○◯▪▫•\-*]\s*', block, re.M):
            questions.append({"text": block, "type": "logic"})
            continue

        qtype = "single"
        if '可多选' in block or '多选' in block:
            qtype = "multiple"
        elif re.search(r'1\s*[-—]\s*5|0\s*[—-].*10', block, re.S):
            qtype = "scale"
        elif '填写' in block or '建议' in block or '请描述' in block:
            qtype = "open"

        questions.append({"text": block, "type": qtype})

    return questions


def render_workspace_text_report(report_data: Dict) -> str:
    """目录级文本报告"""
    summary = report_data.get("summary", {})
    lines = []
    lines.append("=" * 60)
    lines.append("问卷题目质量检测报告")
    lines.append("=" * 60)
    lines.append("")
    lines.append(f"范围: {report_data.get('source_name', '')}")
    lines.append(f"路径: {report_data.get('source_path', '')}")
    lines.append(f"生成时间: {report_data.get('generated_at', '')}")
    lines.append("")
    lines.append(f"文件数: {summary.get('file_count', 0)}")
    lines.append(f"总题数: {summary.get('total_questions', 0)}")
    lines.append(f"需复核文件: {summary.get('needs_review_files', 0)}")
    lines.append("")
    lines.append("题型分布:")
    for qtype, count in summary.get("question_type_counts", {}).items():
        lines.append(f"  {qtype}: {count}")
    lines.append("")
    lines.append("四层问题分布:")
    for layer, count in summary.get("layer_counts", {}).items():
        lines.append(f"  {layer}: {count}")
    lines.append("")
    lines.append("需要人工优化的题块:")
    for file_report in summary.get("review_files", [])[:30]:
        sev = file_report["summary"]["severity_counts"]
        lines.append(f"  - {file_report['relative_path']} | 题目 {file_report['summary']['total_questions']} | 严重 {sev.get('critical', 0)} | 警告 {sev.get('warning', 0)}")
        top_items = file_report["summary"].get("action_items", [])[:4]
        for item in top_items:
            title = f"第{item['index']}题" if item["index"] else "全局"
            lines.append(f"      {title} [{item['layer']}/{item['severity']}] {item['type']}")
            lines.append(f"      建议: {item['suggestion']}")
    if not summary.get("review_files"):
        lines.append("  无")
    lines.append("")
    lines.append("=" * 60)
    lines.append("检测完成")
    lines.append("=" * 60)
    return "\n".join(lines)


def default_output_path(target: Path, fmt: str) -> Path:
    """生成默认导出路径"""
    fmt = fmt.lower()
    ext_map = {"text": ".txt", "json": ".json", "html": ".html", "word": ".docx", "docx": ".docx", "excel": ".xlsx", "xlsx": ".xlsx"}
    suffix = ext_map.get(fmt, ".txt")
    if target.is_dir():
        return target / f"{_safe_filename(target.name)}-audit{suffix}"
    return target.with_suffix(suffix)


if __name__ == "__main__":
    main()
