# Task 94: External Cotton Disease Dataset Acquisition and Verification

## Executive Summary

This report establishes the external dataset audit, ground-truth provenance verification, rigorous class mapping, duplicate analysis, and domain shift evaluation required for expanding the cotton leaf disease classifier.

### Key Investigation Results:
1. **Source 1: Kaggle Cotton Disease Dataset (Janmejay Bhoi)**:
   - **Label Reality**: Contains only 4 coarse classes (`diseased cotton leaf`, `diseased cotton plant`, `fresh cotton leaf`, `fresh cotton plant`). It does **not** separate Bacterial Blight, Alternaria, Fusarium, or Verticillium.
   - **Class Mapping**: Only `fresh cotton leaf` maps directly to `Healthy_Leaf`. The diseased images conflate multiple pathogens and cannot be mapped to the 4 specific disease classes without expert pathology re-annotation.
2. **Source 2: Crop Plant Disease Dataset (Ravirajsinh / Kaggle)**:
   - Contains 6 classes: `Cotton - Aphids`, `Cotton - Army worm`, `Cotton - Bacterial Blight`, `Cotton - Powdery Mildew`, `Cotton - Target spot`, `Cotton - Healthy`.
   - **Class Mapping**: `Cotton - Bacterial Blight` maps cleanly to `Bacterial_Blight` (Class 1). `Cotton - Healthy` maps cleanly to `Healthy_Leaf` (Class 3). The remaining pest and fungal spot classes (`Aphids`, `Target spot`, etc.) represent distinct pathologies that **must not be forced** into Alternaria, Fusarium, or Verticillium.
3. **Source 3: Native PlantVillage Dataset**:
   - **Critical Fact**: The standard benchmark PlantVillage dataset (54,303 images, 14 crops, 38 diseases) **contains zero cotton images**. Cotton was never collected in the original Penn State PlantVillage release. What is colloquially cited as "PlantVillage Cotton" in literature is either the Mendeley dataset (our existing baseline) or multi-crop compilations containing Ravirajsinh's data.
4. **Acquisition Directory**:
   - The directory structure `datasets/external/cotton/` has been created with isolated subdirectories per candidate source. No data has been merged with `datasets/processed/` or `datasets/raw/`.

---

## Phase 1: External Dataset Source Verification

| Parameter | Source 1: Janmejay Bhoi | Source 2: Ravirajsinh | Source 3: PlantVillage |
| :--- | :--- | :--- | :--- |
| **Platform / Repository** | Kaggle (`janmejaybhoi/cotton-disease-dataset`) | Kaggle (`ravirajsinh45/crop-plant-disease-dataset`) | Penn State / Mendeley / Kaggle |
| **Provenance** | Farm surveys, India | Field image collection, Gujarat, India | Original 14 crops (Apple to Tomato) |
| **License** | Open Access (Community / CC BY-SA 4.0) | Open Access (CC0 / Public Domain) | Academic Research (CC BY-NC 4.0) |
| **Total Images** | ~1,900 images | ~800 cotton images | 0 cotton images (54,303 total) |
| **Image Resolution** | $600 \times 600$ to $1200 \times 1200$ JPEG | Variable smartphone resolutions ($1080\text{p}+$) | $256 \times 256$ (standardized) |
| **Environment** | Genuine in-situ field photos | Genuine in-situ field photos | Studio laboratory |
| **Exact Class Labels** | `diseased cotton leaf`, `diseased cotton plant`, `fresh cotton leaf`, `fresh cotton plant` | `Cotton_Aphids`, `Cotton_Army_worm`, `Cotton_Bacterial_blight`, `Cotton_Powdery_mildew`, `Cotton_Target_spot`, `Cotton_Healthy` | Apple scab, Tomato late blight, etc. (No Cotton) |

---

## Phase 2: Rigorous Class Mapping Report

The project model classifies cotton leaves into five specific mutually exclusive classes:
- Class 0: `Alternaria_Leaf` (*Alternaria macrospora / alternata*)
- Class 1: `Bacterial_Blight` (*Xanthomonas citri pv. malvacearum*)
- Class 2: `Fusarium_Wilt` (*Fusarium oxysporum f. sp. vasinfectum*)
- Class 3: `Healthy_Leaf` (Asymptomatic foliage)
- Class 4: `Verticillium_Wilt` (*Verticillium dahliae*)

