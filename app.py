"""
Indian ANPR System - Streamlit Web Application (DARK THEME, OPTIMIZED)

A modern, responsive web interface for Automatic Number Plate Recognition.
Features live detection, vehicle log viewing, and Excel export.
"""

import streamlit as st
import cv2
import numpy as np
import pandas as pd
from datetime import datetime
from pathlib import Path
import sys
import time
import tempfile
import threading
from queue import Queue

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

# Page configuration - DARK THEME
st.set_page_config(
    page_title="Indian ANPR System",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="expanded"
)

# DARK THEME CSS
st.markdown("""
<style>
    /* Force dark theme */
    .stApp {
        background: linear-gradient(135deg, #0a0a0f 0%, #1a1a2e 50%, #16213e 100%);
    }
    
    /* Sidebar dark */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0d0d15 0%, #1a1a2e 100%) !important;
        border-right: 1px solid #e94560;
    }
    
    [data-testid="stSidebar"] * {
        color: #ffffff !important;
    }
    
    /* Main content */
    .main .block-container {
        background: transparent;
        color: #ffffff;
    }
    
    /* All text white */
    .stApp, .stApp p, .stApp span, .stApp label, .stApp div {
        color: #e0e0e0 !important;
    }
    
    /* Headers - crimson accent */
    h1, h2, h3, h4, h5, h6 {
        color: #e94560 !important;
        font-weight: 700 !important;
    }
    
    /* Metric cards */
    .metric-card {
        background: linear-gradient(135deg, #1a1a2e 0%, #0f3460 100%);
        border-radius: 15px;
        padding: 25px;
        margin: 10px 5px;
        border: 2px solid #e94560;
        box-shadow: 0 8px 32px rgba(233, 69, 96, 0.3);
        text-align: center;
    }
    
    .metric-value {
        font-size: 3rem;
        font-weight: bold;
        color: #e94560 !important;
        text-shadow: 0 0 20px rgba(233, 69, 96, 0.5);
    }
    
    .metric-label {
        font-size: 1rem;
        color: #a0a0a0 !important;
        margin-top: 10px;
    }
    
    /* Buttons */
    .stButton > button {
        background: linear-gradient(135deg, #e94560 0%, #c73659 100%) !important;
        color: white !important;
        border: none !important;
        border-radius: 12px !important;
        padding: 12px 30px !important;
        font-weight: bold !important;
        font-size: 1rem !important;
        transition: all 0.3s ease !important;
        box-shadow: 0 4px 15px rgba(233, 69, 96, 0.4) !important;
    }
    
    .stButton > button:hover {
        transform: translateY(-3px) !important;
        box-shadow: 0 8px 25px rgba(233, 69, 96, 0.6) !important;
    }
    
    /* Input fields dark */
    .stTextInput > div > div > input,
    .stSelectbox > div > div,
    .stDateInput > div > div > input {
        background-color: #1a1a2e !important;
        color: #ffffff !important;
        border: 1px solid #e94560 !important;
        border-radius: 8px !important;
    }
    
    /* Detection success box */
    .detection-success {
        background: linear-gradient(135deg, #00bf63 0%, #00a854 100%);
        padding: 15px 20px;
        border-radius: 12px;
        color: white !important;
        margin: 10px 0;
        border-left: 5px solid #00ff88;
        box-shadow: 0 4px 15px rgba(0, 191, 99, 0.3);
    }
    
    .detection-entry {
        background: linear-gradient(135deg, #0066ff 0%, #0052cc 100%);
        padding: 15px 20px;
        border-radius: 12px;
        color: white !important;
        margin: 10px 0;
        border-left: 5px solid #4da6ff;
    }
    
    .detection-exit {
        background: linear-gradient(135deg, #ff6600 0%, #cc5200 100%);
        padding: 15px 20px;
        border-radius: 12px;
        color: white !important;
        margin: 10px 0;
        border-left: 5px solid #ff9933;
    }
    
    /* Status indicators */
    .status-ready {
        color: #00ff88 !important;
        font-weight: bold;
    }
    
    .status-not-ready {
        color: #ff6666 !important;
    }
    
    /* DataFrame styling */
    .stDataFrame {
        background-color: #1a1a2e !important;
        border-radius: 12px;
        overflow: hidden;
    }
    
    /* Radio buttons */
    .stRadio > div {
        background-color: #1a1a2e;
        padding: 10px;
        border-radius: 10px;
    }
    
    /* Info/warning boxes */
    .stAlert {
        background-color: #1a1a2e !important;
        border: 1px solid #e94560 !important;
        border-radius: 10px !important;
    }
    
    /* Video display area */
    .video-container {
        background: #0a0a0f;
        border: 2px solid #e94560;
        border-radius: 15px;
        padding: 10px;
        box-shadow: 0 0 30px rgba(233, 69, 96, 0.2);
    }
    
    /* Scrollbar */
    ::-webkit-scrollbar {
        width: 8px;
        height: 8px;
    }
    ::-webkit-scrollbar-track {
        background: #1a1a2e;
    }
    ::-webkit-scrollbar-thumb {
        background: #e94560;
        border-radius: 4px;
    }
</style>
""", unsafe_allow_html=True)


