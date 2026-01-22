# 🚗 Indian ANPR System

**Automatic Number Plate Recognition for Society Gate Security**

A complete vehicle tracking system using AI-powered license plate detection and recognition.

![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)
![YOLOv8](https://img.shields.io/badge/YOLOv8-Detection-orange.svg)
![PaddleOCR](https://img.shields.io/badge/PaddleOCR-Recognition-green.svg)
![Streamlit](https://img.shields.io/badge/Streamlit-Web_App-red.svg)

## ✨ Features

- 🎯 **YOLOv8 Detection** - High-accuracy plate detection (92% mAP)
- 📝 **PaddleOCR** - Fast Indian plate recognition (~90% accuracy)
- 📹 **Real-time Video** - Webcam + video file support
- 🌐 **Streamlit Dashboard** - Modern, responsive web interface
- 📊 **Excel Logging** - Auto-tracks entry/exit times
- 🔍 **Search & Filter** - Find vehicle records easily

## 🚀 Quick Start

### 1. Install Dependencies

```bash
cd c:\Users\vishw\Desktop\PROJECTS\ANPR-System
pip install -r requirements.txt
```

### 2. Run the Web App

```bash
streamlit run app.py
```

Open http://localhost:8501 in your browser.

## 📁 Project Structure

```
ANPR-System/
├── app.py                    # Streamlit web application
├── src/
│   ├── yolo_detector.py      # YOLOv8 plate detection
│   ├── indian_recognizer.py  # PaddleOCR for Indian plates
│   ├── vehicle_tracker.py    # Entry/exit tracking
│   └── data_manager.py       # Excel data storage
├── vehicle_log.xlsx          # Auto-generated log file
└── requirements.txt
```

## 🖥️ Web App Pages

| Page | Description |
|------|-------------|
| 🏠 Home | Dashboard with live stats, quick actions |
| 🎥 Live Detection | Webcam or video file processing |
| 📋 Vehicle Log | Search, filter, export records |
| ⚙️ Settings | Configure thresholds and paths |

## 📊 Excel Log Format

The system automatically logs vehicles with:

| Column | Description |
|--------|-------------|
| Plate Number | Detected plate (e.g., `MH12AB1234`) |
| Entry Time | When vehicle entered |
| Exit Time | When vehicle exited |
| Duration | Time spent inside |

## 🇮🇳 Indian Plate Formats Supported

- Standard: `MH12AB1234`
- Commercial: `MH12A1234`
- All Indian state codes (MH, DL, KA, TN, etc.)

## ⌨️ Controls

### Webcam Mode
| Key | Action |
|-----|--------|
| Start | Begin detection |
| Stop | Pause detection |

### Video Mode
| Action | Description |
|--------|-------------|
| Upload | Select video file |
| Process | Analyze video for plates |

## 📦 Dependencies

- `streamlit` - Web interface
- `ultralytics` - YOLOv8 detection
- `paddleocr` - Indian OCR
- `opencv-python` - Image processing
- `openpyxl` - Excel handling
- `pandas` - Data management

## 🔧 Configuration

Edit settings in the web app or modify:
- Detection confidence threshold
- Exit timeout (minutes)
- Excel file path

## License

MIT License
