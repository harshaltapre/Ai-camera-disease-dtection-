#!/usr/bin/env python3
"""Analyze INT8 output saturation in W8A8 model."""

import csv
import numpy as np
from collections import Counter

# Read the held-out validation predictions
csv_path = r"D:\Student Projects\Plant_Disease_Identifier -loacal\model_deployment\phase7d_task67\phase1_eval\held_out_val_predictions.csv"

with open(csv_path, 'r') as f:
    reader = csv.DictReader(f)
    rows = list(reader)

print(f"Total images: {len(rows)}")
print()

# Collect statistics
positive_rail_count = 0
negative_rail_count = 0
both_rails_count = 0
tie_count = 0

logit_values = []
int8_values = []

for row in rows:
    logits = eval(row['logits'])
    int8_out = eval(row['int8_output'])

    logit_values.extend(logits)
    int8_values.extend(int8_out)

    if row['at_positive_rail'] == 'True':
        positive_rail_count += 1
    if row['at_negative_rail'] == 'True':
        negative_rail_count += 1
    if row['at_positive_rail'] == 'True' and row['at_negative_rail'] == 'True':
        both_rails_count += 1
    if row['int8_argmax_tied'] == 'True':
        tie_count += 1

logit_values = np.array(logit_values)
int8_values = np.array(int8_values)

print("=== Saturation Statistics ===")
print(f"Images hitting positive rail (127): {positive_rail_count}/{len(rows)} ({100*positive_rail_count/len(rows):.1f}%)")
print(f"Images hitting negative rail (-128): {negative_rail_count}/{len(rows)} ({100*negative_rail_count/len(rows):.1f}%)")
print(f"Images hitting both rails: {both_rails_count}/{len(rows)} ({100*both_rails_count/len(rows):.1f}%)")
print(f"Images with INT8 argmax ties: {tie_count}/{len(rows)} ({100*tie_count/len(rows):.1f}%)")
print()

print("=== Logit Distribution ===")
print(f"Min logit: {logit_values.min():.4f}")
print(f"Max logit: {logit_values.max():.4f}")
print(f"Mean logit: {logit_values.mean():.4f}")
print(f"Std logit: {logit_values.std():.4f}")
print()

print("=== INT8 Output Distribution ===")
print(f"Min INT8: {int8_values.min()}")
print(f"Max INT8: {int8_values.max()}")
print(f"Mean INT8: {int8_values.mean():.2f}")
print(f"Std INT8: {int8_values.std():.2f}")
print()

# Count unique INT8 values
int8_counter = Counter(int8_values)
print("=== Most Common INT8 Values ===")
for val, count in int8_counter.most_common(10):
    print(f"  {val:4d}: {count:5d} ({100*count/len(int8_values):.1f}%)")
print()

# Analyze the quantization
output_exponent = -6
scale = 2.0 ** output_exponent  # 2^-6 = 0.015625

print("=== Quantization Analysis ===")
print(f"Output exponent: {output_exponent}")
print(f"Scale: 2^{output_exponent} = {scale:.6f}")
print(f"Representable range: [{-128 * scale:.4f}, {127 * scale:.4f}]")
print(f"Actual logit range: [{logit_values.min():.4f}, {logit_values.max():.4f}]")
print()

# Check if the actual range fits
min_representable = -128 * scale
max_representable = 127 * scale

if logit_values.min() < min_representable:
    print(f"WARNING UNDERFLOW: Min logit {logit_values.min():.4f} < representable min {min_representable:.4f}")
    print(f"   By factor: {abs(logit_values.min() / min_representable):.2f}x")
else:
    print(f"OK Min logit fits within representable range")

if logit_values.max() > max_representable:
    print(f"WARNING OVERFLOW: Max logit {logit_values.max():.4f} > representable max {max_representable:.4f}")
    print(f"   By factor: {abs(logit_values.max() / max_representable):.2f}x")
else:
    print(f"OK Max logit fits within representable range")
print()

# Calculate what exponent would be needed
current_range = logit_values.max() - logit_values.min()
needed_scale = current_range / 256  # Spread across 256 INT8 levels
needed_exponent = np.log2(needed_scale)

print("=== Required Quantization Parameters ===")
print(f"Current scale: {scale:.6f} (exponent {output_exponent})")
print(f"Needed scale for full range: {needed_scale:.6f}")
print(f"Needed exponent (log2 of needed scale): {needed_exponent:.2f}")
print(f"Closest power-of-2 exponent: {round(needed_exponent)}")
print()

# Calculate alternative quantization with better exponent
alt_exponent = -4  # Less aggressive quantization
alt_scale = 2.0 ** alt_exponent
print(f"Alternative exponent {alt_exponent} would give scale {alt_scale:.6f}")
print(f"Representable range: [{-128 * alt_scale:.4f}, {127 * alt_scale:.4f}]")
if logit_values.min() >= -128 * alt_scale and logit_values.max() <= 127 * alt_scale:
    print(f"OK Full logit range would fit without saturation")
else:
    print(f"WARNING Would still have some saturation")
print()

# Per-class saturation analysis
class_names = ['Alternaria_Leaf', 'Bacterial_Blight', 'Fusarium_Wilt', 'Healthy_Leaf', 'Verticillium_Wilt']
print("=== Per-Class Saturation ===")
for i, class_name in enumerate(class_names):
    class_rows = [r for r in rows if int(r['true_label']) == i]
    class_pos_rail = sum(1 for r in class_rows if r['at_positive_rail'] == 'True')
    class_neg_rail = sum(1 for r in class_rows if r['at_negative_rail'] == 'True')
    class_ties = sum(1 for r in class_rows if r['int8_argmax_tied'] == 'True')
    print(f"{class_name:20s}: {len(class_rows):3d} images, pos_rail={class_pos_rail:3d}, neg_rail={class_neg_rail:3d}, ties={class_ties:2d}")
