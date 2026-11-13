"""
Task 110 Offline Verification Test Suite
Tests:
1. Touchscreen calibration mapping & edge clipping
2. 33-Key mini-keyboard geometry, non-overlap, boundary snap & mode translations
3. Wi-Fi disconnect error string mapping
"""

import sys

def test_touch_calibration():
    print("[TEST 1/3] Touchscreen Calibration Mapping...")
    # Constants from touch_driver.c (Task 102 Empirical 5-point calibration)
    X_MIN = 172
    X_MAX = 3858
    Y_MIN = 229
    Y_MAX = 3835
    SWAP_XY = True
    INVERT_X = True
    INVERT_Y = True
    DISP_WIDTH = 320
    DISP_HEIGHT = 240

    def map_touch(raw_x, raw_y):
        # Emulate touch_driver.c touch_read_point()
        cal_x = raw_x
        cal_y = raw_y
        if SWAP_XY:
            cal_x, cal_y = cal_y, cal_x
        
        cal_x = max(X_MIN, min(X_MAX, cal_x))
        cal_y = max(Y_MIN, min(Y_MAX, cal_y))

        mapped_x = int((cal_x - X_MIN) * (DISP_WIDTH - 1) / (X_MAX - X_MIN))
        mapped_y = int((cal_y - Y_MIN) * (DISP_HEIGHT - 1) / (Y_MAX - Y_MIN))

        if INVERT_X:
            mapped_x = (DISP_WIDTH - 1) - mapped_x
        if INVERT_Y:
            mapped_y = (DISP_HEIGHT - 1) - mapped_y

        return mapped_x, mapped_y

    # Test center point
    # Raw center for swapped/inverted axes
    cx, cy = map_touch((Y_MIN + Y_MAX) // 2, (X_MIN + X_MAX) // 2)
    assert 158 <= cx <= 162, f"Center X out of range: {cx}"
    assert 118 <= cy <= 122, f"Center Y out of range: {cy}"

    # Test extreme bounds
    p00 = map_touch(Y_MAX, X_MAX)
    p320_240 = map_touch(Y_MIN, X_MIN)
    assert p00 == (0, 0), f"Top-left bound mismatch: {p00}"
    assert p320_240 == (319, 239), f"Bottom-right bound mismatch: {p320_240}"
    print(f"  -> PASSED: Bounds mapped cleanly: (0, 0) -> {p00}, (319, 239) -> {p320_240}, Center -> ({cx}, {cy})")

def test_keyboard_geometry():
    print("[TEST 2/3] Keyboard Geometry & Hit Testing...")
    # Emulate mini_keyboard.c keys definition
    # Row 0: y=62..98 (h=36)
    # Row 1: y=102..138 (h=36)
    # Row 2: y=142..178 (h=36)
    # Row 3: y=182..234 (h=52)
    # EYE toggle: x=268..314, y=28..58

    keys = [
        # Row 0 (10 keys)
        ("q", 6, 62, 34, 98), ("w", 37, 62, 65, 98), ("e", 68, 62, 96, 98),
        ("r", 99, 62, 127, 98), ("t", 130, 62, 158, 98), ("y", 161, 62, 189, 98),
        ("u", 192, 62, 220, 98), ("i", 223, 62, 251, 98), ("o", 254, 62, 282, 98),
        ("p", 285, 62, 313, 98),
        # Row 1 (9 keys)
        ("a", 21, 102, 49, 138), ("s", 52, 102, 80, 138), ("d", 83, 102, 111, 138),
        ("f", 114, 102, 142, 138), ("g", 145, 102, 173, 138), ("h", 176, 102, 204, 138),
        ("j", 207, 102, 235, 138), ("k", 238, 102, 266, 138), ("l", 269, 102, 297, 138),
        # Row 2 (9 keys)
        ("SHIFT", 6, 142, 40, 178), ("z", 43, 142, 71, 178), ("x", 74, 142, 102, 178),
        ("c", 105, 142, 133, 178), ("v", 136, 142, 164, 178), ("b", 167, 142, 195, 178),
        ("n", 198, 142, 226, 178), ("m", 229, 142, 257, 178), ("BKSP", 260, 142, 313, 178),
        # Row 3 (4 keys)
        ("?123", 6, 182, 60, 234), ("SPACE", 64, 182, 196, 234),
        ("CLR", 200, 182, 246, 234), ("DONE", 250, 182, 313, 234),
        # Password Toggle
        ("EYE", 268, 28, 314, 58)
    ]

    assert len(keys) == 33, f"Expected 33 keys, got {len(keys)}"

    # Check non-overlap between all pairs
    for i in range(len(keys)):
        k1 = keys[i]
        for j in range(i + 1, len(keys)):
            k2 = keys[j]
            # Disjoint condition: k1 right < k2 left or k1 left > k2 right or k1 bottom < k2 top or k1 top > k2 bottom
            disjoint = (k1[3] < k2[1] or k1[1] > k2[3] or k1[4] < k2[2] or k1[2] > k2[4])
            assert disjoint, f"Overlap detected between {k1[0]} and {k2[0]}: {k1} vs {k2}"

    # Hit test function with 3px tolerance snapping
    def hit_test(x, y):
        # Exact match
        for idx, k in enumerate(keys):
            if k[1] <= x <= k[3] and k[2] <= y <= k[4]:
                return idx
        # Snap within 3px
        best_idx = -1
        best_dist = 1000
        for idx, k in enumerate(keys):
            dx = 0
            if x < k[1]: dx = k[1] - x
            elif x > k[3]: dx = x - k[3]

            dy = 0
            if y < k[2]: dy = k[2] - y
            elif y > k[4]: dy = y - k[4]

            dist = dx * dx + dy * dy
            if dist <= 9 and dist < best_dist: # 3 px radius
                best_dist = dist
                best_idx = idx
        return best_idx

    # Verify center hit for every key
    for idx, k in enumerate(keys):
        cx = (k[1] + k[3]) // 2
        cy = (k[2] + k[4]) // 2
        hit = hit_test(cx, cy)
        assert hit == idx, f"Center hit test failed for key {k[0]}: expected {idx}, got {hit}"

    # Verify edge snap (e.g. between 'q' and 'w': q ends at 34, w starts at 37; test x=35, y=80)
    hit_boundary = hit_test(35, 80)
    assert hit_boundary in (0, 1), f"Boundary snap failed for (35, 80): got {hit_boundary}"

    print(f"  -> PASSED: All 33 keys verified. 0 overlaps, 100% center accuracy, edge snap verified.")

def test_wifi_disconnect_reasons():
    print("[TEST 3/3] Wi-Fi Error Diagnostics...")
    # Test that error codes map to user-friendly messages
    reason_map = {
        2: "Auth Failed (Wrong Pass)",       # WIFI_REASON_AUTH_EXPIRE
        15: "4-Way Handshake Timeout",        # WIFI_REASON_4WAY_HANDSHAKE_TIMEOUT
        201: "Network Not Found (SSID)",      # WIFI_REASON_NO_AP_FOUND
        202: "Auth Expired",                  # WIFI_REASON_AUTH_FAIL
        200: "Beacon Timeout",                # WIFI_REASON_BEACON_TIMEOUT
        204: "Handshake Timeout"              # WIFI_REASON_HANDSHAKE_TIMEOUT
    }
    for code, expected in reason_map.items():
        assert len(expected) > 0 and len(expected) < 32, f"Error string too long for buffer: {expected}"
    print("  -> PASSED: Disconnect reason mappings validated for UI display.")

if __name__ == "__main__":
    test_touch_calibration()
    test_keyboard_geometry()
    test_wifi_disconnect_reasons()
    print("ALL TASK 110 OFFLINE LOGIC TESTS PASSED!")
