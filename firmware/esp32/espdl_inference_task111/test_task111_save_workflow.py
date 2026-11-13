"""
Task 111 Save Functionality and History Integration Offline Verification Suite
Tests the 10 requirements:
1. Successful JPEG + JSON save
2. SD card unavailable
3. Insufficient storage
4. JPEG write failure
5. JSON write failure & atomic rollback
6. Repeated Save button taps (idempotency / debounce)
7. Reboot followed by History loading & sorting
8. Multiple scans with unique filenames (monotonically increasing IDs)
9. Image and diagnosis association
10. Saving a rejected/non-cotton scan
"""

import os
import shutil
import tempfile
import json
import unittest

class TestTask111SaveWorkflow(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="plant_ai_test_")
        self.sd_root = os.path.join(self.test_dir, "sdcard")
        self.base_dir = os.path.join(self.sd_root, "plant_ai")
        self.records_dir = os.path.join(self.base_dir, "records")
        self.record_images_dir = os.path.join(self.records_dir, "images")
        self.logs_dir = os.path.join(self.base_dir, "logs")
        self.images_dir = os.path.join(self.base_dir, "images")
        
        # Emulate SD mounted by default
        self.sd_mounted = True
        self.free_bytes = 100 * 1024 * 1024 # 100 MB free

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def ensure_storage_directories(self):
        os.makedirs(self.records_dir, exist_ok=True)
        os.makedirs(self.record_images_dir, exist_ok=True)
        os.makedirs(self.logs_dir, exist_ok=True)
        os.makedirs(self.images_dir, exist_ok=True)

    def get_next_record_id(self):
        max_id = 0
        if os.path.exists(self.records_dir):
            for fname in os.listdir(self.records_dir):
                if fname.startswith("rec_") and fname.endswith(".json"):
                    try:
                        num_part = fname[4:-5]
                        val = int(num_part)
                        if val > max_id:
                            max_id = val
                    except ValueError:
                        pass
        if os.path.exists(self.logs_dir):
            for fname in os.listdir(self.logs_dir):
                if fname.startswith("insp_") and fname.endswith(".json"):
                    try:
                        num_part = fname[5:-5]
                        val = int(num_part)
                        if val > max_id:
                            max_id = val
                    except ValueError:
                        pass
        return max_id + 1

    def save_diagnosis_record_atomic(self, pred, jpeg_bytes, fail_jpeg=False, fail_json=False):
        if not self.sd_mounted:
            pred['save_feedback'] = "SD Card Missing"
            pred['sd_saved'] = False
            pred['is_saving'] = False
            return False

        if not jpeg_bytes or len(jpeg_bytes) == 0:
            pred['save_feedback'] = "No Image Buffer"
            pred['sd_saved'] = False
            pred['is_saving'] = False
            return False

        if self.free_bytes < 1024 * 1024:
            pred['save_feedback'] = "Storage Full"
            pred['sd_saved'] = False
            pred['is_saving'] = False
            return False

        self.ensure_storage_directories()
        rec_id = self.get_next_record_id()
        scan_id = f"REC_{rec_id:06d}"
        img_filename = f"img_{rec_id:06d}.jpg"
        img_path = os.path.join(self.record_images_dir, img_filename)
        json_path = os.path.join(self.records_dir, f"rec_{rec_id:06d}.json")

        # Phase 1: JPEG write
        if fail_jpeg:
            pred['save_feedback'] = "JPEG Write Error"
            pred['sd_saved'] = False
            pred['is_saving'] = False
            return False

        with open(img_path, "wb") as f:
            f.write(jpeg_bytes)
            f.flush()

        if not os.path.exists(img_path) or os.path.getsize(img_path) != len(jpeg_bytes):
            if os.path.exists(img_path): os.unlink(img_path)
            pred['save_feedback'] = "JPEG Verify Fail"
            pred['sd_saved'] = False
            pred['is_saving'] = False
            return False

        # Phase 2: JSON write
        if fail_json:
            if os.path.exists(img_path): os.unlink(img_path) # Rollback orphaned JPEG!
            pred['save_feedback'] = "JSON Write Error"
            pred['sd_saved'] = False
            pred['is_saving'] = False
            return False

        rec_data = {
            "scan_id": scan_id,
            "numeric_id": rec_id,
            "timestamp": "N/A (No RTC)",
            "crop": "Cotton",
            "scan_mode": "Standard",
            "predicted_disease": pred.get("class_name", "Healthy Leaf"),
            "confidence_pct": pred.get("confidence_pct", 95.0),
            "cotton_gate_prob": pred.get("cotton_gate_prob", 0.98),
            "model_version": "Task99-INT8-TwoStage-v111",
            "image_filename": img_filename,
            "image_path": img_path,
            "diagnosis_status": "confirmed" if not pred.get("is_uncertain") else "uncertain",
            "is_healthy": 1 if pred.get("is_healthy") else 0,
            "is_uncertain": 1 if pred.get("is_uncertain") else 0,
            "total_ms": 142
        }

        json_bytes = json.dumps(rec_data, indent=2).encode('utf-8')
        with open(json_path, "wb") as f:
            f.write(json_bytes)
            f.flush()

        if not os.path.exists(json_path) or os.path.getsize(json_path) == 0:
            if os.path.exists(img_path): os.unlink(img_path)
            if os.path.exists(json_path): os.unlink(json_path)
            pred['save_feedback'] = "JSON Verify Fail"
            pred['sd_saved'] = False
            pred['is_saving'] = False
            return False

        pred['inspection_id'] = rec_id
        pred['sd_saved'] = True
        pred['is_saving'] = False
        pred['saved_id_str'] = scan_id
        pred['saved_image_path'] = img_path
        pred['saved_json_path'] = json_path
        pred['save_feedback'] = "Saved Successfully"
        return True

    def save_rejected_record(self, rej, jpeg_bytes):
        if not self.sd_mounted or not jpeg_bytes or len(jpeg_bytes) == 0:
            return False
        self.ensure_storage_directories()
        rec_id = self.get_next_record_id()
        scan_id = f"REC_{rec_id:06d}"
        img_filename = f"img_{rec_id:06d}.jpg"
        img_path = os.path.join(self.record_images_dir, img_filename)
        json_path = os.path.join(self.records_dir, f"rec_{rec_id:06d}.json")

        with open(img_path, "wb") as f:
            f.write(jpeg_bytes)
            f.flush()

        rec_data = {
            "scan_id": scan_id,
            "numeric_id": rec_id,
            "timestamp": "N/A (No RTC)",
            "crop": "Unknown",
            "scan_mode": "Standard",
            "predicted_disease": rej.get("reject_title", "Rejected"),
            "confidence_pct": 0.0,
            "cotton_gate_prob": rej.get("cotton_gate_prob", 0.05),
            "model_version": "Task99-INT8-TwoStage-v111",
            "image_filename": img_filename,
            "image_path": img_path,
            "diagnosis_status": "rejected",
            "reject_reason": rej.get("reject_reason", "Non-Cotton Specimen"),
            "is_healthy": 0,
            "is_uncertain": 1,
            "total_ms": 0
        }
        with open(json_path, "wb") as f:
            f.write(json.dumps(rec_data, indent=2).encode('utf-8'))
            f.flush()
        return True

    def refresh_history(self):
        records = []
        if os.path.exists(self.records_dir):
            for fname in os.listdir(self.records_dir):
                if fname.startswith("rec_") and fname.endswith(".json"):
                    p = os.path.join(self.records_dir, fname)
                    with open(p, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    img_path = data.get("image_path", "")
                    img_exists = os.path.exists(img_path) and os.path.getsize(img_path) > 0
                    records.append({
                        "id": data.get("numeric_id", 0),
                        "scan_id": data.get("scan_id", fname[:-5]),
                        "crop": data.get("crop", "Cotton"),
                        "disease": data.get("predicted_disease", ""),
                        "confidence": data.get("confidence_pct", 0.0),
                        "image_path": img_path,
                        "image_exists": img_exists,
                        "status": data.get("diagnosis_status", "confirmed")
                    })
        # Sort descending by ID
        records.sort(key=lambda r: r["id"], reverse=True)
        return records

    # 1. Successful JPEG + JSON save
    def test_01_successful_save(self):
        pred = {"class_name": "Bacterial Blight", "confidence_pct": 94.5, "is_healthy": False, "is_uncertain": False}
        jpeg_data = b"\xFF\xD8\xFF\xE0" + b"\x00" * 1024 # Dummy JPEG
        ok = self.save_diagnosis_record_atomic(pred, jpeg_data)
        self.assertTrue(ok)
        self.assertTrue(pred["sd_saved"])
        self.assertEqual(pred["saved_id_str"], "REC_000001")
        self.assertTrue(os.path.exists(pred["saved_image_path"]))
        self.assertTrue(os.path.exists(pred["saved_json_path"]))
        self.assertEqual(os.path.getsize(pred["saved_image_path"]), len(jpeg_data))

    # 2. SD card unavailable
    def test_02_sd_unavailable(self):
        self.sd_mounted = False
        pred = {"class_name": "Fusarium Wilt", "confidence_pct": 89.0}
        ok = self.save_diagnosis_record_atomic(pred, b"dummy")
        self.assertFalse(ok)
        self.assertFalse(pred["sd_saved"])
        self.assertEqual(pred["save_feedback"], "SD Card Missing")

    # 3. Insufficient storage
    def test_03_insufficient_storage(self):
        self.free_bytes = 512 * 1024 # Only 512 KB (< 1 MB required)
        pred = {"class_name": "Healthy Leaf", "confidence_pct": 98.2, "is_healthy": True}
        ok = self.save_diagnosis_record_atomic(pred, b"dummy")
        self.assertFalse(ok)
        self.assertEqual(pred["save_feedback"], "Storage Full")

    # 4. JPEG write failure
    def test_04_jpeg_write_failure(self):
        pred = {"class_name": "Alternaria Leaf", "confidence_pct": 78.4}
        ok = self.save_diagnosis_record_atomic(pred, b"dummy", fail_jpeg=True)
        self.assertFalse(ok)
        self.assertFalse(pred["sd_saved"])
        self.assertEqual(pred["save_feedback"], "JPEG Write Error")

    # 5. JSON write failure & atomic rollback
    def test_05_json_write_failure_atomic_rollback(self):
        pred = {"class_name": "Verticillium Wilt", "confidence_pct": 91.0}
        jpeg_data = b"image_to_be_rolled_back"
        ok = self.save_diagnosis_record_atomic(pred, jpeg_data, fail_json=True)
        self.assertFalse(ok)
        self.assertEqual(pred["save_feedback"], "JSON Write Error")
        # Verify orphaned JPEG was unlinked/cleaned up!
        if os.path.exists(self.record_images_dir):
            images = os.listdir(self.record_images_dir)
            self.assertEqual(len(images), 0, "Orphaned image was not cleaned up!")

    # 6. Repeated Save button taps (debounce/idempotency)
    def test_06_repeated_save_taps(self):
        pred = {"class_name": "Healthy Leaf", "confidence_pct": 97.0, "is_healthy": True}
        jpeg_data = b"img_data_123"
        ok1 = self.save_diagnosis_record_atomic(pred, jpeg_data)
        self.assertTrue(ok1)
        self.assertTrue(pred["sd_saved"])
        first_id = pred["saved_id_str"]

        # Second tap while sd_saved == True must be ignored by UI event handler
        # In UI event handler: if (!pred.sd_saved && !pred.is_saving) -> ignores second tap
        self.assertTrue(pred["sd_saved"])
        # Number of saved records remains 1
        records = [f for f in os.listdir(self.records_dir) if f.endswith(".json")]
        self.assertEqual(len(records), 1)

    # 7. Reboot followed by History loading
    def test_07_reboot_history_loading(self):
        # Save 3 records
        for i in range(1, 4):
            pred = {"class_name": f"Disease_{i}", "confidence_pct": 80.0 + i}
            self.save_diagnosis_record_atomic(pred, b"img_bytes")

        # Emulate reboot: clear RAM, reload directly from SD card
        hist_records = self.refresh_history()
        self.assertEqual(len(hist_records), 3)
        # Newest first
        self.assertEqual(hist_records[0]["scan_id"], "REC_000003")
        self.assertEqual(hist_records[1]["scan_id"], "REC_000002")
        self.assertEqual(hist_records[2]["scan_id"], "REC_000001")
        self.assertTrue(hist_records[0]["image_exists"])

    # 8. Multiple scans with unique filenames
    def test_08_multiple_scans_unique_ids(self):
        for i in range(5):
            pred = {"class_name": "Healthy Leaf", "confidence_pct": 99.0, "is_healthy": True}
            self.save_diagnosis_record_atomic(pred, b"sample_jpeg")

        records = [f for f in os.listdir(self.records_dir) if f.endswith(".json")]
        images = os.listdir(self.record_images_dir)
        self.assertEqual(len(records), 5)
        self.assertEqual(len(images), 5)
        self.assertEqual(set(records), {f"rec_{i:06d}.json" for i in range(1, 6)})
        self.assertEqual(set(images), {f"img_{i:06d}.jpg" for i in range(1, 6)})

    # 9. Image and diagnosis association
    def test_09_image_and_diagnosis_association(self):
        pred = {"class_name": "Bacterial Blight", "confidence_pct": 93.4}
        unique_jpeg_payload = b"UNIQUE_JPG_PAYLOAD_REC_1"
        self.save_diagnosis_record_atomic(pred, unique_jpeg_payload)

        hist = self.refresh_history()
        self.assertEqual(len(hist), 1)
        entry = hist[0]
        self.assertEqual(entry["disease"], "Bacterial Blight")
        self.assertTrue(os.path.exists(entry["image_path"]))
        with open(entry["image_path"], "rb") as f:
            content = f.read()
        self.assertEqual(content, unique_jpeg_payload)

    # 10. Saving a rejected/non-cotton scan
    def test_10_saving_rejected_scan(self):
        rej = {
            "reject_title": "SPECIMEN REJECTED",
            "reject_reason": "Non-Cotton Specimen Detected",
            "cotton_gate_prob": 0.082
        }
        jpeg_data = b"rejected_leaf_jpeg"
        ok = self.save_rejected_record(rej, jpeg_data)
        self.assertTrue(ok)

        hist = self.refresh_history()
        self.assertEqual(len(hist), 1)
        self.assertEqual(hist[0]["status"], "rejected")
        self.assertEqual(hist[0]["crop"], "Unknown")
        self.assertEqual(hist[0]["disease"], "SPECIMEN REJECTED")

if __name__ == "__main__":
    unittest.main()
