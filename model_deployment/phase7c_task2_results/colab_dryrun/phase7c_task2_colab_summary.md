# Phase 7C Task 2 - TFLite validation (Colab run)

Runtime: ai_edge_litert | PyTorch 2.15.0+cpu | ONNX Runtime 1.31.1

Split: val (207 images). Test split: not present in the bundle.


| model | accuracy | macro P | macro R | macro F1 | agreement vs PyTorch |
|---|---|---|---|---|---|
| pytorch | 0.9565 | 0.9543 | 0.9535 | 0.9536 | - |
| onnx | 0.9565 | 0.9543 | 0.9535 | 0.9536 | 1.0000 |
| tflite_fp32 | 0.9565 | 0.9543 | 0.9535 | 0.9536 | 1.0000 |
| tflite_int8 | 0.1256 | 0.0251 | 0.2000 | 0.0446 | 0.1304 |

## INT8 artifact integrity

- distinct output vectors over all 207 images: 1
- all-zero weight tensors (>=500 elements): 21
- nonzero element fraction: 0.8265 (FP32 artifact: 0.9963)
- input-insensitive: True

## Operators (INT8)

```
{
  "CONV_2D": 43,
  "MUL": 19,
  "HARD_SWISH": 19,
  "DEPTHWISE_CONV_2D": 11,
  "MEAN": 10,
  "ADD": 7,
  "SHAPE": 1,
  "STRIDED_SLICE": 1,
  "PACK": 1,
  "RESHAPE": 1,
  "SOFTMAX": 1
}
```
