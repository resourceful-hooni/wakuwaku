/**
 * WAKUWAKU Robot Controller - Frontend
 */

const socket = io();
let emotionChart = null;
let diaryChart = null;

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
    setupSettings(); // New: Settings Handler
    
    // Start camera stream request
    socket.emit('start_monitoring');
});

// --- 1. Sound Synthesizer (Web Audio API) ---
const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
const soundEnabled = true; // Could be toggled in settings

function playTone(freq, type, duration, startTime) {
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.type = type;
    osc.frequency.value = freq;
    osc.connect(gain);
    gain.connect(audioCtx.destination);
    
    osc.start(startTime);
    gain.gain.setValueAtTime(0.1, startTime);
    gain.gain.exponentialRampToValueAtTime(0.001, startTime + duration);
    osc.stop(startTime + duration);
}

function playEmotionSound(emotion) {
    if (!soundEnabled || audioCtx.state === 'suspended') {
        audioCtx.resume();
    }
    
    const now = audioCtx.currentTime;
    
    switch(emotion) {
        case 'happy':
            // Major Arpeggio (C5, E5, G5) - Bright & Bouncy
            playTone(523.25, 'sine', 0.3, now);
            playTone(659.25, 'sine', 0.3, now + 0.1);
            playTone(783.99, 'sine', 0.4, now + 0.2);
            break;
        case 'sad':
            // Minor Descending (G4, Eb4) - Slow & Melancholic
            playTone(392.00, 'triangle', 0.6, now);
            playTone(311.13, 'triangle', 0.8, now + 0.4);
            break;
        case 'angry':
            // Dissonant / Buzz (Sawtooth)
            playTone(150, 'sawtooth', 0.2, now);
            playTone(155, 'sawtooth', 0.2, now);
            break;
        case 'surprised':
            // Slide Up
            const osc = audioCtx.createOscillator();
            const gain = audioCtx.createGain();
            osc.connect(gain);
            gain.connect(audioCtx.destination);
            osc.frequency.setValueAtTime(400, now);
            osc.frequency.exponentialRampToValueAtTime(800, now + 0.3);
            gain.gain.setValueAtTime(0.1, now);
            gain.gain.linearRampToValueAtTime(0, now + 0.3);
            osc.start(now);
            osc.stop(now + 0.3);
            break;
        case 'neutral':
            // Soft Ping
            playTone(440, 'sine', 0.1, now);
            break;
    }
}

let lastPlayedEmotion = '';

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
    
    // Play sound if emotion changed (debounce a bit)
    if (emotion !== lastPlayedEmotion && emotion !== 'neutral') {
        playEmotionSound(emotion);
        lastPlayedEmotion = emotion;
    } else if (emotion === 'neutral' && lastPlayedEmotion !== 'neutral') {
        // Optional: Play sound on return to neutral? Maybe too noisy.
        lastPlayedEmotion = emotion;
    }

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

    // Update Wakuwaku Aura
    const auraEl = document.getElementById('wakuwaku-aura');
    if (auraEl) {
        // Parse wakuwaku_index (0-100 string or number)
        let wakuIndex = 0;
        if (data.wakuwaku_index) {
            wakuIndex = parseFloat(data.wakuwaku_index);
        }
        
        // Reset classes
        auraEl.className = 'wakuwaku-aura';
        
        // Only show aura if the main emotion is 'happy'
        if (emotion === 'happy') {
            // Apply class based on intensity (Happy Purity)
            if (wakuIndex >= 70) {
                auraEl.classList.add('aura-high');
            } else if (wakuIndex >= 40) {
                auraEl.classList.add('aura-medium');
            } else {
                // If main emotion is happy, show at least low aura
                auraEl.classList.add('aura-low');
            }
        }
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

// --- 4. Diary Logic ---
function loadDiaryData() {
    fetch('/api/diary?limit=50')
        .then(r => r.json())
        .then(data => {
            renderDiaryList(data);
            renderDiaryChart(data);
        })
        .catch(err => console.error("Failed to load diary:", err));
}

// Diary Clear Button
document.addEventListener('DOMContentLoaded', () => {
    const clearBtn = document.getElementById('diary-clear-btn');
    if (clearBtn) {
        clearBtn.addEventListener('click', () => {
            if (confirm('정말로 모든 감정 일기 기록을 삭제하시겠습니까?')) {
                fetch('/api/diary', { method: 'DELETE' })
                    .then(r => r.json())
                    .then(data => {
                        if (data.status === 'ok') {
                            showToast('감정 일기가 초기화되었습니다.');
                            loadDiaryData(); // Reload (empty)
                        } else {
                            showToast('초기화 실패: ' + data.message);
                        }
                    })
                    .catch(err => showToast('오류 발생: ' + err));
            }
        });
    }
});

function renderDiaryList(data) {
    const tbody = document.getElementById('diary-list-body');
    if (!tbody) return;
    tbody.innerHTML = '';
    
    data.forEach(log => {
        const tr = document.createElement('tr');
        // Format timestamp: 2025-12-14 15:30:00 -> 15:30:00
        // If timestamp is just HH:MM:SS, use it directly
        const timeStr = log.timestamp.includes(' ') ? log.timestamp.split(' ')[1] : log.timestamp;
        
        tr.innerHTML = `
            <td>${timeStr}</td>
            <td>${emotionIcons[log.emotion] || ''} ${log.emotion}</td>
            <td>${(log.confidence * 100).toFixed(1)}%</td>
            <td>${(log.waku_index * 100).toFixed(1)}%</td>
        `;
        tbody.appendChild(tr);
    });
}

function renderDiaryChart(data) {
    const ctx = document.getElementById('diaryChart');
    if (!ctx) return;
    
    // Aggregate emotions
    const counts = {};
    data.forEach(d => {
        counts[d.emotion] = (counts[d.emotion] || 0) + 1;
    });
    
    const labels = Object.keys(counts);
    const values = Object.values(counts);
    const colors = labels.map(l => emotionColors[l] || '#ccc');
    
    if (diaryChart) {
        diaryChart.destroy();
    }
    
    diaryChart = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: labels,
            datasets: [{
                data: values,
                backgroundColor: colors,
                borderWidth: 1
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'right',
                },
                title: {
                    display: true,
                    text: '최근 감정 분포'
                }
            }
        }
    });
}

