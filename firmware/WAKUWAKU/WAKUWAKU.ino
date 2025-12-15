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
  FEAR,
  STOPPED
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

// --- Tuning Parameters (Default: Happy Mode) ---
int happyInflationDuration = 2000; // Decreased from 3000
int happyPumpPower = 255;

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
    newEmotion = STOPPED;
    stopAll();
  }
  else if (cmd.startsWith("SET_AIR")) {
    // Format: SET_AIR <duration> <power>
    // Example: SET_AIR 1500 255
    int firstSpace = cmd.indexOf(' ');
    int secondSpace = cmd.lastIndexOf(' ');
    
    if (firstSpace > 0 && secondSpace > firstSpace) {
      String durStr = cmd.substring(firstSpace + 1, secondSpace);
      String powStr = cmd.substring(secondSpace + 1);
      
      happyInflationDuration = durStr.toInt();
      happyPumpPower = powStr.toInt();
      
      Serial.print("AIR_UPDATED:");
      Serial.print(happyInflationDuration);
      Serial.print(",");
      Serial.println(happyPumpPower);
    }
    return; // Don't change emotion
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
      // Cycle: Inflate (Variable), Deflate (Variable)
      if (airState == 0) {
        // Inflate
        analogWrite(PIN_PUMP, happyPumpPower);
        digitalWrite(PIN_VALVE1, HIGH);
        digitalWrite(PIN_VALVE2, HIGH);
        digitalWrite(PIN_VALVE3, HIGH);
        if (currentMillis - airTimer > happyInflationDuration) {
          airState = 1;
          airTimer = currentMillis;
        }
      } else if (airState == 1) {
        // Deflate
        analogWrite(PIN_PUMP, 200); // Keep pump running as per LIMERO
        digitalWrite(PIN_VALVE1, LOW);
        digitalWrite(PIN_VALVE2, LOW);
        digitalWrite(PIN_VALVE3, LOW);
        if (currentMillis - airTimer > happyInflationDuration) {
          airState = 0;
          airTimer = currentMillis;
        }
      }
      break;
      
    case ANGRY: // Deep Breathing Guide (Calming Mode for Option B)
    case FEAR:
    case SAD:
      // Cycle: Deep Breath In (3000ms), Hold (1000ms), Deep Breath Out (3000ms)
      // "Calm down..."
      if (airState == 0) {
        // Inflate (Strongly)
        analogWrite(PIN_PUMP, 255); // MAX POWER
        digitalWrite(PIN_VALVE1, HIGH);
        digitalWrite(PIN_VALVE2, HIGH);
        digitalWrite(PIN_VALVE3, HIGH);
        if (currentMillis - airTimer > 3000) { // Decreased from 4000
          airState = 1;
          airTimer = currentMillis;
        }
      } else if (airState == 1) {
        // Hold (Briefly)
        analogWrite(PIN_PUMP, 200); // Stronger hold
        digitalWrite(PIN_VALVE1, HIGH);
        digitalWrite(PIN_VALVE2, HIGH);
        digitalWrite(PIN_VALVE3, HIGH);
        if (currentMillis - airTimer > 1000) {
          airState = 2;
          airTimer = currentMillis;
        }
      } else if (airState == 2) {
        // Deflate (Strongly)
        analogWrite(PIN_PUMP, 255); // MAX POWER
        digitalWrite(PIN_VALVE1, LOW);
        digitalWrite(PIN_VALVE2, LOW);
        digitalWrite(PIN_VALVE3, LOW);
        if (currentMillis - airTimer > 3000) { // Decreased from 4000
          airState = 0;
          airTimer = currentMillis;
        }
      }
      break;
      
    case SURPRISED: // Similar to Happy (Wakuwaku) or Calming? 
      // Let's make Surprised -> Calming as well, or keep it distinct?
      // Option B says "High Stress (Angry/Fearful)" -> Calming.
      // Surprised is usually short-term. Let's treat it as High Stress -> Calming.
      // Fallthrough to above logic if we want, or keep distinct.
      // For simplicity, let's map SURPRISED to Calming too.
      
      // (Copying logic or using fallthrough requires re-structuring switch)
      // Let's just use the same logic block by grouping cases.
      // RE-DOING SWITCH STRUCTURE BELOW via replace_string
      break;

    case NEUTRAL: // Life-like Slow Breathing (Option C: 21-50)
      // Very gentle: Inflate 2500ms, Deflate 2500ms, High Power
      if (airState == 0) {
        // Inflate
        analogWrite(PIN_PUMP, 255); // MAX POWER
        digitalWrite(PIN_VALVE1, HIGH);
        digitalWrite(PIN_VALVE2, HIGH);
        digitalWrite(PIN_VALVE3, HIGH);
        if (currentMillis - airTimer > 2500) { // Decreased from 3500
          airState = 1;
          airTimer = currentMillis;
        }
      } else if (airState == 1) {
        // Deflate
        analogWrite(PIN_PUMP, 200); // Faster deflate
        digitalWrite(PIN_VALVE1, LOW);
        digitalWrite(PIN_VALVE2, LOW);
        digitalWrite(PIN_VALVE3, LOW);
        if (currentMillis - airTimer > 2500) { // Decreased from 3500
          airState = 0;
          airTimer = currentMillis;
        }
      }
      break;

    case STOPPED:
      stopAll();
      break;

    default:
      stopAll();
      break;
  }
}