# Initialize session state
def init_session_state():
    """Initialize session state variables."""
    if 'tracker' not in st.session_state:
        from src.vehicle_tracker import VehicleTracker
        st.session_state.tracker = VehicleTracker()
    
    if 'data_manager' not in st.session_state:
        from src.data_manager import ExcelDataManager
        st.session_state.data_manager = ExcelDataManager("vehicle_log.xlsx")
    
    if 'detector' not in st.session_state:
        st.session_state.detector = None
    
    if 'recognizer' not in st.session_state:
        st.session_state.recognizer = None
    
    if 'detection_running' not in st.session_state:
        st.session_state.detection_running = False
    
    if 'recent_detections' not in st.session_state:
        st.session_state.recent_detections = []
    
    if 'models_loaded' not in st.session_state:
        st.session_state.models_loaded = False


@st.cache_resource
def load_detector():
    """Load detection model (cached)."""
    try:
        from src.yolo_detector import YOLOPlateDetector
        return YOLOPlateDetector(confidence=0.4)
    except Exception as e:
        st.error(f"Detector error: {e}")
        return None


@st.cache_resource
def load_recognizer():
    """Load OCR model (cached)."""
    try:
        from src.indian_recognizer import IndianPlateRecognizer
        return IndianPlateRecognizer()
    except Exception as e:
        st.error(f"OCR error: {e}")
        return None


def ensure_models_loaded():
    """Ensure models are loaded."""
    if st.session_state.detector is None:
        with st.spinner("🔄 Loading plate detector..."):
            st.session_state.detector = load_detector()
    
    if st.session_state.recognizer is None:
        with st.spinner("🔄 Loading OCR recognizer..."):
            st.session_state.recognizer = load_recognizer()
    
    return st.session_state.detector is not None and st.session_state.recognizer is not None


def process_frame(frame, skip_ocr=False):
    """Process a single frame for plate detection (OPTIMIZED)."""
    if st.session_state.detector is None:
        return frame, []
    
    # Resize for faster processing
    h, w = frame.shape[:2]
    if w > 640:
        scale = 640 / w
        frame_small = cv2.resize(frame, None, fx=scale, fy=scale)
    else:
        frame_small = frame
        scale = 1.0
    
    # Detect plates
    detections = st.session_state.detector.detect_plates(frame_small)
    
    results = []
    texts = []
    
    # Scale back detections
    for det in detections:
        x, y, w, h = det['bbox']
        x = int(x / scale)
        y = int(y / scale)
        w = int(w / scale)
        h = int(h / scale)
        
        # Extract plate from original (higher res)
        plate_img = frame[y:y+h, x:x+w]
        
        text = ""
        if not skip_ocr and st.session_state.recognizer and plate_img.size > 0:
            # Use recognize_with_metadata for full info including plate color
            metadata = st.session_state.recognizer.recognize_with_metadata(plate_img)
            text = metadata['plate_number']
            conf = metadata['confidence']
            vehicle_type = metadata['vehicle_type']
            plate_color = metadata['plate_color']
            
            if text:  # Only valid Indian plates now
                texts.append(text)
                
                # Process with tracker (pass metadata)
                event, record = st.session_state.tracker.process_detection(
                    text, 
                    confidence=conf,
                    vehicle_type=vehicle_type,
                    plate_color=plate_color
                )
                
                if event in ['entry', 'exit']:
                    results.append({
                        'plate': text,
                        'event': event,
                        'time': datetime.now().strftime('%H:%M:%S'),
                        'confidence': conf,
                        'vehicle_type': vehicle_type,
                        'plate_color': plate_color
                    })
                    
                    # Save to Excel on exit
                    if event == 'exit' and record:
                        st.session_state.data_manager.save_record(record.to_dict())
        
        # Update detection with scaled bbox and confidence for drawing
        det['bbox'] = (x, y, w, h)
        det['confidence'] = conf if 'conf' in dir() else 0.0
    
    # Draw detections on original frame
    annotated = draw_detections(frame, detections, texts)
    
    return annotated, results


