"""生成东方财富 API 接口说明文档.

本模块用于分析捕获的 API 请求数据，生成详细的接口说明文档。
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

from ...utils.Logger import get_logger

logger = get_logger(__name__)

# 已知的字段映射（从现有代码中提取）
KNOWN_FIELD_MAPPINGS = {
    # 行情总览字段
    "f2": "最新价",
    "f3": "涨跌幅",
    "f4": "涨跌额",
    "f5": "成交量",
    "f6": "成交额",
    "f7": "振幅",
    "f8": "换手率",
    "f9": "市盈率",
    "f10": "量比",
    "f12": "代码",
    "f14": "名称",
    "f15": "最高",
    "f16": "最低",
    "f17": "今开",
    "f18": "昨收",
    "f20": "总市值",
    "f21": "流通市值",
    "f22": "涨速",
    "f23": "涨速比",
    "f24": "市净率",
    "f25": "市销率",
    "f26": "市现率",
    "f37": "ROE",
    "f38": "ROA",
    "f39": "总资产",
    "f40": "净资产",
    "f41": "净利润",
    "f45": "营业收入",
    "f46": "营业利润",
    "f48": "每股收益",
    "f49": "每股净资产",
    "f57": "上市日期",
    "f61": "总股本",
    "f100": "行业",
    "f112": "所属板块",
    "f113": "概念",
    "f114": "地域",
    "f115": "风格",
    "f221": "涨速排名",
}

# 已知的参数说明
KNOWN_PARAM_DESCRIPTIONS = {
    "pn": "页码（从1开始）",
    "pz": "每页大小",
    "po": "排序方向（1=降序，0=升序）",
    "np": "未知参数，通常为1",
    "ut": "用户令牌（固定值）",
    "fltt": "浮点数格式（1=整数，2=小数）",
    "invt": "投资类型（2=股票）",
    "fid": "排序字段（如f22=涨速，f3=涨跌幅）",
    "fs": "证券过滤器（市场类型筛选）",
    "fields": "字段列表（逗号分隔的f字段）",
    "secid": "证券ID（市场代码格式，如1.000001）",
    "secids": "证券ID列表（多个证券，逗号分隔）",
    "beg": "开始日期（格式：YYYYMMDD）",
    "end": "结束日期（格式：YYYYMMDD）",
    "klt": "K线周期（101=日，102=周，103=月）",
    "fqt": "复权类型（0=不复权，1=前复权，2=后复权）",
    "fields1": "字段组1",
    "fields2": "字段组2",
    "_": "时间戳（毫秒，用于防止缓存）",
}

# 市场代码说明
MARKET_CODE_PATTERNS = {
    "1.": "上海证券交易所",
    "0.": "深圳证券交易所",
    "2.": "北京证券交易所",
}

# 证券过滤器说明
FS_PATTERNS = {
    "m:0 t:6": "沪深A股",
    "m:0 t:80": "沪深A股",
    "m:1 t:2": "沪深A股",
    "m:1 t:23": "沪深A股",
    "m:0 t:81": "沪深A股",
    "s:2048": "全部",
}


class APIDocGenerator:
    """API 文档生成器."""

    def __init__(self):
        """初始化文档生成器."""
        self.api_docs: List[Dict[str, Any]] = []

    def analyze_api_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """分析单个 API 请求并生成文档.

        Args:
            request: API 请求信息（包含 url, method, params 等）

        Returns:
            包含接口文档信息的字典
        """
        url = request.get("url", "")
        method = request.get("method", "GET")
        params = request.get("params", {})
        post_data = request.get("post_data")
        path = request.get("path", "")

        # 解析 URL
        parsed = urlparse(url)
        domain = parsed.netloc
        api_path = parsed.path

        # 分析接口类型
        api_type = self._identify_api_type(api_path, params)

        # 分析参数
        param_docs = self._analyze_params(params)

        # 分析字段列表
        fields_info = self._analyze_fields(params.get("fields", ""))

        # 构建文档
        doc = {
            "name": self._generate_api_name(api_path, api_type),
            "description": self._generate_description(api_type, params),
            "method": method,
            "url": url,
            "base_url": f"https://{domain}",
            "path": api_path,
            "api_type": api_type,
            "parameters": param_docs,
            "fields": fields_info,
            "post_data": post_data,
            "example": self._generate_example(url, params, method, post_data),
        }

        return doc

    def _identify_api_type(self, path: str, params: Dict[str, Any]) -> str:
        """识别 API 类型."""
        if "/qt/clist/get" in path:
            return "行情列表"
        elif "/qt/stock/get" in path:
            return "实时行情"
        elif "/qt/ulist.np/get" in path:
            return "资金流向"
        elif "/qt/stock/kline/get" in path:
            return "K线数据"
        elif "/qt/stock/trend" in path:
            return "分时数据"
        elif "/datacenter" in path:
            return "数据中心"
        elif "/api/data" in path:
            return "数据接口"
        else:
            return "未知接口"

    def _analyze_params(self, params: Dict[str, Any]) -> List[Dict[str, Any]]:
        """分析参数并生成参数说明."""
        param_docs = []

        for key, value in params.items():
            param_doc = {
                "name": key,
                "type": self._infer_param_type(value),
                "required": True,  # 默认必需，可根据实际情况调整
                "default": None,
                "description": KNOWN_PARAM_DESCRIPTIONS.get(key, "未知参数"),
                "example": value,
            }

            # 特殊处理
            if key == "fs":
                param_doc["description"] = self._explain_fs_filter(value)
            elif key == "secid" or key == "secids":
                param_doc["description"] = self._explain_secid(value)
            elif key == "fid":
                param_doc["description"] = self._explain_fid(value)
            elif key == "fields":
                param_doc["description"] = "字段列表（逗号分隔的f字段）"
                param_doc["fields_detail"] = self._analyze_fields(value)

            param_docs.append(param_doc)

        return param_docs

    def _analyze_fields(self, fields_str: str) -> Dict[str, Any]:
        """分析字段列表."""
        if not fields_str:
            return {"fields": [], "mapped_fields": []}

        field_list = [f.strip() for f in fields_str.split(",") if f.strip()]
        mapped_fields = []

        for field in field_list:
            mapped_fields.append({
                "field": field,
                "name": KNOWN_FIELD_MAPPINGS.get(field, "未知字段"),
                "description": self._infer_field_description(field),
            })

        return {
            "fields": field_list,
            "mapped_fields": mapped_fields,
            "count": len(field_list),
        }

    def _infer_field_description(self, field: str) -> str:
        """推断字段描述."""
        if field in KNOWN_FIELD_MAPPINGS:
            return KNOWN_FIELD_MAPPINGS[field]

        # 根据字段名模式推断
        if field.startswith("f"):
            num = field[1:]
            if num.isdigit():
                return f"字段 f{num}（具体含义需查看API文档）"

        return "未知字段"

    def _explain_fs_filter(self, fs_value: str) -> str:
        """解释证券过滤器."""
        parts = fs_value.split(" ")
        explanations = []
        for part in parts:
            if part in FS_PATTERNS:
                explanations.append(f"{part}: {FS_PATTERNS[part]}")
            else:
                explanations.append(f"{part}: 未知")
        return "证券过滤器 - " + " | ".join(explanations)

    def _explain_secid(self, secid_value: str) -> str:
        """解释证券ID格式."""
        if isinstance(secid_value, list):
            secid_value = secid_value[0] if secid_value else ""

        if "." in str(secid_value):
            prefix = str(secid_value).split(".")[0] + "."
            market = MARKET_CODE_PATTERNS.get(prefix, "未知市场")
            return f"证券ID（{market}），格式：{prefix}股票代码"
        return "证券ID（市场代码格式）"

    def _explain_fid(self, fid_value: str) -> str:
        """解释排序字段."""
        field_name = KNOWN_FIELD_MAPPINGS.get(fid_value, "未知字段")
        return f"排序字段：{fid_value}（{field_name}）"

    def _infer_param_type(self, value: Any) -> str:
        """推断参数类型."""
        if isinstance(value, bool):
            return "boolean"
        elif isinstance(value, int):
            return "integer"
        elif isinstance(value, float):
            return "float"
        elif isinstance(value, str):
            if value.isdigit():
                return "string (numeric)"
            elif "," in value:
                return "string (comma-separated)"
            else:
                return "string"
        elif isinstance(value, list):
            return "array"
        else:
            return "unknown"

    def _generate_api_name(self, path: str, api_type: str) -> str:
        """生成 API 名称."""
        # 从路径提取关键信息
        path_parts = [p for p in path.split("/") if p]
        if path_parts:
            last_part = path_parts[-1]
            return f"{api_type} - {last_part}"
        return api_type

    def _generate_description(self, api_type: str, params: Dict[str, Any]) -> str:
        """生成接口描述."""
        desc = f"东方财富 {api_type} 接口"

        # 根据参数添加更多描述
        if "fs" in params:
            desc += "，支持市场筛选"
        if "fields" in params:
            desc += "，可自定义字段"
        if "pn" in params and "pz" in params:
            desc += "，支持分页"

        return desc

    def _generate_example(
        self,
        url: str,
        params: Dict[str, Any],
        method: str,
        post_data: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """生成请求示例."""
        example = {
            "method": method,
            "url": url,
        }

        if method == "GET":
            example["params"] = params
        else:
            example["params"] = params
            if post_data:
                example["body"] = post_data

        return example

    def generate_docs_from_analysis_result(
        self, analysis_result: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """从分析结果生成文档.

        Args:
            analysis_result: 分析脚本返回的结果字典

        Returns:
            API 文档列表
        """
        data_apis = analysis_result.get("data_apis", [])

        docs = []
        for api in data_apis:
            try:
                doc = self.analyze_api_request(api)
                docs.append(doc)
            except Exception as e:
                logger.error(f"分析 API 请求时出错: {e}")

        self.api_docs = docs
        return docs

    def generate_markdown(
        self,
        output_file: Optional[str] = None,
        title: str = "东方财富 API 接口说明文档",
    ) -> str:
        """生成 Markdown 格式的文档.

        Args:
            output_file: 输出文件路径，如果为 None 则返回字符串
            title: 文档标题

        Returns:
            Markdown 格式的文档字符串
        """
        if not self.api_docs:
            return "# 暂无 API 文档\n\n未找到可用的 API 文档。"

        from datetime import datetime
        
        lines = [f"# {title}\n"]
        lines.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        lines.append(f"共 {len(self.api_docs)} 个接口\n\n")
        lines.append("---\n\n")

        # 按接口类型分组
        grouped = defaultdict(list)
        for doc in self.api_docs:
            grouped[doc["api_type"]].append(doc)

        # 生成文档
        for api_type, docs in sorted(grouped.items()):
            lines.append(f"## {api_type}\n\n")

            for i, doc in enumerate(docs, 1):
                lines.append(f"### {i}. {doc['name']}\n\n")
                lines.append(f"**描述**: {doc['description']}\n\n")
                lines.append(f"**请求方法**: `{doc['method']}`\n\n")
                lines.append(f"**接口路径**: `{doc['path']}`\n\n")
                lines.append(f"**完整URL**: `{doc['url']}`\n\n")

                # 参数说明
                if doc["parameters"]:
                    lines.append("#### 请求参数\n\n")
                    lines.append("| 参数名 | 类型 | 必需 | 说明 | 示例 |\n")
                    lines.append("|--------|------|------|------|------|\n")

                    for param in doc["parameters"]:
                        param_name = param["name"]
                        param_type = param["type"]
                        param_required = "是" if param.get("required") else "否"
                        param_desc = param["description"]
                        param_example = str(param.get("example", ""))[:50]

                        lines.append(
                            f"| {param_name} | {param_type} | {param_required} | "
                            f"{param_desc} | `{param_example}` |\n"
                        )
                    lines.append("\n")

                # 字段说明
                if doc.get("fields") and doc["fields"].get("mapped_fields"):
                    lines.append("#### 字段说明\n\n")
                    lines.append("| 字段 | 名称 | 说明 |\n")
                    lines.append("|------|------|------|\n")

                    for field_info in doc["fields"]["mapped_fields"]:
                        field = field_info["field"]
                        name = field_info["name"]
                        desc = field_info["description"]

                        lines.append(f"| {field} | {name} | {desc} |\n")

                    lines.append("\n")

                # 请求示例
                if doc.get("example"):
                    lines.append("#### 请求示例\n\n")
                    lines.append("```http\n")
                    example = doc["example"]
                    lines.append(f"{example['method']} {example['url']}\n")

                    if example.get("params"):
                        lines.append("\n参数:\n")
                        for k, v in example["params"].items():
                            lines.append(f"  {k} = {v}\n")

                    if example.get("body"):
                        lines.append("\n请求体:\n")
                        lines.append(f"  {json.dumps(example['body'], ensure_ascii=False, indent=2)}\n")

                    lines.append("```\n\n")

                lines.append("---\n\n")

        markdown_content = "".join(lines)

        if output_file:
            output_path = Path(output_file)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(markdown_content)
            logger.info(f"文档已保存到: {output_path}")

        return markdown_content


def generate_docs_from_file(
    analysis_file: str, output_file: Optional[str] = None
) -> str:
    """从分析结果文件生成文档.

    Args:
        analysis_file: 分析结果 JSON 文件路径
        output_file: 输出 Markdown 文件路径，如果为 None 则打印到控制台

    Returns:
        Markdown 格式的文档字符串
    """
    # 读取分析结果
    with open(analysis_file, "r", encoding="utf-8") as f:
        analysis_result = json.load(f)

    # 生成文档
    generator = APIDocGenerator()
    docs = generator.generate_docs_from_analysis_result(analysis_result)

    # 生成 Markdown
    markdown = generator.generate_markdown(output_file=output_file)

    return markdown


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("使用方法: python generate_api_docs.py <analysis_result.json> [output.md]")
        sys.exit(1)

    analysis_file = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else None

    generate_docs_from_file(analysis_file, output_file)

