/**
 * 홍와우의 와쿠와쿠 - Frontend JavaScript
 * 실시간 WebSocket 통신 및 UI 업데이트
 */

// WebSocket 연결
const socket = io();

// 감정 아이콘 맵
const emotionIcons = {
    'happy': '😊',
    'sad': '😢',
    'angry': '😠',
    'fearful': '😨',
    'neutral': '😐',
    'disgust': '🤢'
};
function updateEmotion(emotion, confidence, fps) {
    console.log('updateEmotion called with:', emotion, confidence, fps);
    const emotionCircle = document.getElementById('emotion-circle');
    const emotionClass = emotion ? emotionColors[emotion] || 'neutral' : 'neutral';
    
    // 클래스 업데이트 (이전 클래스 제거)
    emotionCircle.className = 'emotion-circle ' + emotionClass;
    
    // 이모티콘은 숨김 처리됨
    const emotionNameEl = document.getElementById('emotion-name');
    emotionNameEl.textContent = emotion ? emotion.toUpperCase() : '분석 중...';
    if (!emotion) {
        emotionNameEl.classList.add('gray');
    } else {
        emotionNameEl.classList.remove('gray');
    }
    // confidence: 0~100 정수 (백엔드에서 이미 0-100으로 옴)
    let percent = Math.round(parseFloat(confidence));
    document.getElementById('emotion-confidence').textContent = percent + '%';
    
    // FPS 표시
    if (fps !== undefined && fps !== null) {
        console.log('Updating FPS:', fps);
        const fpsElement = document.getElementById('emotion-fps-overlay');
        console.log('FPS element:', fpsElement);
        if (fpsElement) {
            fpsElement.textContent = 'FPS: ' + fps;
        } else {
            console.error('FPS element not found');
        }
    }
}

const emotionColors = {
    'happy': 'happy',
    'sad': 'sad',
    'angry': 'angry',
    'fearful': 'fearful',
    'neutral': 'neutral',
    'disgust': 'angry'
};

// 햅틱 패턴 설명
const hapticPatterns = {
    'calming_pulse': '🔇 진정 리듬',
    'relaxing_wave': '〰️ 이완 파동',
    'cheerful_pulse': '✨ 경쾌한 박자',
    'soothing_pulse': '💤 부드러운 리듬',
    'grounding_pulse': '🌍 안정화 리듬'
};

// 온도 모드 설명
const temperatureModes = {
    'heat': '🔥 가열 중',
    'cool': '❄️ 냉각 중',
    'neutral': '⚖️ 중립 유지'
};

// 상태 관리
let state = {
    isMonitoring: false,
    chart: null,
    chartData: {
        emotions: [],
        heart_rates: [],
        stress_levels: [],
        wakuwaku_levels: [],
        timestamps: []
    }
};

// ==================== 초기화 ====================

document.addEventListener('DOMContentLoaded', () => {
    initializeChart();
    setupEventListeners();
    // 페이지 로드시 카메라 감정인식 자동 시작
    socket.emit('camera_emotion_stream');
    console.log("✅ 홍와우의 와쿠와쿠 시스템 초기화 및 카메라 감정인식 자동 시작");

    // 웹캠 영상 표시
    const webcamVideo = document.getElementById('webcam-video');
    if (webcamVideo && navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
        navigator.mediaDevices.getUserMedia({ video: true, audio: false })
            .then(stream => {
                webcamVideo.srcObject = stream;
            })
            .catch(err => {
                console.warn('웹캠 접근 실패:', err);
            });
    }

    // 세로 레이아웃: 메뉴 클릭 시 해당 섹션만 카메라 아래에 부드럽게 표시
    const menuBtns = document.querySelectorAll('.menu-btn');
    const panelSections = document.querySelectorAll('.vertical-sections .panel-section');
    function hideAllPanels() {
        panelSections.forEach(sec => {
            sec.classList.remove('active');
            sec.style.display = 'none';
        });
    }
    menuBtns.forEach(btn => {
        btn.addEventListener('click', function () {
            hideAllPanels();
            const section = btn.dataset.section;
            const el = document.getElementById('section-' + section);
            if (el) {
                el.style.display = 'block';
                // 트리거 리플로우 후 애니메이션
                void el.offsetWidth;
                el.classList.add('active');
            }
            menuBtns.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
        });
    });
    // 최초 진입 시 모든 panel-section 숨김
    hideAllPanels();
});

// ==================== 차트 초기화 ====================

