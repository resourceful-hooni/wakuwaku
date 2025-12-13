char air_data; // 변수 선언 추가

void setup() {
  // put your setup code here, to run once:
  pinMode(16, OUTPUT); // Pump control
  pinMode(17, OUTPUT); // Valve 1 body
  pinMode(18, OUTPUT); // Valve 2 tail
  pinMode(19, OUTPUT); // Valve 3 flow out
  Serial.begin(9600);
}

void loop() {
  // put your main code here, to run repeatedly:
  while (Serial.available()) {
    air_data = Serial.read();
    
    if (air_data == '1') { // fast breathe in
      analogWrite(16, 255);
      digitalWrite(17, HIGH);
      digitalWrite(18, HIGH);
      digitalWrite(19, HIGH);
      delay(2000);
      break;
    }
    
    if (air_data == '2') { // slow breathe in
      analogWrite(16, 200);
      digitalWrite(17, HIGH);
      digitalWrite(18, HIGH);
      digitalWrite(19, HIGH);
      delay(2000);
      break;
    }
    
    if (air_data == '3') { // fast breathe out
      analogWrite(16, 200);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(2000);
      break;
    }
    
    if (air_data == '4') { // slow breathe out
      analogWrite(16, 200);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(2000);
      break;
    }
    
    if (air_data == '5') { // Scenario 1 wakuwaku body & tail
      // 패턴 1: Fast inflate
      analogWrite(16, 255);
      digitalWrite(17, HIGH);
      digitalWrite(18, HIGH);
      digitalWrite(19, HIGH);
      delay(1000);
      
      analogWrite(16, 255);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      // 패턴 2: Fast inflate
      analogWrite(16, 220);
      digitalWrite(17, HIGH);
      digitalWrite(18, HIGH);
      digitalWrite(19, HIGH);
      delay(1000);
      
      analogWrite(16, 220);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
        // 패턴 1: Fast inflate
      analogWrite(16, 255);
      digitalWrite(17, HIGH);
      digitalWrite(18, HIGH);
      digitalWrite(19, HIGH);
      delay(1000);
      
      analogWrite(16, 255);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      // 패턴 2: Fast inflate
      analogWrite(16, 220);
      digitalWrite(17, HIGH);
      digitalWrite(18, HIGH);
      digitalWrite(19, HIGH);
      delay(1000);
      
      analogWrite(16, 220);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
        // 패턴 1: Fast inflate
      analogWrite(16, 255);
      digitalWrite(17, HIGH);
      digitalWrite(18, HIGH);
      digitalWrite(19, HIGH);
      delay(1000);
      
      analogWrite(16, 255);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      // 패턴 2: Fast inflate
      analogWrite(16, 220);
      digitalWrite(17, HIGH);
      digitalWrite(18, HIGH);
      digitalWrite(19, HIGH);
      delay(1000);
      
      analogWrite(16, 220);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
        // 패턴 1: Fast inflate
      analogWrite(16, 255);
      digitalWrite(17, HIGH);
      digitalWrite(18, HIGH);
      digitalWrite(19, HIGH);
      delay(1000);
      
      analogWrite(16, 255);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      // 패턴 2: Fast inflate
      analogWrite(16, 220);
      digitalWrite(17, HIGH);
      digitalWrite(18, HIGH);
      digitalWrite(19, HIGH);
      delay(1000);
      
      analogWrite(16, 220);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
        // 패턴 1: Fast inflate
      analogWrite(16, 255);
      digitalWrite(17, HIGH);
      digitalWrite(18, HIGH);
      digitalWrite(19, HIGH);
      delay(1000);
      
      analogWrite(16, 255);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      // 패턴 2: Fast inflate
      analogWrite(16, 220);
      digitalWrite(17, HIGH);
      digitalWrite(18, HIGH);
      digitalWrite(19, HIGH);
      delay(1000);
      
      analogWrite(16, 220);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
    
      break;
    }
    
    if (air_data == '6') { // Scenario 2 Wakuwaku body only
      // Body만 작동
      analogWrite(16, 255);
      digitalWrite(17, HIGH);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 255);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 220);
      digitalWrite(17, HIGH);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 220);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 200);
      digitalWrite(17, HIGH);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 200);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
       analogWrite(16, 255);
      digitalWrite(17, HIGH);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 255);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 220);
      digitalWrite(17, HIGH);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 220);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 200);
      digitalWrite(17, HIGH);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 200);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
       analogWrite(16, 255);
      digitalWrite(17, HIGH);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 255);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 220);
      digitalWrite(17, HIGH);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 220);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 200);
      digitalWrite(17, HIGH);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 200);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      break;
    }
    
    if (air_data == '7') { // Scenario 3 WakuWaku tail only
      // Tail만 작동
      analogWrite(16, 255);
      digitalWrite(17, LOW);
      digitalWrite(18, HIGH);
      digitalWrite(19, LOW);
      delay(500);
      
      analogWrite(16, 255);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 255);
      digitalWrite(17, LOW);
      digitalWrite(18, HIGH);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 255);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 255);
      digitalWrite(17, LOW);
      digitalWrite(18, HIGH);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 200);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);

        analogWrite(16, 200);
      digitalWrite(17, LOW);
      digitalWrite(18, HIGH);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 200);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 200);
      digitalWrite(17, LOW);
      digitalWrite(18, HIGH);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 200);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 180);
      digitalWrite(17, LOW);
      digitalWrite(18, HIGH);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 180);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
       analogWrite(16, 255);
      digitalWrite(17, LOW);
      digitalWrite(18, HIGH);
      digitalWrite(19, LOW);
      delay(500);
      
      analogWrite(16, 255);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 255);
      digitalWrite(17, LOW);
      digitalWrite(18, HIGH);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 255);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 255);
      digitalWrite(17, LOW);
      digitalWrite(18, HIGH);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 200);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);

        analogWrite(16, 200);
      digitalWrite(17, LOW);
      digitalWrite(18, HIGH);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 200);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 200);
      digitalWrite(17, LOW);
      digitalWrite(18, HIGH);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 200);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 180);
      digitalWrite(17, LOW);
      digitalWrite(18, HIGH);
      digitalWrite(19, LOW);
      delay(1000);
      
      analogWrite(16, 180);
      digitalWrite(17, LOW);
      digitalWrite(18, LOW);
      digitalWrite(19, LOW);
      delay(1000);
      break;
    }
    
    // else - breathe all out (기본 동작)
    break;
  }
}
