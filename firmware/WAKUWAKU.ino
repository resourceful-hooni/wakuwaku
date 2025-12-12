#include <ESP32Servo.h>

// ==========================================
// WAKUWAKU Robot Firmware v2.0
// Controls: Air Pump, Valves, Servo (Tail), Vibration (Haptic)
// Communication: Serial (115200 baud)
// ==========================================

// --- Pin Definitions ---
#define PIN_PUMP    16
#define PIN_VALVE1  17
#define PIN_VALVE2  18
#define PIN_VALVE3  19
#define PIN_SERVO   21
#define PIN_VIB     22

// --- Objects ---
Servo myServo;

// --- State Definitions ---
enum Emotion {
  NEUTRAL,
  HAPPY,
  SAD,
  ANGRY,
  SURPRISED,
  FEAR
};

Emotion currentEmotion = NEUTRAL;

// --- Timing & State Variables ---
unsigned long currentMillis = 0;

// Air System
unsigned long airTimer = 0;
int airState = 0; // 0: Idle/Start, 1: Phase1, 2: Phase2, ...

// Servo System
unsigned long servoTimer = 0;
int servoState = 0; // 0: Center/Stop, 1: Move Positive, 2: Move Negative

// Vibration System
unsigned long vibTimer = 0;
int vibState = 0; // 0: Off, 1: Pulse1, 2: Gap1, 3: Pulse2, 4: Gap2 (Rest)

// --- Setup ---
void setup() {
  Serial.begin(115200);
  
  // Air Pins
  pinMode(PIN_PUMP, OUTPUT);
  pinMode(PIN_VALVE1, OUTPUT);
  pinMode(PIN_VALVE2, OUTPUT);
  pinMode(PIN_VALVE3, OUTPUT);
  
  // Vibration Pin
  pinMode(PIN_VIB, OUTPUT);
  
  // Servo
  myServo.attach(PIN_SERVO);
  
  // Initialize
  stopAll();
  Serial.println("WAKUWAKU_READY");
}

// --- Main Loop ---
void loop() {
  currentMillis = millis();
  
  // 1. Read Serial Commands
  if (Serial.available() > 0) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    parseCommand(cmd);
  }
  
  // 2. Update Actuators
  updateAir();
  updateServo();
  updateVibration();
}

// --- Command Parsing ---
void parseCommand(String cmd) {
  Emotion newEmotion = currentEmotion;
  
  if (cmd == "HAPPY") newEmotion = HAPPY;
  else if (cmd == "SAD") newEmotion = SAD;
  else if (cmd == "ANGRY") newEmotion = ANGRY;
  else if (cmd == "SURPRISED") newEmotion = SURPRISED;
  else if (cmd == "NEUTRAL") newEmotion = NEUTRAL;
  else if (cmd == "STOP") {
    newEmotion = NEUTRAL;
    stopAll();
  }
  
  // If emotion changed, reset pattern states
  if (newEmotion != currentEmotion) {
    currentEmotion = newEmotion;
    resetPatterns();
    Serial.print("MODE_SET:");
    Serial.println(cmd);
  }
}

void resetPatterns() {
  airState = 0;
  servoState = 0;
  vibState = 0;
  airTimer = currentMillis;
  servoTimer = currentMillis;
  vibTimer = currentMillis;
  
  // Safety stop during transition
  stopAll();
}

void stopAll() {
  analogWrite(PIN_PUMP, 0);
  digitalWrite(PIN_VALVE1, LOW);
  digitalWrite(PIN_VALVE2, LOW);
  digitalWrite(PIN_VALVE3, LOW);
  analogWrite(PIN_VIB, 0);
  myServo.write(90); // Stop for 360 servo
}

// --- Actuator Logic ---

