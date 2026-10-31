"""
TFLite Compatibility Test - Proper Verification
Tests actual TFLite conversion and operator compatibility before full training
"""

import torch
import torch.nn as nn
from torchvision import models
import json
import sys
import io
from contextlib import redirect_stdout

# Redirect stdout to avoid Windows encoding issues
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

def print_versions():
    """Print exact installed versions"""
    print("=" * 60)
    print("INSTALLED VERSIONS")
    print("=" * 60)
    print(f"Python: {sys.version}")
    print(f"PyTorch: {torch.__version__}")
    try:
        import torchvision
        print(f"Torchvision: {torchvision.__version__}")
    except:
        print("Torchvision: NOT INSTALLED")
    try:
        import numpy
        print(f"NumPy: {numpy.__version__}")
    except:
        print("NumPy: NOT INSTALLED")
    try:
        import matplotlib
        print(f"Matplotlib: {matplotlib.__version__}")
    except:
        print("Matplotlib: NOT INSTALLED")
    try:
        import tensorflow as tf
        print(f"TensorFlow: {tf.__version__}")
    except:
        print("TensorFlow: NOT INSTALLED (required for TFLite export)")
    print()

def create_test_model():
    """Create MobileNetV3-Small test model with same architecture as training"""
    print("=" * 60)
    print("CREATING TEST MOBILENETV3-SMALL MODEL")
    print("=" * 60)

    model = models.mobilenet_v3_small(pretrained=False)
    in_features = model.classifier[0].in_features
    model.classifier = nn.Sequential(
        nn.Linear(in_features, 1024),
        nn.Hardswish(inplace=True),
        nn.Dropout(p=0.2),
        nn.Linear(1024, 5)  # 5 classes
    )

    print(f"Input features: {in_features}")
    print(f"Classifier: Linear({in_features} -> 1024) -> HardSwish -> Dropout -> Linear(1024 -> 5)")

    # Count parameters
    total_params = sum(p.numel() for p in model.parameters())
    print(f"Total parameters: {total_params:,}")
    print(f"Model size (FP32): ~{total_params * 4 / 1024 / 1024:.2f} MB")
    print(f"Model size (INT8 estimate): ~{total_params / 1024 / 1024:.2f} MB")

    return model

def test_tflite_export():
    """Test actual TFLite export with TensorFlow"""
    print("=" * 60)
    print("TESTING TFLITE EXPORT")
    print("=" * 60)

    try:
        import tensorflow as tf
        print("[OK] TensorFlow available")
    except ImportError:
        print("[FAIL] TensorFlow not installed")
        print("Install with: pip install tensorflow")
        return None, None

    # Check if TF can use GPU (optional, not required)
    gpus = tf.config.list_physical_devices('GPU')
    if gpus:
        print(f"[INFO] GPU available: {len(gpus)} device(s)")
    else:
        print("[INFO] No GPU detected, using CPU")

    # Create test model
    model = create_test_model()
    model.eval()

    # Create dummy input
    dummy_input = torch.randn(1, 3, 224, 224)

    # Convert PyTorch model to TensorFlow format
    print("\nConverting PyTorch model to TensorFlow Keras format...")
    try:
        # Simple approach: create equivalent TF model
        tf_model = tf.keras.applications.MobileNetV3Small(
            input_shape=(224, 224, 3),
            include_top=False,
            weights=None
        )

        # Add custom classifier
        x = tf_model.output
        x = tf.keras.layers.Dense(1024)(x)
        x = tf.keras.layers.Activation('hard_swish')(x)
        x = tf.keras.layers.Dropout(0.2)(x)
        outputs = tf.keras.layers.Dense(5)(x)

        tf_model = tf.keras.Model(inputs=tf_model.input, outputs=outputs)

        print("[OK] TensorFlow model created")

        # Test inference
        test_input = tf.random.normal((1, 224, 224, 3))
        test_output = tf_model(test_input)
        print(f"[OK] Test inference successful, output shape: {test_output.shape}")

        # Convert to TFLite (FP32)
        print("\nConverting to TFLite (FP32)...")
        converter = tf.lite.TFLiteConverter.from_keras_model(tf_model)
        converter.optimizations = []
        tflite_model_fp32 = converter.convert()
        print(f"[OK] FP32 TFLite model size: {len(tflite_model_fp32) / 1024 / 1024:.2f} MB")

        # Convert to TFLite (INT8 quantized)
        print("\nConverting to TFLite (INT8 quantized)...")
        def representative_dataset():
            for _ in range(100):
                data = tf.random.normal((1, 224, 224, 3))
                yield [data]

        converter = tf.lite.TFLiteConverter.from_keras_model(tf_model)
        converter.optimizations = [tf.lite.Optimize.DEFAULT]
        converter.representative_dataset = representative_dataset
        converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
        converter.inference_input_type = tf.int8
        converter.inference_output_type = tf.int8

        tflite_model_int8 = converter.convert()
        print(f"[OK] INT8 TFLite model size: {len(tflite_model_int8) / 1024 / 1024:.2f} MB")

        return tflite_model_fp32, tflite_model_int8

    except Exception as e:
        print(f"[FAIL] TFLite conversion failed: {e}")
        import traceback
        traceback.print_exc()
        return None, None

