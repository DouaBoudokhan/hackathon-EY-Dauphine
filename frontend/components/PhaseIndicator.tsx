"use client";

import { AnalysisPhase } from "@/lib/api";
import { CheckCircle, Circle, SkipForward } from "lucide-react";
import { cn } from "@/lib/utils";

interface PhaseIndicatorProps {
  phases: AnalysisPhase[];
}

export function PhaseIndicator({ phases }: PhaseIndicatorProps) {
  const getPhaseIcon = (status: string) => {
    switch (status) {
      case "completed":
        return <CheckCircle className="w-5 h-5 text-green-600" />;
      case "skipped":
        return <SkipForward className="w-5 h-5 text-slate-400" />;
      default:
        return <Circle className="w-5 h-5 text-slate-300" />;
    }
  };

  const getPhaseColor = (status: string) => {
    switch (status) {
      case "completed":
        return "bg-green-500";
      case "skipped":
        return "bg-slate-300";
      default:
        return "bg-slate-200";
    }
  };

  return (
    <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-6">
      <h3 className="text-lg font-bold text-slate-900 mb-4">Analysis Pipeline</h3>
      
      <div className="relative">
        {/* Progress Line */}
        <div className="absolute left-4 top-6 bottom-6 w-0.5 bg-slate-200" />
        
        <div className="space-y-4">
          {phases.map((phase, index) => (
            <div key={phase.phase} className="relative flex items-start gap-4">
              {/* Phase Circle */}
              <div
                className={cn(
                  "relative z-10 w-8 h-8 rounded-full flex items-center justify-center text-white text-sm font-bold",
                  phase.status === "completed"
                    ? "bg-green-500"
                    : phase.status === "skipped"
                    ? "bg-slate-300"
                    : "bg-slate-200"
                )}
              >
                {phase.status === "completed" ? (
                  <CheckCircle className="w-5 h-5" />
                ) : phase.status === "skipped" ? (
                  <SkipForward className="w-4 h-4" />
                ) : (
                  phase.phase
                )}
              </div>

              {/* Phase Content */}
              <div className="flex-1 pb-4">
                <div className="flex items-center gap-2">
                  <h4
                    className={cn(
                      "font-semibold",
                      phase.status === "completed"
                        ? "text-slate-900"
                        : "text-slate-500"
                    )}
                  >
                    {phase.name}
                  </h4>
                  <span
                    className={cn(
                      "px-2 py-0.5 text-xs font-medium rounded-full",
                      phase.status === "completed"
                        ? "bg-green-100 text-green-700"
                        : phase.status === "skipped"
                        ? "bg-slate-100 text-slate-500"
                        : "bg-slate-100 text-slate-400"
                    )}
                  >
                    {phase.status}
                  </span>
                </div>
                <p className="text-sm text-slate-500 mt-1">{phase.description}</p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