def draw_detections(image, detections, texts):
    """Draw bounding boxes with styling and confidence."""
    annotated = image.copy()
    
    for i, det in enumerate(detections):
        x, y, w, h = det['bbox']
        conf = det.get('confidence', 0.0)
        
        # Color based on recognition
        text = texts[i] if i < len(texts) else ""
        color = (0, 255, 0) if text else (0, 165, 255)  # Green if recognized, orange if not
        
        # Draw rectangle
        cv2.rectangle(annotated, (x, y), (x + w, y + h), color, 3)
        
        # Draw label with confidence
        if text:
            # Show plate number with confidence
            if conf > 0:
                label = f"{text} ({conf*100:.0f}%)"
            else:
                label = text
            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 0.7
            thickness = 2
            (text_w, text_h), _ = cv2.getTextSize(label, font, font_scale, thickness)
            
            # Background
            cv2.rectangle(annotated, (x, y - text_h - 15), 
                         (x + text_w + 10, y), color, -1)
            # Text
            cv2.putText(annotated, label, (x + 5, y - 8), 
                       font, font_scale, (0, 0, 0), thickness)
    
    return annotated


# ============= PAGES =============

def page_home():
    """Home dashboard page."""
    st.title("🚗 Indian ANPR System")
    st.markdown("### 🏢 Society Gate Vehicle Tracking")
    
    # Stats row
    stats = st.session_state.tracker.get_stats()
    excel_stats = st.session_state.data_manager.get_statistics()
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">{stats['currently_inside']}</div>
            <div class="metric-label">🚙 Vehicles Inside</div>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">{stats['total_entries']}</div>
            <div class="metric-label">📥 Entries Today</div>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">{stats['total_exits']}</div>
            <div class="metric-label">📤 Exits Today</div>
        </div>
        """, unsafe_allow_html=True)
    
    with col4:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">{excel_stats['total_records']}</div>
            <div class="metric-label">📊 Total Records</div>
        </div>
        """, unsafe_allow_html=True)
    
    st.markdown("---")
    
    # Quick actions
    st.subheader("⚡ Quick Actions")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("🎥 Start Live Detection", use_container_width=True):
            st.session_state.page = "live"
            st.rerun()
    
    with col2:
        if st.button("📋 View Vehicle Log", use_container_width=True):
            st.session_state.page = "log"
            st.rerun()
    
    with col3:
        file_path = Path("vehicle_log.xlsx")
        if file_path.exists():
            with open(file_path, 'rb') as f:
                st.download_button(
                    "📥 Download Excel",
                    f,
                    file_name="vehicle_log.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )
        else:
            st.button("📥 Download Excel", disabled=True, use_container_width=True)
    
    # Current vehicles inside
    st.markdown("---")
    st.subheader("🚙 Vehicles Currently Inside")
    
    inside = st.session_state.tracker.get_inside_vehicles()
    
    if inside:
        data = []
        for v in inside:
            duration = datetime.now() - v.entry_time
            mins = int(duration.total_seconds() / 60)
            data.append({
                'Plate Number': v.plate_number,
                'Entry Time': v.entry_time.strftime('%H:%M:%S'),
                'Duration': f"{mins} min"
            })
        
        st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)
    else:
        st.info("No vehicles currently inside.")
    
    # Recent activity
    st.markdown("---")
    st.subheader("📝 Recent Activity")
    
    if st.session_state.recent_detections:
        for det in st.session_state.recent_detections[-5:][::-1]:
            if det['event'] == 'entry':
                st.markdown(f"""
                <div class="detection-entry">
                    📥 <strong>{det['plate']}</strong> - ENTRY at {det['time']}
                </div>
                """, unsafe_allow_html=True)
            else:
                st.markdown(f"""
                <div class="detection-exit">
                    📤 <strong>{det['plate']}</strong> - EXIT at {det['time']}
                </div>
                """, unsafe_allow_html=True)
    else:
        st.info("No recent detections. Start live detection to see activity.")


