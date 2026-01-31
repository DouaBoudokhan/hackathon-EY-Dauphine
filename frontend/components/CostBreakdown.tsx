"use client";

import { CostEstimate } from "@/lib/api";
import { Calculator, Wrench, Clock, TrendingUp } from "lucide-react";
import { formatCurrency } from "@/lib/utils";

interface CostBreakdownProps {
  costEstimate: CostEstimate;
}

export function CostBreakdown({ costEstimate }: CostBreakdownProps) {
  const { cost_summary, damage_assessments } = costEstimate;

  if (!cost_summary) {
    return (
      <div className="p-6 bg-slate-900/60 rounded-2xl border border-white/5 text-center text-slate-400">
        Données d'estimation incomplètes ou indisponibles.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Main Total Card */}
      <div className="relative overflow-hidden bg-gradient-to-br from-indigo-600 to-indigo-800 rounded-3xl p-8 shadow-2xl">
        <div className="absolute top-0 right-0 p-32 bg-white/10 blur-[80px] rounded-full pointer-events-none" />

        <div className="relative z-10 flex flex-col md:flex-row justify-between items-end gap-6">
          <div className="space-y-2">
            <h3 className="text-indigo-200 font-medium flex items-center gap-2">
              <Calculator className="w-5 h-5" /> Estimation Totale
            </h3>
            <div className="text-5xl font-bold text-white tracking-tight">
              {formatCurrency(cost_summary.total_estimated_cost_tnd)} <span className="text-2xl text-indigo-200">TND</span>
            </div>
            <div className="inline-flex items-center gap-2 px-3 py-1 bg-white/10 rounded-full border border-white/10 text-sm text-indigo-100">
              <TrendingUp className="w-3.5 h-3.5" />
              Fourchette: {formatCurrency(cost_summary.cost_range_min_tnd)} - {formatCurrency(cost_summary.cost_range_max_tnd)} TND
            </div>
          </div>

          <div className="bg-white/10 backdrop-blur-md rounded-2xl p-4 border border-white/10 min-w-[200px]">
            <div className="text-xs text-indigo-200 uppercase font-bold tracking-wider mb-2">Détail Rapide</div>
            <div className="flex justify-between items-center text-sm mb-1">
              <span className="text-indigo-100">Pièces</span>
              <span className="font-bold text-white">{formatCurrency(cost_summary.total_parts_cost_tnd)}</span>
            </div>
            <div className="flex justify-between items-center text-sm">
              <span className="text-indigo-100">Main d'œuvre</span>
              <span className="font-bold text-white">{formatCurrency(cost_summary.total_labor_cost_tnd)}</span>
            </div>
          </div>
        </div>
      </div>

      {/* Detailed Breakdown */}
      <div className="grid lg:grid-cols-2 gap-6">
        {/* Left: Summary Table */}
        <div className="bg-slate-900/40 border border-white/5 rounded-2xl p-6">
          <h4 className="text-white font-bold mb-4 flex items-center gap-2">
            <Calculator className="w-4 h-4 text-slate-400" /> Calcul détaillé
          </h4>
          <div className="space-y-3">
            {[
              { label: "Coût Pièces", value: cost_summary.total_parts_cost_tnd },
              { label: "Coût Main d'œuvre", value: cost_summary.total_labor_cost_tnd },
              { label: "Sous-total", value: cost_summary.subtotal_tnd, border: true },
              { label: "Imprévus (10%)", value: cost_summary.contingency_10_percent },
            ].map((item, i) => (
              <div key={i} className={`flex justify-between items-center py-2 ${item.border ? 'border-t border-white/10 mt-2 pt-2' : ''}`}>
                <span className="text-slate-400 text-sm">{item.label}</span>
                <span className="text-white font-mono font-medium">{formatCurrency(item.value)} TND</span>
              </div>
            ))}
            <div className="flex justify-between items-center py-4 mt-2 border-t border-white/10">
              <span className="text-white font-bold">Total Final</span>
              <span className="text-xl font-bold text-indigo-400">{formatCurrency(cost_summary.total_estimated_cost_tnd)} TND</span>
            </div>
          </div>
        </div>

        {/* Right: Repair Details List */}
        <div className="bg-slate-900/40 border border-white/5 rounded-2xl p-6 flex flex-col">
          <h4 className="text-white font-bold mb-4 flex items-center gap-2">
            <Wrench className="w-4 h-4 text-slate-400" /> Opérations
          </h4>
          <div className="space-y-2 overflow-y-auto max-h-[300px] pr-2 custom-scrollbar">
            {damage_assessments?.map((assessment, index) => (
              <div key={index} className="bg-white/5 rounded-xl p-3 border border-white/5 hover:bg-white/10 transition-colors">
                <div className="flex justify-between items-start mb-1">
                  <span className="font-bold text-slate-200 capitalize text-sm">{assessment.damage_type}</span>
                  <span className="font-mono text-emerald-400 font-bold text-sm">{formatCurrency(assessment.estimated_cost_tnd)}</span>
                </div>
                <div className="text-xs text-slate-400 flex items-center gap-1.5 mb-1.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-slate-500" />
                  {assessment.affected_part?.replace(/_/g, " ")}
                </div>
                <div className="text-xs text-indigo-300 bg-indigo-500/10 px-2 py-1 rounded-lg inline-block border border-indigo-500/20">
                  {assessment.recommendation}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