function initializeChart() {
    const ctx = document.getElementById('realtimeChart').getContext('2d');
    
    state.chart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: [],
            datasets: [
                {
                    label: '💓 심박수 (bpm)',
                    data: [],
                    borderColor: '#FF6B6B',
                    backgroundColor: 'rgba(255, 107, 107, 0.1)',
                    borderWidth: 2,
                    fill: true,
                    pointRadius: 0,
                    tension: 0.3
                },
                {
                    label: '😰 스트레스 (0-100)',
                    data: [],
                    borderColor: '#FFC107',
                    backgroundColor: 'rgba(255, 193, 7, 0.1)',
                    borderWidth: 2,
                    fill: true,
                    pointRadius: 0,
                    tension: 0.3
                },
                {
                    label: '✨ 와쿠와쿠 (0-100)',
                    data: [],
                    borderColor: '#FF6B9D',
                    backgroundColor: 'rgba(255, 107, 157, 0.1)',
                    borderWidth: 2,
                    fill: true,
                    pointRadius: 0,
                    tension: 0.3
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: {
                mode: 'index',
                intersect: false
            },
            scales: {
                y: {
                    beginAtZero: true,
                    max: 150,
                    ticks: {
                        color: '#B0B0B0'
                    },
                    grid: {
                        color: 'rgba(255, 107, 157, 0.1)'
                    }
                },
                x: {
                    ticks: {
                        color: '#B0B0B0'
                    },
                    grid: {
                        color: 'rgba(255, 107, 157, 0.1)'
                    }
                }
            },
            plugins: {
                legend: {
                    labels: {
                        color: '#FFFFFF'
                    }
                }
            }
        }
    });
}

// ==================== 이벤트 리스너 ====================

function setupEventListeners() {
    document.getElementById('start-btn').addEventListener('click', startMonitoring);
    document.getElementById('stop-btn').addEventListener('click', stopMonitoring);
    document.getElementById('reset-btn').addEventListener('click', resetData);
}

function startMonitoring() {
    console.log("🚀 모니터링 시작");
    state.isMonitoring = true;
    
    document.getElementById('start-btn').disabled = true;
    document.getElementById('stop-btn').disabled = false;
    document.getElementById('status-dot').classList.add('active');
    document.getElementById('status-text').textContent = '모니터링 중...';
    
    socket.emit('start_monitoring');
}

function stopMonitoring() {
    console.log("⏹️ 모니터링 중지");
    state.isMonitoring = false;
    
    document.getElementById('start-btn').disabled = false;
    document.getElementById('stop-btn').disabled = true;
    document.getElementById('status-dot').classList.remove('active');
    document.getElementById('status-text').textContent = '준비 완료';
}

function resetData() {
    console.log("🔄 데이터 초기화");
    state.chartData = {
        emotions: [],
        heart_rates: [],
        stress_levels: [],
        wakuwaku_levels: [],
        timestamps: []
    };
    state.chart.data.labels = [];
    state.chart.data.datasets.forEach(dataset => {
        dataset.data = [];
    });
    state.chart.update();
}

// ==================== WebSocket 이벤트 ====================
// 카메라 감정인식 실시간 업데이트
socket.on('camera_emotion_update', (data) => {
    console.log('📡 camera_emotion_update received:', data);
    try {
        updateEmotion(data.emotion, data.confidence, data.fps || '30.0');
    } catch (error) {
        console.error('Error in updateEmotion:', error);
    }
});

socket.on('connect', () => {
    console.log("✅ 서버에 연결되었습니다");
});

socket.on('update', (data) => {
    updateUI(data);
    updateChart(data);
});

socket.on('monitoring_status', (data) => {
    console.log(`상태: ${data.status}`);
});

// ==================== UI 업데이트 ====================

function updateUI(data) {
    // 감정 업데이트
    updateEmotion(data.emotion, data.confidence, null);
    
    // 생체신호 업데이트
    updateBiometrics(data.biometric);
    
    // 분석 결과 업데이트
    updateAnalysis(data.analysis);
    
    // 피드백 업데이트
    updateFeedback(data.feedback);
}

// ==================== 생체신호 업데이트 ====================

function updateBiometrics(biometric) {
    // 심박수
    updateBiometricValue('heart-rate', biometric.heart_rate);
    updateProgressBar('heart-rate-bar', biometric.heart_rate, 120);
    
    // HRV
    updateBiometricValue('hrv', biometric.hrv?.toFixed(1) || '--');
    updateProgressBar('hrv-bar', biometric.hrv || 0, 100);
    
    // GSR
    updateBiometricValue('gsr', biometric.gsr);
    updateProgressBar('gsr-bar', biometric.gsr, 4095);
    
    // 체온
    updateBiometricValue('temperature', biometric.temperature?.toFixed(1) || '--');
    updateProgressBar('temperature-bar', biometric.temperature || 0, 40);
    
    // EMG 좌측
    updateBiometricValue('emg-left', biometric.emg_left);
    updateProgressBar('emg-left-bar', biometric.emg_left, 400);
    
    // EMG 우측
    updateBiometricValue('emg-right', biometric.emg_right);
    updateProgressBar('emg-right-bar', biometric.emg_right, 400);
}

function updateBiometricValue(elementId, value) {
    const element = document.getElementById(elementId);
    if (element) {
        element.textContent = value === null ? '--' : value;
    }
}

function updateProgressBar(elementId, value, max) {
    const element = document.getElementById(elementId);
    if (element) {
        const percentage = Math.min(100, (value / max) * 100);
        element.style.width = `${percentage}%`;
    }
}