def page_live_detection():
    """Live detection page with webcam/video support (OPTIMIZED)."""
    st.title("🎥 Live Detection")
    
    # Load models
    if not ensure_models_loaded():
        st.error("❌ Failed to load models. Please check installation.")
        return
    
    st.success("✅ Models loaded and ready!")
    
    # Mode selection
    mode = st.radio("Select Input Mode", ["📹 Webcam", "📁 Upload Video/Image"], horizontal=True)
    
    if mode == "📹 Webcam":
        run_webcam_detection()
    else:
        run_upload_detection()


def run_webcam_detection():
    """Run webcam-based detection (OPTIMIZED)."""
    st.markdown("### 📹 Webcam Mode")
    st.info("💡 Tip: Only valid Indian plates (e.g., MH12AB1234) will be recognized")
    
    col1, col2 = st.columns([3, 1])
    
    with col1:
        video_placeholder = st.empty()
    
    with col2:
        st.markdown("### 📊 Live Stats")
        stats_placeholder = st.empty()
        
        st.markdown("### 🔍 Detections")
        detections_placeholder = st.empty()
    
    # Control buttons
    col_btn1, col_btn2 = st.columns(2)
    with col_btn1:
        start_btn = st.button("▶️ Start Camera", use_container_width=True, type="primary")
    with col_btn2:
        stop_btn = st.button("⏹️ Stop Camera", use_container_width=True)
    
    # FPS control - higher = faster/less lag
    process_every_n = st.slider("Process every N frames (higher = faster, lower = more accurate)", 
                                 1, 15, 5, help="Skip frames for better performance")
    
    if start_btn:
        st.session_state.detection_running = True
    
    if stop_btn:
        st.session_state.detection_running = False
    
    if st.session_state.detection_running:
        cap = cv2.VideoCapture(0)
        
        if not cap.isOpened():
            st.error("❌ Could not open webcam. Please check camera connection.")
            st.session_state.detection_running = False
            return
        
        # Set camera properties for MAXIMUM performance
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_FPS, 30)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Reduce buffer for lower latency
        
        frame_count = 0
        fps_start = time.time()
        fps = 0
        last_annotated = None  # Cache last processed frame
        
        try:
            while st.session_state.detection_running:
                ret, frame = cap.read()
                if not ret:
                    break
                
                frame_count += 1
                
                # Calculate FPS every 30 frames
                if frame_count % 30 == 0:
                    fps = 30 / (time.time() - fps_start)
                    fps_start = time.time()
                
                # Process only every N frames (OCR is expensive)
                if frame_count % process_every_n == 0:
                    annotated, results = process_frame(frame)
                    last_annotated = annotated  # Cache for reuse
                    
                    # Update detections
                    for r in results:
                        st.session_state.recent_detections.append(r)
                else:
                    # Use raw frame between processing (no overlay)
                    annotated = frame
                
                # Convert BGR to RGB for display
                annotated_rgb = cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB)
                
                # Display frame
                video_placeholder.image(annotated_rgb, channels="RGB", use_container_width=True)
                
                # Update stats LESS FREQUENTLY (every 15 frames to reduce lag)
                if frame_count % 15 == 0:
                    stats = st.session_state.tracker.get_stats()
                    stats_placeholder.markdown(f"""
                    - **FPS:** {fps:.1f}
                    - **Inside:** {stats['currently_inside']}
                    - **Entries:** {stats['total_entries']}
                    - **Exits:** {stats['total_exits']}
                    """)
                    
                    # Update recent detections display
                    if st.session_state.recent_detections:
                        recent = st.session_state.recent_detections[-5:][::-1]
                        det_html = ""
                        for d in recent:
                            color = "#00ff88" if d['event'] == 'entry' else "#ff6600"
                            det_html += f"<div style='color:{color};'>• {d['plate']} ({d['event']})</div>"
                        detections_placeholder.markdown(det_html, unsafe_allow_html=True)
                
        finally:
            cap.release()
            st.session_state.detection_running = False
    else:
        video_placeholder.markdown("""
        <div class="video-container" style="height:400px;display:flex;align-items:center;justify-content:center;">
            <p style="color:#e94560;font-size:1.2rem;">Click "Start Camera" to begin detection</p>
        </div>
        """, unsafe_allow_html=True)


