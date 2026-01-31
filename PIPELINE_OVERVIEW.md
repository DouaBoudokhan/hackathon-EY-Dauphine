# Car Damage Detection & Cost Estimation Pipeline

## Architecture Overview

### 🔷 Layer 1: Input Layer
**Purpose**: Data acquisition from user

**Inputs**:
- **Required**: Image of damaged car (primary input)
- **Optional**: 
  - Car model/make (e.g., "Toyota Camry")
  - Fabrication/manufacture year (e.g., "2019")

**Data Format**:
```json
{
  "image": "base64_encoded_image or file upload",
  "car_model": "optional string",
  "fabrication_year": "optional string/int"
}
```

---

### 🔷 Layer 2: Processing Layer
**Purpose**: Multi-model analysis and feature extraction

#### Model 1: Car Parts Segmentation
- **Input**: Damaged car image
- **Process**: Semantic segmentation to identify car parts
- **Output**: 
  - Segmentation masks for each detected part (hood, bumper, door, fender, etc.)
  - Bounding boxes with part labels
  - Confidence scores per part
- **Technology**: YOLO/Mask R-CNN/U-Net based segmentation
- **Visualization**: Colored masks overlaid on original image

#### Model 2: Damage Detection & Segmentation
- **Input**: Damaged car image
- **Process**: Identify and segment damaged areas
- **Output**:
  - Damage type classification (scratch, dent, crack, shattered, missing)
  - Damage severity (minor, moderate, severe)
  - Damage masks and locations
  - Confidence scores per damage
- **Technology**: Classification + Segmentation model

#### Model 3: Damage-to-Part Mapping
- **Input**: 
  - Car parts masks (from Model 1)
  - Damage masks (from Model 2)
- **Process**: Spatial correlation analysis
- **Output**: 
  - Mapping structure: `{part_name: [damage_types], severity_level, affected_area_percentage}`
  - Example: `{"front_bumper": ["crack", "scratch"], "severity": "moderate", "coverage": 35%}`
- **Logic**: Intersection Over Union (IoU) between part masks and damage masks

#### Model 4: Car Model & Year Identifier
- **Input**: Car image (same as input)
- **Condition**: Only runs if car_model/year NOT provided by user
- **Process**: 
  - Car make/model classification
  - Year estimation (optional, can use external API/database)
- **Output**:
  - Predicted car make and model
  - Estimated fabrication year (if possible)
  - Confidence score
- **Technology**: CNN-based classifier (ResNet/EfficientNet) or API integration

#### Model 5: Cost Estimation Engine
- **Input**: 
  - Damage-to-part mapping (from Model 3)
  - Car model & year (from user input or Model 4)
- **Process**: 
  - Query parts database for pricing (by model/year)
  - Calculate repair costs based on:
    - Part replacement cost
    - Labor cost (by damage severity)
    - Paint/refinishing cost
  - Apply regional/market adjustments
- **Output**:
  - Itemized cost breakdown per damaged part
  - Total estimated repair cost
  - Cost range (min/max estimates)
- **Data Source**: Parts pricing database, labor rate tables

---

### 🔷 Layer 3: Output Layer
**Purpose**: Generate comprehensive damage and cost report

**Report Components**:

1. **Executive Summary**
   - Total estimated cost
   - Number of damaged parts
   - Overall damage severity

2. **Visual Analysis**
   - Original image
   - Parts segmentation visualization
   - Damage detection visualization
   - Combined overlay (parts + damage)

3. **Detailed Damage Inventory**
   - Table format:
     ```
     | Part Name | Damage Type | Severity | Coverage | Est. Cost |
     |-----------|-------------|----------|----------|-----------|
     | Front Bumper | Crack, Scratch | Moderate | 35% | $450 |
     | Hood | Dent | Minor | 15% | $320 |
     ```

4. **Cost Breakdown**
   - Parts costs
   - Labor costs
   - Paint/materials costs
   - Subtotals and grand total

5. **Car Information**
   - Make/Model
   - Year
   - Detection confidence (if auto-detected)

6. **Metadata**
   - Analysis timestamp
   - Model versions used
   - Confidence scores

**Output Format**: JSON + PDF/HTML report

---

## Pipeline Flow Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                        INPUT LAYER                              │
│  Image + Optional(car_model, fabrication_year)                 │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                     PROCESSING LAYER                            │
│                                                                 │
│  ┌──────────────────┐  ┌──────────────────┐                   │
│  │  Model 1:        │  │  Model 2:        │                   │
│  │  Parts           │  │  Damage          │                   │
│  │  Segmentation    │  │  Detection       │                   │
│  └────────┬─────────┘  └────────┬─────────┘                   │
│           │                     │                              │
│           └──────────┬──────────┘                              │
│                      ▼                                          │
│           ┌──────────────────────┐                             │
│           │  Model 3:            │                             │
│           │  Damage-Part         │                             │
│           │  Mapper              │                             │
│           └──────────┬───────────┘                             │
│                      │                                          │
│  ┌──────────────────┐│                                         │
│  │  Model 4:        ││  (conditional - if user didn't provide) │
│  │  Car Identifier  ││                                         │
│  └──────────┬───────┘│                                         │
│             │        │                                          │
│             └────┬───┘                                          │
│                  ▼                                              │
│           ┌──────────────────────┐                             │
│           │  Model 5:            │                             │
│           │  Cost Estimator      │                             │
│           └──────────┬───────────┘                             │
└──────────────────────┼─────────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────────┐
│                      OUTPUT LAYER                               │
│  Comprehensive Damage & Cost Report (JSON + Visual)             │
└─────────────────────────────────────────────────────────────────┘
```

---

## Current Implementation Status

Based on your workspace structure:

### ✅ Existing Components
- `models/parts_detector.py` - Model 1 (Parts Segmentation)
- `models/damage_detector.py` - Model 2 (Damage Detection)
- `services/damage_mapper.py` - Model 3 (Damage-Part Mapping)
- `services/car_identifier.py` - Model 4 (Car Identifier)
- `services/cost_estimator.py` - Model 5 (Cost Estimation)
- `services/visualizer.py` - Visualization support
- `schemas/responses.py` - Output schemas

### 🔧 Integration Needed
- Pipeline orchestration in `backend/main.py`
- Error handling and fallbacks
- Model weight loading configuration
- API endpoints structure

---

## Next Steps

1. **Review this overview** - confirm the pipeline structure
2. **Define detailed specs** for each model's input/output
3. **Review existing code** to see what's already implemented
4. **Identify gaps** and missing components
5. **Build/refine orchestration** logic in main.py
6. **Test end-to-end** with sample images

---

## Questions to Consider

1. What format should the final report be in? (JSON, PDF, HTML, all?)
2. Do we need real-time processing or batch processing?
3. Should the pipeline support multiple images at once?
4. What's the fallback if Model 4 (car identifier) fails?
5. Do we need a database for parts pricing or use an API?
6. Should we cache results or process fresh each time?