void updateAir() {
  // Logic based on LIMERO.ino: Inflate (Pump ON, Valve HIGH), Deflate (Pump ON, Valve LOW)
  // Note: Deflate logic in LIMERO was Pump ON + Valve LOW. We will follow that.
  
  switch (currentEmotion) {
    case HAPPY: // Fast Breathing (Wakuwaku)
      // Cycle: Inflate 500ms, Deflate 500ms
      if (airState == 0) {
        // Inflate
        analogWrite(PIN_PUMP, 255);
        digitalWrite(PIN_VALVE1, HIGH);
        digitalWrite(PIN_VALVE2, HIGH);
        digitalWrite(PIN_VALVE3, HIGH);
        if (currentMillis - airTimer > 500) {
          airState = 1;
          airTimer = currentMillis;
        }
      } else if (airState == 1) {
        // Deflate
        analogWrite(PIN_PUMP, 200); // Keep pump running as per LIMERO
        digitalWrite(PIN_VALVE1, LOW);
        digitalWrite(PIN_VALVE2, LOW);
        digitalWrite(PIN_VALVE3, LOW);
        if (currentMillis - airTimer > 500) {
          airState = 0;
          airTimer = currentMillis;
        }
      }
      break;
      
    case SAD: // Slow Deep Breathing (Hug)
      // Cycle: Inflate 2000ms, Deflate 2000ms
      if (airState == 0) {
        // Inflate
        analogWrite(PIN_PUMP, 180); // Slower pump
        digitalWrite(PIN_VALVE1, HIGH);
        digitalWrite(PIN_VALVE2, HIGH);
        digitalWrite(PIN_VALVE3, HIGH);
        if (currentMillis - airTimer > 2000) {
          airState = 1;
          airTimer = currentMillis;
        }
      } else if (airState == 1) {
        // Deflate
        analogWrite(PIN_PUMP, 150);
        digitalWrite(PIN_VALVE1, LOW);
        digitalWrite(PIN_VALVE2, LOW);
        digitalWrite(PIN_VALVE3, LOW);
        if (currentMillis - airTimer > 2000) {
          airState = 0;
          airTimer = currentMillis;
        }
      }
      break;
      
    case ANGRY: // Tense / Erratic
      // Inflate fast, Hold, Deflate fast
      if (airState == 0) {
        // Inflate
        analogWrite(PIN_PUMP, 255);
        digitalWrite(PIN_VALVE1, HIGH);
        digitalWrite(PIN_VALVE2, HIGH);
        digitalWrite(PIN_VALVE3, HIGH);
        if (currentMillis - airTimer > 300) {
          airState = 1;
          airTimer = currentMillis;
        }
      } else if (airState == 1) {
        // Hold (Pump Off, Valves Closed? Or Pump On to maintain pressure?)
        // Assuming Valves HIGH = Open to Air, LOW = Exhaust? 
        // If LIMERO says Inflate = Valve HIGH, Deflate = Valve LOW.
        // To Hold, maybe Pump OFF, Valve HIGH (if check valve exists) or Pump ON.
        // Let's try Pump OFF, Valve HIGH (Trap air if possible, otherwise just keep inflating)
        // We'll just keep inflating for "Tense" look
        analogWrite(PIN_PUMP, 100); // Maintain
        digitalWrite(PIN_VALVE1, HIGH);
        digitalWrite(PIN_VALVE2, HIGH);
        digitalWrite(PIN_VALVE3, HIGH);
        if (currentMillis - airTimer > 1000) {
          airState = 2;
          airTimer = currentMillis;
        }
      } else if (airState == 2) {
        // Deflate
        analogWrite(PIN_PUMP, 255);
        digitalWrite(PIN_VALVE1, LOW);
        digitalWrite(PIN_VALVE2, LOW);
        digitalWrite(PIN_VALVE3, LOW);
        if (currentMillis - airTimer > 300) {
          airState = 0;
          airTimer = currentMillis;
        }
      }
      break;
      
    case SURPRISED: // Sudden Inflate and Stop
      if (airState == 0) {
        analogWrite(PIN_PUMP, 255);
        digitalWrite(PIN_VALVE1, HIGH);
        digitalWrite(PIN_VALVE2, HIGH);
        digitalWrite(PIN_VALVE3, HIGH);
        if (currentMillis - airTimer > 1500) {
          airState = 1; // Stay inflated
        }
      } else {
        // Hold state
        analogWrite(PIN_PUMP, 0); // Stop pump
        digitalWrite(PIN_VALVE1, HIGH); // Keep valves 'open' (if that traps air?)
        // If valves are solenoid: usually Power = Open. 
        // If we cut power (LOW), they close. If they are 2-way, air is trapped.
        // If they are 3-way (exhaust), LOW might be exhaust.
        // Based on LIMERO, LOW is deflate. So HIGH is probably seal/fill.
        // We'll keep HIGH to hold.
      }
      break;
      
    case NEUTRAL:
    default:
      stopAll();
      break;
  }
}

void updateServo() {
  // 360 Servo: 90=Stop, >90=CW, <90=CCW
  
  switch (currentEmotion) {
    case HAPPY: // Fast Wag
      if (servoState == 0) {
        myServo.write(120); // Move one way
        if (currentMillis - servoTimer > 200) {
          servoState = 1;
          servoTimer = currentMillis;
        }
      } else {
        myServo.write(60); // Move other way
        if (currentMillis - servoTimer > 200) {
          servoState = 0;
          servoTimer = currentMillis;
        }
      }
      break;
      
    case SAD: // Slow Wag / Droop
      if (servoState == 0) {
        myServo.write(100); // Slow move
        if (currentMillis - servoTimer > 1000) {
          servoState = 1;
          servoTimer = currentMillis;
        }
      } else {
        myServo.write(80); // Slow move back
        if (currentMillis - servoTimer > 1000) {
          servoState = 0;
          servoTimer = currentMillis;
        }
      }
      break;
      
    case ANGRY: // Twitch
       if (servoState == 0) {
        myServo.write(150); // Fast jerk
        if (currentMillis - servoTimer > 100) {
          servoState = 1;
          servoTimer = currentMillis;
        }
      } else {
        myServo.write(90); // Stop
        if (currentMillis - servoTimer > 500) { // Wait
          servoState = 0;
          servoTimer = currentMillis;
        }
      }
      break;
      
    default:
      myServo.write(90); // Stop
      break;
  }
}

void updateVibration() {
  // Heartbeat simulation
  // Pattern: Pulse ... Pulse ... (BPM)
  // Or: Lub-Dub ... Lub-Dub
  
  int bpm = 60;
  int strength = 150;
  
  switch (currentEmotion) {
    case HAPPY: bpm = 100; strength = 200; break;
    case SAD: bpm = 50; strength = 100; break;
    case ANGRY: bpm = 130; strength = 255; break;
    case SURPRISED: bpm = 140; strength = 255; break;
    case NEUTRAL: bpm = 70; strength = 120; break;
  }
  
  long beatInterval = 60000 / bpm;
  
  // Simple single pulse for now
  if (vibState == 0) { // Pulse ON
    analogWrite(PIN_VIB, strength);
    if (currentMillis - vibTimer > 100) { // 100ms pulse
      vibState = 1;
      vibTimer = currentMillis;
    }
  } else { // Rest
    analogWrite(PIN_VIB, 0);
    if (currentMillis - vibTimer > (beatInterval - 100)) {
      vibState = 0;
      vibTimer = currentMillis;
    }
  }
}