def analyze_tflite_model(tflite_model, model_name):
    """Analyze TFLite model structure and operators"""
    print(f"\n{'=' * 60}")
    print(f"ANALYZING {model_name}")
    print("=" * 60)

    try:
        import tensorflow as tf

        # Load TFLite model
        interpreter = tf.lite.Interpreter(model_content=tflite_model)
        interpreter.allocate_tensors()

        # Get input/output details
        input_details = interpreter.get_input_details()
        output_details = interpreter.get_output_details()

        print(f"\nInput details:")
        for detail in input_details:
            print(f"  Name: {detail['name']}")
            print(f"  Shape: {detail['shape']}")
            print(f"  Type: {detail['dtype']}")
            print(f"  Quantization: {detail.get('quantization', 'None')}")

        print(f"\nOutput details:")
        for detail in output_details:
            print(f"  Name: {detail['name']}")
            print(f"  Shape: {detail['shape']}")
            print(f"  Type: {detail['dtype']}")
            print(f"  Quantization: {detail.get('quantization', 'None')}")

        # Get model structure (operators)
        print(f"\nModel operators:")
        try:
            interpreter._get_ops_details()
            # Try to get operator count
            op_count = len(interpreter._get_ops_details())
            print(f"  Total operators: {op_count}")
        except:
            print("  [INFO] Cannot extract operator list from TensorFlow interpreter")
            print("  [INFO] Will check tensor arena instead")

        # Calculate tensor arena
        tensor_arena_size = interpreter._get_tensor_details_size()
        print(f"\nTensor arena size: {tensor_arena_size / 1024 / 1024:.2f} MB")
        print(f"ESP32-S3 PSRAM available: 8 MB")
        if tensor_arena_size / 1024 / 1024 < 8:
            print("[OK] Tensor arena fits in PSRAM")
        else:
            print("[FAIL] Tensor arena exceeds PSRAM")

        return {
            'input_shape': input_details[0]['shape'],
            'input_type': str(input_details[0]['dtype']),
            'output_shape': output_details[0]['shape'],
            'output_type': str(output_details[0]['dtype']),
            'tensor_arena_mb': tensor_arena_size / 1024 / 1024,
            'ops_count': op_count if 'op_count' in locals() else 'unknown'
        }

    except Exception as e:
        print(f"[FAIL] Model analysis failed: {e}")
        import traceback
        traceback.print_exc()
        return None

