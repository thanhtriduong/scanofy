"use client";

import { createContext, useContext } from "react";
import { LayoutDashboard } from "lucide-react";
import type { LearningFeature, NodeSummary } from "@/types/documents";

export type CanvasResult = NodeSummary | LearningFeature;
export const CanvasPlacementContext = createContext<((result: CanvasResult) => void) | null>(null);
export function CanvasResultAction({ result }: { result: CanvasResult }) {
  const place = useContext(CanvasPlacementContext);
  if (!place) return null;
  return <button type="button" onClick={() => place(result)} className="scanofy-control inline-flex min-h-10 items-center gap-2 border border-border px-3 text-sm hover:bg-surface">
    <LayoutDashboard size={16} aria-hidden="true" />Đưa lên canvas
  </button>;
}
