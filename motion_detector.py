import cv2
import numpy as np
import requests
import time
from datetime import datetime
import os
import threading

# ===== CONFIGURATION =====
TELEGRAM_BOT_TOKEN = "7609257936:AAELv-GpopMaYexoNSGXhu7TmJW16hu1940"
TELEGRAM_CHAT_ID = "6139854737"  # Get from @userinfobot

# Motion detection settings
MOTION_THRESHOLD = 800  # Lower = more sensitive
MIN_CONTOUR_AREA = 500  # Minimum size (filters out small movements)
MIN_TIME_BETWEEN_ALERTS = 8  # Seconds between alerts
DETECT_HUMANS = True  # Use human detection
MIN_HUMAN_CONFIDENCE = 0.3  # How confident to be (0.0-1.0, lower = more detections)

# Visual settings
SHOW_PREVIEW = True  # Show what camera sees
DRAW_DETECTION_BOXES = True  # Draw boxes around detected humans/motion

# ===== DO NOT EDIT BELOW THIS LINE =====

def send_telegram_photo(image_path, caption):
    """Send photo to Telegram"""
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendPhoto"
    try:
        with open(image_path, 'rb') as photo:
            response = requests.post(
                url, 
                data={'chat_id': TELEGRAM_CHAT_ID, 'caption': caption}, 
                files={'photo': photo},
                timeout=30
            )
        if response.status_code == 200:
            print("✅ Alert sent successfully!")
            return response.json()
        else:
            print(f"❌ Failed to send: {response.text}")
            return None
    except Exception as e:
        print(f"❌ Error sending photo: {e}")
        return None

def send_telegram_message(message):
    """Send text message to Telegram"""
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        response = requests.post(
            url, 
            data={'chat_id': TELEGRAM_CHAT_ID, 'text': message},
            timeout=10
        )
        return response.json() if response.status_code == 200 else None
    except Exception as e:
        print(f"❌ Error: {e}")
        return None

def send_alert_async(image_path, caption):
    """Send alert in background thread"""
    thread = threading.Thread(target=send_telegram_photo, args=(image_path, caption))
    thread.daemon = True
    thread.start()

def test_telegram_connection():
    """Test if Telegram bot works"""
    print("\n🔍 Testing Telegram connection...")
    result = send_telegram_message("🧪 Test message from human detector!")
    if result:
        print("✅ Telegram connection successful!")
        return True
    else:
        print("❌ Telegram connection failed.")
        return False

def initialize_human_detector():
    """Initialize HOG human detector"""
    hog = cv2.HOGDescriptor()
    hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
    return hog

