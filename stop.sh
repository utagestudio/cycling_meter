#!/bin/bash
# stop.sh
# エアロバイクシステム停止スクリプト
cd "$(dirname "$0")"

echo "=== エアロバイク システム停止 ==="
# SIGTERM: the program saves the data and puts the e-paper to sleep
pkill -f "cycling_meter.py"
for i in $(seq 10); do
    pgrep -f "cycling_meter.py" > /dev/null || break
    sleep 1
done
pkill -9 -f "cycling_meter.py"
rm -f ./pid/cycling_meter.pid
echo "=== 停止完了 ==="
