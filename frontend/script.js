/**
 * WAKUWAKU Robot Controller - Frontend
 */

const socket = io();
let emotionChart = null;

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

    // Webcam
    const video = document.getElementById('webcam-video');
    if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
        navigator.mediaDevices.getUserMedia({ video: true })
            .then(stream => {
                video.srcObject = stream;
            })
            .catch(err => console.error("Webcam Error:", err));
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
        text.textContent = 'System Online';
    } else {
        dot.style.backgroundColor = '#F44336';
        text.textContent = 'Disconnected';
    }
}

function updateDashboard(data) {
    // 1. Emotion Overlay
    const emotion = data.emotion || 'neutral';
    document.getElementById('current-emotion-icon').textContent = emotionIcons[emotion] || '😐';
    document.getElementById('current-emotion-text').textContent = emotion.toUpperCase();
    document.getElementById('current-confidence').textContent = data.confidence + '%';
    
    // 2. Robot Status
    document.getElementById('robot-connection').textContent = data.robot_status;
    document.getElementById('robot-mode').textContent = emotion.toUpperCase() + " MODE";
    document.getElementById('robot-last-cmd').textContent = "CMD: " + emotion.toUpperCase();
    
    // 3. Chart Update
    updateChart(data.timestamp, emotion);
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
                            const map = {5:'Happy', 4:'Surprised', 3:'Neutral', 2:'Sad', 1:'Angry'};
                            return map[value] || '';
                        }
                    }
                }
            }
        }
    });
}

function updateChart(timestamp, emotion) {
    const map = {'happy':5, 'surprised':4, 'neutral':3, 'sad':2, 'angry':1, 'fearful':1};
    const value = map[emotion] || 3;
    
    const color = emotionColors[emotion] || '#808080';
    
    if (emotionChart.data.labels.length > 20) {
        emotionChart.data.labels.shift();
        emotionChart.data.datasets[0].data.shift();
        emotionChart.data.datasets[0].pointBackgroundColor.shift();
    }
    
    emotionChart.data.labels.push(timestamp);
    emotionChart.data.datasets[0].data.push(value);
    
    // Dynamic point colors
    if (!emotionChart.data.datasets[0].pointBackgroundColor) {
        emotionChart.data.datasets[0].pointBackgroundColor = [];
    }
    emotionChart.data.datasets[0].pointBackgroundColor.push(color);
    
    emotionChart.update();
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
