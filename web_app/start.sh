#!/bin/bash

echo "========================================"
echo "手部动作标注 Web 服务启动器"
echo "========================================"
echo ""

cd "$(dirname "$0")"

echo "[1/3] 检查依赖..."
python3 -c "import flask" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "正在安装依赖包..."
    pip3 install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
fi

echo ""
echo "[2/3] 创建必要文件夹..."
mkdir -p uploads
mkdir -p outputs

echo ""
echo "[3/3] 启动服务..."
echo ""
echo "========================================"
echo "服务地址: http://localhost:5000"
echo "按 Ctrl+C 停止服务"
echo "========================================"
echo ""

python3 app.py
