#!/usr/bin/env python3
"""
AI分析模块 - 使用Ollama本地AI模型进行股票分析
"""

from __future__ import annotations

import json
from typing import Dict, List, Any, Optional
from dataclasses import dataclass

import requests


@dataclass
class AIAnalysisResult:
    """AI分析结果"""
    summary: str  # 分析摘要
    key_points: List[str]  # 关键要点
    risk_assessment: str  # 风险评估
    suggestion: str  # 操作建议
    confidence: float  # 置信度（0-1）


class OllamaAIAnalyzer:
    """Ollama AI分析器"""
    
    def __init__(
        self,
        model: str = "deepseek-r1:latest",
        base_url: str = "http://localhost:11434",
        timeout: int = 90  # deepseek-r1模型响应较慢，需要更长时间
    ):
        """
        初始化AI分析器
        
        Args:
            model: Ollama模型名称，默认deepseek-r1:latest
            base_url: Ollama服务地址，默认http://localhost:11434
            timeout: 请求超时时间（秒），默认30秒
        """
        self.model = model
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        self.api_url = f"{self.base_url}/api/generate"
    
    def _check_ollama_available(self) -> bool:
        """检查Ollama服务是否可用"""
        try:
            response = requests.get(
                f"{self.base_url}/api/tags",
                timeout=5
            )
            if response.status_code == 200:
                # 检查模型是否存在
                tags_data = response.json()
                models = [model.get('name', '') for model in tags_data.get('models', [])]
                if self.model not in models:
                    # 模型不存在，但服务可用
                    return True  # 仍然返回True，让API调用时处理模型不存在的情况
                return True
            return False
        except Exception:
            return False
    
    def _generate_prompt(self, analysis_data: Dict[str, Any]) -> str:
        """
        生成AI分析提示词
        
        Args:
            analysis_data: 分析数据字典
        
        Returns:
            格式化的提示词
        """
        code = analysis_data.get('code', '')
        current_price = analysis_data.get('current_price', 0)
        price_change_pct = analysis_data.get('price_change_pct', 0) * 100
        
        # 提取关键指标
        enhanced_feature = analysis_data.get('enhanced_feature')
        pressure_score = enhanced_feature.pressure_score if enhanced_feature else 0
        main_force_net_ratio = enhanced_feature.main_force_net_ratio * 100 if enhanced_feature else 0
        
        enhanced_metrics = analysis_data.get('enhanced_metrics', {})
        large_net_ratio = enhanced_metrics.get('large_net_ratio', 0)
        volume_trend = enhanced_metrics.get('volume_trend', '')
        position_level = enhanced_metrics.get('position_level', '')
        
        # 成交量预测
        volume_prediction = analysis_data.get('volume_prediction')
        completion_pct = volume_prediction.completion_percentage if volume_prediction else 0
        
        # 资金分类意图
        fund_classification = analysis_data.get('fund_classification', {})
        intents = fund_classification.get('intents', [])
        main_intent = ""
        if intents:
            main_force_intents = [i for i in intents if i.fund_type in ['超大单', '大单']]
            if main_force_intents:
                main_intent = main_force_intents[0].intent
        
        prompt = f"""作为资深股票交易员，请简洁分析以下股票数据：

股票代码: {code}
当前价格: {current_price:.2f}元，涨跌幅: {price_change_pct:+.2f}%
盘口压力: {pressure_score:+.2f}，主力净流入: {main_force_net_ratio:+.2f}%，大单净流入: {large_net_ratio:+.2f}%
价格位置: {position_level}，成交量: {volume_trend}，完成度: {completion_pct:.1f}%
主力意图: {main_intent if main_intent else "暂无"}

请用100字以内给出：1)市场状态评估 2)关键风险 3)操作建议（买入/持有/卖出/观望）"""

        return prompt
    
    def analyze(
        self,
        analysis_data: Dict[str, Any],
        enable_ai: bool = True
    ) -> Optional[AIAnalysisResult]:
        """
        使用AI分析股票数据
        
        Args:
            analysis_data: 分析数据字典
            enable_ai: 是否启用AI分析，默认True
        
        Returns:
            AI分析结果，如果失败或未启用则返回None
        """
        if not enable_ai:
            return None
        
        # 检查Ollama服务是否可用
        if not self._check_ollama_available():
            return None
        
        try:
            # 生成提示词
            prompt = self._generate_prompt(analysis_data)
            
            # 调用Ollama API
            payload = {
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "top_p": 0.9,
                    "num_predict": 150  # 限制输出长度，加快响应
                }
            }
            
            response = requests.post(
                self.api_url,
                json=payload,
                timeout=self.timeout
            )
            
            if response.status_code != 200:
                # 输出错误信息以便调试
                try:
                    error_data = response.json()
                    error_msg = error_data.get('error', f'HTTP {response.status_code}')
                    print(f"  ⚠️ Ollama API错误: {error_msg}")
                except:
                    print(f"  ⚠️ Ollama API错误: HTTP {response.status_code}")
                return None
            
            result = response.json()
            ai_response = result.get('response', '').strip()
            
            if not ai_response:
                print(f"  ⚠️ Ollama返回空响应")
                return None
            
            # 解析AI响应（简单解析，可以根据实际响应格式优化）
            return self._parse_ai_response(ai_response, analysis_data)
            
        except requests.exceptions.Timeout:
            # 超时静默失败
            return None
        except requests.exceptions.ConnectionError:
            # 连接错误静默失败
            return None
        except Exception as e:
            # 其他错误静默失败
            return None
    
    def _parse_ai_response(
        self,
        ai_response: str,
        analysis_data: Dict[str, Any]
    ) -> AIAnalysisResult:
        """
        解析AI响应
        
        Args:
            ai_response: AI返回的文本
            analysis_data: 原始分析数据
        
        Returns:
            AI分析结果
        """
        # 简单解析：将AI响应作为摘要
        # 可以根据实际需求优化解析逻辑
        lines = [line.strip() for line in ai_response.split('\n') if line.strip()]
        
        summary = ai_response[:200] if len(ai_response) > 200 else ai_response
        
        # 提取关键要点（简单提取，可以优化）
        key_points = []
        for line in lines[:5]:  # 最多5个要点
            if len(line) > 10:
                key_points.append(line)
        
        # 风险评估（基于数据推断）
        enhanced_feature = analysis_data.get('enhanced_feature')
        pressure_score = enhanced_feature.pressure_score if enhanced_feature else 0
        main_force_net_ratio = enhanced_feature.main_force_net_ratio * 100 if enhanced_feature else 0
        
        if abs(pressure_score) > 0.3 or abs(main_force_net_ratio) > 5:
            risk_assessment = "中等风险"
        elif abs(pressure_score) > 0.5 or abs(main_force_net_ratio) > 10:
            risk_assessment = "较高风险"
        else:
            risk_assessment = "较低风险"
        
        # 操作建议（从AI响应中提取关键词）
        suggestion = "观望"
        if "买入" in ai_response or "建仓" in ai_response:
            suggestion = "考虑买入"
        elif "卖出" in ai_response or "减仓" in ai_response:
            suggestion = "考虑卖出"
        elif "持有" in ai_response:
            suggestion = "持有"
        
        # 置信度（基于数据质量）
        confidence = 0.7  # 默认置信度
        if enhanced_feature and analysis_data.get('enhanced_metrics'):
            confidence = 0.8
        
        return AIAnalysisResult(
            summary=summary,
            key_points=key_points[:3],  # 最多3个要点
            risk_assessment=risk_assessment,
            suggestion=suggestion,
            confidence=confidence
        )


def analyze_with_ai(
    analysis_data: Dict[str, Any],
    model: str = "deepseek-r1:latest",
    base_url: str = "http://localhost:11434",
    enable_ai: bool = True
) -> Optional[AIAnalysisResult]:
    """
    使用AI分析股票数据
    
    Args:
        analysis_data: 分析数据字典
        model: Ollama模型名称，默认deepseek-r1:latest
        base_url: Ollama服务地址
        enable_ai: 是否启用AI分析
    
    Returns:
        AI分析结果
    """
    analyzer = OllamaAIAnalyzer(model=model, base_url=base_url)
    return analyzer.analyze(analysis_data, enable_ai=enable_ai)