def detect_motion():
    """Main detection loop with human detection"""
    print("\n📹 Opening webcam...")
    
    # Try different backends
    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    if not cap.isOpened():
        cap = cv2.VideoCapture(0)
    
    if not cap.isOpened():
        print("❌ Could not open webcam!")
        return
    
    # Set higher quality for better image capture
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    cap.set(cv2.CAP_PROP_FPS, 30)
    cap.set(cv2.CAP_PROP_BRIGHTNESS, 0.5)
    cap.set(cv2.CAP_PROP_CONTRAST, 0.5)
    cap.set(cv2.CAP_PROP_AUTOFOCUS, 1)
    cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 1)
    
    print("✅ Webcam opened")
    print("⏳ Waiting for camera to adjust to lighting...")
    
    # Wait for auto-exposure and auto-focus to stabilize
    for i in range(50):
        ret, frame = cap.read()
        if i % 10 == 0:
            print(f"   Adjusting... {i}/50")
        time.sleep(0.1)
    
    # Verify we can capture images
    ret, test_frame = cap.read()
    if not ret or test_frame is None:
        print("❌ Cannot capture frames from camera")
        cap.release()
        return
    
    # Check if frame is too dark
    gray_test = cv2.cvtColor(test_frame, cv2.COLOR_BGR2GRAY)
    brightness = np.mean(gray_test)
    print(f"   Camera brightness: {brightness:.1f}/255")
    
    if brightness < 20:
        print("⚠️  WARNING: Camera image is very dark!")
        print("   Please turn on room lights or adjust camera position")
    
    # Initialize human detector if enabled
    hog = None
    if DETECT_HUMANS:
        print("🤖 Initializing human detector...")
        hog = initialize_human_detector()
        print("✅ Human detection ready")
    
    # Initialize background subtractor
    back_sub = cv2.createBackgroundSubtractorMOG2(
        history=500,
        varThreshold=25,
        detectShadows=True
    )
    
    # Train background model
    print("📊 Learning background (don't move)...")
    for i in range(30):
        ret, frame = cap.read()
        if ret and frame is not None:
            back_sub.apply(frame, learningRate=0.1)
        time.sleep(0.05)
    
    ret, frame1 = cap.read()
    if not ret or frame1 is None:
        print("❌ Error capturing initial frame")
        cap.release()
        return
    
    last_alert_time = 0
    frame_count = 0
    human_detections = 0
    motion_detections = 0
    
    print("\n" + "="*60)
    print("🛡️  HUMAN DETECTION SYSTEM ACTIVE")
    print("="*60)
    print(f"👤 Human detection: {'ENABLED ✅' if DETECT_HUMANS else 'DISABLED'}")
    print(f"📊 Motion threshold: {MOTION_THRESHOLD}")
    print(f"⏱️  Alert cooldown: {MIN_TIME_BETWEEN_ALERTS}s")
    if SHOW_PREVIEW:
        print("👁️  Live preview: Press 'Q' to close window")
    print("="*60 + "\n")
    
    send_telegram_message(
        "🛡️ Human Detection System Active!\n\n"
        "👤 AI-powered human detection enabled\n"
        "📸 High-quality image capture\n"
        "⚡ Monitoring your room..."
    )
    
    try:
        while True:
            ret, frame2 = cap.read()
            
            if not ret or frame2 is None:
                print("⚠️  Frame error, retrying...")
                time.sleep(0.1)
                continue
            
            # Ensure frame is not black
            frame_brightness = np.mean(cv2.cvtColor(frame2, cv2.COLOR_BGR2GRAY))
            if frame_brightness < 5:
                print("⚠️  Camera producing black frames!")
                time.sleep(0.5)
                continue
            
            motion_detected = False
            human_detected = False
            detection_confidence = 0
            human_boxes = []
            
            # Human detection
            if DETECT_HUMANS and hog is not None and frame_count % 3 == 0:  # Check every 3 frames
                # Resize for faster detection
                small_frame = cv2.resize(frame2, (640, 480))
                
                # Detect humans
                humans, weights = hog.detectMultiScale(
                    small_frame,
                    winStride=(8, 8),
                    padding=(4, 4),
                    scale=1.05,
                    hitThreshold=MIN_HUMAN_CONFIDENCE
                )
                
                if len(humans) > 0:
                    human_detected = True
                    human_detections += 1
                    detection_confidence = float(np.max(weights)) if len(weights) > 0 else 0
                    
                    # Scale boxes back to original size
                    scale_x = frame2.shape[1] / 640
                    scale_y = frame2.shape[0] / 480
                    human_boxes = [(int(x*scale_x), int(y*scale_y), 
                                   int(w*scale_x), int(h*scale_y)) for (x,y,w,h) in humans]
            
            # Motion detection (backup method)
            fg_mask = back_sub.apply(frame2, learningRate=0.001)
            diff = cv2.absdiff(frame1, frame2)
            gray = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)
            blur = cv2.GaussianBlur(gray, (21, 21), 0)
            _, thresh = cv2.threshold(blur, 20, 255, cv2.THRESH_BINARY)
            
            # Combine methods
            combined = cv2.bitwise_or(thresh, fg_mask)
            dilated = cv2.dilate(combined, None, iterations=3)
            contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            # Calculate motion
            significant_contours = [c for c in contours if cv2.contourArea(c) > MIN_CONTOUR_AREA]
            motion_area = sum(cv2.contourArea(c) for c in significant_contours)
            
            if motion_area > MOTION_THRESHOLD:
                motion_detected = True
                motion_detections += 1
            
            # Prepare display frame
            display_frame = frame2.copy()
            
            # Draw human detection boxes
            if DRAW_DETECTION_BOXES and human_boxes:
                for (x, y, w, h) in human_boxes:
                    cv2.rectangle(display_frame, (x, y), (x+w, y+h), (0, 0, 255), 3)
                    cv2.putText(display_frame, "HUMAN", (x, y-10), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
            
            # Draw motion boxes
            if DRAW_DETECTION_BOXES and significant_contours:
                for contour in significant_contours:
                    if cv2.contourArea(contour) > MIN_CONTOUR_AREA:
                        x, y, w, h = cv2.boundingRect(contour)
                        cv2.rectangle(display_frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
            
            # Status overlay
            status = "🚨 HUMAN DETECTED!" if human_detected else ("MOTION" if motion_detected else "Monitoring...")
            color = (0, 0, 255) if human_detected else ((0, 255, 255) if motion_detected else (0, 255, 0))
            cv2.putText(display_frame, status, (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.2, color, 3)
            cv2.putText(display_frame, f"Motion: {int(motion_area)}", (10, 80), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            if human_detected:
                cv2.putText(display_frame, f"Humans: {len(human_boxes)}", (10, 110), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            
            # Show preview
            if SHOW_PREVIEW:
                cv2.imshow('Human Detector - Press Q to quit', display_frame)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
            
            # Send alert if detection occurs
            should_alert = human_detected or (motion_detected and not DETECT_HUMANS)
            
            if should_alert:
                current_time = time.time()
                
                if current_time - last_alert_time >= MIN_TIME_BETWEEN_ALERTS:
                    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    filename = f"alert_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
                    
                    print(f"\n🚨🚨🚨 {'HUMAN' if human_detected else 'MOTION'} DETECTED! 🚨🚨🚨")
                    print(f"   Time: {timestamp}")
                    if human_detected:
                        print(f"   👤 Humans detected: {len(human_boxes)}")
                        print(f"   🎯 Confidence: {detection_confidence:.2f}")
                    print(f"   📊 Motion score: {motion_area:.0f}")
                    
                    # Save the ACTUAL captured frame (not display frame)
                    cv2.imwrite(filename, frame2)
                    print(f"   💾 Image saved: {filename}")
                    
                    # Verify image was saved correctly
                    if os.path.exists(filename):
                        file_size = os.path.getsize(filename)
                        print(f"   ✅ File size: {file_size} bytes")
                        
                        # Send alert
                        if human_detected:
                            caption = (
                                f"🚨 HUMAN DETECTED IN YOUR ROOM!\n\n"
                                f"👤 Humans: {len(human_boxes)}\n"
                                f"🎯 Confidence: {detection_confidence:.2f}\n"
                                f"📅 {timestamp}\n"
                                f"⚠️ Someone is there!"
                            )
                        else:
                            caption = (
                                f"🚨 MOTION DETECTED!\n\n"
                                f"📊 Motion score: {motion_area:.0f}\n"
                                f"📅 {timestamp}\n"
                                f"⚠️ Activity in your room!"
                            )
                        
                        print(f"   📤 Sending to Telegram...")
                        send_alert_async(filename, caption)
                        
                        # Clean up after delay
                        time.sleep(3)
                        try:
                            os.remove(filename)
                        except:
                            pass
                    else:
                        print(f"   ❌ Failed to save image!")
                    
                    last_alert_time = current_time
                    print(f"   ⏱️  Next alert in {MIN_TIME_BETWEEN_ALERTS}s\n")
            
            frame1 = frame2
            frame_count += 1
            
            if frame_count % 150 == 0:
                print(f"✅ Active | Frames: {frame_count} | Humans: {human_detections} | Motion: {motion_detections}")
            
            time.sleep(0.03)
            
    except KeyboardInterrupt:
        print("\n\n⏹️  Stopping detector...")
        send_telegram_message("🛑 Human detection stopped.")
    finally:
        cap.release()
        cv2.destroyAllWindows()
        print("✅ Done!")

if __name__ == "__main__":
    print("\n" + "="*60)
    print("👤 HUMAN DETECTION SYSTEM v3.0")
    print("="*60)
    
    if TELEGRAM_CHAT_ID == "PASTE_YOUR_CHAT_ID_HERE":
        print("\n❌ SETUP REQUIRED!")
        print("Get Chat ID from @userinfobot on Telegram")
        print("="*60)
    else:
        if test_telegram_connection():
            print("\n🚀 Starting in 3 seconds...")
            print("💡 Stand in front of camera to test detection!")
            time.sleep(3)
            detect_motion()
        else:
            print("\n❌ Fix Telegram setup")