function updateAnalysis(analysis) {
    // 스트레스 레벨
    const stressLevel = analysis.stress_level || 0;
    document.getElementById('stress-level').textContent = stressLevel;
    updateProgressBar('stress-bar', stressLevel, 100);
    
    // 웰니스 점수
    const wellnessScore = analysis.wellness_score || 0;
    document.getElementById('wellness-score').textContent = wellnessScore;
    updateProgressBar('wellness-bar', wellnessScore, 100);
    
    // 와쿠와쿠 지수
    const wakukakuLevel = analysis.wakuwaku_level || 0;
    document.getElementById('wakuwaku-value').textContent = wakukakuLevel;
    updateProgressBar('wakuwaku-bar', wakukakuLevel, 100);
    
    // 와쿠와쿠 메시지
    const wakuMessage = getWakuMessage(wakukakuLevel);
    document.getElementById('wakuwaku-message').textContent = wakuMessage;
    
    // 감정 안정성
    const stability = analysis.emotion_stability || 'stable';
    const stabilityElement = document.getElementById('emotion-stability');
    stabilityElement.className = 'emotion-stability ' + stability;
    stabilityElement.textContent = getStabilityText(stability);
    
    // 추천사항
    document.getElementById('recommendation').textContent = 
        analysis.recommendation || '상태를 분석 중입니다...';
}

function updateFeedback(feedback) {
    // 햅틱 피드백
    const hapticPattern = feedback.haptic?.pattern || 'none';
    document.getElementById('haptic-pattern').textContent = 
        hapticPatterns[hapticPattern] || '대기 중';
    document.getElementById('haptic-info').textContent = 
        `강도: ${feedback.haptic?.intensity || 0}%`;
    updateProgressBar('haptic-intensity-bar', feedback.haptic?.intensity || 0, 100);
    
    // 온도 피드백
    const tempMode = feedback.temperature?.mode || 'neutral';
    document.getElementById('temperature-mode').textContent = 
        temperatureModes[tempMode] || '⚙️ 중립';
    document.getElementById('temperature-info').textContent = 
        `강도: ${feedback.temperature?.intensity || 0}%`;
    updateProgressBar('temperature-intensity-bar', feedback.temperature?.intensity || 0, 100);
}

// ==================== 헬퍼 함수 ====================

function getWakuMessage(level) {
    if (level >= 80) return "🎉 최고의 와쿠와쿠! 오늘 하루가 정말 기대돼요!";
    if (level >= 60) return "😊 좋은 와쿠와쿠! 즐거운 마음이 넘쳐요!";
    if (level >= 40) return "😐 보통 상태입니다. 조금 더 편해질 거예요!";
    if (level >= 20) return "😔 조용한 상태네요. 천천히 회복해봐요.";
    return "😢 마음이 무겁군요. 깊게 숨을 쉬어보세요.";
}

function getStabilityText(stability) {
    const textMap = {
        'stable': '😊 안정',
        'unstable': '😐 불안정',
        'high_stress': '😰 고스트레스'
    };
    return textMap[stability] || '분석 중';
}

// ==================== 차트 업데이트 ====================

function updateChart(data) {
    const timestamp = new Date().toLocaleTimeString();
    
    // 데이터 추가
    state.chartData.timestamps.push(timestamp);
    state.chartData.heart_rates.push(data.biometric?.heart_rate || 0);
    state.chartData.stress_levels.push(data.analysis?.stress_level || 0);
    state.chartData.wakuwaku_levels.push(data.analysis?.wakuwaku_level || 0);
    
    // 최근 60개 데이터만 유지
    const maxDataPoints = 60;
    if (state.chartData.timestamps.length > maxDataPoints) {
        state.chartData.timestamps.shift();
        state.chartData.heart_rates.shift();
        state.chartData.stress_levels.shift();
        state.chartData.wakuwaku_levels.shift();
    }
    
    // 차트 업데이트
    state.chart.data.labels = state.chartData.timestamps;
    state.chart.data.datasets[0].data = state.chartData.heart_rates;
    state.chart.data.datasets[1].data = state.chartData.stress_levels;
    state.chart.data.datasets[2].data = state.chartData.wakuwaku_levels;
    state.chart.update('none');
}

// 감정 백분율(소수점 제외) 표시 및 FPS 표시
function updateEmotionUI({emoji, name, confidence, fps}) {
  document.getElementById('emotion-emoji').textContent = emoji || '😊';
  document.getElementById('emotion-name').textContent = name || '분석 중...';
  document.getElementById('emotion-confidence').textContent = (confidence !== undefined) ? (Math.round(confidence) + '%') : '0%';
  document.getElementById('emotion-fps').textContent = fps ? `FPS: ${Math.round(fps)}` : 'FPS: --';
}
// 실제 감정 분석 결과 수신 시 updateEmotionUI({emoji, name, confidence, fps}) 호출 필요

console.log(`
╔════════════════════════════════════════════════════╗
║        홍와우의 와쿠와쿠                            ║
║    내일 학교 갈 생각에 와쿠와쿠해!                  ║
║                                                   ║
║    프론트엔드 로드 완료 ✅                         ║
╚════════════════════════════════════════════════════╝
`);