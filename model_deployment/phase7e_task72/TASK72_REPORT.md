# Task #72 — W8A8 pre-clamp investigation: results and root cause

PC-only. No model, exponent, calibration, firmware or hardware change. No flash.
All numbers come from ESP-PPQ's `TorchExecutor` (floating-point fake-quant simulation of the
integer graph) and the float checkpoint. **None of this is ESP-DL integer-kernel or
hardware-parity evidence** — the device's integer kernels remain unmeasured by this task.

Reproduce:
```
venv_espdl\Scripts\python.exe model_deployment\phase7e_task72\task72_capture_preclamp.py
venv_espdl\Scripts\python.exe model_deployment\phase7e_task72\task72_diagnose_csv_mismatch.py
venv_espdl\Scripts\python.exe model_deployment\phase7e_task72\task72_diagnose_double_deploy.py
venv_espdl\Scripts\python.exe model_deployment\phase7e_task72\task72_variants.py
venv_espdl\Scripts\python.exe model_deployment\phase7e_task72\task72_diagnose_tensor_storage.py
venv_espdl\Scripts\python.exe model_deployment\phase7e_task72\task72_weight_error_stats.py
```

## 1. Artifact preservation (verified, not asserted)

| artifact | sha256 (prefix) | state |
|---|---|---|
| production `cotton_disease_espdl_w8a8_optimized.espdl` | `a9e8ea141e300f4a…` | unchanged, equals Task #68 issue D's expected hash; 1,788,944 B |
| Task #67 `phase1/graph_full.pkl` | `5638ccfbc1ce5e47…` | source, read-only; work done on `artifacts/graph_full.task67.copy.pkl` (same hash) |
| Task #67 `held_out_val_predictions.csv` | `b7c49000c68bfacb…` | read-only |
| `mobilenet_v3_small_best.pt` | `af830de18e2e543e…` | read-only |

Recorded automatically in `artifacts/preclamp_capture.json → artifact_snapshot`.

## 2. The tensor immediately before final output quantization — found, and it is exposed

- Final op: **`node_linear_1`, type `Gemm`, platform `TargetPlatform.ESPDL_S3_INT8`**,
  producing graph output var `output`.
- Its inputs are `hardswish_18` [1,1024] (activation), `classifier.3.weight` [5,1024]
  (parameter), `classifier.3.bias` [5] (parameter).
- Output TQC: **state ACTIVATED**, scale **0.015625 = 2⁻⁶ exactly (power of two)**,
  **offset 0**, 8 bits, **quant range [−128, 127]**, rounding **ROUND_HALF_UP**.
  Clipping is explicit inside the quantisation primitive
  (`qfunction/linear.py:136-138`: `round(x/scale)+offset → clamp(quant_min, quant_max) → (q−offset)*scale`).
- **PPQ does expose the pre-quant values.** The executor keeps the raw op result
  (`executor/torch.py:559 fp_outputs = outputs`) and hands *both* to a `QuantOPRuntimeHook`
  (`executor/torch.py:586-588`, `outputs=fp_outputs, quant_outputs=outputs`). Returning the
  post-quant list makes the hook observation-only: execution is untouched, and one pass
  yields V2 (pre-clamp) and V1 (deployed) for the same forward. No config was mutated to
  get them, no float model was substituted.

### Verification gates (all three were required before interpreting anything)

| gate | result |
|---|---|
| (a) V1 reproduces Task #67's recorded int8 | **906/925 values, 166/185 images** — 19 images differ by exactly ±1 LSB (13 × −1, 6 × +1). **Impact: 0 prediction changes; accuracy 85.95% either way.** §6 explains what was ruled out. |
| (b) V1 == `clamp(floor(V2/2⁻⁶ + 0.5))` | **925/925** — the deployed output is produced from the measured pre-clamp tensor by rounding + clamping and nothing else |
| (c) determinism | second full pass bit-identical (max |Δ| = 0.0), and 1-thread vs 8-thread BLAS bit-identical |

Gate (b) is the important one: it proves V2 is the *actual* predecessor of V1, so
"remove the final quantisation" is a real measurement, not a proxy.

## 3. Pre-clamp values of the deployed graph (V2), n=185

```
range [-6.4640, +13.9180]      percentiles 1/50/99: -5.792 / -2.099 / +13.132
values outside the [-2.0000, +1.9844] window: 692/925 (74.8%)
images with at least one clipped value: 185/185 (100%)
top1-top2 margin of V2: min 0.0127, median 7.535, max 14.929
images whose V2 margin is below one output LSB (0.015625): 1/185
```

Correction to Task #68/Stage 2 wording: the quantised network's own pre-clamp range is
[−6.46, +13.92], not the float checkpoint's [−15.5, +38.5]. Intermediate quantisation
already compresses the logits; the float figure is not what this model computes.

## 4. Classification performance at the two decision points

Same graph, same 185 images, same preprocessing, same label order.

