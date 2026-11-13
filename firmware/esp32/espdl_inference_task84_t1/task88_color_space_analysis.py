#!/usr/bin/env python3
"""
Task 88 — Color Space and Non-Leaf Object Discrimination Analysis
Analyzes whether the current preprocessing_detect_leaf filter can distinguish
real cotton leaves from non-leaf materials (green paper, wood, human skin).
"""

import json
import numpy as np

def test_color_rules(R, G, B):
    max_c = max(R, G, B)
    min_c = min(R, G, B)
    chroma = max_c - min_c

    # Current C++ logic in preprocessing.cpp:
    is_chloro = (G * 100 >= R * 78) and (G >= B + 8) and (chroma >= 10) and (20 <= max_c <= 252)
    is_necrotic = (R > G) and (G * 100 >= R * 58) and (G >= B + 12) and (chroma >= 18) and (25 <= max_c <= 245)
    is_foliage = is_chloro or is_necrotic

    # True green check (stricter rule where green must dominate or equal red)
    is_strict_green = (G >= R) and (G >= B + 8) and (chroma >= 10) and (20 <= max_c <= 252)

    return {
        'RGB': (R, G, B),
        'chroma': chroma,
        'max_c': max_c,
        'is_chloro': is_chloro,
        'is_necrotic': is_necrotic,
        'is_foliage': is_foliage,
        'is_strict_green': is_strict_green
    }

materials = {
    # Genuine Leaves
    'Cotton Healthy Leaf (Daylight)': (173, 182, 162),
    'Cotton Healthy Leaf (Room light)': (65, 85, 45),
    'Cotton Chlorotic / Yellowing Leaf': (180, 195, 80),
    'Cotton Necrotic Lesion (Brown)': (145, 105, 55),
    
    # Uniform Green Non-Leaf Objects
    'Green Construction Paper': (60, 175, 70),
    'Green Plastic Folder': (40, 190, 80),
    'Green Fabric / Cotton Shirt': (50, 160, 65),
    'Green Desk Mat': (75, 140, 85),
    'Neon Green Highlighter / Card': (120, 240, 50),
    
    # Human Skin Tones (Fitzpatrick Scales)
    'Skin Type I (Pale / Fair)': (230, 185, 160),
    'Skin Type II (Fair / Peach)': (215, 170, 140),
    'Skin Type III (Medium / Olive)': (185, 145, 115),
    'Skin Type IV (Moderate Brown)': (155, 115, 85),
    'Skin Type V (Dark Brown)': (120, 85, 60),
    'Skin Type VI (Deeply Pigmented)': (80, 55, 40),
    
    # Wood and Background Materials
    'Pine / Light Wood Desk': (210, 175, 120),
    'Oak Desk / Medium Laminate': (165, 125, 80),
    'Dark Walnut Desk': (95, 65, 45),
    'Cardboard Packaging': (185, 145, 100),
    'White Copy Paper': (240, 240, 240),
    'Gray Office Partition': (140, 140, 140),
    'Black Mousepad': (30, 30, 30)
}

def main():
    results = {}
    for name, (r, g, b) in materials.items():
        results[name] = test_color_rules(r, g, b)

    print(f"{'Material':35s} | {'RGB':15s} | {'Chloro':6s} | {'Necro':6s} | {'Foliage':7s} | {'StrictG':7s}")
    print("-" * 88)
    for name, res in results.items():
        rgb_str = f"({res['RGB'][0]},{res['RGB'][1]},{res['RGB'][2]})"
        print(f"{name:35s} | {rgb_str:15s} | {str(res['is_chloro']):6s} | {str(res['is_necrotic']):6s} | {str(res['is_foliage']):7s} | {str(res['is_strict_green']):7s}")

    with open('firmware/esp32/espdl_inference_task84_t1/task88_color_discrimination.json', 'w') as f:
        json.dump(results, f, indent=2)

if __name__ == '__main__':
    main()
