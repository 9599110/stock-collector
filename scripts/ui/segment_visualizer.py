#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票分段强弱数据可视化界面

功能：
1. 读取股票日志文件（如 ./600977.log）
2. 调用现有分析工具获取分段数据
3. 用图形界面展示分段强弱、价格走势、资金流向等

用法:
    python scripts/ui/segment_visualizer.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, List, Optional, Any
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
import numpy as np
from datetime import datetime

# 设置matplotlib中文字体
plt.rcParams['font.sans-serif'] = ['Arial Unicode MS', 'SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from stock_collector.utils.script_utils import setup_project_path
setup_project_path()

from scripts.analyze.per_second_flow_segments import PerSecondFlowAnalyzer


class SegmentVisualizer:
    """分段数据可视化器"""
    
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("股票分段强弱数据可视化")
        self.root.geometry("1400x900")
        
        self.analysis_result: Optional[Dict[str, Any]] = None
        self.current_market = 0  # 0=创业板/科创板，1=主板
        
        self._create_widgets()
        
    def _create_widgets(self):
        """创建界面组件"""
        # 顶部控制面板
        control_frame = ttk.Frame(self.root, padding="10")
        control_frame.pack(fill=tk.X)
        
        # 文件选择
        ttk.Label(control_frame, text="日志文件:").grid(row=0, column=0, padx=5, sticky=tk.W)
        self.file_path_var = tk.StringVar()
        ttk.Entry(control_frame, textvariable=self.file_path_var, width=50).grid(row=0, column=1, padx=5)
        ttk.Button(control_frame, text="选择文件", command=self._select_file).grid(row=0, column=2, padx=5)
        
        # 市场选择
        ttk.Label(control_frame, text="市场类型:").grid(row=0, column=3, padx=5, sticky=tk.W)
        self.market_var = tk.IntVar(value=0)
        ttk.Radiobutton(control_frame, text="创业板/科创板", variable=self.market_var, value=0).grid(row=0, column=4, padx=5)
        ttk.Radiobutton(control_frame, text="主板", variable=self.market_var, value=1).grid(row=0, column=5, padx=5)
        
        # 分析按钮
        ttk.Button(control_frame, text="开始分析", command=self._analyze_file).grid(row=0, column=6, padx=10)
        
        # 创建Notebook用于多标签页
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 创建各个标签页
        self._create_overview_tab()
        self._create_segment_strength_tab()
        self._create_price_flow_tab()
        self._create_segment_details_tab()
        
    def _create_overview_tab(self):
        """创建概览标签页"""
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text="概览")
        
        # 创建概览信息显示区域
        self.overview_text = tk.Text(frame, wrap=tk.WORD, font=("Consolas", 10))
        self.overview_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        scrollbar = ttk.Scrollbar(frame, command=self.overview_text.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.overview_text.config(yscrollcommand=scrollbar.set)
        
    def _create_segment_strength_tab(self):
        """创建分段强弱标签页"""
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text="分段强弱")
        
        # 创建matplotlib图表
        self.strength_fig = Figure(figsize=(12, 6), dpi=100)
        self.strength_ax = self.strength_fig.add_subplot(111)
        
        self.strength_canvas = FigureCanvasTkAgg(self.strength_fig, frame)
        self.strength_canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        
        toolbar = NavigationToolbar2Tk(self.strength_canvas, frame)
        toolbar.update()
        
    def _create_price_flow_tab(self):
        """创建价格和资金流向标签页"""
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text="价格与资金流向")
        
        # 创建双Y轴图表
        self.price_flow_fig = Figure(figsize=(12, 6), dpi=100)
        self.price_flow_ax1 = self.price_flow_fig.add_subplot(111)
        self.price_flow_ax2 = self.price_flow_ax1.twinx()
        
        self.price_flow_canvas = FigureCanvasTkAgg(self.price_flow_fig, frame)
        self.price_flow_canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        
        toolbar = NavigationToolbar2Tk(self.price_flow_canvas, frame)
        toolbar.update()
        
    def _create_segment_details_tab(self):
        """创建分段详情标签页"""
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text="分段详情")
        
        # 创建Treeview显示分段列表
        columns = ("ID", "方向", "时间范围", "持续时间", "价格变化", "净流入", "评分")
        self.details_tree = ttk.Treeview(frame, columns=columns, show="headings", height=20)
        
        for col in columns:
            self.details_tree.heading(col, text=col)
            self.details_tree.column(col, width=120, anchor=tk.CENTER)
        
        # 添加滚动条
        scrollbar_y = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=self.details_tree.yview)
        scrollbar_x = ttk.Scrollbar(frame, orient=tk.HORIZONTAL, command=self.details_tree.xview)
        self.details_tree.configure(yscrollcommand=scrollbar_y.set, xscrollcommand=scrollbar_x.set)
        
        self.details_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar_y.pack(side=tk.RIGHT, fill=tk.Y)
        scrollbar_x.pack(side=tk.BOTTOM, fill=tk.X)
        
        # 绑定双击事件查看详情
        self.details_tree.bind("<Double-1>", self._show_segment_detail)
        
    def _select_file(self):
        """选择日志文件"""
        file_path = filedialog.askopenfilename(
            title="选择股票日志文件",
            filetypes=[("JSON文件", "*.log"), ("所有文件", "*.*")]
        )
        if file_path:
            self.file_path_var.set(file_path)
            
    def _analyze_file(self):
        """分析选定的文件"""
        file_path = self.file_path_var.get()
        if not file_path or not Path(file_path).exists():
            messagebox.showerror("错误", "请选择有效的日志文件")
            return
            
        try:
            self.current_market = self.market_var.get()
            
            # 调用分析工具
            analyzer = PerSecondFlowAnalyzer()
            self.analysis_result = analyzer.analyze(file_path)
            
            # 更新各个标签页
            self._update_overview()
            self._update_segment_strength()
            self._update_price_flow()
            self._update_segment_details()
            
            messagebox.showinfo("成功", "分析完成！")
            
        except Exception as e:
            messagebox.showerror("错误", f"分析失败: {str(e)}")
            import traceback
            traceback.print_exc()
            
    def _update_overview(self):
        """更新概览标签页"""
        if not self.analysis_result:
            return
            
        result = self.analysis_result
        macro = result.get('macro_analysis', {})
        overall = macro.get('overall_statistics', {})
        
        text = f"""
{'='*80}
股票代码: {result['code']}
{'='*80}

【整体统计】
  总交易秒数: {result['total_seconds']}秒
  识别分段数: {result['total_segments']}个
  流入分段: {result['inflow_segments']}个
  流出分段: {result['outflow_segments']}个

【整体资金流向】
  整体净流入: {self._format_number(overall.get('total_net_flow', 0))}手
  整体净流入比例: {overall.get('overall_net_flow_ratio', 0):+.2f}%
  总成交量: {self._format_number(overall.get('total_volume', 0))}手

【价格走势】
  前收盘价: {result['pre_price']:.2f}元
  当前价格: {overall.get('current_price', 0):.2f}元
  最高价: {overall.get('max_price', 0):.2f}元
  最低价: {overall.get('min_price', 0):.2f}元
  涨跌幅: {overall.get('price_change_pct', 0):+.2f}%
  振幅: {overall.get('price_amplitude', 0):.2f}%

【主力操作模式】
"""
        
        patterns = macro.get('pattern_statistics', {})
        pattern_names = {
            'accumulation': '建仓',
            'shakeout': '洗盘',
            'pullup': '拉升',
            'consolidation': '整理'
        }
        
        for pattern_key, pattern_name in pattern_names.items():
            count = patterns.get(pattern_key, 0)
            if count > 0:
                text += f"  {pattern_name}: {count}个分段\n"
        
        # 投资建议
        advice = macro.get('investment_advice', {})
        if advice:
            text += f"""
【综合投资建议】
  综合评级: {advice.get('rating', 'N/A')} (评分: {advice.get('score', 0):.1f}/100)
  风险等级: {advice.get('risk_level', 'N/A')}
  操作建议: {advice.get('recommendation', 'N/A')}
"""
        
        self.overview_text.delete(1.0, tk.END)
        self.overview_text.insert(1.0, text)
        
    def _update_segment_strength(self):
        """更新分段强弱图表"""
        if not self.analysis_result:
            return
            
        segments = self.analysis_result.get('segments', [])
        if not segments:
            return
            
        self.strength_ax.clear()
        
        # 提取数据
        segment_ids = []
        scores = []
        net_flows = []
        colors = []
        
        for item in segments:
            segment = item['segment']
            quality = item['quality']
            
            segment_ids.append(segment.segment_id)
            scores.append(quality['score'])
            net_flows.append(segment.net_flow)
            
            # 根据方向设置颜色
            if segment.direction == 'inflow':
                colors.append('green' if quality['score'] >= 60 else 'lightgreen')
            else:
                colors.append('red' if quality['score'] >= 60 else 'lightcoral')
        
        # 创建柱状图
        x = np.arange(len(segment_ids))
        width = 0.6
        
        bars = self.strength_ax.bar(x, scores, width, color=colors, alpha=0.7, edgecolor='black')
        
        # 添加数值标签
        for i, (bar, score) in enumerate(zip(bars, scores)):
            height = bar.get_height()
            self.strength_ax.text(bar.get_x() + bar.get_width()/2., height,
                                f'{score:.1f}',
                                ha='center', va='bottom', fontsize=8)
        
        self.strength_ax.set_xlabel('分段ID', fontsize=12)
        self.strength_ax.set_ylabel('评分', fontsize=12)
        self.strength_ax.set_title('分段强弱评分分布', fontsize=14, fontweight='bold')
        self.strength_ax.set_xticks(x)
        self.strength_ax.set_xticklabels(segment_ids, rotation=45, ha='right')
        self.strength_ax.grid(True, alpha=0.3)
        self.strength_ax.set_ylim(0, 100)
        
        # 添加图例
        from matplotlib.patches import Patch
        legend_elements = [
            Patch(facecolor='green', alpha=0.7, label='流入段(强)'),
            Patch(facecolor='lightgreen', alpha=0.7, label='流入段(弱)'),
            Patch(facecolor='red', alpha=0.7, label='流出段(强)'),
            Patch(facecolor='lightcoral', alpha=0.7, label='流出段(弱)')
        ]
        self.strength_ax.legend(handles=legend_elements, loc='upper right')
        
        self.strength_fig.tight_layout()
        self.strength_canvas.draw()
        
    def _update_price_flow(self):
        """更新价格和资金流向图表"""
        if not self.analysis_result:
            return
            
        segments = self.analysis_result.get('segments', [])
        if not segments:
            return
            
        self.price_flow_ax1.clear()
        self.price_flow_ax2.clear()
        
        # 提取数据
        segment_ids = []
        prices = []
        net_flows = []
        times = []
        
        for item in segments:
            segment = item['segment']
            segment_ids.append(segment.segment_id)
            prices.append(segment.end_price)
            net_flows.append(segment.net_flow)
            
            # 转换时间为数值（用于x轴）
            try:
                time_obj = datetime.strptime(segment.end_time, "%H:%M:%S")
                time_float = time_obj.hour * 3600 + time_obj.minute * 60 + time_obj.second
                times.append(time_float)
            except:
                times.append(len(times))
        
        # 绘制价格走势（左Y轴）
        color1 = 'tab:blue'
        self.price_flow_ax1.set_xlabel('时间', fontsize=12)
        self.price_flow_ax1.set_ylabel('价格 (元)', color=color1, fontsize=12)
        line1 = self.price_flow_ax1.plot(times, prices, color=color1, marker='o', 
                                         linewidth=2, markersize=4, label='价格')
        self.price_flow_ax1.tick_params(axis='y', labelcolor=color1)
        self.price_flow_ax1.grid(True, alpha=0.3)
        
        # 绘制资金流向（右Y轴）
        color2 = 'tab:green'
        self.price_flow_ax2.set_ylabel('净流入 (手)', color=color2, fontsize=12)
        bars = self.price_flow_ax2.bar(times, net_flows, width=30, alpha=0.5, 
                                       color=color2, label='净流入')
        self.price_flow_ax2.tick_params(axis='y', labelcolor=color2)
        
        # 格式化x轴时间显示
        def format_time(seconds):
            h = int(seconds // 3600)
            m = int((seconds % 3600) // 60)
            s = int(seconds % 60)
            return f"{h:02d}:{m:02d}:{s:02d}"
        
        # 设置x轴标签
        if times:
            step = max(1, len(times) // 10)
            tick_positions = times[::step]
            tick_labels = [format_time(t) for t in tick_positions]
            self.price_flow_ax1.set_xticks(tick_positions)
            self.price_flow_ax1.set_xticklabels(tick_labels, rotation=45, ha='right')
        
        self.price_flow_ax1.set_title('价格走势与资金流向', fontsize=14, fontweight='bold')
        
        # 添加图例
        lines1, labels1 = self.price_flow_ax1.get_legend_handles_labels()
        lines2, labels2 = self.price_flow_ax2.get_legend_handles_labels()
        self.price_flow_ax1.legend(lines1 + lines2, labels1 + labels2, loc='upper left')
        
        self.price_flow_fig.tight_layout()
        self.price_flow_canvas.draw()
        
    def _update_segment_details(self):
        """更新分段详情列表"""
        if not self.analysis_result:
            return
            
        # 清空现有数据
        for item in self.details_tree.get_children():
            self.details_tree.delete(item)
            
        segments = self.analysis_result.get('segments', [])
        
        for item in segments:
            segment = item['segment']
            quality = item['quality']
            
            direction = "流入" if segment.direction == 'inflow' else "流出"
            time_range = f"{segment.start_time} ~ {segment.end_time}"
            duration = f"{segment.duration_seconds}秒"
            price_change = f"{segment.price_change:+.3f}元 ({segment.price_change_pct:+.2f}%)"
            net_flow = f"{self._format_number(segment.net_flow)}手"
            score = f"{quality['score']:.1f}"
            
            self.details_tree.insert("", tk.END, values=(
                segment.segment_id,
                direction,
                time_range,
                duration,
                price_change,
                net_flow,
                score
            ))
            
    def _show_segment_detail(self, event):
        """显示分段详情"""
        selection = self.details_tree.selection()
        if not selection:
            return
            
        item = self.details_tree.item(selection[0])
        segment_id = int(item['values'][0])
        
        # 查找对应的分段
        segments = self.analysis_result.get('segments', [])
        for item in segments:
            if item['segment'].segment_id == segment_id:
                segment = item['segment']
                quality = item['quality']
                
                detail_text = f"""
分段 #{segment.segment_id} 详细信息
{'='*60}

方向: {'流入' if segment.direction == 'inflow' else '流出'}
时间范围: {segment.start_time} ~ {segment.end_time} ({segment.duration_seconds}秒)

价格信息:
  起始价格: {segment.start_price:.2f}元
  结束价格: {segment.end_price:.2f}元
  最低价格: {segment.min_price:.2f}元
  最高价格: {segment.max_price:.2f}元
  价格跨度: {segment.price_span:.3f}元
  价格变化: {segment.price_change:+.3f}元 ({segment.price_change_pct:+.2f}%)

成交量信息:
  总成交量: {self._format_number(segment.total_volume)}手
  买入量: {self._format_number(segment.buy_volume)}手
  卖出量: {self._format_number(segment.sell_volume)}手
  净流入: {self._format_number(segment.net_flow)}手

速度指标:
  成交量速度: {segment.volume_speed:.1f}手/秒
  资金流向速度: {segment.flow_speed:.1f}手/秒
  价格变化速度: {segment.price_speed:.4f}元/秒

强度指标:
  资金流向强度: {segment.flow_intensity:.2%}
  价格强度: {segment.price_intensity:.6f}

质量评估:
  综合评分: {quality['score']:.1f}/100
  速度等级: {quality['speed_level']}
  价格跨度等级: {quality['span_level']}
  强度等级: {quality['intensity_level']}
  建议: {quality['recommendation']}
"""
                
                # 创建新窗口显示详情
                detail_window = tk.Toplevel(self.root)
                detail_window.title(f"分段 #{segment_id} 详情")
                detail_window.geometry("600x500")
                
                text_widget = tk.Text(detail_window, wrap=tk.WORD, font=("Consolas", 10))
                text_widget.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
                text_widget.insert(1.0, detail_text)
                text_widget.config(state=tk.DISABLED)
                
                break
                
    def _format_number(self, num: float) -> str:
        """格式化数字显示"""
        if abs(num) >= 10000:
            return f"{num/10000:.2f}万"
        else:
            return f"{num:.0f}"


def main():
    """主函数"""
    root = tk.Tk()
    app = SegmentVisualizer(root)
    root.mainloop()


if __name__ == '__main__':
    main()

