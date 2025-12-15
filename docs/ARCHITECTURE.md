# WakuWaku System Architecture

```mermaid
graph TD
    %% Styles
    classDef hardware fill:#f9f,stroke:#333,stroke-width:2px;
    classDef backend fill:#dfd,stroke:#333,stroke-width:2px;
    classDef frontend fill:#ddf,stroke:#333,stroke-width:2px;
    classDef storage fill:#ff9,stroke:#333,stroke-width:2px;

    subgraph Hardware [Hardware Layer]
        Webcam(Webcam):::hardware
        ESP32(ESP32 Robot):::hardware
    end

    subgraph Backend [Backend Server (Python/Flask)]
        CamCap[Camera Capture & Stream]:::backend
        YOLO[YOLOv11 Inference]:::backend
        Smooth[Smoothing & Aggregation]:::backend
        SocketS[Socket.IO Server]:::backend
        SerialMgr[Serial Controller]:::backend
        API[REST API Endpoints]:::backend
    end

    subgraph Storage [Data Layer]
        DB[(SQLite Database)]:::storage
    end

    subgraph Frontend [Frontend (Browser)]
        UI[Dashboard UI]:::frontend
        SocketC[Socket.IO Client]:::frontend
        Audio[Web Audio API]:::frontend
        Chart[Chart.js]:::frontend
        Views[Views: Dashboard, Control, Diary, Settings]:::frontend
    end

    %% Data Flow
    Webcam ==>|Raw Video| CamCap
    CamCap -.->|MJPEG Stream| UI
    CamCap -->|Frame| YOLO
    YOLO -->|Emotion/Confidence| Smooth
    
    Smooth -->|Aggregated State| SocketS
    Smooth -->|Log Data (10s)| DB
    
    SocketS ==>|Real-time Update| SocketC
    SocketC -->|Update DOM| UI
    SocketC -->|Trigger| Audio
    SocketC -->|Update| Chart
    
    UI -->|User Interaction| Views
    Views -->|API Requests| API
    
    API -->|Read/Write| DB
    API -->|Manual Control| SerialMgr
    
    SerialMgr ==>|UART Command| ESP32
    
    %% Feedback
    ESP32 -.->|Haptic/Motion| User((User))
    Audio -.->|Sound| User
    UI -.->|Visual| User
```
