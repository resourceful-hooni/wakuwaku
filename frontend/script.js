/**
 * WAKUWAKU Robot Controller - Frontend
 */

const socket = io();
let emotionChart = null;

// Throttle expensive Chart.js redraws (collect points always, render at most 1Hz)
let _lastChartRenderMs = 0;

// 1Hz chart aggregation buffer (sliding window)
let _chartBucket = [];
let _chartBucketStartMs = 0;

// simple UI FPS counter (based on incoming update events)
let _fpsTs = [];

// Emotion Data
const emotionColors = {
    'happy': '#FFD700',
    'sad': '#4169E1',
    'angry': '#FF4500',
    'fearful': '#9932CC',
    'surprised': '#FFA500',
    'neutral': '#808080'
};

const emotionIcons = {
    'happy': '😊',
    'sad': '😢',
    'angry': '😠',
    'fearful': '😨',
    'surprised': '😲',
    'neutral': '😐'
};

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    initChart();
    setupUI();
    
    // Start camera stream request
    socket.emit('start_monitoring');
});

function setupUI() {
    // Navigation
    document.querySelectorAll('.menu-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.menu-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            
            document.querySelectorAll('.panel-section').forEach(s => s.style.display = 'none');
            document.getElementById('section-' + btn.dataset.section).style.display = 'block';
        });
    });

    // Control Buttons
    document.getElementById('start-btn').addEventListener('click', () => {
        socket.emit('start_monitoring');
    });
    
    document.getElementById('stop-btn').addEventListener('click', () => {
        socket.emit('stop_monitoring');
    });

    // Debug controls
    const debugToggle = document.getElementById('debug-toggle');
    const debugSaveFrameBtn = document.getElementById('debug-save-frame');

    if (debugToggle) {
        // Load current debug setting
        fetch('/api/debug')
            .then(r => r.json())
            .then(data => {
                if (data && data.ok) debugToggle.checked = !!data.enabled;
            })
            .catch(() => {});

        debugToggle.addEventListener('change', () => {
            fetch('/api/debug', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ enabled: debugToggle.checked })
            }).catch(() => {});
        });
    }

    if (debugSaveFrameBtn) {
        debugSaveFrameBtn.addEventListener('click', () => {
            fetch('/api/debug/frame', { method: 'POST' })
                .then(r => r.json())
                .then(() => {
                    // best-effort notice
                    console.log('Requested debug frame save.');
                })
                .catch(() => {});
        });
    }

    // Webcam preview (served from backend)
    // We intentionally avoid browser getUserMedia() here because it can compete
    // with OpenCV for the camera device on macOS and cause black/frozen frames.
    const video = document.getElementById('webcam-video');
    if (video) {
        // If it's a <video>, swap it to an <img> stream source at runtime
        // by using the element as a container.
        let img = document.getElementById('webcam-stream');
        if (!img) {
            img = document.createElement('img');
            img.id = 'webcam-stream';
            img.alt = 'camera stream';
            img.style.width = '100%';
            img.style.height = '100%';
            img.style.objectFit = 'cover';
            // Replace the original video element
            video.parentNode.replaceChild(img, video);
        }
        img.src = '/api/camera/stream';
    }
}

// Socket Events
socket.on('connect', () => {
    updateStatus(true);
});

socket.on('disconnect', () => {
    updateStatus(false);
});

socket.on('system_status', (data) => {
    const isRunning = data.is_running || data.status === 'started';
    document.getElementById('start-btn').disabled = isRunning;
    document.getElementById('stop-btn').disabled = !isRunning;
});

socket.on('update', (data) => {
    updateDashboard(data);
});

function updateStatus(connected) {
    const dot = document.getElementById('status-dot');
    const text = document.getElementById('status-text');
    
    if (connected) {
        dot.style.backgroundColor = '#4CAF50';
        text.textContent = '연결됨';
    } else {
        dot.style.backgroundColor = '#F44336';
        text.textContent = '연결 끊김';
    }
}

function updateDashboard(data) {
    // 1. Emotion Overlay
    // Use smoothed decision from backend (this is also what drives the robot)
    const emotion = (data.smoothed_emotion || data.emotion || 'neutral');
    const nameEl = document.getElementById('emotion-name');
    const confEl = document.getElementById('emotion-confidence');
    const circleEl = document.getElementById('emotion-circle');

    if (nameEl) nameEl.textContent = emotion.toUpperCase();
    // backend sends already-formatted percent string like "87.3" or "87.3%" depending on version
    const confRaw = (data.confidence ?? '0').toString();
    const confClean = confRaw.endsWith('%') ? confRaw : (confRaw + '%');
    if (confEl) confEl.textContent = confClean;
    if (circleEl) {
        circleEl.className = 'emotion-circle ' + emotion;
    }

    // Update FPS overlay based on update events (best-effort)
    const fpsEl = document.getElementById('emotion-fps-overlay');
    if (fpsEl) {
        const now = performance.now();
        _fpsTs.push(now);
        const cutoff = now - 1000;
        while (_fpsTs.length && _fpsTs[0] < cutoff) _fpsTs.shift();

        // Show: UI update rate + backend model-only FPS + end-to-end FPS
        const uiFps = _fpsTs.length;
        const modelFps = (data && typeof data.model_fps !== 'undefined') ? data.model_fps : null;
        const e2eFps = (data && typeof data.e2e_fps !== 'undefined') ? data.e2e_fps : null;

        let tail = '';
        if (modelFps !== null) tail += ` model ${modelFps}`;
        if (e2eFps !== null) tail += ` e2e ${e2eFps}`;
        fpsEl.textContent = `FPS: ${uiFps}${tail ? ' (' + tail.trim() + ')' : ''}`;
    }
    
    // 2. Robot Status
    document.getElementById('robot-connection').textContent = data.robot_status;
    document.getElementById('robot-mode').textContent = emotion.toUpperCase() + " MODE";
    document.getElementById('robot-last-cmd').textContent = "CMD: " + emotion.toUpperCase();
    
    // 3. Chart Update
    updateChart(data.timestamp, emotion, data.smoothed_confidence || data.confidence);
}