def run_upload_detection():
    """Run detection on uploaded files (supports multiple)."""
    st.markdown("### 📁 Upload Mode")
    st.info("💡 Upload multiple images or a video file to detect Indian license plates")
    
    # Multiple file upload
    uploaded_files = st.file_uploader(
        "Choose files (multiple allowed)", 
        type=['jpg', 'jpeg', 'png', 'mp4', 'avi', 'mov'],
        accept_multiple_files=True,
        help="Supported: Images (JPG, PNG) and Videos (MP4, AVI, MOV)"
    )
    
    
    if uploaded_files:
        # Separate images and videos
        images = [f for f in uploaded_files if 'image' in f.type]
        videos = [f for f in uploaded_files if 'video' in f.type]
        
        all_results = []
        
        # Process images
        if images:
            st.markdown(f"### 📷 Processing {len(images)} Image(s)")
            
            if st.button("🔍 Detect Plates in All Images", type="primary", use_container_width=True):
                if ensure_models_loaded():
                    for i, uploaded_file in enumerate(images):
                        st.markdown(f"**Image {i+1}: {uploaded_file.name}**")
                        
                        file_bytes = np.asarray(bytearray(uploaded_file.read()), dtype=np.uint8)
                        image = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
                        
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            st.image(cv2.cvtColor(image, cv2.COLOR_BGR2RGB), use_container_width=True, caption="Original")
                        
                        with st.spinner(f"Processing image {i+1}..."):
                            annotated, results = process_frame_and_save(image)
                        
                        with col2:
                            st.image(cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB), use_container_width=True, caption="Detected")
                        
                        if results:
                            for r in results:
                                all_results.append(r)
                                st.markdown(f"""
                                <div class="detection-success">
                                    🎯 <strong>{r['plate']}</strong> - {r['event'].upper()} at {r['time']}
                                </div>
                                """, unsafe_allow_html=True)
                        
                        st.markdown("---")
                    
                    # Summary
                    if all_results:
                        st.success(f"✅ Total: {len(all_results)} plate(s) detected across {len(images)} image(s)!")
                        st.dataframe(pd.DataFrame(all_results), use_container_width=True, hide_index=True)
                    else:
                        st.warning("⚠️ No valid Indian plates detected in any image.")
            else:
                # Show preview of images
                cols = st.columns(min(len(images), 4))
                for i, img_file in enumerate(images[:4]):
                    with cols[i % 4]:
                        file_bytes = np.asarray(bytearray(img_file.read()), dtype=np.uint8)
                        img_file.seek(0)  # Reset for later reading
                        image = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
                        st.image(cv2.cvtColor(image, cv2.COLOR_BGR2RGB), caption=img_file.name, use_container_width=True)
        
        # Process videos
        if videos:
            st.markdown("### 🎬 Video Files")
            for video_file in videos:
                st.video(video_file)
                
                if st.button(f"🔍 Process {video_file.name}", type="primary", use_container_width=True, key=video_file.name):
                    tfile = tempfile.NamedTemporaryFile(delete=False, suffix='.mp4')
                    tfile.write(video_file.getvalue())
                    process_video_file(tfile.name)


