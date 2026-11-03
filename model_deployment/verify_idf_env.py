"""
ESP-IDF Environment Verification
==================================
"""
import os
import sys
import subprocess

# Set environment variables
os.environ['IDF_PATH'] = r'D:\Espressif\frameworks\esp-idf-v5.5.6'
os.environ['IDF_TOOLS_PATH'] = r'D:\Espressif\python_env'

# Add paths to PATH
python_scripts = r'D:\Espressif\python_env\idf5.5_py3.11_env\Scripts'
idf_python = r'D:\Espressif\tools\idf-python\3.11.2'
xtensa_bin = r'D:\Espressif\tools\xtensa-esp-elf\bin'
cmake_bin = r'D:\Espressif\tools\cmake\bin'
ninja_bin = r'D:\Espressif\tools\ninja'

os.environ['PATH'] = f"{python_scripts};{idf_python};{xtensa_bin};{cmake_bin};{ninja_bin};{os.environ['PATH']}"

print("=" * 70)
print("ESP-IDF Environment Verification")
print("=" * 70)

print(f"\nIDF_PATH: {os.environ['IDF_PATH']}")
print(f"IDF_TOOLS_PATH: {os.environ['IDF_TOOLS_PATH']}")
print(f"Python: {sys.executable}")
print(f"Python Version: {sys.version}")

# Check if paths exist
print(f"\nChecking paths...")
print(f"  IDF_PATH exists: {os.path.exists(os.environ['IDF_PATH'])}")
print(f"  Python env exists: {os.path.exists(python_scripts)}")
print(f"  idf-tools idf.py exists: {os.path.exists(os.path.join(os.environ['IDF_PATH'], 'tools', 'idf.py'))}")

# Try to run idf.py --version
print(f"\nAttempting to run idf.py --version...")
idf_py = os.path.join(os.environ['IDF_PATH'], 'tools', 'idf.py')
python_exe = os.path.join(python_scripts, 'python.exe')

try:
    result = subprocess.run(
        [python_exe, idf_py, '--version'],
        capture_output=True,
        text=True,
        timeout=30
    )
    print(f"  Return code: {result.returncode}")
    print(f"  STDOUT:\n{result.stdout}")
    if result.stderr:
        print(f"  STDERR:\n{result.stderr}")
except Exception as e:
    print(f"  Error: {e}")

# Try to run activate.py
print(f"\nAttempting to run activate.py --export...")
activate_py = os.path.join(os.environ['IDF_PATH'], 'tools', 'activate.py')
try:
    result = subprocess.run(
        [python_exe, activate_py, '--export'],
        capture_output=True,
        text=True,
        timeout=30
    )
    print(f"  Return code: {result.returncode}")
    print(f"  STDOUT:\n{result.stdout}")
    if result.stderr:
        print(f"  STDERR:\n{result.stderr}")
except Exception as e:
    print(f"  Error: {e}")

print("\n" + "=" * 70)
