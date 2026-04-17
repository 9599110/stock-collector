#!/usr/bin/env python3
"""股票数据 API 服务（支持多数据源和自动切换）.

提供 REST API 接口，支持多个数据源：
1. 主数据源：MySQL 数据库（本地存储的数据）
2. 备用数据源1：东方财富 API（实时数据）
3. 备用数据源2：麦蕊 API（如果配置）

当主数据源无法获取数据时，自动切换到备用数据源。
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

# 设置项目路径
from stock_collector.utils.script_utils import setup_project_path
setup_project_path()

try:
    from fastapi import FastAPI, HTTPException, Query
    from fastapi.middleware.cors import CORSMiddleware
    from pydantic import BaseModel, Field
    import uvicorn
    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False
    print("请安装 FastAPI: pip install fastapi uvicorn")

from stock_collector.core.mysql_db import MySQLDB
from stock_collector.utils.Logger import get_logger

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False

logger = get_logger(__name__)

# 创建 FastAPI 应用
if FASTAPI_AVAILABLE:
    app = FastAPI(
        title="Stock Data API (Multi-Source)",
        description="股票数据 API 服务，支持多数据源和自动切换",
        version="2.0.0"
    )
    
    # 配置 CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # 初始化数据库连接
    db = MySQLDB(use_pool=True)


# Pydantic 模型（复用原有模型）
class StockOverviewResponse(BaseModel):
    """股票概览响应模型."""
    code: str
    name: Optional[str] = None
    pe: Optional[float] = None
    pe9: Optional[float] = None
    pb: Optional[float] = None
    change_pct: Optional[float] = None
    volume: Optional[float] = None
    amount: Optional[float] = None
    update_time: Optional[str] = None
    source: Optional[str] = Field(None, description="数据来源: mysql, eastmoney, mairui")


class StockHistoryResponse(BaseModel):
    """股票历史数据响应模型."""
    code: str
    date: str
    open: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    close: Optional[float] = None
    volume: Optional[float] = None
    amount: Optional[float] = None
    source: Optional[str] = Field(None, description="数据来源")


class AnalysisRequest(BaseModel):
    """分析请求模型."""
    code: str = Field(..., description="股票代码")
    analysis_type: str = Field(default="trend", description="分析类型: trend, technical, fundamental")
    period: int = Field(default=30, description="分析周期（天数）")


class AnalysisResponse(BaseModel):
    """分析响应模型."""
    code: str
    name: Optional[str] = None
    analysis_type: str
    period: int
    result: Dict[str, Any]
    timestamp: str
    source: Optional[str] = Field(None, description="数据来源")


# 数据源接口抽象类
class DataSource:
    """数据源抽象基类."""
    
    def get_stock_overview(self, code: Optional[str] = None, **kwargs) -> List[Dict[str, Any]]:
        """获取股票概览数据."""
        raise NotImplementedError
    
    def get_stock_history(self, code: str, start_date: Optional[str] = None, 
                         end_date: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """获取股票历史数据."""
        raise NotImplementedError


# MySQL 数据源（主数据源）
class MySQLDataSource(DataSource):
    """MySQL 数据库数据源."""
    
    def __init__(self):
        self.db = MySQLDB(use_pool=True)
        self.source_name = "mysql"
    
    def get_stock_overview(self, code: Optional[str] = None, **kwargs) -> List[Dict[str, Any]]:
        """从 MySQL 获取股票概览."""
        try:
            sql = "SELECT code, name, pe, pe9, pb, change_pct, volume, amount, update_time FROM market_overview WHERE 1=1"
            params: List[Any] = []
            
            if code:
                sql += " AND code = %s"
                params.append(code)
            
            # 添加其他筛选条件
            if kwargs.get("pe_min") is not None:
                sql += " AND pe >= %s"
                params.append(kwargs["pe_min"])
            
            if kwargs.get("pe_max") is not None:
                sql += " AND pe <= %s"
                params.append(kwargs["pe_max"])
            
            if kwargs.get("change_pct_min") is not None:
                sql += " AND change_pct >= %s"
                params.append(kwargs["change_pct_min"])
            
            if kwargs.get("change_pct_max") is not None:
                sql += " AND change_pct <= %s"
                params.append(kwargs["change_pct_max"])
            
            if kwargs.get("order_by"):
                allowed_fields = ["pe", "pe9", "pb", "change_pct", "volume", "amount", "update_time", "code"]
                order_by = kwargs["order_by"]
                if order_by.lower() in allowed_fields:
                    order_dir = "DESC" if kwargs.get("order_desc", False) else "ASC"
                    sql += f" ORDER BY {order_by} {order_dir}"
            
            sql += f" LIMIT {kwargs.get('limit', 100)}"
            
            with self.db.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(sql, params)
                    results = cursor.fetchall()
            
            # 添加数据源标识
            for row in results:
                row["source"] = self.source_name
            
            return results
            
        except Exception as e:
            logger.error(f"MySQL 数据源获取失败: {str(e)}")
            raise
    
    def get_stock_history(self, code: str, start_date: Optional[str] = None,
                         end_date: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """从 MySQL 获取股票历史数据."""
        try:
            sql = "SELECT code, `date`, open, high, low, close, volume, amount FROM stock_history_data WHERE code = %s"
            params: List[Any] = [code]
            
            if start_date:
                sql += " AND `date` >= %s"
                params.append(start_date)
            
            if end_date:
                sql += " AND `date` <= %s"
                params.append(end_date)
            
            sql += " ORDER BY `date` DESC LIMIT %s"
            params.append(limit)
            
            with self.db.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(sql, params)
                    results = cursor.fetchall()
            
            # 添加数据源标识
            for row in results:
                row["source"] = self.source_name
            
            return results
            
        except Exception as e:
            logger.error(f"MySQL 历史数据获取失败: {str(e)}")
            raise


# 东方财富数据源（备用数据源1）
class EastMoneyDataSource(DataSource):
    """东方财富 API 数据源."""
    
    def __init__(self):
        self.source_name = "eastmoney"
        try:
            from stock_collector.providers.eastmoney.api.today_market_overview import (
                get_market_overview_page
            )
            from stock_collector.providers.eastmoney.utils import convert_stock_code_to_market_code
            from stock_collector.core.http_client import HttpClient
            self._get_market_overview = get_market_overview_page
            self._convert_code = convert_stock_code_to_market_code
            self._http_client = HttpClient()
            self._available = True
        except ImportError as e:
            logger.warning(f"东方财富模块导入失败: {str(e)}，将跳过该数据源")
            self._available = False
    
    def get_stock_overview(self, code: Optional[str] = None, **kwargs) -> List[Dict[str, Any]]:
        """从东方财富获取股票概览."""
        if not self._available:
            raise Exception("东方财富数据源不可用")
        
        try:
            # 调用东方财富 API
            page_num = 1
            page_size = kwargs.get("limit", 100)
            
            # 获取市场概览数据
            df = self._get_market_overview(
                page_num=page_num,
                page_size=page_size,
                order="1",  # 排序方式
                sort_field="f22"  # 排序字段
            )
            
            if df is None or df.empty:
                return []
            
            # 转换为标准格式
            results = []
            for _, row in df.iterrows():
                # 使用 pandas 的 notna 函数检查
                import pandas as pd
                
                stock_data = {
                    "code": str(row.get("代码", "")),
                    "name": str(row.get("名称", "")),
                    "pe": float(row.get("市盈率", 0)) if pd.notna(row.get("市盈率")) else None,
                    "pe9": None,  # 东方财富 API 可能不提供 TTM 市盈率
                    "pb": float(row.get("市净率", 0)) if pd.notna(row.get("市净率")) else None,
                    "change_pct": float(row.get("涨跌幅", 0)) if pd.notna(row.get("涨跌幅")) else None,
                    "volume": float(row.get("成交量", 0)) if pd.notna(row.get("成交量")) else None,
                    "amount": float(row.get("成交额", 0)) if pd.notna(row.get("成交额")) else None,
                    "update_time": datetime.now(),
                    "source": self.source_name
                }
                
                # 如果指定了股票代码，进行筛选
                if code:
                    if stock_data["code"] == code or stock_data["code"] == code.replace(".", ""):
                        results.append(stock_data)
                        break
                else:
                    # 应用筛选条件
                    if kwargs.get("pe_max") is not None and stock_data["pe"] is not None:
                        if stock_data["pe"] > kwargs["pe_max"]:
                            continue
                    
                    if kwargs.get("pe_min") is not None and stock_data["pe"] is not None:
                        if stock_data["pe"] < kwargs["pe_min"]:
                            continue
                    
                    if kwargs.get("change_pct_min") is not None and stock_data["change_pct"] is not None:
                        if stock_data["change_pct"] < kwargs["change_pct_min"]:
                            continue
                    
                    if kwargs.get("change_pct_max") is not None and stock_data["change_pct"] is not None:
                        if stock_data["change_pct"] > kwargs["change_pct_max"]:
                            continue
                    
                    results.append(stock_data)
            
            # 排序
            if kwargs.get("order_by") and results:
                order_field = kwargs["order_by"]
                reverse = kwargs.get("order_desc", False)
                
                if order_field in ["pe", "pb", "change_pct", "volume", "amount"]:
                    results.sort(
                        key=lambda x: x.get(order_field) or 0,
                        reverse=reverse
                    )
            
            # 限制数量
            limit = kwargs.get("limit", 100)
            results = results[:limit]
            
            logger.info(f"从东方财富获取 {len(results)} 条股票概览数据")
            return results
            
        except Exception as e:
            logger.error(f"东方财富数据源获取失败: {str(e)}", exc_info=True)
            raise
    
    def get_stock_history(self, code: str, start_date: Optional[str] = None,
                         end_date: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """从东方财富获取股票历史数据."""
        if not self._available:
            raise Exception("东方财富数据源不可用")
        
        try:
            # TODO: 实现东方财富历史K线数据获取
            # 可以使用项目中的其他 API 模块，如 daily_market_trends
            logger.warning("东方财富历史数据源暂未完全实现，返回空数据")
            return []
            
        except Exception as e:
            logger.error(f"东方财富历史数据获取失败: {str(e)}")
            raise


# 数据源管理器（支持自动切换）
class DataSourceManager:
    """数据源管理器，支持多数据源和自动切换."""
    
    def __init__(self):
        self.sources: List[DataSource] = [
            MySQLDataSource(),  # 主数据源
            EastMoneyDataSource(),  # 备用数据源1
            # 可以添加更多备用数据源
        ]
    
    def get_stock_overview(self, code: Optional[str] = None, **kwargs) -> List[Dict[str, Any]]:
        """获取股票概览，自动切换数据源."""
        last_error = None
        
        for source in self.sources:
            try:
                logger.info(f"尝试从 {source.source_name} 获取数据...")
                results = source.get_stock_overview(code, **kwargs)
                
                if results:
                    logger.info(f"✓ 从 {source.source_name} 成功获取 {len(results)} 条数据")
                    return results
                else:
                    logger.warning(f"⚠ {source.source_name} 返回空数据，尝试下一个数据源")
                    
            except Exception as e:
                last_error = e
                logger.warning(f"✗ {source.source_name} 获取失败: {str(e)}，尝试下一个数据源")
                continue
        
        # 所有数据源都失败
        if last_error:
            raise HTTPException(
                status_code=503,
                detail=f"所有数据源都无法获取数据。最后错误: {str(last_error)}"
            )
        else:
            raise HTTPException(
                status_code=404,
                detail="未找到数据"
            )
    
    def get_stock_history(self, code: str, start_date: Optional[str] = None,
                         end_date: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """获取股票历史数据，自动切换数据源."""
        last_error = None
        
        for source in self.sources:
            try:
                logger.info(f"尝试从 {source.source_name} 获取历史数据...")
                results = source.get_stock_history(code, start_date, end_date, limit)
                
                if results:
                    logger.info(f"✓ 从 {source.source_name} 成功获取 {len(results)} 条历史数据")
                    return results
                else:
                    logger.warning(f"⚠ {source.source_name} 返回空历史数据，尝试下一个数据源")
                    
            except Exception as e:
                last_error = e
                logger.warning(f"✗ {source.source_name} 历史数据获取失败: {str(e)}，尝试下一个数据源")
                continue
        
        # 所有数据源都失败
        if last_error:
            raise HTTPException(
                status_code=503,
                detail=f"所有数据源都无法获取历史数据。最后错误: {str(last_error)}"
            )
        else:
            raise HTTPException(
                status_code=404,
                detail=f"股票 {code} 的历史数据不存在"
            )


# 初始化数据源管理器
data_source_manager = DataSourceManager()


@app.get("/", tags=["Root"])
async def root():
    """API 根路径."""
    return {
        "message": "Stock Data API (Multi-Source with Fallback)",
        "version": "2.0.0",
        "features": [
            "Multi-source data support",
            "Automatic fallback",
            "MySQL (primary)",
            "EastMoney (fallback)",
        ],
        "endpoints": {
            "overview": "/api/stocks/overview",
            "history": "/api/stocks/history",
            "analyze": "/api/stocks/analyze",
            "health": "/api/health"
        }
    }


@app.get("/api/health", tags=["Health"])
async def health_check():
    """健康检查."""
    sources_status = {}
    
    for source in data_source_manager.sources:
        try:
            # 简单测试数据源是否可用
            if hasattr(source, 'db'):
                with source.db.get_connection() as conn:
                    with conn.cursor() as cursor:
                        cursor.execute("SELECT 1")
            sources_status[source.source_name] = "available"
        except Exception as e:
            sources_status[source.source_name] = f"unavailable: {str(e)}"
    
    return {
        "status": "healthy",
        "sources": sources_status,
        "timestamp": datetime.now().isoformat()
    }


@app.get("/api/stocks/overview", tags=["Stocks"], response_model=List[StockOverviewResponse])
async def get_stock_overview(
    code: Optional[str] = Query(None, description="股票代码"),
    pe_min: Optional[float] = Query(None, description="最小市盈率"),
    pe_max: Optional[float] = Query(None, description="最大市盈率"),
    change_pct_min: Optional[float] = Query(None, description="最小涨跌幅"),
    change_pct_max: Optional[float] = Query(None, description="最大涨跌幅"),
    order_by: Optional[str] = Query(None, description="排序字段"),
    order_desc: bool = Query(False, description="是否降序"),
    limit: int = Query(100, ge=1, le=1000, description="返回记录数")
):
    """获取股票市场概览数据（支持多数据源自动切换）."""
    try:
        kwargs = {
            "pe_min": pe_min,
            "pe_max": pe_max,
            "change_pct_min": change_pct_min,
            "change_pct_max": change_pct_max,
            "order_by": order_by,
            "order_desc": order_desc,
            "limit": limit
        }
        
        results = data_source_manager.get_stock_overview(code, **kwargs)
        
        # 转换为响应模型
        stocks = []
        for row in results:
            stocks.append(StockOverviewResponse(
                code=row.get("code", ""),
                name=row.get("name"),
                pe=float(row["pe"]) if row.get("pe") is not None else None,
                pe9=float(row["pe9"]) if row.get("pe9") is not None else None,
                pb=float(row["pb"]) if row.get("pb") is not None else None,
                change_pct=float(row["change_pct"]) if row.get("change_pct") is not None else None,
                volume=float(row["volume"]) if row.get("volume") is not None else None,
                amount=float(row["amount"]) if row.get("amount") is not None else None,
                update_time=row.get("update_time").isoformat() if row.get("update_time") else None,
                source=row.get("source", "unknown")
            ))
        
        logger.info(f"查询股票概览: code={code}, 返回{len(stocks)}条记录")
        return stocks
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"查询股票概览失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@app.get("/api/stocks/history", tags=["Stocks"], response_model=List[StockHistoryResponse])
async def get_stock_history(
    code: str = Query(..., description="股票代码"),
    start_date: Optional[str] = Query(None, description="开始日期 (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="结束日期 (YYYY-MM-DD)"),
    limit: int = Query(100, ge=1, le=1000, description="返回记录数")
):
    """获取股票历史K线数据（支持多数据源自动切换）."""
    try:
        # 验证日期格式
        if start_date:
            try:
                datetime.strptime(start_date, "%Y-%m-%d")
            except ValueError:
                raise HTTPException(status_code=400, detail=f"开始日期格式错误: {start_date}")
        
        if end_date:
            try:
                datetime.strptime(end_date, "%Y-%m-%d")
            except ValueError:
                raise HTTPException(status_code=400, detail=f"结束日期格式错误: {end_date}")
        
        if start_date and end_date and start_date > end_date:
            raise HTTPException(status_code=400, detail="开始日期不能晚于结束日期")
        
        results = data_source_manager.get_stock_history(code, start_date, end_date, limit)
        
        # 转换为响应模型
        history = []
        for row in results:
            history.append(StockHistoryResponse(
                code=row.get("code", ""),
                date=str(row.get("date", "")),
                open=float(row["open"]) if row.get("open") is not None else None,
                high=float(row["high"]) if row.get("high") is not None else None,
                low=float(row["low"]) if row.get("low") is not None else None,
                close=float(row["close"]) if row.get("close") is not None else None,
                volume=float(row["volume"]) if row.get("volume") is not None else None,
                amount=float(row["amount"]) if row.get("amount") is not None else None,
                source=row.get("source", "unknown")
            ))
        
        logger.info(f"查询股票历史数据: code={code}, 返回{len(history)}条记录")
        return history
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"查询股票历史数据失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@app.post("/api/stocks/analyze", tags=["Stocks"], response_model=AnalysisResponse)
async def analyze_stock(request: AnalysisRequest):
    """分析股票数据（支持多数据源）."""
    try:
        code = request.code
        analysis_type = request.analysis_type
        period = request.period
        
        # 计算日期范围
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=period)
        
        # 获取历史数据（使用数据源管理器）
        history_data = data_source_manager.get_stock_history(
            code, 
            start_date=str(start_date), 
            end_date=str(end_date),
            limit=period + 10
        )
        
        if not history_data:
            raise HTTPException(status_code=404, detail=f"股票 {code} 在指定时间段内没有历史数据")
        
        # 获取数据源
        data_source = history_data[0].get("source", "unknown") if history_data else "unknown"
        
        # 获取股票基本信息（尝试从概览数据获取）
        overview_data = None
        try:
            overview_results = data_source_manager.get_stock_overview(code, limit=1)
            if overview_results:
                overview_data = overview_results[0]
        except Exception:
            pass
        
        # 执行分析（复用原有分析逻辑）
        result: Dict[str, Any] = {}
        
        if analysis_type == "trend":
            closes = [float(h["close"]) for h in history_data if h.get("close") is not None]
            if closes:
                first_price = closes[0]
                last_price = closes[-1]
                change_pct = ((last_price - first_price) / first_price * 100) if first_price > 0 else 0
                
                ma5 = sum(closes[-5:]) / min(5, len(closes)) if len(closes) >= 5 else None
                ma20 = sum(closes[-20:]) / min(20, len(closes)) if len(closes) >= 20 else None
                
                result = {
                    "trend": "上涨" if change_pct > 0 else "下跌",
                    "change_pct": round(change_pct, 2),
                    "first_price": round(first_price, 2),
                    "last_price": round(last_price, 2),
                    "ma5": round(ma5, 2) if ma5 else None,
                    "ma20": round(ma20, 2) if ma20 else None,
                    "data_points": len(history_data)
                }
        
        elif analysis_type == "technical":
            closes = [float(h["close"]) for h in history_data if h.get("close") is not None]
            volumes = [float(h["volume"]) for h in history_data if h.get("volume") is not None]
            
            if closes:
                result = {
                    "current_price": round(closes[-1], 2),
                    "highest_price": round(max(closes), 2),
                    "lowest_price": round(min(closes), 2),
                    "price_range": round(max(closes) - min(closes), 2),
                    "avg_volume": round(sum(volumes) / len(volumes), 2) if volumes else None,
                    "data_points": len(history_data)
                }
        
        elif analysis_type == "fundamental":
            if overview_data:
                result = {
                    "pe": float(overview_data["pe"]) if overview_data.get("pe") else None,
                    "pe9": float(overview_data["pe9"]) if overview_data.get("pe9") else None,
                    "pb": float(overview_data["pb"]) if overview_data.get("pb") else None,
                    "name": overview_data.get("name")
                }
            else:
                result = {"message": "未找到基本面数据"}
        
        else:
            raise HTTPException(status_code=400, detail=f"不支持的分析类型: {analysis_type}")
        
        response = AnalysisResponse(
            code=code,
            name=overview_data.get("name") if overview_data else None,
            analysis_type=analysis_type,
            period=period,
            result=result,
            timestamp=datetime.now().isoformat(),
            source=data_source
        )
        
        logger.info(f"股票分析完成: code={code}, type={analysis_type}, source={data_source}")
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"股票分析失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"分析失败: {str(e)}")


def main():
    """启动 API 服务."""
    if not FASTAPI_AVAILABLE:
        logger.error("FastAPI 未安装，请运行: pip install fastapi uvicorn")
        return 1
    
    logger.info("启动股票数据 API 服务（多数据源版本）...")
    logger.info("API 文档: http://localhost:8000/docs")
    logger.info("健康检查: http://localhost:8000/api/health")
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
