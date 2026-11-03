"""
Phase 7: Check Output Scales of Investigation Models
====================================================

Extract output scales from all investigation_tmp ESP-DL models to find
which calibration settings produced the widest output range.
"""

import json
import os
from pathlib import Path

TMP_DIR = "model_deployment/investigation_tmp"

def get_output_scale(espdl_path):
    """Extract output scale from ESP-DL JSON companion file."""
    json_path = espdl_path.replace('.espdl', '.json')
    if not os.path.exists(json_path):
        return None

    with open(json_path) as f:
        data = json.load(f)

    # Find output tensor config
    for node_name, node_config in data['configs'].items():
        if 'output' in node_config:
            output_hash = str(node_config['output']['hash'])
            scale = data['values'].get(output_hash, {}).get('scale')
            return scale

    return None

print("=" * 70)
print("PHASE 7: Investigation Model Output Scales")
print("=" * 70)

espdl_files = sorted([f for f in os.listdir(TMP_DIR) if f.endswith('.espdl')])

results = []
for espdl_file in espdl_files:
    espdl_path = os.path.join(TMP_DIR, espdl_file)
    scale = get_output_scale(espdl_path)
    if scale:
        range_min = -128 * scale
        range_max = 127 * scale
        results.append({
            'model': espdl_file,
            'scale': scale,
            'range': [range_min, range_max],
            'width': range_max - range_min
        })

# Sort by range width (widest first)
results.sort(key=lambda x: x['width'], reverse=True)

print(f"\nFound {len(results)} models with output scale metadata:\n")
for r in results:
    print(f"{r['model']}")
    print(f"  Scale: {r['scale']:.8f}")
    print(f"  Range: [{r['range'][0]:.3f}, {r['range'][1]:.3f}]")
    print(f"  Width: {r['width']:.3f}")
    print()

# Compare with required scale from PyTorch analysis
required_scale = 0.33878729
required_range = [-128 * required_scale, 127 * required_scale]

print("=" * 70)
print("COMPARISON WITH REQUIRED SCALE")
print("=" * 70)
print(f"\nRequired from PyTorch: {required_scale:.8f}")
print(f"Required range: [{required_range[0]:.3f}, {required_range[1]:.3f}]")
print(f"Required width: {required_range[1] - required_range[0]:.3f}")
print()

best = results[0] if results else None
if best:
    coverage_pct = 100 * best['width'] / (required_range[1] - required_range[0])
    print(f"Best investigation model: {best['model']}")
    print(f"  Scale: {best['scale']:.8f}")
    print(f"  Covers: {coverage_pct:.1f}% of required range")
    if coverage_pct < 100:
        print(f"  [WARNING] Even the best investigation model does NOT cover full logit range")
