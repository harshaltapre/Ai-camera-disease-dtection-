"""
Test script to verify ESP32-to-server workflow
Simulates ESP32 uploading 5 images and triggering analysis
"""

import requests
import json
from pathlib import Path

# Server configuration
SERVER_URL = "http://10.148.78.218:8000"
DEVICE_TOKEN = "test_token_12345"
DEVICE_ID = "ESP32-001"

# Get 5 test images from dataset
test_images = [
    "../datasets/processed/test/Alternaria_Leaf/test_00009.jpg",
    "../datasets/processed/test/Bacterial_Blight/test_01164.jpg",
    "../datasets/processed/test/Fusarium_Wilt/test_00825.jpg",
    "../datasets/processed/test/Healthy_Leaf/test_00491.jpg",
    "../datasets/processed/test/Verticillium_Wilt/test_00176.jpg"
]

headers = {
    "Authorization": f"Bearer {DEVICE_TOKEN}"
}

print("=" * 70)
print("ESP32-TO-SERVER WORKFLOW TEST")
print("=" * 70)

# Step 1: Start inspection
print("\n[STEP 1] Starting inspection...")
start_response = requests.post(
    f"{SERVER_URL}/api/v1/inspection/start",
    json={
        "device_id": DEVICE_ID,
        "capture_mode": "sequence",
        "planned_image_count": 5
    },
    headers=headers
)

print(f"Status: {start_response.status_code}")
if start_response.status_code in [200, 201]:
    start_data = start_response.json()
    inspection_id = start_data["inspection_id"]
    print(f"Inspection ID: {inspection_id}")
    print(f"Status: {start_data['status']}")
else:
    print(f"Error: {start_response.text}")
    exit(1)

# Step 2: Upload 5 images
print(f"\n[STEP 2] Uploading {len(test_images)} images...")
for i, image_path in enumerate(test_images, 1):
    if not Path(image_path).exists():
        print(f"  Image {i}: NOT FOUND - {image_path}")
        continue

    print(f"  Uploading image {i}/{len(test_images)}: {Path(image_path).name}")

    with open(image_path, "rb") as f:
        files = {"image": ("image.jpg", f, "image/jpeg")}
        data = {
            "sequence_number": i,
            "capture_mode": "sequence"
        }

        upload_response = requests.post(
            f"{SERVER_URL}/api/v1/inspection/{inspection_id}/image",
            headers=headers,
            files=files,
            data=data
        )

        if upload_response.status_code == 201:
            upload_data = upload_response.json()
            print(f"    [OK] Uploaded: {upload_data['image_id']} ({upload_data['size_bytes']} bytes)")
        else:
            print(f"    [FAIL] Failed: {upload_response.status_code} - {upload_response.text}")

# Step 3: Trigger analysis
print(f"\n[STEP 3] Triggering analysis...")
analyze_response = requests.post(
    f"{SERVER_URL}/api/v1/inspection/{inspection_id}/analyze",
    json={"image_count": 5},
    headers=headers
)

print(f"Status: {analyze_response.status_code}")
if analyze_response.status_code == 202:
    analyze_data = analyze_response.json()
    print(f"Analysis status: {analyze_data['status']}")
    print(f"Estimated duration: {analyze_data['estimated_duration_seconds']}s")
else:
    print(f"Error: {analyze_response.text}")
    exit(1)

# Step 4: Get analysis result
print(f"\n[STEP 4] Retrieving analysis result...")
import time
time.sleep(3)  # Wait for analysis to complete

result_response = requests.get(
    f"{SERVER_URL}/api/v1/inspection/{inspection_id}/result",
    headers=headers
)

print(f"Status: {result_response.status_code}")
if result_response.status_code == 200:
    result_data = result_response.json()

    print("\n" + "=" * 70)
    print("ANALYSIS RESULT")
    print("=" * 70)
    print(f"Inspection ID: {result_data['inspection_id']}")
    print(f"Device ID: {result_data['device_id']}")
    print(f"Timestamp: {result_data['timestamp']}")
    print(f"Crop: {result_data['crop']}")
    print(f"Predicted Disease: {result_data['likely_disease']}")
    print(f"Status: {result_data['status']}")
    print(f"Average Confidence: {result_data['confidence']['mobilenet_avg']:.4f}")
    print()

    print("Individual Image Results:")
    individual_results = result_data['model_outputs']['mobilenet']['individual_results']
    for i, img_result in enumerate(individual_results, 1):
        print(f"\n  Image {i}:")
        print(f"    Predicted: {img_result['class']}")
        print(f"    Confidence: {img_result['score']:.4f}")
        print(f"    Class probabilities:")
        for class_name, score in sorted(img_result['all_scores'].items(), key=lambda x: x[1], reverse=True):
            print(f"      {class_name}: {score:.4f}")

    print("\nAverage Class Scores (Aggregated):")
    avg_scores = result_data['model_outputs']['mobilenet']['all_average_scores']
    for class_name, score in sorted(avg_scores.items(), key=lambda x: x[1], reverse=True):
        print(f"  {class_name}: {score:.4f}")

    print("\nEvidence Summary:")
    print(f"  {result_data['evidence_summary']}")

    print("\nRecommended Action:")
    print(f"  {result_data['recommended_action']}")

    print("=" * 70)
else:
    print(f"Error: {result_response.text}")

print("\n[SUCCESS] Workflow test completed")