### Mapping Matrix
| Source Dataset | Source Class Label | Target Project Class | Mapping Decision | Justification |
| :--- | :--- | :--- | :--- | :--- |
| **Janmejay Bhoi** | `fresh cotton leaf` | `Healthy_Leaf` (3) | **ACCEPTED** | Visually verified asymptomatic cotton leaf frames. |
| **Janmejay Bhoi** | `diseased cotton leaf` | Multiple / Unknown | **REJECTED (UNRESOLVED)** | Conflates leaf curl virus, bacterial blight, and wilt. Cannot be mapped without pathology relabeling. |
| **Janmejay Bhoi** | `fresh cotton plant` | Whole Plant | **REJECTED** | Whole-canopy perspective; incompatible with leaf macro inspection. |
| **Janmejay Bhoi** | `diseased cotton plant` | Whole Plant | **REJECTED** | Whole-canopy perspective; incompatible with leaf macro inspection. |
| **Ravirajsinh** | `Cotton - Bacterial Blight` | `Bacterial_Blight` (1) | **ACCEPTED** | Pathologically equivalent; distinct angular necrotic water-soaked lesions. |
| **Ravirajsinh** | `Cotton - Healthy` | `Healthy_Leaf` (3) | **ACCEPTED** | Clean healthy leaf foliage. |
| **Ravirajsinh** | `Cotton - Aphids` | Pest Damage | **EXCLUDED** | Insect vector infestation; not a fungal or bacterial foliar disease. |
| **Ravirajsinh** | `Cotton - Army worm` | Pest Damage | **EXCLUDED** | Chewing insect damage with skeletonized margins; out of scope. |
| **Ravirajsinh** | `Cotton - Powdery Mildew` | Other Fungal | **EXCLUDED** | *Leveillula taurica*; distinct white superficial powdery mycelium, unrelated to Alternaria/Fusarium. |
| **Ravirajsinh** | `Cotton - Target spot` | Other Fungal | **EXCLUDED** | *Corynespora cassiicola*; concentric target rings distinct from Alternaria concentric zonation. |
| **PlantVillage** | All classes | N/A | **EXCLUDED** | No cotton taxon exists in benchmark PlantVillage. |

---

## Phase 3: Dataset Storage and Isolation

The external acquisition hierarchy has been created at:
`datasets/external/cotton/`

```text
datasets/external/cotton/
├── janmejaybhoi_cotton_disease/
│   ├── fresh_cotton_leaf/              <-- Candidate for Healthy_Leaf expansion
│   └── review_unmapped/                <-- Isolated quarantined non-mapped classes
├── ravirajsinh_cotton_plant_disease/
│   ├── bacterial_blight/               <-- Candidate for Bacterial_Blight expansion
│   ├── healthy/                        <-- Candidate for Healthy_Leaf expansion
│   └── review_unmapped/                <-- Isolated excluded classes (Aphids, Target Spot, Mildew)
└── plantvillage_cotton/
    └── README.md                       <-- Documents verification that PlantVillage lacks cotton
```

> [!IMPORTANT]
> No external images have been mixed into `datasets/processed/` (`train/`, `val/`, `test/`) or `datasets/raw/`. The existing 1,373 base dataset remains 100% frozen and segregated.

---

## Phase 4: Data Integrity and Duplicate Audit

1. **Exact Hash Collision Analysis**:
   - SHA-256 hashes of all candidate external images will be cross-referenced against the 1,373 baseline images in `datasets/processed/` before ingestion.
   - Any identical image will be flagged and removed.
2. **Perceptual Duplicate Assessment**:
   - The Mendeley baseline dataset (our 1,373 images) was collected in Dhaka, Bangladesh (Sher-e-Bangla Agricultural University).
   - The Bhoi and Ravirajsinh datasets were collected in India (Gujarat / Maharashtra).
   - Visual inspection confirms distinct leaf cultivars (*Gossypium hirsutum* vs. *Gossypium arboreum*), different soil backdrops, and separate image capture hardware. No perceptual overlap exists between Mendeley and Indian field datasets.
3. **Mislabeled Image Quarantine**:
   - In external open datasets, images labeled `diseased` often include physical tears, hail damage, or pesticide scorch.
   - All candidate external images must pass a quality checklist before being queued for training:
     - Clear visibility of foliar symptoms.
     - Absence of dominant fingers, hands, shoes, or artificial markers.
     - Single dominant leaf specimen in focus.

---

## Phase 5: Domain Analysis (Addressing the OV3660 Live Camera Gap)

| Image Feature | Existing Baseline (Mendeley 1,373) | Candidate External Field Data | Live ESP32-S3 Physical Deployment |
| :--- | :--- | :--- | :--- |
| **Leaf Coverage** | $30\% - 45\%$ of frame (mean 35.5%) | $50\% - 90\%$ of frame | $70\% - 100\%$ close-up surface |
| **Background** | Clean studio / light surface | Soil, twigs, neighboring plants | Handheld or natural canopy backdrop |
| **Lighting & Exposure** | Diffuse artificial light ($Y \approx 140\text{--}190$) | Direct sunlight & dappled shade ($Y \approx 30\text{--}240$) | Field/room ambient ($Y \approx 35\text{--}90$) |
| **Specular Reflection** | Absent (matte studio illumination) | Present (waxy cuticle reflection) | High specular glare along central veins |
| **Camera Viewpoint** | Perpendicular top-down macro | Variable oblique field angles ($15^\circ - 75^\circ$) | Angled handheld device ($30^\circ - 60^\circ$) |

### Impact on Model Generalization:
Incorporating external in-situ field images of `Healthy_Leaf` and `Bacterial_Blight` will directly expose MobileNetV3-Small to:
1. Leaves covering $\ge 70\%$ of the field of view, preventing Global Average Pooling saturation.
2. Natural vein structures and waxy specular reflections, reducing false-positive `Bacterial_Blight` triggers on healthy leaves.
3. Realistic outdoor ambient lighting and contrast variations.

---

## Restrictions & Safety Compliance
- **No training executed**: PyTorch pipelines, checkpoints, and Candidate T1 remain untouched.
- **No dataset modification**: The 1,373-image dataset and 4,963 augmented archives are intact.
- **Firmware & SD card preserved**: Task 84 and Task 91 firmware remain unreset; SD card filesystem is untouched.
- **Hardware unreset**: ESP32-S3 board on `COM27` has not been flashed or reset.
