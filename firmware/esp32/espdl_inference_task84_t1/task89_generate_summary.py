#!/usr/bin/env python3
"""
Task 89: Quantitative Summary and Offline Replay Evaluation
"""

import json
import os

base_dir = os.path.dirname(os.path.abspath(__file__))

gp = json.load(open(os.path.join(base_dir, 'task89_green_paper_20frames.json')))
hp = json.load(open(os.path.join(base_dir, 'task89_human_palm_20frames.json')))
ws = json.load(open(os.path.join(base_dir, 'task89_wooden_surface_20frames.json')))
hl = json.load(open(os.path.join(base_dir, 'task89_healthy_leaf_30frames.json')))

def eval_gate(f, T_low=1.2, min_luma=35.0):
    c = f.get('chloro', 0.0)
    fo = f.get('foliage', 0.0)
    gr = f.get('grad', 0.0)
    lu = f.get('luma', 0.0)
    
    if fo >= 80.0 and c >= 40.0:
        min_grad = T_low
        path = 'FULL_FOLIAGE_PATH'
    else:
        min_grad = 3.0
        path = 'PRIMARY_PATH'
        
    if lu < min_luma:
        return False, 'DARK_OR_COVERED_LENS', min_grad, path
    elif lu > 248.0:
        return False, 'OVEREXPOSED_FRAME', min_grad, path
    elif gr < min_grad:
        return False, 'UNIFORM_OR_BLURRED_BACKGROUND', min_grad, path
    elif c < 2.0:
        return False, 'INSUFFICIENT_LEAF_CHLOROPHYLL', min_grad, path
    elif fo < 8.0:
        return False, 'INSUFFICIENT_LEAF_AREA', min_grad, path
    else:
        return True, 'ACCEPTED', min_grad, path

summary = {}
for name, data, is_gen in [
    ('green_paper', gp, False),
    ('human_palm', hp, False),
    ('wooden_surface', ws, False),
    ('healthy_leaf', hl, True)
]:
    ch = [f['chloro'] for f in data if f.get('chloro') is not None]
    fo = [f['foliage'] for f in data if f.get('foliage') is not None]
    gr = [f['grad'] for f in data if f.get('grad') is not None]
    lu = [f['luma'] for f in data if f.get('luma') is not None]
    
    base_acc = sum(1 for f in data if f.get('leaf_detected') is True)
    prop_acc = sum(1 for f in data if eval_gate(f)[0] is True)
    
    summary[name] = {
        'total_frames': len(data),
        'is_genuine': is_gen,
        'metrics': {
            'chloro_min': round(min(ch), 2),
            'chloro_mean': round(sum(ch)/len(ch), 2),
            'chloro_max': round(max(ch), 2),
            'foliage_min': round(min(fo), 2),
            'foliage_mean': round(sum(fo)/len(fo), 2),
            'foliage_max': round(max(fo), 2),
            'grad_min': round(min(gr), 2),
            'grad_mean': round(sum(gr)/len(gr), 2),
            'grad_max': round(max(gr), 2),
            'luma_min': round(min(lu), 2),
            'luma_mean': round(sum(lu)/len(lu), 2),
            'luma_max': round(max(lu), 2),
        },
        'baseline_gate_T30': {
            'accepted': base_acc,
            'rate_pct': round(base_acc / len(data) * 100.0, 2)
        },
        'proposed_dual_path_T12': {
            'accepted': prop_acc,
            'rate_pct': round(prop_acc / len(data) * 100.0, 2)
        }
    }

out_path = os.path.join(base_dir, 'task89_summary_results.json')
with open(out_path, 'w', encoding='utf-8') as f:
    json.dump(summary, f, indent=2)

print(f"Summary written to: {out_path}")
print(json.dumps(summary, indent=2))
