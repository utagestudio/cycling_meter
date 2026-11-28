// Format like the e-paper (Python f"{value:N.1f}"): right-aligned with spaces
function fixed(value, width, digits) {
  return value.toFixed(digits).padStart(width, ' ');
}

function setText(id, text) {
  document.getElementById(id).textContent = text;
}

function setOnline(online) {
  document.body.classList.toggle('offline', !online);
  setText('status', online ? 'オンライン' : '接続できません');
}

function updateData() {
  fetch('/api/data', { signal: AbortSignal.timeout(3000) })
    .then(response => {
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return response.json();
    })
    .then(data => {
      setText('distance', fixed(data.distance, 5, 2));
      setText('calories', fixed(data.calories, 6, 1));
      setText('speed', fixed(data.speed, 4, 1));
      setText('cadence', fixed(data.cadence, 5, 1));
      setText('time', data.elapsed_time);
      setText('last-update', new Date(data.last_update).toLocaleTimeString('ja-JP'));

      // cadence pie: 120rpm = full circle
      const rate = Math.min(data.cadence / 120 * 100, 100);
      document.getElementById('cadence-pie').setAttribute('stroke-dasharray', `${rate} ${100 - rate}`);

      setOnline(true);
    })
    .catch(error => {
      setOnline(false);
    });
}

function resetSession() {
  if (!confirm('セッションをリセットしますか？')) return;

  fetch('/api/reset', { method: 'POST' })
    .then(response => response.json())
    .then(data => {
      if (data.status !== 'success') {
        alert('リセットに失敗しました: ' + data.message);
      }
      updateData();
    })
    .catch(error => {
      console.error('リセットエラー:', error);
      alert('リセットに失敗しました');
    });
}

// 1秒ごとに更新
setInterval(updateData, 1000);
updateData();
