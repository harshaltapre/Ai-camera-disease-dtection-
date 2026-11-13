#include <iostream>
#include <cassert>
#include <cmath>
#include <vector>
#include <iomanip>

#include "consensus_engine.h"

// Test helpers
consensus_frame_input_t make_frame(int idx, int attempt, const std::vector<int8_t>& raw_int8) {
    consensus_frame_input_t f = {};
    f.frame_index = idx;
    f.attempt_index = attempt;
    for (int i = 0; i < kNumClasses; i++) {
        f.raw_logits_int8[i] = raw_int8[i];
        f.real_logits[i] = (float)raw_int8[i] * 0.25f;
    }
    // find top1 and top2
    int top1 = 0;
    for (int i = 1; i < kNumClasses; i++) {
        if (f.real_logits[i] > f.real_logits[top1]) top1 = i;
    }
    int top2 = (top1 == 0) ? 1 : 0;
    for (int i = 0; i < kNumClasses; i++) {
        if (i == top1) continue;
        if (f.real_logits[i] > f.real_logits[top2]) top2 = i;
    }
    f.top1_class_idx = top1;
    f.top2_class_idx = top2;
    f.top1_margin = f.real_logits[top1] - f.real_logits[top2];
    f.weight = std::max(0.5f, f.top1_margin);
    return f;
}