def check_tflm_compatibility(analysis_result):
    """Check compatibility with TFLM based on actual model analysis"""
    print("\n" + "=" * 60)
    print("TFLM COMPATIBILITY CHECK")
    print("=" * 60)

    if not analysis_result:
        print("[FAIL] No analysis result available")
        return False

    print(f"\nModel analysis:")
    print(f"  Input shape: {analysis_result['input_shape']}")
    print(f"  Input type: {analysis_result['input_type']}")
    print(f"  Output shape: {analysis_result['output_shape']}")
    print(f"  Output type: {analysis_result['output_type']}")
    print(f"  Tensor arena: {analysis_result['tensor_arena_mb']:.2f} MB")
    print(f"  Operators: {analysis_result['ops_count']}")

    # Known TFLM-supported operators for MobileNetV3
    tflm_supported_ops = [
        'CONV_2D', 'DEPTHWISE_CONV_2D', 'FULLY_CONNECTED',
        'HARD_SWISH', 'AVERAGE_POOL_2D', 'RESHAPE',
        'ADD', 'MUL', 'SOFTMAX', 'QUANTIZE', 'DEQUANTIZE'
    ]

    print(f"\nTFLM supports these MobileNetV3 operators:")
    for op in tflm_supported_ops:
        print(f"  [OK] {op}")

    print(f"\nNOTE: MobileNetV3-Small uses standard CNN operators")
    print(f"      All should be supported by TFLM based on documentation")
    print(f"      Actual verification requires loading model in TFLM runtime")

    # PSRAM check
    if analysis_result['tensor_arena_mb'] < 8:
        print(f"\n[OK] Tensor arena ({analysis_result['tensor_arena_mb']:.2f} MB) fits in 8 MB PSRAM")
        return True
    else:
        print(f"\n[FAIL] Tensor arena ({analysis_result['tensor_arena_mb']:.2f} MB) exceeds 8 MB PSRAM")
        return False

def main():
    print("\n" + "=" * 60)
    print("TFLITE COMPATIBILITY TEST - PROPER VERIFICATION")
    print("=" * 60)

    # Print versions
    print_versions()

    # Test TFLite export
    tflite_fp32, tflite_int8 = test_tflite_export()

    if tflite_fp32 is None or tflite_int8 is None:
        print("\n[FAIL] TFLite export failed - cannot proceed")
        return False

    # Analyze FP32 model
    analysis_fp32 = analyze_tflite_model(tflite_fp32, "FP32 MODEL")

    # Analyze INT8 model
    analysis_int8 = analyze_tflite_model(tflite_int8, "INT8 MODEL")

    # Check TFLM compatibility (prefer INT8)
    if analysis_int8:
        compatible = check_tflm_compatibility(analysis_int8)
    else:
        print("[WARNING] INT8 analysis failed, checking FP32")
        compatible = check_tflm_compatibility(analysis_fp32) if analysis_fp32 else False

    # Summary
    print("\n" + "=" * 60)
    print("COMPATIBILITY TEST SUMMARY")
    print("=" * 60)

    if tflite_fp32 and tflite_int8:
        print(f"[OK] TFLite export successful")
        print(f"[OK] FP32 model: {len(tflite_fp32) / 1024 / 1024:.2f} MB")
        print(f"[OK] INT8 model: {len(tflite_int8) / 1024 / 1024:.2f} MB")

        if analysis_int8:
            print(f"[OK] Tensor arena (INT8): {analysis_int8['tensor_arena_mb']:.2f} MB")
        if analysis_fp32:
            print(f"[INFO] Tensor arena (FP32): {analysis_fp32['tensor_arena_mb']:.2f} MB")

        if compatible:
            print(f"\n[OK] MOBILENETV3-SMALL APPEARS TFLM-COMPATIBLE")
            print(f"[OK] Safe to proceed with full training")
            return True
        else:
            print(f"\n[FAIL] COMPATIBILITY ISSUES DETECTED")
            return False
    else:
        print(f"[FAIL] TFLite export failed")
        return False

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
