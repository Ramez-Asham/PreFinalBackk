import numpy as np
from ultralytics import YOLO

try:
    from tflite_runtime.interpreter import Interpreter
except ImportError:
    import tensorflow as tf
    Interpreter = tf.lite.Interpreter


_model = None
_interpreter = None
_input_details = None
_output_details = None


def get_model():
    global _model
    if _model is None:
        _model = YOLO("yolov8n.pt")
    return _model


def get_tflite_interpreter():
    global _interpreter, _input_details, _output_details
    if _interpreter is None:
        _interpreter = Interpreter(model_path="epoch60_mobile_locked_int8.tflite")
        _interpreter.allocate_tensors()
        _input_details = _interpreter.get_input_details()
        _output_details = _interpreter.get_output_details()
    return _interpreter, _input_details, _output_details


def run_tflite_inference(frame: np.ndarray):
    interpreter, input_details, output_details = get_tflite_interpreter()
    input_data = np.expand_dims(frame, axis=0).astype(np.float32)
    interpreter.set_tensor(input_details[0]['index'], input_data)
    interpreter.invoke()
    return interpreter.get_tensor(output_details[0]['index'])