int main() {
    std::cout << "========================================" << std::endl;
    std::cout << "RUNNING TASK 92 OFFLINE CONSENSUS UNIT TESTS" << std::endl;
    std::cout << "========================================" << std::endl;

    int tests_passed = 0;
    int total_tests = 0;

    // Test 1: Insufficient valid frames (< 3 frames)
    {
        total_tests++;
        std::cout << "\n[Test 1] Insufficient frames (K=2)... ";
        std::vector<consensus_frame_input_t> frames = {
            make_frame(1, 1, {-8, 16, -10, -5, -4}), // Bacterial
            make_frame(2, 2, {-6, 18, -12, -4, -2})  // Bacterial
        };
        consensus_result_t res;
        consensus_compute(frames.data(), 2, &res);
        if (!res.decisive && std::string(res.uncertain_reason) == "INSUFFICIENT_VALID_FRAMES") {
            std::cout << "PASS (UNCERTAIN: " << res.uncertain_reason << ")" << std::endl;
            tests_passed++;
        } else {
            std::cout << "FAIL!" << std::endl;
        }
    }

    // Test 2: Unanimous 5-frame Healthy Leaf with high margin
    {
        total_tests++;
        std::cout << "\n[Test 2] Unanimous 5 frames (Healthy Leaf)... ";
        std::vector<consensus_frame_input_t> frames = {
            make_frame(1, 1, {-10, -12, -15, 24, -8}), // Healthy (24 * 0.25 = 6.0)
            make_frame(2, 2, {-12, -14, -18, 28, -6}), // Healthy (7.0)
            make_frame(3, 3, {-8,  -10, -14, 20, -10}),// Healthy (5.0)
            make_frame(4, 4, {-10, -10, -16, 26, -8}), // Healthy (6.5)
            make_frame(5, 5, {-14, -12, -12, 22, -6})  // Healthy (5.5)
        };
        consensus_result_t res;
        consensus_compute(frames.data(), 5, &res);
        if (res.decisive && std::string(res.final_diagnosis) == "Healthy_Leaf" &&
            res.modal_agreement_fraction == 1.0f && res.consensus_margin >= 1.00f) {
            std::cout << "PASS (Diagnosis: " << res.final_diagnosis 
                      << ", Agreement: " << res.modal_agreement_fraction * 100 << "%, Margin: " 
                      << res.consensus_margin << " logits)" << std::endl;
            tests_passed++;
        } else {
            std::cout << "FAIL!" << std::endl;
        }
    }

    // Test 3: 4-frame Consensus with 1 outlier (3 Bacterial, 1 Alternaria) -> 75% agreement
    {
        total_tests++;
        std::cout << "\n[Test 3] 4 frames with 1 outlier (3 Bacterial, 1 Alternaria)... ";
        std::vector<consensus_frame_input_t> frames = {
            make_frame(1, 1, {-4, 20, -10, -12, -8}), // Bacterial Blight (+5.0, top2=-4->-1.0 => margin=6.0)
            make_frame(2, 2, {16, 12, -8, -10, -6}),  // Alternaria Leaf (+4.0, top2=+3.0 => margin=1.0)
            make_frame(3, 4, {-6, 24, -12, -10, -4}), // Bacterial Blight (+6.0, margin=7.0)
            make_frame(4, 5, {-8, 18, -10, -8, -6})   // Bacterial Blight (+4.5, margin=6.0)
        };
        consensus_result_t res;
        consensus_compute(frames.data(), 4, &res);
        if (res.decisive && std::string(res.final_diagnosis) == "Bacterial_Blight" &&
            res.modal_agreement_fraction == 0.75f && res.consensus_margin >= 1.00f) {
            std::cout << "PASS (Diagnosis: " << res.final_diagnosis 
                      << ", Agreement: " << res.modal_agreement_fraction * 100 << "%, Margin: " 
                      << res.consensus_margin << " logits)" << std::endl;
            tests_passed++;
        } else {
            std::cout << "FAIL!" << std::endl;
        }
    }

    // Test 4: 3-frame Quorum (Minimum valid images: 3/3 Fusarium Wilt)
    {
        total_tests++;
        std::cout << "\n[Test 4] 3 frames quorum (3 Fusarium Wilt)... ";
        std::vector<consensus_frame_input_t> frames = {
            make_frame(1, 1, {-6, -8, 22, -10, -4}),
            make_frame(2, 3, {-8, -6, 20, -12, -6}),
            make_frame(3, 7, {-4, -10, 24, -8, -2})
        };
        consensus_result_t res;
        consensus_compute(frames.data(), 3, &res);
        if (res.decisive && std::string(res.final_diagnosis) == "Fusarium_Wilt" &&
            res.modal_agreement_fraction == 1.0f && res.consensus_margin >= 1.00f) {
            std::cout << "PASS (Diagnosis: " << res.final_diagnosis 
                      << ", Agreement: " << res.modal_agreement_fraction * 100 << "%, Margin: " 
                      << res.consensus_margin << " logits)" << std::endl;
            tests_passed++;
        } else {
            std::cout << "FAIL!" << std::endl;
        }
    }

    // Test 5: Disagreement / Split vote (2 Verticillium, 2 Alternaria, 1 Bacterial) -> Agreement 40% < 60%
    {
        total_tests++;
        std::cout << "\n[Test 5] Split vote (2 Verticillium, 2 Alternaria, 1 Bacterial)... ";
        std::vector<consensus_frame_input_t> frames = {
            make_frame(1, 1, {-8, -10, -6, -12, 16}), // Verticillium
            make_frame(2, 2, {18, -8, -6, -10, -4}),  // Alternaria
            make_frame(3, 3, {-6, 16, -10, -8, -6}),  // Bacterial
            make_frame(4, 4, {16, -10, -8, -12, -4}), // Alternaria
            make_frame(5, 5, {-10, -8, -4, -10, 18})  // Verticillium
        };
        consensus_result_t res;
        consensus_compute(frames.data(), 5, &res);
        if (!res.decisive && std::string(res.uncertain_reason) == "WEAK_MODAL_AGREEMENT") {
            std::cout << "PASS (UNCERTAIN: " << res.uncertain_reason 
                      << ", Agreement: " << res.modal_agreement_fraction * 100 << "%)" << std::endl;
            tests_passed++;
        } else {
            std::cout << "FAIL!" << std::endl;
        }
    }

    // Test 6: High agreement but weak consensus margin (< 1.00 logit)
    {
        total_tests++;
        std::cout << "\n[Test 6] 5 frames with 80% agreement but weak consensus margin (< 1.00)... ";
        std::vector<consensus_frame_input_t> frames = {
            make_frame(1, 1, {10, 9, 0, -4, -6}),  // Alternaria +2.50, Bacterial +2.25 (margin = 0.25)
            make_frame(2, 2, {12, 11, 2, -2, -4}), // Alternaria +3.00, Bacterial +2.75 (margin = 0.25)
            make_frame(3, 3, {8, 7, 0, -6, -8}),   // Alternaria +2.00, Bacterial +1.75 (margin = 0.25)
            make_frame(4, 4, {11, 10, 1, -3, -5}), // Alternaria +2.75, Bacterial +2.50 (margin = 0.25)
            make_frame(5, 5, {6, 8, -2, -6, -4})   // Bacterial +2.00, Alternaria +1.50
        };
        consensus_result_t res;
        consensus_compute(frames.data(), 5, &res);
        if (!res.decisive && std::string(res.uncertain_reason) == "INSUFFICIENT_CONSENSUS_MARGIN") {
            std::cout << "PASS (UNCERTAIN: " << res.uncertain_reason 
                      << ", Margin: " << res.consensus_margin << " < 1.00)" << std::endl;
            tests_passed++;
        } else {
            std::cout << "FAIL!" << std::endl;
        }
    }

    std::cout << "\n----------------------------------------" << std::endl;
    std::cout << "Summary: " << tests_passed << "/" << total_tests << " offline tests PASSED." << std::endl;
    std::cout << "----------------------------------------" << std::endl;

    return (tests_passed == total_tests) ? 0 : 1;
}
