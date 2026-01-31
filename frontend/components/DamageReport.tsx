import { DamageMapping } from "@/lib/api";
import { AlertTriangle, MapPin, Gauge, CheckCircle2 } from "lucide-react";
import { cn, getDamageTypeColor } from "@/lib/utils";

interface DamageReportProps {
  mappings: DamageMapping[];
  className?: string;
}

export function DamageReport({ mappings, className }: DamageReportProps) {
  if (!mappings || mappings.length === 0) {
    return (
      <div className="text-center p-6 text-slate-400 border border-white/5 rounded-2xl bg-slate-900/40">
        Aucun dommage détecté ou données indisponibles.
      </div>
    );
  }

  return (
    <div className={cn("grid gap-4 md:grid-cols-2", className)}>
      {mappings.map((mapping, index) => (
        <div
          key={index}
          className="group bg-slate-800/40 border border-white/5 rounded-2xl p-4 hover:bg-slate-800/60 hover:border-indigo-500/30 transition-all duration-300"
        >
          <div className="flex items-start gap-4">
            {/* Icon Box */}
            <div className={cn(
              "w-10 h-10 rounded-xl flex items-center justify-center shadow-lg",
              getDamageTypeColor(mapping.damage_type).replace('bg-', 'bg-opacity-20 bg-')
            )}>
              <div className={cn("w-3 h-3 rounded-full", getDamageTypeColor(mapping.damage_type))} />
            </div>

            <div className="flex-1 min-w-0">
              <div className="flex items-center justify-between gap-2 mb-1">
                <h4 className="font-bold text-white capitalize text-lg tracking-tight">
                  {mapping.damage_type}
                </h4>
                <span className={cn(
                  "text-xs font-bold px-2 py-0.5 rounded-md border",
                  mapping.damage_confidence > 0.8
                    ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                    : "bg-amber-500/10 text-amber-400 border-amber-500/20"
                )}>
                  {(mapping.damage_confidence * 100).toFixed(0)}%
                </span>
              </div>

              <div className="flex items-center gap-1.5 text-sm text-slate-400 mb-3">
                <MapPin className="w-3.5 h-3.5 text-indigo-400" />
                <span className="capitalize font-medium text-slate-300">
                  {mapping.part_name.replace(/_/g, " ")}
                </span>
              </div>

              {/* Stats Grid */}
              <div className="grid grid-cols-2 gap-2 mt-2">
                <div className="bg-slate-950/50 rounded-lg p-2 border border-white/5 flex flex-col">
                  <span className="text-[10px] uppercase text-slate-500 font-bold">Surface</span>
                  <span className="text-sm font-semibold text-white">{mapping.damage_area_percentage.toFixed(1)}%</span>
                </div>
                <div className="bg-slate-900/50 rounded-lg p-2 border border-white/5 flex flex-col">
                  <span className="text-[10px] uppercase text-slate-500 font-bold">Score</span>
                  <span className="text-sm font-semibold text-white">{mapping.overlap_score.toFixed(1)}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