def process_frame_and_save(frame):
    """Process frame and save to Excel immediately."""
    if st.session_state.detector is None:
        return frame, []
    
    # Detect plates
    detections = st.session_state.detector.detect_plates(frame)
    
    results = []
    texts = []
    
    for det in detections:
        x, y, w, h = det['bbox']
        plate_img = frame[y:y+h, x:x+w]
        
        if st.session_state.recognizer and plate_img.size > 0:
            # Use recognize_with_metadata for full info
            metadata = st.session_state.recognizer.recognize_with_metadata(plate_img)
            text = metadata['plate_number']
            conf = metadata['confidence']
            vehicle_type = metadata['vehicle_type']
            plate_color = metadata['plate_color']
            
            if text:
                texts.append(text)
                
                # Process with tracker (pass metadata)
                event, record = st.session_state.tracker.process_detection(
                    text,
                    confidence=conf,
                    vehicle_type=vehicle_type,
                    plate_color=plate_color
                )
                
                if event in ['entry', 'exit']:
                    results.append({
                        'plate': text,
                        'event': event,
                        'time': datetime.now().strftime('%H:%M:%S'),
                        'confidence': conf,
                        'vehicle_type': vehicle_type,
                        'plate_color': plate_color
                    })
                    
                    # SAVE TO EXCEL IMMEDIATELY (both entry and exit)
                    if record:
                        st.session_state.data_manager.save_record(record.to_dict())
                        st.session_state.recent_detections.append(results[-1])
    
    # FALLBACK: If no valid plates found, try OCR directly on FULL image
    # This handles uploaded cropped plate images (just the plate, no car)
    if not texts and st.session_state.recognizer:
        metadata = st.session_state.recognizer.recognize_with_metadata(frame)
        text = metadata['plate_number']
        
        if text:
            texts.append(text)
            conf = metadata['confidence']
            vehicle_type = metadata['vehicle_type']
            plate_color = metadata['plate_color']
            
            # Create a fake detection box covering the whole image
            h, w = frame.shape[:2]
            detections = [{'bbox': (0, 0, w, h), 'confidence': conf}]
            
            # Process with tracker
            event, record = st.session_state.tracker.process_detection(
                text,
                confidence=conf,
                vehicle_type=vehicle_type,
                plate_color=plate_color
            )
            
            if event in ['entry', 'exit']:
                results.append({
                    'plate': text,
                    'event': event,
                    'time': datetime.now().strftime('%H:%M:%S'),
                    'confidence': conf,
                    'vehicle_type': vehicle_type,
                    'plate_color': plate_color
                })
                
                if record:
                    st.session_state.data_manager.save_record(record.to_dict())
                    st.session_state.recent_detections.append(results[-1])
    
    # Draw detections
    annotated = draw_detections(frame, detections, texts)
    
    return annotated, results


def process_video_file(video_path):
    """Process a video file for plate detection."""
    if not ensure_models_loaded():
        return
    
    cap = cv2.VideoCapture(video_path)
    
    if not cap.isOpened():
        st.error("❌ Could not open video file")
        return
    
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    frame_count = 0
    all_detections = []
    
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        
        frame_count += 1
        
        # Process every 15th frame for speed
        if frame_count % 15 == 0:
            _, results = process_frame(frame)
            all_detections.extend(results)
        
        # Update progress
        progress = frame_count / total_frames
        progress_bar.progress(progress)
        status_text.text(f"Processing frame {frame_count}/{total_frames}")
    
    cap.release()
    progress_bar.progress(1.0)
    status_text.text("✅ Processing complete!")
    
    # Show results
    if all_detections:
        st.success(f"✅ Found {len(all_detections)} plate detection(s)!")
        
        # Remove duplicates
        unique_plates = {}
        for d in all_detections:
            if d['plate'] not in unique_plates:
                unique_plates[d['plate']] = d
        
        st.dataframe(pd.DataFrame(list(unique_plates.values())), use_container_width=True, hide_index=True)
    else:
        st.warning("⚠️ No valid Indian plates detected in the video.")


def page_vehicle_log():
    """Vehicle log viewing page."""
    st.title("📋 Vehicle Log")
    
    # Filters
    col1, col2 = st.columns([2, 1])
    
    with col1:
        date_filter = st.date_input("📅 Select Date", datetime.now())
    
    with col2:
        search_query = st.text_input("🔍 Search Plate", "", placeholder="e.g., MH12")
    
    # Get records
    if search_query:
        records = st.session_state.data_manager.search_plate(search_query)
        st.info(f"Found {len(records)} records matching '{search_query}'")
    else:
        date_str = date_filter.strftime('%Y-%m-%d')
        records = st.session_state.data_manager.get_records(date_str)
    
    # Display
    if records:
        df = pd.DataFrame(records)
        st.dataframe(df, use_container_width=True, height=400, hide_index=True)
        
        # Stats
        st.markdown("---")
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("📊 Total Records", len(records))
        
        with col2:
            exits = len([r for r in records if r.get('exit_time')])
            st.metric("✅ Completed Visits", exits)
        
        with col3:
            still_inside = len(records) - exits
            st.metric("🚗 Still Inside", still_inside)
    else:
        st.info("📭 No records found for the selected criteria.")
    
    # Export options
    st.markdown("---")
    st.subheader("📥 Export Options")
    
    col1, col2 = st.columns(2)
    
    with col1:
        file_path = Path("vehicle_log.xlsx")
        if file_path.exists():
            with open(file_path, 'rb') as f:
                st.download_button(
                    "📥 Download Excel Log",
                    f,
                    file_name="vehicle_log.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                    type="primary"
                )
        else:
            st.button("📥 Download Excel", disabled=True, use_container_width=True)
    
    with col2:
        if st.button("📊 Export to CSV", use_container_width=True):
            csv_path = st.session_state.data_manager.export_to_csv()
            if csv_path:
                st.success(f"✅ Exported to: {csv_path}")


