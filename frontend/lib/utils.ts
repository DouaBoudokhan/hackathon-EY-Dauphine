import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

/**
 * Merge Tailwind CSS classes with clsx
 */
export function cn(...inputs: ClassValue[]) {
    return twMerge(clsx(inputs));
}

/**
 * Get severity color classes based on severity level
 */
export function getSeverityColor(severity: string): string {
    switch (severity?.toLowerCase()) {
        case "critical":
            return "text-red-600 bg-red-100";
        case "severe":
            return "text-orange-600 bg-orange-100";
        case "moderate":
            return "text-yellow-600 bg-yellow-100";
        case "minor":
            return "text-green-600 bg-green-100";
        case "none":
            return "text-gray-600 bg-gray-100";
        default:
            return "text-slate-600 bg-slate-100";
    }
}

/**
 * Format currency in Tunisian Dinar (TND)
 */
export function formatCurrency(amount: number | string): string {
    const numAmount = typeof amount === "string" ? parseFloat(amount) : amount;
    if (isNaN(numAmount)) return "N/A";

    return new Intl.NumberFormat("fr-TN", {
        style: "currency",
        currency: "TND",
        minimumFractionDigits: 0,
        maximumFractionDigits: 0,
    }).format(numAmount);
}

/**
 * Format percentage with specified decimal places
 */
export function formatPercentage(value: number, decimals: number = 1): string {
    return `${(value * 100).toFixed(decimals)}%`;
}

/**
 * Get color class for damage type
 */
export function getDamageTypeColor(damageType: string): string {
    switch (damageType?.toLowerCase()) {
        case "dent":
            return "bg-orange-500";
        case "scratch":
            return "bg-yellow-500";
        case "crack":
            return "bg-red-500";
        case "glass shatter":
            return "bg-purple-500";
        case "lamp broken":
            return "bg-blue-500";
        case "tire flat":
            return "bg-gray-600";
        default:
            return "bg-slate-400";
    }
}
