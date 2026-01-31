"use client";

import { useMemo, useState } from "react";
import { AnalysisResponse, updateExpertReview } from "@/lib/api";
import { CostBreakdown } from "./CostBreakdown";
import { DamageReport } from "./DamageReport";
import { PhaseIndicator } from "./PhaseIndicator";
import { VisualizationGallery } from "./VisualizationGallery";
import { CrashSimulation, detectCrashType } from "./CrashSimulation";
import {
  Car,
  AlertTriangle,
  CheckCircle,
  XCircle,
  RotateCcw,
  Wrench,
  MapPin,
  Layers,
  FileText,
  DollarSign,
  ShieldCheck,
  Activity,
  Edit3,
  Save,
  X
} from "lucide-react";
import { cn, getSeverityColor, formatCurrency } from "@/lib/utils";
import { motion, AnimatePresence } from "framer-motion";

interface AnalysisResultsProps {
  results: AnalysisResponse;
  imageUrl: string | null;
  onReset: () => void;
}

export function AnalysisResults({
  results,
  imageUrl,
  onReset,
}: AnalysisResultsProps) {
  const { car_identification, summary, cost_estimate, damage_mappings, visualizations, analysis_phases, expert_review, fraud_analysis } = results;
  const [activeTab, setActiveTab] = useState<"overview" | "damages" | "financial" | "insurance">("overview");
  
  // Expert editing state
  const [isEditing, setIsEditing] = useState(false);
  const [expertNotes, setExpertNotes] = useState(expert_review?.expert_notes || "");
  const [adjustedCost, setAdjustedCost] = useState(expert_review?.adjusted_cost?.toString() || "");
  const [reviewedBy, setReviewedBy] = useState(expert_review?.reviewed_by || "");
  const [reviewStatus, setReviewStatus] = useState<"pending" | "reviewed" | "approved" | "rejected">(expert_review?.status || "pending");
  const [isSaving, setIsSaving] = useState(false);
  const [saveMessage, setSaveMessage] = useState("");

  const handleSaveReview = async () => {
    setIsSaving(true);
    setSaveMessage("");
    
    try {
      await updateExpertReview({
        imageName: results.image_name,
        expertNotes: expertNotes || undefined,
        adjustedCost: adjustedCost ? parseFloat(adjustedCost) : undefined,
        reviewedBy: reviewedBy || undefined,
        status: reviewStatus,
      });
      
      setSaveMessage("✅ Expert review saved successfully!");
      setIsEditing(false);
      
      setTimeout(() => setSaveMessage(""), 3000);
    } catch (err) {
      setSaveMessage("❌ Failed to save review: " + (err instanceof Error ? err.message : "Unknown error"));
    } finally {
      setIsSaving(false);
    }
  };

  const handleCancelEdit = () => {
    setIsEditing(false);
    setExpertNotes(expert_review?.expert_notes || "");
    setAdjustedCost(expert_review?.adjusted_cost?.toString() || "");
    setReviewedBy(expert_review?.reviewed_by || "");
    setReviewStatus(expert_review?.status || "pending");
  };

  // Detect crash type
  const crashAnalysis = useMemo(() => {
    if (damage_mappings && damage_mappings.length > 0) {
      return detectCrashType(damage_mappings);
    }
    return { crashType: "front" as const, confidence: 50, description: "Investigation en cours" };
  }, [damage_mappings]);

  const containerAnimations = {
    hidden: { opacity: 0 },
    show: { opacity: 1, transition: { staggerChildren: 0.1 } }
  };

  const itemAnimations = {
    hidden: { opacity: 0, y: 10 },
    show: { opacity: 1, y: 0 }
  };

  return (
    <motion.div
      variants={containerAnimations}
      initial="hidden"
      animate="show"
      className="space-y-8"
    >
      {/* --- DASHBOARD HEADER --- */}
      <div className="flex flex-col md:flex-row gap-6 items-start justify-between bg-slate-900/60 backdrop-blur-xl border border-white/10 p-6 rounded-3xl shadow-2xl">
        <div className="flex items-center gap-5">
          <div className="p-4 bg-indigo-500/10 rounded-2xl border border-indigo-500/20 shadow-inner">
            <Car className="w-8 h-8 text-indigo-400" />
          </div>
          <div>
            <div className="flex items-center gap-3">
              <h2 className="text-3xl font-bold text-white tracking-tight">
                {car_identification.make} <span className="text-transparent bg-clip-text bg-gradient-to-r from-indigo-400 to-cyan-400">{car_identification.model}</span>
              </h2>
              <span className={cn(
                "px-2.5 py-0.5 text-xs font-bold uppercase tracking-wider rounded-full border",
                car_identification.confidence === "high"
                  ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                  : "bg-amber-500/10 text-amber-400 border-amber-500/20"
              )}>
                {car_identification.year}
              </span>
            </div>
            <p className="text-slate-400 text-sm mt-1 flex items-center gap-2">
              <ShieldCheck className="w-3.5 h-3.5" />
              Identification fiable à {car_identification.confidence === 'high' ? '98%' : '85%'}
            </p>
          </div>
        </div>

        <button
          onClick={onReset}
          className="group px-5 py-2.5 bg-white/5 hover:bg-white/10 border border-white/10 rounded-xl text-slate-300 transition-all flex items-center gap-2 text-sm font-medium"
        >
          <RotateCcw className="w-4 h-4 group-hover:-rotate-180 transition-transform duration-500" />
          Nouvelle Analyse
        </button>
      </div>

      {/* --- TABS NAVIGATION --- */}
      <div className="flex flex-wrap gap-2 p-1.5 bg-slate-900/40 rounded-2xl border border-white/5 sticky top-24 z-30 backdrop-blur-lg">
        {[
          { id: "overview", label: "Vue d'ensemble", icon: <Layers className="w-4 h-4" /> },
          { id: "damages", label: "Détails Sinistres", icon: <Activity className="w-4 h-4" /> },
          { id: "financial", label: "Estimation & Coûts", icon: <DollarSign className="w-4 h-4" />, hidden: !cost_estimate },
          { id: "insurance", label: "Expertise Assurance", icon: <FileText className="w-4 h-4" />, hidden: !cost_estimate?.insurance_recommendation }
        ].filter(t => !t.hidden).map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id as any)}
            className={cn(
              "flex-1 min-w-[140px] flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold transition-all relative overflow-hidden",
              activeTab === tab.id
                ? "text-white shadow-lg"
                : "text-slate-500 hover:text-slate-300 hover:bg-white/5"
            )}
          >
            {activeTab === tab.id && (
              <motion.div
                layoutId="activeTab"
                className="absolute inset-0 bg-gradient-to-r from-indigo-600 to-cyan-600 rounded-xl z-0"
              />
            )}
            <span className="relative z-10 flex items-center gap-2">
              {tab.icon} {tab.label}
            </span>
          </button>
        ))}
      </div>

      {/* --- CONTENT AREA --- */}
      <AnimatePresence mode="wait">

        {/* VIEW: OVERVIEW */}
        {activeTab === "overview" && (
          <motion.div
            key="overview"
            variants={containerAnimations}
            initial="hidden" animate="show" exit={{ opacity: 0, y: 10 }}
            className="grid lg:grid-cols-12 gap-6"
          >
            {/* Left: Stats & 3D */}
            <div className="lg:col-span-8 space-y-6">
              {/* Phases */}
              {analysis_phases && <PhaseIndicator phases={analysis_phases} />}

              {/* Visual Gallery */}
              {visualizations && (
                <div className="bg-slate-900/60 backdrop-blur-md rounded-3xl border border-white/10 overflow-hidden shadow-2xl">
                  <VisualizationGallery visualizations={visualizations} originalImageUrl={imageUrl} />
                </div>
              )}
            </div>

            {/* Right: Summary Cards */}
            <motion.div variants={itemAnimations} className="lg:col-span-4 space-y-4">
              {/* Impact Card */}
              <div className="bg-gradient-to-br from-indigo-500/10 to-violet-500/10 border border-indigo-500/20 p-6 rounded-3xl relative overflow-hidden group">
                <div className="absolute top-0 right-0 p-20 bg-indigo-500/20 blur-[80px] rounded-full group-hover:bg-indigo-500/30 transition-colors" />
                <h3 className="text-indigo-300 font-semibold mb-1 flex items-center gap-2">
                  <Activity className="w-4 h-4" /> Analyse d'Impact
                </h3>
                <div className="text-3xl font-bold text-white mb-2">{crashAnalysis.description}</div>
                <div className="flex items-center gap-2 text-sm text-slate-400">
                  <div className="h-1.5 flex-1 bg-slate-700/50 rounded-full overflow-hidden">
                    <div className="h-full bg-indigo-500 rounded-full" style={{ width: `${crashAnalysis.confidence}%` }} />
                  </div>
                  <span>{crashAnalysis.confidence}% Confiance</span>
                </div>
              </div>

              {/* Quick Stats Grid */}
              <div className="grid grid-cols-2 gap-4">
                <div className="bg-slate-900/60 border border-white/5 p-5 rounded-2xl">
                  <div className="text-slate-400 text-xs uppercase font-bold tracking-wider mb-2">Total Damages</div>
                  <div className="text-3xl font-bold text-white">{summary.total_damages}</div>
                </div>
                <div className="bg-slate-900/60 border border-white/5 p-5 rounded-2xl">
                  <div className="text-slate-400 text-xs uppercase font-bold tracking-wider mb-2">Severity</div>
                  <div className={cn("text-3xl font-bold", getSeverityColor(summary.severity))}>
                    {summary.severity}
                  </div>
                </div>
              </div>

              {/* Crash Simulation Mini */}
              <div className="bg-slate-900/60 border border-white/5 rounded-3xl overflow-hidden p-1">
                <CrashSimulation
                  crashType={crashAnalysis.crashType}
                  affectedParts={summary.affected_parts}
                  damageTypes={summary.unique_damage_types}
                />
              </div>
            </motion.div>
          </motion.div>
        )}

        {/* VIEW: DAMAGES */}
        {activeTab === "damages" && (
          <motion.div
            key="damages"
            initial={{ opacity: 0, scale: 0.98 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.98 }}
            className="bg-slate-900/60 backdrop-blur-xl border border-white/10 rounded-3xl p-6"
          >
            <h3 className="text-xl font-bold text-white mb-6 flex items-center gap-2">
              <AlertTriangle className="w-5 h-5 text-amber-500" />
              Rapport détaillé des dommages
            </h3>
            <DamageReport mappings={damage_mappings} />
          </motion.div>
        )}

        {/* VIEW: FINANCIAL */}
        {activeTab === "financial" && cost_estimate && (
          <motion.div
            key="financial"
            initial={{ opacity: 0, scale: 0.98 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.98 }}
          >
            <div className="bg-slate-900/60 backdrop-blur-xl border border-white/10 rounded-3xl p-6">
              <CostBreakdown costEstimate={cost_estimate} />
            </div>
          </motion.div>
        )}

        {/* VIEW: INSURANCE */}
        {activeTab === "insurance" && cost_estimate?.insurance_recommendation && (
          <motion.div
            key="insurance"
            initial={{ opacity: 0, scale: 0.98 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.98 }}
            className="space-y-6"
          >
            {/* Recommendation Card */}
            <div className="bg-gradient-to-br from-indigo-900/40 to-slate-900/40 backdrop-blur-xl border border-indigo-500/30 rounded-3xl p-8 relative overflow-hidden">
              <div className="absolute top-0 right-0 p-32 bg-indigo-500/10 blur-[100px] rounded-full" />

              <h3 className="relative z-10 text-2xl font-bold text-white mb-8 flex items-center gap-3">
                <ShieldCheck className="w-8 h-8 text-indigo-400" />
                Recommandation d'Expertise
              </h3>

              <div className="grid md:grid-cols-3 gap-8 relative z-10">
                {/* Verdict */}
                <div className="space-y-2">
                  <div className="text-sm text-indigo-300 font-semibold uppercase tracking-wider">Verdict Sinistre</div>
                  <div className="flex items-center gap-3">
                    {cost_estimate.insurance_recommendation.claim_validity?.toUpperCase() === 'VALID' ? (
                      <CheckCircle className="w-6 h-6 text-emerald-400" />
                    ) : (
                      <AlertTriangle className="w-6 h-6 text-amber-400" />
                    )}
                    <span className="text-xl font-bold text-white">{cost_estimate.insurance_recommendation.claim_validity}</span>
                  </div>
                </div>

                {/* Action */}
                <div className="space-y-2">
                  <div className="text-sm text-indigo-300 font-semibold uppercase tracking-wider">Action Recommandée</div>
                  <div className="text-xl font-bold text-white bg-white/5 py-1 px-3 rounded-lg inline-block border border-white/10">
                    {cost_estimate.insurance_recommendation.recommended_action}
                  </div>
                </div>

                {/* Fraud */}
                <div className="space-y-2">
                  <div className="text-sm text-red-300 font-semibold uppercase tracking-wider">Indicateurs Fraude</div>
                  {cost_estimate.insurance_recommendation.fraud_indicators?.length > 0 && cost_estimate.insurance_recommendation.fraud_indicators[0] !== 'none' ? (
                    <div className="flex flex-wrap gap-2">
                      {cost_estimate.insurance_recommendation.fraud_indicators.map((ind, i) => (
                        <span key={i} className="px-2 py-1 bg-red-500/20 text-red-300 border border-red-500/30 rounded text-sm font-medium">
                          {ind}
                        </span>
                      ))}
                    </div>
                  ) : (
                    <div className="text-emerald-400 font-medium flex items-center gap-2">
                      <CheckCircle className="w-4 h-4" /> Aucun détecté
                    </div>
                  )}
                </div>
              </div>

              {/* Notes */}
              {cost_estimate.insurance_recommendation.notes && (
                <div className="mt-8 pt-6 border-t border-white/10">
                  <p className="text-slate-300 italic">
                    " {cost_estimate.insurance_recommendation.notes} "
                  </p>
                </div>
              )}
            </div>

            {/* Market Notes */}
            {cost_estimate.tunisian_market_notes && (
              <div className="bg-slate-900/60 backdrop-blur-xl border border-white/10 rounded-3xl p-8">
                <h3 className="text-xl font-bold text-white mb-6 flex items-center gap-2">
                  <MapPin className="w-6 h-6 text-emerald-500" />
                  Contexte Marché Tunisien (TND)
                </h3>
                <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-6">
                  <div className="p-4 bg-white/5 rounded-2xl border border-white/5">
                    <div className="text-sm text-emerald-400 mb-1">Disponibilité Pièces</div>
                    <div className="font-semibold text-white">{cost_estimate.tunisian_market_notes.parts_availability}</div>
                  </div>
                  <div className="p-4 bg-white/5 rounded-2xl border border-white/5">
                    <div className="text-sm text-emerald-400 mb-1">Durée Réparation</div>
                    <div className="font-semibold text-white">{cost_estimate.tunisian_market_notes.estimated_repair_time_days} Jours</div>
                  </div>
                  <div className="p-4 bg-white/5 rounded-2xl border border-white/5 col-span-2">
                    <div className="text-sm text-emerald-400 mb-1">Garages Recommandés</div>
                    <div className="font-semibold text-white truncate">{cost_estimate.tunisian_market_notes.recommended_garages}</div>
                  </div>
                </div>
              </div>
            )}
          </motion.div>
        )}

      </AnimatePresence>
      
      {/* Expert Review Panel */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="bg-gradient-to-br from-indigo-900/30 to-slate-900/50 backdrop-blur-xl border border-indigo-500/30 rounded-3xl p-8 relative overflow-hidden"
      >
        <div className="absolute top-0 right-0 p-32 bg-indigo-500/10 blur-[100px] rounded-full pointer-events-none" />
        
        <div className="relative z-10">
          <div className="flex items-center justify-between mb-6">
            <h3 className="text-2xl font-bold text-white flex items-center gap-3">
              <ShieldCheck className="w-7 h-7 text-indigo-400" />
              Expert Review
            </h3>
            
            {!isEditing ? (
              <button
                onClick={() => setIsEditing(true)}
                className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 rounded-xl font-semibold text-white transition-all flex items-center gap-2"
              >
                <Edit3 className="w-4 h-4" />
                Edit Review
              </button>
            ) : (
              <div className="flex gap-2">
                <button
                  onClick={handleSaveReview}
                  disabled={isSaving}
                  className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 disabled:bg-slate-600 rounded-xl font-semibold text-white transition-all flex items-center gap-2"
                >
                  <Save className="w-4 h-4" />
                  {isSaving ? "Saving..." : "Save"}
                </button>
                <button
                  onClick={handleCancelEdit}
                  disabled={isSaving}
                  className="px-4 py-2 bg-slate-700 hover:bg-slate-600 rounded-xl font-semibold text-white transition-all flex items-center gap-2"
                >
                  <X className="w-4 h-4" />
                  Cancel
                </button>
              </div>
            )}
          </div>
          
          {saveMessage && (
            <motion.div
              initial={{ opacity: 0, y: -10 }}
              animate={{ opacity: 1, y: 0 }}
              className={cn(
                "mb-4 p-3 rounded-xl font-semibold",
                saveMessage.includes("✅") ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30" : "bg-red-500/20 text-red-300 border border-red-500/30"
              )}
            >
              {saveMessage}
            </motion.div>
          )}
          
          <div className="grid md:grid-cols-2 gap-6">
            {/* Status Selection */}
            <div>
              <label className="block text-sm font-semibold text-indigo-300 mb-2">Review Status</label>
              {isEditing ? (
                <select
                  value={reviewStatus}
                  onChange={(e) => setReviewStatus(e.target.value as any)}
                  className="w-full px-4 py-3 bg-slate-950/50 border border-slate-700 hover:border-indigo-500/40 focus:border-indigo-500 rounded-xl text-white focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                >
                  <option value="pending">Pending Review</option>
                  <option value="reviewed">Reviewed</option>
                  <option value="approved">Approved</option>
                  <option value="rejected">Rejected</option>
                </select>
              ) : (
                <div className={cn(
                  "px-4 py-3 rounded-xl font-semibold capitalize",
                  reviewStatus === "approved" ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30" :
                  reviewStatus === "rejected" ? "bg-red-500/20 text-red-300 border border-red-500/30" :
                  reviewStatus === "reviewed" ? "bg-indigo-500/20 text-indigo-300 border border-indigo-500/30" :
                  "bg-amber-500/20 text-amber-300 border border-amber-500/30"
                )}>
                  {reviewStatus}
                </div>
              )}
            </div>
            
            {/* Reviewed By */}
            <div>
              <label className="block text-sm font-semibold text-indigo-300 mb-2">Reviewed By</label>
              {isEditing ? (
                <input
                  type="text"
                  value={reviewedBy}
                  onChange={(e) => setReviewedBy(e.target.value)}
                  placeholder="Expert name..."
                  className="w-full px-4 py-3 bg-slate-950/50 border border-slate-700 hover:border-indigo-500/40 focus:border-indigo-500 rounded-xl text-white placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                />
              ) : (
                <div className="px-4 py-3 bg-white/5 rounded-xl text-white">
                  {reviewedBy || "Not reviewed yet"}
                </div>
              )}
            </div>
            
            {/* Adjusted Cost */}
            <div>
              <label className="block text-sm font-semibold text-indigo-300 mb-2">Adjusted Cost (TND)</label>
              {isEditing ? (
                <input
                  type="number"
                  value={adjustedCost}
                  onChange={(e) => setAdjustedCost(e.target.value)}
                  placeholder="Override AI estimate..."
                  className="w-full px-4 py-3 bg-slate-950/50 border border-slate-700 hover:border-indigo-500/40 focus:border-indigo-500 rounded-xl text-white placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                />
              ) : (
                <div className="px-4 py-3 bg-white/5 rounded-xl text-white font-mono">
                  {adjustedCost ? `${formatCurrency(parseFloat(adjustedCost))} TND` : "Using AI estimate"}
                </div>
              )}
              {cost_estimate && (
                <div className="text-xs text-slate-400 mt-1">
                  AI Estimate: {formatCurrency(cost_estimate.cost_summary.total_estimated_cost_tnd)} TND
                </div>
              )}
            </div>
            
            {/* Expert Notes */}
            <div className="md:col-span-2">
              <label className="block text-sm font-semibold text-indigo-300 mb-2">Expert Notes</label>
              {isEditing ? (
                <textarea
                  value={expertNotes}
                  onChange={(e) => setExpertNotes(e.target.value)}
                  placeholder="Add expert comments, observations, or justifications..."
                  rows={4}
                  className="w-full px-4 py-3 bg-slate-950/50 border border-slate-700 hover:border-indigo-500/40 focus:border-indigo-500 rounded-xl text-white placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 resize-none"
                />
              ) : (
                <div className="px-4 py-3 bg-white/5 rounded-xl text-slate-300 min-h-[100px]">
                  {expertNotes || "No expert notes added yet."}
                </div>
              )}
            </div>
          </div>
          
          {/* Fraud Analysis Display */}
          {fraud_analysis && (
            <div className="mt-6 pt-6 border-t border-white/10">
              <h4 className="text-lg font-bold text-white mb-4 flex items-center gap-2">
                <AlertTriangle className="w-5 h-5 text-amber-500" />
                Fraud Analysis
              </h4>
              <div className="grid md:grid-cols-4 gap-4">
                <div className="p-4 bg-white/5 rounded-xl">
                  <div className="text-xs text-slate-400 mb-1">User Declared</div>
                  <div className="font-mono font-bold text-white">{formatCurrency(fraud_analysis.user_declared_cost_tnd)} TND</div>
                </div>
                <div className="p-4 bg-white/5 rounded-xl">
                  <div className="text-xs text-slate-400 mb-1">AI Estimated</div>
                  <div className="font-mono font-bold text-white">{formatCurrency(fraud_analysis.ai_estimated_cost_tnd)} TND</div>
                </div>
                <div className="p-4 bg-white/5 rounded-xl">
                  <div className="text-xs text-slate-400 mb-1">Difference</div>
                  <div className={cn(
                    "font-mono font-bold",
                    fraud_analysis.cost_difference_tnd > 0 ? "text-red-400" : "text-emerald-400"
                  )}>
                    {fraud_analysis.cost_difference_tnd > 0 ? "+" : ""}{formatCurrency(fraud_analysis.cost_difference_tnd)} TND ({fraud_analysis.cost_difference_percent.toFixed(1)}%)
                  </div>
                </div>
                <div className="p-4 bg-white/5 rounded-xl">
                  <div className="text-xs text-slate-400 mb-1">Risk Level</div>
                  <div className={cn(
                    "font-bold uppercase",
                    fraud_analysis.risk_level === "HIGH" ? "text-red-400" :
                    fraud_analysis.risk_level === "MEDIUM" ? "text-amber-400" :
                    "text-emerald-400"
                  )}>
                    {fraud_analysis.risk_level}
                  </div>
                </div>
              </div>
              {fraud_analysis.flags.length > 0 && (
                <div className="mt-4 p-4 bg-red-500/10 border border-red-500/20 rounded-xl">
                  <div className="text-sm font-semibold text-red-300 mb-2">⚠️ Flags:</div>
                  <ul className="space-y-1">
                    {fraud_analysis.flags.map((flag, i) => (
                      <li key={i} className="text-sm text-red-200">• {flag}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </div>
      </motion.div>
    </motion.div>
  );
}