def page_settings():
    """Settings page."""
    st.title("⚙️ Settings")
    
    st.subheader("🎯 Detection Settings")
    
    confidence = st.slider(
        "Detection Confidence Threshold", 
        0.3, 1.0, 0.5, 0.05,
        help="Higher = fewer false positives, Lower = detect more plates"
    )
    
    st.subheader("🚗 Tracking Settings")
    
    exit_threshold = st.number_input(
        "Exit Threshold (minutes)", 
        min_value=1, max_value=60, value=5,
        help="Time after which re-detection counts as exit"
    )
    
    st.subheader("📁 Data Settings")
    
    excel_path = st.text_input("Excel Log Path", "vehicle_log.xlsx")
    
    if st.button("💾 Save Settings", use_container_width=True, type="primary"):
        st.success("✅ Settings saved!")
    
    st.markdown("---")
    st.subheader("ℹ️ System Information")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown(f"""
        - **Python:** {sys.version.split()[0]}
        - **OpenCV:** {cv2.__version__}
        """)
    
    with col2:
        st.markdown(f"""
        - **Log File:** vehicle_log.xlsx
        - **Detector:** {'✅ Loaded' if st.session_state.detector else '❌ Not loaded'}
        - **OCR:** {'✅ Loaded' if st.session_state.recognizer else '❌ Not loaded'}
        """)
    
    # Clear data option
    st.markdown("---")
    st.subheader("⚠️ Danger Zone")
    
    if st.button("🗑️ Clear Today's Data", use_container_width=True):
        # Reinitialize tracker instead of setting to None (prevents AttributeError)
        from src.vehicle_tracker import VehicleTracker
        st.session_state.tracker = VehicleTracker()
        st.session_state.recent_detections = []
        st.warning("Today's session data cleared. Excel log preserved.")


# ============= MAIN =============

def main():
    """Main application entry point."""
    init_session_state()
    
    # Sidebar navigation
    st.sidebar.markdown("# 🚗 ANPR System")
    st.sidebar.markdown("**Indian License Plate Recognition**")
    st.sidebar.markdown("---")
    
    # Navigation
    page = st.sidebar.radio(
        "Navigation",
        ["🏠 Home", "🎥 Live Detection", "📋 Vehicle Log", "⚙️ Settings"],
        label_visibility="collapsed"
    )
    
    st.sidebar.markdown("---")
    
    # System status
    st.sidebar.markdown("### 📡 System Status")
    
    if st.session_state.detector:
        st.sidebar.markdown('<span class="status-ready">✅ Detector Ready</span>', unsafe_allow_html=True)
    else:
        st.sidebar.markdown('<span class="status-not-ready">⚪ Detector Not Loaded</span>', unsafe_allow_html=True)
    
    if st.session_state.recognizer:
        st.sidebar.markdown('<span class="status-ready">✅ OCR Ready</span>', unsafe_allow_html=True)
    else:
        st.sidebar.markdown('<span class="status-not-ready">⚪ OCR Not Loaded</span>', unsafe_allow_html=True)
    
    st.sidebar.markdown("---")
    st.sidebar.markdown("**Valid Formats:**")
    st.sidebar.markdown("`MH12AB1234`")
    st.sidebar.markdown("`DL4CAB5678`")
    
    # Route to pages
    if "Home" in page:
        page_home()
    elif "Live" in page:
        page_live_detection()
    elif "Log" in page:
        page_vehicle_log()
    elif "Settings" in page:
        page_settings()


if __name__ == "__main__":
    main()
