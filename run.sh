#!/bin/bash
# run.sh
# エアロバイクシステム起動スクリプト
cd "$(dirname "$0")"

echo "=== エアロバイク システム起動 ==="
pkill -f "cycling_meter.py"
sleep 2

python3 src/cycling_meter.py &
PID=$!
mkdir -p pid
echo "$PID" > ./pid/cycling_meter.pid

echo "起動しました: PID $PID"
echo "アクセス方法: http://localhost:5000"
echo "停止方法: ./stop.sh"