function setupUI() {
    // Navigation
    document.querySelectorAll('.menu-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            // Skip if it's the settings button (handled separately)
            if (btn.id === 'settings-btn') return;

            document.querySelectorAll('.menu-btn').forEach(b => {
                // Only remove active from navigation tabs, not settings
                if (b.id !== 'settings-btn') b.classList.remove('active');
            });
            btn.classList.add('active');
            
            const sectionId = 'section-' + btn.dataset.section;
            const section = document.getElementById(sectionId);
            
            if (section) {
                document.querySelectorAll('.panel-section').forEach(s => s.style.display = 'none');
                section.style.display = 'block';
                
                if (btn.dataset.section === 'diary') {
                    loadDiaryData();
                }
            }
        });
    });

    // Control Buttons
    document.getElementById('start-btn').addEventListener('click', () => {
        socket.emit('start_monitoring');
    });
    
    document.getElementById('stop-btn').addEventListener('click', () => {
        socket.emit('stop_monitoring');
    });

    // Manual Control Buttons
    document.querySelectorAll('.cmd-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const cmd = btn.dataset.cmd;
            fetch('/api/control', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ command: cmd })
            })
            .then(r => r.json())
            .then(data => {
                console.log('Command sent:', data);
                showToast(`명령 전송 완료: ${cmd.toUpperCase()}`);
            })
            .catch(err => {
                console.error('Error sending command:', err);
                showToast('명령 전송 실패!');
            });
        });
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

// --- 3. Settings Panel Logic ---
function setupSettings() {
    const modal = document.getElementById('settings-modal');
    const btn = document.getElementById('settings-btn');
    const close = document.getElementById('settings-close');
    const save = document.getElementById('settings-save');

    if (!modal || !btn) return;

    // Open
    btn.addEventListener('click', () => {
        modal.style.display = 'flex';
        // Load current config
        fetch('/api/config')
            .then(r => r.json())
            .then(config => {
                document.getElementById('cfg-emit').value = config.emit_interval || 0.15;
                document.getElementById('cfg-window').value = config.aggregation_window || 24;
                document.getElementById('cfg-camera').value = config.camera_device || 0;
            });
    });

    // Robot Tuning Sliders
    const durSlider = document.getElementById('cfg-duration');
    const powSlider = document.getElementById('cfg-power');
    const durVal = document.getElementById('val-duration');
    const powVal = document.getElementById('val-power');

    if (durSlider && powSlider) {
        // Update labels
        durSlider.addEventListener('input', () => durVal.textContent = durSlider.value);
        powSlider.addEventListener('input', () => powVal.textContent = powSlider.value);

        // Send to robot on change (debounce could be good, but simple change event is safer)
        const sendRobotConfig = () => {
            fetch('/api/robot/config', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    duration: parseInt(durSlider.value),
                    power: parseInt(powSlider.value)
                })
            })
            .then(r => r.json())
            .then(data => {
                console.log('Robot config sent:', data);
                showToast(`로봇 설정 전송: ${durSlider.value}ms / ${powSlider.value}`);
            })
            .catch(err => console.error(err));
        };

        durSlider.addEventListener('change', sendRobotConfig);
        powSlider.addEventListener('change', sendRobotConfig);
    }

    // Close
    close.addEventListener('click', () => {
        modal.style.display = 'none';
    });

    // Save
    save.addEventListener('click', () => {
        const newConfig = {
            emit_interval: parseFloat(document.getElementById('cfg-emit').value),
            aggregation_window: parseInt(document.getElementById('cfg-window').value)
        };
        const camId = parseInt(document.getElementById('cfg-camera').value);

        // 1. Update general config
        fetch('/api/config', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(newConfig)
        })
        .then(r => r.json())
        .then(data => {
            // 2. Update camera config
            return fetch('/api/camera/config', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ device_id: camId })
            });
        })
        .then(r => r.json())
        .then(data => {
            alert('설정이 저장되었습니다! (카메라 변경 시 잠시 멈출 수 있습니다)');
            modal.style.display = 'none';
        })
        .catch(err => {
            console.error(err);
            alert('설정 저장 중 오류가 발생했습니다.');
        });
    });
}

// --- 5. Toast Notification ---
function showToast(message) {
    let container = document.querySelector('.toast-container');
    if (!container) {
        container = document.createElement('div');
        container.className = 'toast-container';
        document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = 'toast';
    toast.textContent = message;
    container.appendChild(toast);

    // Trigger reflow
    void toast.offsetWidth;
    toast.classList.add('show');

    setTimeout(() => {
        toast.classList.remove('show');
        setTimeout(() => {
            container.removeChild(toast);
        }, 300);
    }, 3000);
}
