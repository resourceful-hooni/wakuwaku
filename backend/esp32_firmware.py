"""
홍와우의 와쿠와쿠 - ESP32 펌웨어
심박수 + GSR + 체온 + EMG 센서 통합 제어

MicroPython 환경
"""

from machine import I2C, ADC, PWM, Pin, UART
import json
import time
import math
from collections import deque

# ==================== 설정 ====================

class Config:
    # 시리얼 통신
    UART_BAUD = 115200
    
    # 센서 업데이트 간격 (ms)
    UPDATE_INTERVAL = 500
    
    # I2C 설정
    I2C_SDA = 21
    I2C_SCL = 22
    
    # ADC 핀
    GSR_PIN = 34        # ADC1_CH6
    EMG_LEFT_PIN = 35   # ADC1_CH7
    EMG_RIGHT_PIN = 32  # ADC1_CH4
    
    # PWM 핀
    THALAMIC_PIN = 25   # 펠티어
    HAPTIC_PIN = 26     # 햅틱
    
    # 심박수 센서 I2C 주소
    HR_SENSOR_ADDR = 0x57
    
    # 체온 센서 I2C 주소
    TEMP_SENSOR_ADDR = 0x5A

# ==================== 센서 클래스 ====================

class HeartRateSensor:
    """MAX30102 심박수 센서"""
    def __init__(self, i2c, addr=Config.HR_SENSOR_ADDR):
        self.i2c = i2c
        self.addr = addr
        self.heart_rate = 0
        self.spo2 = 0
    
    def read(self):
        try:
            # MAX30102 FIFO 데이터 레지스터
            data = self.i2c.readfrom(self.addr, 6)
            red = (data[0] << 16) | (data[1] << 8) | data[2]
            ir = (data[3] << 16) | (data[4] << 8) | data[5]
            
            # 간단한 심박수 계산 (실제로는 더 복잡)
            if ir > 0:
                ratio = (red / ir) * 100
                self.heart_rate = int(60 + (ratio - 100) / 2)
                self.heart_rate = max(40, min(200, self.heart_rate))
            
            return self.heart_rate
        except:
            return self.heart_rate

class TemperatureSensor:
    """MLX90614 비접촉 온도 센서"""
    def __init__(self, i2c, addr=Config.TEMP_SENSOR_ADDR):
        self.i2c = i2c
        self.addr = addr
        self.temperature = 0.0
    
    def read(self):
        try:
            # 물체 온도 레지스터 0x07
            data = self.i2c.readfrom(self.addr, 2)
            raw_temp = (data[1] << 8) | data[0]
            # 온도 계산
            self.temperature = (raw_temp * 0.02) - 273.15
            return self.temperature
        except:
            return self.temperature

class GSRSensor:
    """갈바닉 반응 센서 (피부 전도도)"""
    def __init__(self, adc_pin):
        self.adc = ADC(Pin(adc_pin))
        self.adc.atten(ADC.ATTN_11DB)  # 최대 범위
        self.gsr_value = 0
    
    def read(self):
        raw = self.adc.read()
        # 평활화 (이전값 * 0.7 + 현재값 * 0.3)
        self.gsr_value = int(self.gsr_value * 0.7 + raw * 0.3)
        return self.gsr_value

class EMGSensor:
    """근전도 센서 (AD8232 또는 MyoWare)"""
    def __init__(self, adc_pin, window_size=10):
        self.adc = ADC(Pin(adc_pin))
        self.adc.atten(ADC.ATTN_11DB)
        self.window_size = window_size
        self.rms_value = 0
        self.samples = deque(maxlen=window_size)
    
    def read(self):
        """RMS 값 계산"""
        raw = self.adc.read()
        
        # 센터링 (2048 = 중점)
        centered = raw - 2048
        self.samples.append(centered * centered)
        
        if len(self.samples) >= self.window_size:
            mean = sum(self.samples) / len(self.samples)
            self.rms_value = int(math.sqrt(mean))
        
        return self.rms_value

class ThermoelectricController:
    """펠티어 소자 제어"""
    def __init__(self, pwm_pin, freq=1000):
        self.pwm = PWM(Pin(pwm_pin), freq=freq)
    
    def set_temperature(self, mode, intensity):
        """
        mode: 'heat', 'cool', 'neutral'
        intensity: 0-100
        """
        duty = int(intensity * 1023 / 100)
        
        if mode == 'heat':
            self.pwm.duty(duty)
        elif mode == 'cool':
            self.pwm.duty(1023 - duty)
        else:  # neutral
            self.pwm.duty(512)

