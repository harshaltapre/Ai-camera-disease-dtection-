import sys
print("Python:", sys.version)
for pkg in ["torch", "torchvision", "esp_ppq", "onnx", "onnxruntime", "PIL", "numpy", "sklearn"]:
    try:
        m = __import__(pkg)
        ver = getattr(m, "__version__", "installed")
        extra = ""
        if pkg == "torch":
            extra = f" (cuda={m.cuda.is_available()})"
        print(f"  {pkg}: {ver}{extra}")
    except Exception as e:
        print(f"  {pkg}: MISSING ({e})")
