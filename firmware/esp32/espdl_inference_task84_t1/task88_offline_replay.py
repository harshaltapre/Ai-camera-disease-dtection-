#!/usr/bin/env python3
"""
Task 88 — Offline Leaf Gate Replay and Evaluation Script
Evaluates baseline gate (T=3.0) vs proposed dual-path gate across thresholds T in {1.0, 1.2, 1.5, 1.8}.
"""

import json
import os
import re

def evaluate_gate(chloro, foliage, grad, luma, center_chloro=None, center_foliage=None, threshold_low=1.0, min_luma=15.0):
    if center_chloro is None:
        center_chloro = chloro
    if center_foliage is None:
        center_foliage = foliage

    # Dual-path rule
    if foliage >= 80.0 and chloro >= 40.0:
        min_grad = threshold_low
    else:
        min_grad = 3.0

    if luma < min_luma:
        return False, 'DARK_OR_COVERED_LENS', min_grad
    elif luma > 248.0:
        return False, 'OVEREXPOSED_FRAME', min_grad
    elif grad < min_grad:
        return False, 'UNIFORM_OR_BLURRED_BACKGROUND', min_grad
    elif chloro < 2.0 or center_chloro < 3.0:
        return False, 'INSUFFICIENT_LEAF_CHLOROPHYLL', min_grad
    elif foliage < 8.0 or center_foliage < 11.0:
        return False, 'INSUFFICIENT_LEAF_AREA', min_grad
    else:
        return True, 'NONE', min_grad

def parse_log(path):
    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
        text = f.read()
    matches = re.findall(
        r'Gate Metrics\s*:\s*reason=([A-Z_]+)\s*\|\s*chloro=([0-9.]+)%[^|]*\|\s*foliage=([0-9.]+)%[^|]*\|\s*grad=([0-9.]+)\s*\|\s*luma=([0-9.]+)',
        text
    )
    return [{
        'orig_reason': m[0],
        'chloro': float(m[1]),
        'foliage': float(m[2]),
        'grad': float(m[3]),
        'luma': float(m[4])
    } for m in matches]

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.abspath(os.path.join(base_dir, '..', '..', '..'))

    # Load genuine leaf datasets
    t80 = json.load(open(os.path.join(project_root, 'firmware', 'esp32', 'espdl_inference', 'task80_parsed.json')))
    t85 = json.load(open(os.path.join(project_root, 'firmware', 'esp32', 'espdl_inference_task84_t1', 'task85_healthy_leaf_30frames.json')))
    t86 = json.load(open(os.path.join(project_root, 'firmware', 'esp32', 'espdl_inference_task84_t1', 'task86_healthy_leaf_30frames.json')))
    t87 = json.load(open(os.path.join(project_root, 'firmware', 'esp32', 'espdl_inference_task84_t1', 'task87_healthy_leaf_30frames.json')))

    # Load negative non-leaf datasets from serial logs
    neg_t85_dark = parse_log(os.path.join(project_root, 'firmware', 'esp32', 'espdl_inference_task84_t1', 'task85_live_leaf_30frames.log'))[:40]
    neg_t84_dark = parse_log(os.path.join(project_root, 'firmware', 'esp32', 'espdl_inference_task84_t1', 'task84_hardware_validation.log'))
    neg_t77_desk = parse_log(os.path.join(project_root, 'firmware', 'esp32', 'espdl_inference', 'task77_phase4_run1.log'))
    neg_live1_dark = parse_log(os.path.join(project_root, 'firmware', 'esp32', 'espdl_inference', 'live_validation_run1.log'))
    neg_live2_dark = parse_log(os.path.join(project_root, 'firmware', 'esp32', 'espdl_inference', 'live_validation_run2.log'))

    genuine_sets = {
        'Task 80 (25cm leaf + perimeter edge)': t80,
        'Task 85 (Close-up 100% leaf fill, room light)': t85,
        'Task 86 (Corrected 100% leaf fill, room light)': t86,
        'Task 87 (Daylight full-frame leaf)': t87
    }

    negative_sets = {
        'Task 85 Covered Lens Baseline': neg_t85_dark,
        'Task 84 Covered Lens Baseline': neg_t84_dark,
        'Task 77 Room/Desk Background': neg_t77_desk,
        'Live1 Covered Lens Baseline': neg_live1_dark,
        'Live2 Covered Lens Baseline': neg_live2_dark
    }

    thresholds = [1.0, 1.2, 1.5, 1.8, 3.0]
    results = {}

    for T in thresholds:
        t_key = f'T_{T:.1f}'
        results[t_key] = {'genuine': {}, 'negative': {}, 'summary': {}}
        tot_gen_pass, tot_gen_frames = 0, 0
        tot_neg_fp, tot_neg_frames = 0, 0

        for name, frames in genuine_sets.items():
            passed = sum(1 for f in frames if evaluate_gate(f['chloro'], f['foliage'], f['grad'], f['luma'], threshold_low=T)[0])
            results[t_key]['genuine'][name] = {
                'passed': passed,
                'total': len(frames),
                'rate_pct': round(passed / len(frames) * 100.0, 2)
            }
            tot_gen_pass += passed
            tot_gen_frames += len(frames)

        for name, frames in negative_sets.items():
            fp = sum(1 for f in frames if evaluate_gate(f['chloro'], f['foliage'], f['grad'], f['luma'], threshold_low=T)[0])
            results[t_key]['negative'][name] = {
                'false_positives': fp,
                'total': len(frames),
                'fp_rate_pct': round(fp / len(frames) * 100.0, 2)
            }
            tot_neg_fp += fp
            tot_neg_frames += len(frames)

        results[t_key]['summary'] = {
            'genuine_passed': tot_gen_pass,
            'genuine_total': tot_gen_frames,
            'tpr_pct': round(tot_gen_pass / tot_gen_frames * 100.0, 2),
            'negative_fp': tot_neg_fp,
            'negative_total': tot_neg_frames,
            'fpr_pct': round(tot_neg_fp / tot_neg_frames * 100.0, 2)
        }

    out_json = os.path.join(base_dir, 'task88_replay_results.json')
    with open(out_json, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2)

    print(f'Wrote results to {out_json}')

if __name__ == '__main__':
    main()