class HapticController:
    """햅틱 모터 제어"""
    def __init__(self, pwm_pin, freq=50):
        self.pwm = PWM(Pin(pwm_pin), freq=freq)
        self.pattern = 'none'
        self.intensity = 0
    
    def pulse(self, intensity, duration_ms):
        """단순 진동"""
        duty = int(intensity * 1023 / 100)
        self.pwm.duty(duty)
        time.sleep_ms(duration_ms)
        self.pwm.duty(0)
    
    def pattern_calming_pulse(self, intensity):
        """진정 맥박 (천천한 박자)"""
        for _ in range(3):
            self.pulse(intensity, 400)
            time.sleep_ms(600)
    
    def pattern_relaxing_wave(self, intensity):
        """이완 파동 (증감 반복)"""
        for i in range(10):
            duty = int(intensity * (1023 / 100) * (i / 10))
            self.pwm.duty(duty)
            time.sleep_ms(100)
    
    def pattern_cheerful_pulse(self, intensity):
        """경쾌한 박자"""
        for _ in range(4):
            self.pulse(intensity, 150)
            time.sleep_ms(200)

# ==================== 메인 컨트롤러 ====================

class WakuWakuController:
    def __init__(self):
        # I2C 초기화
        self.i2c = I2C(scl=Pin(Config.I2C_SCL), sda=Pin(Config.I2C_SDA), freq=100000)
        
        # 센서 초기화
        self.hr_sensor = HeartRateSensor(self.i2c)
        self.temp_sensor = TemperatureSensor(self.i2c)
        self.gsr_sensor = GSRSensor(Config.GSR_PIN)
        self.emg_left = EMGSensor(Config.EMG_LEFT_PIN)
        self.emg_right = EMGSensor(Config.EMG_RIGHT_PIN)
        
        # 제어기 초기화
        self.tec = ThermoelectricController(Config.THALAMIC_PIN)
        self.haptic = HapticController(Config.HAPTIC_PIN)
        
        # 시리얼 통신 (PC와 통신)
        self.uart = UART(1, Config.UART_BAUD, tx=17, rx=16)
        
        # 데이터 버퍼
        self.last_update = 0
    
    def read_all_sensors(self):
        """모든 센서에서 데이터 읽기"""
        return {
            'heart_rate': self.hr_sensor.read(),
            'gsr': self.gsr_sensor.read(),
            'temperature': self.temp_sensor.read(),
            'emg_left': self.emg_left.read(),
            'emg_right': self.emg_right.read(),
            'signal_quality': 0.95,
            'timestamp': time.time()
        }
    
    def send_to_pc(self, data):
        """PC로 데이터 전송"""
        json_data = json.dumps(data) + '\n'
        self.uart.write(json_data.encode())
    
    def receive_from_pc(self):
        """PC에서 명령 수신"""
        if self.uart.any():
            try:
                line = self.uart.readline().decode().strip()
                data = json.loads(line)
                return data
            except:
                return None
        return None
    
    def apply_feedback(self, feedback_data):
        """
        PC에서 받은 피드백 적용
        
        feedback_data: {
            'haptic': {'intensity': 0-100, 'pattern': str},
            'temperature': {'mode': str, 'intensity': 0-100}
        }
        """
        try:
            # 햅틱 피드백 적용
            if 'haptic' in feedback_data:
                haptic_cmd = feedback_data['haptic']
                intensity = haptic_cmd.get('intensity', 0)
                pattern = haptic_cmd.get('pattern', 'none')
                
                if pattern == 'calming_pulse':
                    self.haptic.pattern_calming_pulse(intensity)
                elif pattern == 'relaxing_wave':
                    self.haptic.pattern_relaxing_wave(intensity)
                elif pattern == 'cheerful_pulse':
                    self.haptic.pattern_cheerful_pulse(intensity)
                else:
                    self.haptic.pulse(intensity, 300)
            
            # 온도 피드백 적용
            if 'temperature' in feedback_data:
                temp_cmd = feedback_data['temperature']
                mode = temp_cmd.get('mode', 'neutral')
                intensity = temp_cmd.get('intensity', 0)
                
                self.tec.set_temperature(mode, intensity)
        
        except Exception as e:
            print(f"❌ 피드백 적용 에러: {e}")
    
    def run(self):
        """메인 루프"""
        print("✅ 홍와우의 와쿠와쿠 ESP32 펌웨어 시작")
        
        while True:
            try:
                current_time = time.time_ms()
                
                # 센서 데이터 읽기 (500ms마다)
                if current_time - self.last_update >= Config.UPDATE_INTERVAL:
                    biometric_data = self.read_all_sensors()
                    
                    # PC로 전송
                    self.send_to_pc(biometric_data)
                    
                    self.last_update = current_time
                
                # PC에서 피드백 수신
                feedback = self.receive_from_pc()
                if feedback:
                    self.apply_feedback(feedback)
                
                time.sleep_ms(10)
            
            except Exception as e:
                print(f"❌ 메인 루프 에러: {e}")
                time.sleep(1)

# ==================== 실행 ====================

if __name__ == '__main__':
    controller = WakuWakuController()
    controller.run()