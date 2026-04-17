#!/usr/bin/env python3
"""股票数据 API 服务，供 OpenClaw 调用.

提供 REST API 接口，让 OpenClaw 可以访问 MySQL 中的股票数据进行股票分析。
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path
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

logger = get_logger(__name__)

# 创建 FastAPI 应用
if FASTAPI_AVAILABLE:
    app = FastAPI(
        title="Stock Data API",
        description="股票数据 API 服务，供 OpenClaw 调用进行股票分析",
        version="1.0.0"
    )
    
    # 配置 CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # 生产环境应限制具体域名
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # 初始化数据库连接
    db = MySQLDB(use_pool=True)


# Pydantic 模型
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


class StockSearchResponse(BaseModel):
    """股票搜索响应模型."""

    code: str
    name: Optional[str] = None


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


@app.get("/", tags=["Root"])
async def root():
    """API 根路径."""
    return {
        "message": "Stock Data API for OpenClaw",
        "version": "1.0.0",
        "endpoints": {
            "overview": "/api/stocks/overview",
            "history": "/api/stocks/history",
            "search": "/api/stocks/search",
            "analyze": "/api/stocks/analyze",
            "health": "/api/health"
        }
    }


@app.get("/api/health", tags=["Health"])
async def health_check():
    """健康检查."""
    try:
        # 测试数据库连接
        with db.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        
        return {
            "status": "healthy",
            "database": "connected",
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        logger.error(f"健康检查失败: {str(e)}")
        raise HTTPException(status_code=503, detail=f"数据库连接失败: {str(e)}")


@app.get("/api/stocks/overview", tags=["Stocks"], response_model=List[StockOverviewResponse])
async def get_stock_overview(
    code: Optional[str] = Query(None, description="股票代码"),
    pe_min: Optional[float] = Query(None, description="最小市盈率"),
    pe_max: Optional[float] = Query(None, description="最大市盈率"),
    change_pct_min: Optional[float] = Query(None, description="最小涨跌幅"),
    change_pct_max: Optional[float] = Query(None, description="最大涨跌幅"),
    order_by: Optional[str] = Query(None, description="排序字段，如: pe, change_pct"),
    order_desc: bool = Query(False, description="是否降序排列"),
    limit: int = Query(100, ge=1, le=1000, description="返回记录数")
):
    """获取股票市场概览数据.
    
    支持按市盈率、涨跌幅等条件筛选和排序。
    """
    try:
        # 构建 SQL 查询
        sql = "SELECT code, name, pe, pe9, pb, change_pct, volume, amount, update_time FROM market_overview WHERE 1=1"
        params: List[Any] = []
        
        if code:
            sql += " AND code = %s"
            params.append(code)
        
        if pe_min is not None:
            sql += " AND pe >= %s"
            params.append(pe_min)
        
        if pe_max is not None:
            sql += " AND pe <= %s"
            params.append(pe_max)
        
        if change_pct_min is not None:
            sql += " AND change_pct >= %s"
            params.append(change_pct_min)
        
        if change_pct_max is not None:
            sql += " AND change_pct <= %s"
            params.append(change_pct_max)
        
        if order_by:
            # 验证 order_by 字段，防止 SQL 注入
            allowed_order_fields = ["pe", "pe9", "pb", "change_pct", "volume", "amount", "update_time", "code"]
            if order_by.lower() not in allowed_order_fields:
                raise HTTPException(
                    status_code=400,
                    detail=f"不支持的排序字段: {order_by}。支持的字段: {', '.join(allowed_order_fields)}"
                )
            order_dir = "DESC" if order_desc else "ASC"
            sql += f" ORDER BY {order_by} {order_dir}"
        
        sql += f" LIMIT {limit}"
        
        # 执行查询
        with db.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql, params)
                results = cursor.fetchall()
        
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
                update_time=row.get("update_time").isoformat() if row.get("update_time") else None
            ))
        
        # 构建查询条件日志
        query_params = {
            "code": code,
            "pe_min": pe_min,
            "pe_max": pe_max,
            "change_pct_min": change_pct_min,
            "change_pct_max": change_pct_max,
            "order_by": order_by,
            "limit": limit
        }
        logger.info(f"查询股票概览: 条件={query_params}, 返回{len(stocks)}条记录")
        return stocks
        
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
    """获取股票历史K线数据."""
    try:
        # 验证日期格式
        if start_date:
            try:
                datetime.strptime(start_date, "%Y-%m-%d")
            except ValueError:
                raise HTTPException(status_code=400, detail=f"开始日期格式错误，应为 YYYY-MM-DD: {start_date}")
        
        if end_date:
            try:
                datetime.strptime(end_date, "%Y-%m-%d")
            except ValueError:
                raise HTTPException(status_code=400, detail=f"结束日期格式错误，应为 YYYY-MM-DD: {end_date}")
        
        # 验证日期范围
        if start_date and end_date:
            if start_date > end_date:
                raise HTTPException(status_code=400, detail="开始日期不能晚于结束日期")
        
        # 构建 SQL 查询（date 为 MySQL 保留字，需用反引号）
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
        
        # 执行查询
        with db.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql, params)
                results = cursor.fetchall()
        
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
                amount=float(row["amount"]) if row.get("amount") is not None else None
            ))
        
        logger.info(f"查询股票历史数据: code={code}, 返回{len(history)}条记录")
        return history
        
    except Exception as e:
        logger.error(f"查询股票历史数据失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@app.get(
    "/api/stocks/search",
    tags=["Stocks"],
    response_model=List[StockSearchResponse],
)
async def search_stocks(
    q: str = Query(..., min_length=1, description="搜索关键词（股票代码或名称片段）"),
    limit: int = Query(20, ge=1, le=200, description="返回记录数"),
):
    """搜索股票代码/名称（给 OpenClaw 选股用）."""
    try:
        query = q.strip()
        if not query:
            return []

        # 优先 stock_instrument（若存在），否则回退 market_overview
        # 用参数化 LIKE，避免注入；code 优先精确/前缀匹配能更快命中
        with db.get_connection() as conn:
            with conn.cursor() as cursor:
                try:
                    sql = (
                        "SELECT code, name "
                        "FROM stock_instrument "
                        "WHERE code LIKE %s OR name LIKE %s "
                        "ORDER BY (code = %s) DESC, (code LIKE %s) DESC, code ASC "
                        "LIMIT %s"
                    )
                    params = [f"%{query}%", f"%{query}%", query, f"{query}%", limit]
                    cursor.execute(sql, params)
                    rows = cursor.fetchall()
                except Exception:
                    sql = (
                        "SELECT code, MIN(name) AS name "
                        "FROM market_overview "
                        "WHERE code LIKE %s OR name LIKE %s "
                        "GROUP BY code "
                        "ORDER BY (code = %s) DESC, (code LIKE %s) DESC, code ASC "
                        "LIMIT %s"
                    )
                    params = [f"%{query}%", f"%{query}%", query, f"{query}%", limit]
                    cursor.execute(sql, params)
                    rows = cursor.fetchall()

        results: List[StockSearchResponse] = [
            StockSearchResponse(code=row.get("code", ""), name=row.get("name"))
            for row in (rows or [])
        ]
        logger.info(f"搜索股票: q={query}, 返回{len(results)}条记录")
        return results

    except Exception as e:
        logger.error(f"搜索股票失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"搜索失败: {str(e)}")


@app.post("/api/stocks/analyze", tags=["Stocks"], response_model=AnalysisResponse)
async def analyze_stock(request: AnalysisRequest):
    """分析股票数据.
    
    支持趋势分析、技术分析、基本面分析等。
    """
    try:
        code = request.code
        analysis_type = request.analysis_type
        period = request.period
        
        # 计算日期范围
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=period)
        
        # 获取历史数据
        sql = """
            SELECT `date`, open, high, low, close, volume, amount
            FROM stock_history_data
            WHERE code = %s AND `date` >= %s AND `date` <= %s
            ORDER BY `date` ASC
        """
        
        with db.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql, (code, start_date, end_date))
                history_data = cursor.fetchall()
                
                # 获取股票基本信息
                cursor.execute(
                    "SELECT name, pe, pe9, pb FROM market_overview WHERE code = %s LIMIT 1",
                    (code,)
                )
                overview = cursor.fetchone()
        
        if not history_data:
            raise HTTPException(status_code=404, detail=f"股票 {code} 在指定时间段内没有历史数据")
        
        # 执行分析
        result: Dict[str, Any] = {}
        
        if analysis_type == "trend":
            # 趋势分析
            closes = [float(row["close"]) for row in history_data if row.get("close") is not None]
            if closes:
                first_price = closes[0]
                last_price = closes[-1]
                change_pct = ((last_price - first_price) / first_price * 100) if first_price > 0 else 0
                
                # 计算移动平均线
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
            # 技术分析
            closes = [float(row["close"]) for row in history_data if row.get("close") is not None]
            volumes = [float(row["volume"]) for row in history_data if row.get("volume") is not None]
            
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
            # 基本面分析
            if overview:
                result = {
                    "pe": float(overview["pe"]) if overview.get("pe") else None,
                    "pe9": float(overview["pe9"]) if overview.get("pe9") else None,
                    "pb": float(overview["pb"]) if overview.get("pb") else None,
                    "name": overview.get("name")
                }
            else:
                result = {"message": "未找到基本面数据"}
        
        else:
            raise HTTPException(status_code=400, detail=f"不支持的分析类型: {analysis_type}")
        
        response = AnalysisResponse(
            code=code,
            name=overview.get("name") if overview else None,
            analysis_type=analysis_type,
            period=period,
            result=result,
            timestamp=datetime.now().isoformat()
        )
        
        logger.info(f"股票分析完成: code={code}, type={analysis_type}, period={period}")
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
    
    logger.info("启动股票数据 API 服务...")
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

