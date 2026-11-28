
function setOnline(online) {
  document.body.classList.toggle('offline', !online);
  document.getElementById('status').textContent = online ? 'オンライン' : '接続できません';
}

function updateData() {
  fetch('/api/data', { signal: AbortSignal.timeout(3000) })
    .then(response => {
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return response.json();
    })
    .then(data => {
      document.getElementById('speed').textContent = data.speed.toFixed(1);
      document.getElementById('distance').textContent = data.distance.toFixed(2);
      document.getElementById('time').textContent = data.elapsed_time;
      document.getElementById('calories').textContent = data.calories.toFixed(1);
      document.getElementById('last-update').textContent = new Date(data.last_update).toLocaleString('ja-JP');
      setOnline(true);

      //cadence
      document.getElementById('cadence').textContent = data.cadence.toFixed(1);
      const cadence_rate = data.cadence / 120 * 100;
        document.documentElement.style.setProperty('--cadence-rate', `${Math.min(cadence_rate, 100)}`);
    })
    .catch(error => {
      setOnline(false);
    });
}

function resetSession() {
  if (confirm('セッションをリセットしますか？')) {
    fetch('/api/reset', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      }
    })
      .then(response => response.json())
      .then(data => {
        if (data.status === 'success') {
          alert('セッションがリセットされました');
          // リセット後すぐにデータを更新
          updateData();
        } else {
          alert('リセットに失敗しました: ' + data.message);
        }
      })
      .catch(error => {
        console.error('リセットエラー:', error);
        alert('リセットに失敗しました');
      });
  }
}

// 1秒ごとにデータを更新
setInterval(updateData, 1000);

// 初回実行
updateData();