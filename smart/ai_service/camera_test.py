import cv2
import numpy as np
import threading
import time

try:
    from tensorflow.lite.python.interpreter import Interpreter
except ImportError:
    import tensorflow as tf
    Interpreter = tf.lite.Interpreter

MODEL_PATH = "epoch60_mobile_locked_int8.tflite"
CONFIDENCE_THRESHOLD = 0.35  # Confidence threshold for detections
NMS_THRESHOLD = 0.45         # Non-Maximum Suppression threshold

# Class names mapping. Adjust this order if your custom street detection model has a different mapping.
CLASS_NAMES = {
    0: "Person",
    1: "Bicycle",
    2: "Car",
    3: "Motorcycle",
    4: "Bus",
    5: "Truck"
}

# Threaded video capture to completely eliminate camera buffer latency
class VideoStream:
    def __init__(self, src=0):
        self.cap = cv2.VideoCapture(src)
        if not self.cap.isOpened():
            raise RuntimeError(f"Cannot open camera. Try changing VideoStream(0) to VideoStream(1).")
        self.ret, self.frame = self.cap.read()
        self.stopped = False
        self.lock = threading.Lock()

    def start(self):
        t = threading.Thread(target=self.update, args=())
        t.daemon = True
        t.start()
        return self

    def update(self):
        while not self.stopped:
            ret, frame = self.cap.read()
            if not ret:
                self.stopped = True
                break
            with self.lock:
                self.ret = ret
                self.frame = frame
            time.sleep(0.01)  # Reduce CPU usage slightly in the capture thread

    def read(self):
        with self.lock:
            if self.frame is None:
                return False, None
            return self.ret, self.frame.copy()

    def stop(self):
        self.stopped = True
        self.cap.release()


# Load model and retrieve details
interpreter = Interpreter(model_path=MODEL_PATH)
interpreter.allocate_tensors()

input_details  = interpreter.get_input_details()
output_details = interpreter.get_output_details()

input_shape = input_details[0]['shape']
input_h, input_w = input_shape[1], input_shape[2]

print(f"Model loaded | Input shape: {input_shape}")
print("Press 'q' to quit | Press 's' to save a screenshot")

# Start threaded camera capture
vs = VideoStream(0).start()

frame_count = 0
prev_time = time.time()
fps = 0.0

while not vs.stopped:
    ret, frame = vs.read()
    if not ret or frame is None:
        time.sleep(0.01)
        continue

    orig_h, orig_w = frame.shape[:2]

    # Preprocess frame (resize and color convert)
    resized = cv2.resize(frame, (input_w, input_h))
    rgb     = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)

    input_dtype = input_details[0]['dtype']
    if input_dtype == np.float32:
        input_data = (rgb.astype(np.float32) / 255.0)
    elif input_dtype == np.uint8:
        input_data = rgb.astype(np.uint8)
    else:
        input_data = rgb.astype(input_dtype)

    input_data = np.expand_dims(input_data, axis=0)

    # Run inference
    interpreter.set_tensor(input_details[0]['index'], input_data)
    interpreter.invoke()

    # Retrieve output tensors
    outputs = [interpreter.get_tensor(od['index']) for od in output_details]

    frame_count += 1
    overlay = frame.copy()

    # Parse YOLOv8 output: shape (1, 10, 3549)
    if len(outputs) == 1 and outputs[0].ndim == 3 and outputs[0].shape[1] == 10:
        predictions = outputs[0][0]  # shape: (10, 3549)
        predictions = predictions.T  # shape: (3549, 10)

        bboxes = []
        confidences = []
        class_ids = []

        for row in predictions:
            scores = row[4:]
            class_id = np.argmax(scores)
            score = scores[class_id]

            if score >= CONFIDENCE_THRESHOLD:
                xc, yc, w, h = row[0], row[1], row[2], row[3]
                
                # Check and convert normalized coordinates if necessary
                if xc <= 1.0 and yc <= 1.0 and w <= 1.0 and h <= 1.0:
                    xc *= input_w
                    yc *= input_h
                    w *= input_w
                    h *= input_h

                # Scale coordinates up to original frame dimensions
                x1 = int((xc - w / 2.0) / input_w * orig_w)
                y1 = int((yc - h / 2.0) / input_h * orig_h)
                box_w = int(w / input_w * orig_w)
                box_h = int(h / input_h * orig_h)

                bboxes.append([x1, y1, box_w, box_h])
                confidences.append(float(score))
                class_ids.append(int(class_id))

        # Perform vectorized Non-Maximum Suppression (NMS) to eliminate duplicate boxes
        indices = cv2.dnn.NMSBoxes(bboxes, confidences, CONFIDENCE_THRESHOLD, NMS_THRESHOLD)
        
        if len(indices) > 0:
            flat_indices = np.array(indices).flatten()
            for idx in flat_indices:
                x1, y1, box_w, box_h = bboxes[idx]
                conf = confidences[idx]
                cid = class_ids[idx]

                # Draw beautiful green bounding box
                color = (0, 255, 0)
                cv2.rectangle(overlay, (x1, y1), (x1 + box_w, y1 + box_h), color, 2)
                
                # Draw text background banner
                label = f"{CLASS_NAMES.get(cid, f'Class {cid}')}: {conf:.2f}"
                (w_label, h_label), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)
                cv2.rectangle(overlay, (x1, y1 - h_label - 10), (x1 + w_label, y1), color, -1)
                
                # Draw text label in high-contrast black
                cv2.putText(overlay, label, (x1, y1 - 5),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)

    # Standard fallback parser (e.g. SSD/Object Detection API formats with 4 output tensors)
    elif len(outputs) >= 4:
        boxes      = outputs[0][0]
        class_ids  = outputs[1][0]
        scores     = outputs[2][0]
        num_dets   = int(outputs[3][0])

        for i in range(num_dets):
            score = float(scores[i])
            if score < CONFIDENCE_THRESHOLD:
                continue

            ymin, xmin, ymax, xmax = boxes[i]
            x1 = int(xmin * orig_w)
            y1 = int(ymin * orig_h)
            x2 = int(xmax * orig_w)
            y2 = int(ymax * orig_h)

            cv2.rectangle(overlay, (x1, y1), (x2, y2), (0, 255, 0), 2)
            label = f"Class {int(class_ids[i])}: {score:.2f}"
            cv2.putText(overlay, label, (x1, y1 - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 2)

    # Measure and draw real-time FPS
    curr_time = time.time()
    time_diff = curr_time - prev_time
    if time_diff >= 0.5:
        fps = frame_count / time_diff
        frame_count = 0
        prev_time = curr_time

    cv2.putText(overlay, f"FPS: {fps:.1f}", (15, 35),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2, cv2.LINE_AA)
    cv2.putText(overlay, "q: Quit | s: Screenshot", (15, orig_h - 15),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)

    # Display image
    cv2.imshow("SMART AID — Real-time Detection (q to quit)", overlay)

    key = cv2.waitKey(1) & 0xFF
    if key == ord('q'):
        break
    elif key == ord('s'):
        filename = f"screenshot_{int(time.time())}.jpg"
        cv2.imwrite(filename, overlay)
        print(f"Saved: {filename}")

# Clean up
vs.stop()
cv2.destroyAllWindows()
print("Done.")