| decision point | accuracy | macro P | macro R | macro F1 | int8 ties | clipped values |
|---|---|---|---|---|---|---|
| **V2** deployed graph, head **not** quantised | **86.49%** (160/185) | 0.8565 | 0.8577 | 0.8479 | 0 | — |
| **V1** deployed graph + final output quant (shipped) | **85.95%** (159/185) | 0.8484 | 0.8634 | 0.8508 | **29** | 692/925 |
| **F** float checkpoint, head not quantised | 95.14% (176/185) | — | — | 0.9521 | 0 | — |
| **F** float checkpoint forced through the −6 head | 92.97% | — | — | 0.9300 | 14 | 705/925 |

Confusion (V2 head → V1 head): Bacterial_Blight recall 0.50 → 0.656,
Fusarium_Wilt 0.959 → 0.918, Verticillium_Wilt 0.870 → 0.783,
Alternaria_Leaf 0.960 → 0.960, Healthy_Leaf 1.000 → 1.000.

### Where the 9.19 pp loss actually comes from

| component | measured | in images |
|---|---|---|
| **final output quantisation (the −6 head)** | 86.49 → 85.95 = **−0.54 pp** | **net 1 image** |
| **W8A8 internals + BN-fold/export transform** | 95.14 → 86.49 = **−8.65 pp** | 16 images |
| total | 95.14 → 85.95 = −9.19 pp | 17 images |

**This supersedes the Task #68 Stage 2 estimate.** That estimate said the head cost
~2.2 pp and internals ~7 pp; it had to be built from the *float* network forced through the
head (2.17 pp) because the quantised graph's pre-clamp tensor had never been captured.
Measured on the quantised graph itself, the head costs 0.54 pp and internals 8.65 pp.
The 2.17 pp figure is still true — of the float network — but it is not this model.

### The head's real damage is decision fidelity, not accuracy

Of 185 images the shipped head **changes the winner on 12 (6.5%)**, and all 12 are ties:

| outcome on those 12 | count |
|---|---|
| tie-break wrong, V2 head right | **6** |
| tie-break right, V2 head wrong (correct **by accident**) | **5** |
| both wrong | 1 |

So the net −1 image hides a 6-loss / 5-lucky-win split. And of the 29 ties, **28 have a
V2 top1-top2 margin of at least one LSB (median 1.409, i.e. ~90 LSBs)** — they are **rail
collisions, not genuine ambiguity**; exactly 1 tie is a real near-tie. This is the
quantified answer to Task #68 issue A: a tied argmax on this model is destroying ordering
information the network actually had, and it lands on the wrong class more often than the
coin flip an operator would assume.

## 5. Weight vs activation split: not measurable the way the brief hoped, and why

I ran the config-state ablations (parameters→FP32, activations→FP32, both) and **the
results are invalid and must not be used**:

| variant | accuracy | verdict |
|---|---|---|
| B weights→FP32 | 17.84% | below chance — artifact |
| C activations→FP32 | 84.86% | artifact |
| D all→FP32 | 25.41%, V2 head range ±590, 167 ties | artifact |

`task72_diagnose_tensor_storage.py` shows why: the graph's conv weights are **not** the
checkpoint's floats — `features.0.0.weight` differs from the checkpoint by 4.21× its own
range (BN-folded and rescaled into the ESP-DL domain), while
`features.1.block.1.fc1.weight` matches exactly (0.0000) because it is not folded. Only
11/119 parameter tensors are integer-valued, and those are `PPQ_Variable_*` constants.
So setting a config to `FP32` stops the requant step while leaving the tensor in the
scale-folded domain: the op then receives out-of-domain numbers. There is no float-precision
version of *this* graph obtainable by toggling states.

Closest valid measurements actually produced:

- **Static per-tensor quantisation error** (`artifacts/per_tensor_quantisation_error.json`,
  74 weight + 34 bias tensors, computed with the executor's own arithmetic):
  **all weights are per-tensor, none per-channel** (consistent with the ESP32-S3 per-channel
  limitation); median worst-case error 0.53% of tensor max; worst real weight tensors
  `features.10.block.2.fc1/fc2.weight` 29.4% (scale 2⁻⁷, 2 values clipped) and
  `features.11.block.1.0.weight` 18.3% (scale 2⁻³) — i.e. the squeeze-excite layers;
  **127 weight values clip at their own int8 range across 8 tensors**, independent of the
  output head.
- Two configs (`features.1.block.1.fc2.bias` scale 2⁻³⁹, `features.4.block.2.fc2.bias`
  2⁻³³) produce 100% error and fully-clipped statistics under naive arithmetic. Those are
  degenerate/absorbed bias configs, handled by ESP-DL's bias path, not by a runtime
  fake-quant — treat their numbers as meaningless, and treat this as evidence that bias
  configs do not obey the naive model (see the `bias_exp == data_exp + filter_exp` rule).
- **Upper bound on internals:** the 8.65 pp figure in §4 bounds weight + activation +
  fold losses *together*; splitting them needs a legitimately re-derived float graph, which
  this task's restrictions forbid.
- **Not measurable on PC at all:** ESP-DL integer kernel behaviour (32-bit accumulation,
  LUT activation approximations, requant shifts). That is Gate A's job, not this task's.

## 6. Open item: the 19-value divergence from Task #67's CSV

Unexplained, bounded, immaterial to the conclusions. Ruled out by direct experiment:
BLAS thread count (bit-identical 0/925 differences), executor construction/`deploy()` count
(bit-identical, 0/119 parameter tensors changed), and non-determinism (2 passes identical).
The CSV (02:21) postdates the retained pickle (02:13), so it is not an older graph. What
remains is a difference in the numerical state of that session's executor that no retained
artifact pins down. Because all 19 deltas are ±1 LSB and produce **0 prediction changes**,
every conclusion in §4 holds under either int8 set; both give 85.95%.

## 7. Is changing the output exponent justified?

- **As an accuracy fix: no.** Measured cost of the whole final-output quantisation step is
  0.54 pp (1 image) on 185 samples — indistinguishable from zero at this n, and the accuracy
  problem that matters (8.65 pp) is internal to the W8A8 network. Anyone citing "85.95%
  because exponent −6" is attributing the wrong cause.
- **As a decision-fidelity fix: yes, and it is cheap to justify.** A wider window removes
  28 of the 29 ties, which are rail collisions, and restores the network's own ordering on
  12/185 (6.5%) of images — including the 6 where the current tie-break is wrong and the 5
  where it is right only by luck. Ties are a trust and protocol problem the hardware test
  cannot ignore, and it is the one this exponent actually causes.
- **Constraints unchanged:** re-export needs separate approval; `−4` still clips 134/185
  images on the float reference and `−3` clears all but 51 values, so if it is done, −3 is
  the better candidate than the −4 that was proposed; and the export must be re-checked
  against the ESP-DL `bias_exp == data_exp + filter_exp` rule that broke `E01_shift_fixed`
  before anyone calls it hardware-usable.
- **Zero-change alternative available now:** firmware tie detection, which Task #68 Stage 2
  reviewed, is the correct immediate mitigation, but it must distinguish *tie at the +127
  rail* (= ordering destroyed, treat as unmeasured) from *tie at any other value* (= genuine
  near-tie, 1 case in this set). Reporting either as "predicted class X" is what issue A
  objects to.

## 8. Recommended next experiment

1. **PC-only, shadow artifact (no production change):** export the same frozen W8A8 graph
   with output exponent −3 (and −4 as control), then re-run *this exact harness* — the
   pre-clamp capture plus V1/V2 heads — on the same 185 images and on the untouched test
   split once the split-leakage decision (#54) is resolved. Success criteria to agree on
   first: ties → 0; ≥ the 12 head-level flips restored to the V2 head's answers; accuracy
   change reported with its confidence interval, not as a point estimate; ESP-DL
   compatibility check passes. Nothing from step 1 may be described as hardware-validated.
2. **Then, and only then, the measurement PC cannot make:** on-device capture of raw int8
   outputs for identical input tensors (Gate A shape) to confirm ESP-DL kernels reproduce V1
   — requires hardware authorisation and a verified rollback point, which Stage 1 already
   prepared for the *current* board contents (`espdl_diag_61`, not production).
3. **Dataset:** n=185 cannot resolve 0.5 pp (1 image). If accuracy claims are to keep two
   decimals, the held-out set needs to grow to ≥500 independently labelled images — this is
   the same limit that made §7's accuracy answer "no" rather than "no, precisely".

## 9. Deliverables

| file | content |
|---|---|
| `task72_common.py` | artifact preservation + hashing, read-only loaders, hook factory, metrics, deployed/no-clamp quantisation arithmetic, TQC evidence dump |
| `task72_capture_preclamp.py` | V1/V2 capture + gates (a)(b)(c) → `artifacts/preclamp_capture.{npz,json}` |
| `task72_diagnose_csv_mismatch.py` | the 19-value divergence: deltas, boundary/ulp analysis, thread-order test |
| `task72_diagnose_double_deploy.py` | reproduces Task #67's harness shape; rules out deploy-count/param mutation |
| `task72_variants.py` | variant matrix, head-level metrics, `artifacts/variant_metrics.json`, `variant_per_image.json`, `task72_per_image_comparison.csv` |
| `task72_diagnose_tensor_storage.py` | proof that the ablations are invalid (folded weight domain) |
| `task72_weight_error_stats.py` | per-tensor quantisation error budget → `artifacts/per_tensor_quantisation_error.json` |
| `task72_per_image_comparison.csv` | per image: pre-clamp values, int8 codes, both heads' predictions, margin, clip count, tie flag, for every variant |

Measured vs derived, explicitly: §2–§4 are measured (V2 captured from the executor, V1
verified as its round+clamp image). §5's weight/activation split is *not* measured — the
ablation numbers are artifacts and the 8.65 pp is a bound. §7's exponent comparison on the
float reference carries over from Task #68 Stage 2 and is labelled there as float-model,
not quantised-graph, evidence.
