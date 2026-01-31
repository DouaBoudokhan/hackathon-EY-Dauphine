// API client for Car Damage Assessment Backend

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

// Types
export interface CarIdentification {
    make: string;
    model: string;
    year: string;
    confidence: "high" | "medium" | "low" | "unknown";
}

export interface PartDetection {
    class: string;
    confidence: number;
    bbox: number[];
}

export interface DamageDetection {
    class: string;
    confidence: number;
    bbox: number[];
    mask_percentage?: number;
}

export interface DamageMapping {
    damage_id: number;
    damage_class: string;
    damage_type: string; // Alias for damage_class or specific type
    damage_confidence: number;
    part_name: string;
    part_confidence: number;
    overlap_percentage: number;
    overlap_score: number; // Added to match usage
    match_method: string; // Added to match usage
    damage_area_percentage: number; // Added to match usage
}

export interface DamageAssessment {
    damage_type: string;
    affected_part: string;
    recommendation: string;
    estimated_cost_tnd: number;
    notes?: string;
}

export interface CostSummary {
    total_estimated_cost_tnd: number;
    cost_range_min_tnd: number;
    cost_range_max_tnd: number;
    total_parts_cost_tnd: number;
    total_labor_cost_tnd: number;
    subtotal_tnd: number;
    contingency_10_percent: number;
}

export interface CostEstimate {
    error?: string;
    cost_summary: CostSummary;
    damage_assessments?: DamageAssessment[];
    vehicle_summary?: {
        market_value_tnd: string;
        [key: string]: unknown;
    };
    insurance_recommendation?: {
        claim_validity: string;
        recommended_action: string;
        total_loss_assessment: string;
        fraud_indicators: string[];
        notes?: string;
    };
    tunisian_market_notes?: {
        parts_availability: string;
        recommended_garages: string;
        estimated_repair_time_days: number;
        additional_considerations?: string;
    };
    [key: string]: unknown;
}

export interface Visualizations {
    parts_image?: string;
    damage_image?: string;
    combined_image?: string;
}

export interface AnalysisPhase {
    phase: number;
    name: string;
    status: "completed" | "skipped" | "pending";
    description: string;
}

export interface AnalysisSummary {
    total_parts: number;
    total_damages: number;
    total_damage_percentage: number;
    severity: string;
    unique_damage_types: string[];
    affected_parts: string[];
}

export interface UserInput {
    car_model: string | null;
    fabrication_year: string | null;
    user_description: string | null;
    user_declared_cost: number | null;
}

export interface FraudAnalysis {
    user_declared_cost_tnd: number;
    ai_estimated_cost_tnd: number;
    cost_difference_tnd: number;
    cost_difference_percent: number;
    risk_level: "HIGH" | "MEDIUM" | "LOW";
    flags: string[];
}

export interface ExpertReview {
    status: "pending" | "reviewed" | "approved" | "rejected";
    expert_notes: string | null;
    adjusted_cost: number | null;
    reviewed_by: string | null;
    reviewed_at: string | null;
}

export interface AnalysisResponse {
    image_name: string;
    image_shape: { height: number; width: number };
    car_identification: CarIdentification;
    user_input: UserInput;
    parts_detected: PartDetection[];
    damages_detected: DamageDetection[];
    damage_mappings: DamageMapping[];
    cost_estimate: CostEstimate | null;
    fraud_analysis: FraudAnalysis | null;
    visualizations: Visualizations;
    expert_review: ExpertReview;
    analysis_phases: AnalysisPhase[];
    summary: AnalysisSummary;
    timestamp: string;
}

export interface ChatRequest {
    message: string;
    session_id?: string;
    username?: string;
}

export interface ChatResponse {
    response: string;
    session_id: string;
    timestamp: string;
}

export interface AnalyzeImageOptions {
    carModel?: string;
    fabricationYear?: string;
    userDescription?: string;
    userDeclaredCost?: number;
    partsThreshold?: number;
    damageThreshold?: number;
    focusMainCar?: boolean;
}

/**
 * Analyze a car damage image
 */
export async function analyzeImage(
    file: File,
    options: AnalyzeImageOptions = {}
): Promise<AnalysisResponse> {
    const formData = new FormData();
    formData.append("file", file);

    const params = new URLSearchParams();
    
    if (options.partsThreshold !== undefined) {
        params.append("parts_threshold", options.partsThreshold.toString());
    }
    if (options.damageThreshold !== undefined) {
        params.append("damage_threshold", options.damageThreshold.toString());
    }
    if (options.focusMainCar !== undefined) {
        params.append("focus_main_car", options.focusMainCar.toString());
    }
    if (options.carModel) {
        params.append("car_model", options.carModel);
    }
    if (options.fabricationYear) {
        params.append("fabrication_year", options.fabricationYear);
    }
    if (options.userDescription) {
        params.append("user_description", options.userDescription);
    }
    if (options.userDeclaredCost !== undefined) {
        params.append("user_declared_cost", options.userDeclaredCost.toString());
    }

    const url = params.toString() 
        ? `${API_BASE_URL}/analyze?${params}` 
        : `${API_BASE_URL}/analyze`;

    const response = await fetch(url, {
        method: "POST",
        body: formData,
    });

    if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || `Analysis failed with status ${response.status}`);
    }

    return response.json();
}

/**
 * Send a message to the AI insurance assistant
 */
export async function sendChatMessage(request: ChatRequest): Promise<ChatResponse> {
    const response = await fetch(`${API_BASE_URL}/api/chat`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify(request),
    });

    if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || "Failed to send message");
    }

    return response.json();
}

/**
 * Identify car make, model, and year only
 */
export async function identifyCar(file: File): Promise<CarIdentification> {
    const formData = new FormData();
    formData.append("file", file);

    const response = await fetch(`${API_BASE_URL}/identify/car`, {
        method: "POST",
        body: formData,
    });

    if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || `Car identification failed with status ${response.status}`);
    }

    const data = await response.json();
    return data.car_identification;
}

/**
 * Update expert review for a damage analysis
 */
export interface ExpertReviewUpdate {
    imageName: string;
    expertNotes?: string;
    adjustedCost?: number;
    reviewedBy?: string;
    status?: "pending" | "reviewed" | "approved" | "rejected";
}

export async function updateExpertReview(review: ExpertReviewUpdate): Promise<ExpertReview> {
    const params = new URLSearchParams({
        image_name: review.imageName,
    });
    
    if (review.expertNotes) params.append("expert_notes", review.expertNotes);
    if (review.adjustedCost !== undefined) params.append("adjusted_cost", review.adjustedCost.toString());
    if (review.reviewedBy) params.append("reviewed_by", review.reviewedBy);
    if (review.status) params.append("status", review.status);

    const response = await fetch(`${API_BASE_URL}/expert/review?${params}`, {
        method: "POST",
    });

    if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || "Failed to update expert review");
    }

    const data = await response.json();
    return data.expert_review;
}