void updateServo() {
  // 360 Servo: 90=Stop, >90=CW, <90=CCW
  
  if (currentEmotion == STOPPED) {
    myServo.write(90);
    return;
  }
  
  switch (currentEmotion) {
    case HAPPY: // Fast Wag (Wider Range)
      if (servoState == 0) {
        myServo.write(135); // Increased range (was 120)
        if (currentMillis - servoTimer > 300) { // Faster (was 400)
          servoState = 1;
          servoTimer = currentMillis;
        }
      } else {
        myServo.write(45); // Increased range (was 60)
        if (currentMillis - servoTimer > 300) { // Faster (was 400)
          servoState = 0;
          servoTimer = currentMillis;
        }
      }
      break;
      
    case SAD: // Slow Wag / Droop (More visible)
      if (servoState == 0) {
        myServo.write(110); // Increased range (was 100)
        if (currentMillis - servoTimer > 1000) {
          servoState = 1;
          servoTimer = currentMillis;
        }
      } else {
        myServo.write(70); // Increased range (was 80)
        if (currentMillis - servoTimer > 1000) {
          servoState = 0;
          servoTimer = currentMillis;
        }
      }
      break;
      
    case ANGRY: // Twitch (Stronger)
       if (servoState == 0) {
        myServo.write(160); // Stronger jerk (was 150)
        if (currentMillis - servoTimer > 100) {
          servoState = 1;
          servoTimer = currentMillis;
        }
      } else {
        myServo.write(90); // Stop
        if (currentMillis - servoTimer > 400) { // Faster recovery (was 500)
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
  if (currentEmotion == STOPPED) {
    analogWrite(PIN_VIB, 0);
    return;
  }

  // Heartbeat simulation
  int bpm = 60;
  int strength = 150;
  bool isHeartbeat = false; // false: Single Pulse, true: Lub-Dub (Heartbeat)
  
  switch (currentEmotion) {
    case HAPPY:     bpm = 100; strength = 200; isHeartbeat = false; break;
    case SAD:       bpm = 50;  strength = 100; isHeartbeat = true;  break;
    case ANGRY:     bpm = 130; strength = 255; isHeartbeat = false; break;
    case SURPRISED: bpm = 140; strength = 255; isHeartbeat = false; break;
    case NEUTRAL:   bpm = 60;  strength = 120; isHeartbeat = true;  break;
    default:        bpm = 60;  strength = 120; isHeartbeat = true;  break;
  }
  
  long beatInterval = 60000 / bpm;
  
  if (!isHeartbeat) {
    // Single Pulse Pattern (Simple)
    if (vibState == 0) { // Pulse ON
      analogWrite(PIN_VIB, strength);
      if (currentMillis - vibTimer > 100) {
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
  } else {
    // Heartbeat Pattern (Lub-Dub)
    // State: 0=Lub, 1=Gap, 2=Dub, 3=Rest
    if (vibState == 0) {
      analogWrite(PIN_VIB, strength);
      if (currentMillis - vibTimer > 100) {
        vibState = 1;
        vibTimer = currentMillis;
      }
    } else if (vibState == 1) {
      analogWrite(PIN_VIB, 0);
      if (currentMillis - vibTimer > 100) {
        vibState = 2;
        vibTimer = currentMillis;
      }
    } else if (vibState == 2) {
      analogWrite(PIN_VIB, (int)(strength * 0.8)); // Second beat slightly softer
      if (currentMillis - vibTimer > 100) {
        vibState = 3;
        vibTimer = currentMillis;
      }
    } else {
      analogWrite(PIN_VIB, 0);
      if (currentMillis - vibTimer > (beatInterval - 300)) {
        vibState = 0;
        vibTimer = currentMillis;
      }
    }
  }
}
