#!/bin/bash
# 启动股票分段强弱数据可视化界面

cd "$(dirname "$0")/../.."
python scripts/ui/segment_visualizer.py ./600977.log

