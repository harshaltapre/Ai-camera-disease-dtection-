"""
Extract actual operators from INT8 TFLite model using flatbuffers
"""
import flatbuffers
import sys

# Try to use TFLite schema
try:
    # Import TFLite schema - we'll need to generate or use the schema
    # For now, let's try a simpler approach using the TF Lite Python API
    import tensorflow as tf
    
    MODEL_PATH = "cotton_disease_deployment_int8/cotton_disease_int8.tflite"
    
    print("=" * 70)
    print("EXTRACTING OPERATORS FROM INT8 MODEL")
    print("=" * 70)
    
    # Load model
    print("\nLoading model...")
    interpreter = tf.lite.Interpreter(model_path=MODEL_PATH)
    interpreter.allocate_tensors()
    
    # Get model details
    print("\nModel details:")
    print(f"  Input details: {interpreter.get_input_details()}")
    print(f"  Output details: {interpreter.get_output_details()}")
    
    # Try to get subgraph details
    try:
        # TensorFlow 2.x doesn't expose operator details directly
        # We need to parse the FlatBuffer manually
        print("\nNote: TensorFlow 2.x doesn't expose operator details via API")
        print("Need to parse FlatBuffer directly")
        
        # Read the model file
        with open(MODEL_PATH, 'rb') as f:
            model_data = f.read()
        
        print(f"\nModel size: {len(model_data)} bytes")
        print(f"First 100 bytes (hex): {model_data[:100].hex()}")
        
        # TFLite FlatBuffer magic number
        if model_data[:4] == b'TFL3':
            print("✓ Valid TFLite FlatBuffer (v3)")
        else:
            print(f"⚠ Unknown magic: {model_data[:4]}")
            
    except Exception as e:
        print(f"Error: {e}")
        
except ImportError as e:
    print(f"Error importing tensorflow: {e}")
    print("Install with: pip install tensorflow")
except Exception as e:
    print(f"Error: {e}")