// Chart.js
function initChart() {
    const ctx = document.getElementById('emotionChart').getContext('2d');
    emotionChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: [],
            datasets: [{
                label: 'Emotion Confidence', // Simplified: just showing presence or mapping emotion to value?
                // Mapping emotions to Y-axis values might be confusing.
                // Let's just show a "Activity" line or maybe just list emotions.
                // Better: A scatter plot or just a line where Y is arbitrary but color changes?
                // Let's try mapping emotions to values: Happy=5, Surprised=4, Neutral=3, Sad=2, Angry=1
                data: [],
                borderColor: '#333',
                tension: 0.4
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: {
                    beginAtZero: true,
                    max: 6,
                    ticks: {
                        callback: function(value) {
                            const map = {6:'Fearful', 5:'Happy', 4:'Surprised', 3:'Neutral', 2:'Sad', 1:'Angry'};
                            return map[value] || '';
                        }
                    }
                }
            }
        }
    });
}

function updateChart(timestamp, emotion, confidence) {
    // Give each emotion a unique Y-level so the chart can represent all classes.
    // 6: fearful, 5: happy, 4: surprised, 3: neutral, 2: sad, 1: angry
    const map = { 'fearful': 6, 'happy': 5, 'surprised': 4, 'neutral': 3, 'sad': 2, 'angry': 1 };
    const value = map[emotion] || 3;
    
    const color = emotionColors[emotion] || '#808080';

    // --- 1Hz bucket aggregation ---
    const now = performance.now();
    if (!_chartBucketStartMs) _chartBucketStartMs = now;

    // push into bucket
    let conf = 0;
    try {
        const s = (confidence ?? '0').toString();
        conf = parseFloat(s.replace('%', '')) / 100.0;
        if (!isFinite(conf)) conf = 0;
    } catch {
        conf = 0;
    }
    _chartBucket.push({ emotion, conf, timestamp, color, value });

    // If less than 1 second elapsed, don't add a chart point yet.
    if ((now - _chartBucketStartMs) < 1000) {
        return;
    }

    // Aggregate: weighted vote by confidence.
    const scores = {};
    let lastTs = timestamp;
    for (const item of _chartBucket) {
        scores[item.emotion] = (scores[item.emotion] || 0) + Math.max(0, item.conf);
        lastTs = item.timestamp;
    }
    const bestEmotion = Object.keys(scores).length
        ? Object.keys(scores).reduce((a, b) => (scores[a] >= scores[b] ? a : b))
        : (emotion || 'neutral');

    const bestValue = map[bestEmotion] || 3;
    const bestColor = emotionColors[bestEmotion] || '#808080';

    // Slide window: reset bucket for next second.
    _chartBucket = [];
    _chartBucketStartMs = now;
    
    if (emotionChart.data.labels.length > 60) {
        emotionChart.data.labels.shift();
        emotionChart.data.datasets[0].data.shift();
        emotionChart.data.datasets[0].pointBackgroundColor.shift();
    }
    
    emotionChart.data.labels.push(lastTs);
    emotionChart.data.datasets[0].data.push(bestValue);
    
    // Dynamic point colors
    if (!emotionChart.data.datasets[0].pointBackgroundColor) {
        emotionChart.data.datasets[0].pointBackgroundColor = [];
    }
    emotionChart.data.datasets[0].pointBackgroundColor.push(bestColor);

    // Render throttle (1 update/sec)
    if ((now - _lastChartRenderMs) >= 1000) {
        emotionChart.update();
        _lastChartRenderMs = now;
    }
}

// Manual Control
window.sendManual = function(cmd) {
    fetch('/api/control', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ command: cmd }),
    })
    .then(response => response.json())
    .then(data => {
        console.log('Manual Command:', data);
        if(data.status === 'sent') {
            // Update UI to show manual command was sent
            document.getElementById('robot-last-cmd').textContent = "MANUAL: " + cmd;
        } else {
            alert('Failed to send command: ' + (data.message || 'Unknown error'));
        }
    })
    .catch((error) => {
        console.error('Error:', error);
        alert('Error sending command');
    });
};
