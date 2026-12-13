"use client";

import { NodeExportActions } from "@/components/reader/node-export-actions";
import { CanvasResultAction, type CanvasResult } from "./canvas-result-action";
import type { LearningFeature, NodeSummary } from "@/types/documents";

export type TaskKind = "summary" | LearningFeature["kind"];
export const TASK_LABELS: Record<TaskKind, string> = {
  summary: "Tóm tắt", translation: "Dịch", multiple_choice: "Trắc nghiệm",
  essay: "Tự luận", explanation: "Giải thích", flashcards: "Flashcards",
};
export const kindOf = (result: CanvasResult): TaskKind => "kind" in result ? result.kind : "summary";
export const resultKey = (result: CanvasResult) => `${"kind" in result ? "learning" : "summary"}:${result.id}`;
export const isPolicyOld = (result: CanvasResult) => "is_policy_current" in result && result.is_policy_current === false;

/** Short description of the options a saved result was made with. */
export function resultMeta(result: CanvasResult) {
  const parts: string[] = [];
  if ("kind" in result) {
    if (result.kind === "translation") parts.push(result.target_language === "en" ? "→ Tiếng Anh" : "→ Tiếng Việt");
    if (["multiple_choice", "essay"].includes(result.kind)) parts.push(`${result.items.length} câu`);
    if (result.kind === "flashcards") parts.push(`${result.items.length} thẻ`);
  } else parts.push(`${result.points.length} ý`);
  parts.push(new Date(result.created_at).toLocaleString("vi-VN", { hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit" }));
  return parts.join(" · ");
}

function Citations({ result, index, onSource }: { result: CanvasResult; index: number; onSource: (blockId: string) => void }) {
  const cites = result.points[index]?.citations ?? [];
  if (!cites.length) return null;
  return <div className="mt-2 space-y-2">{cites.map((cite, i) => <div key={i}>
    <blockquote className="break-words border-l-2 border-border pl-2 text-sm leading-6 text-muted-foreground">{cite.quote}</blockquote>
    {result.is_current
      ? <button type="button" onClick={() => onSource(cite.block_id)} className="reader-citation text-sm text-info hover:underline">Mở nguồn {i + 1} · Trang {cite.page_number}</button>
      : <span className="text-xs text-muted-foreground">Nguồn cũ · Trang {cite.page_number}</span>}
  </div>)}</div>;
}

function SummaryBody({ summary, onSource }: { summary: NodeSummary; onSource: (blockId: string) => void }) {
  return <ul className="space-y-3">{summary.points.map((point, index) => <li key={index} className="border-b border-border pb-3">
    <p className="whitespace-pre-wrap break-words text-[15px] leading-7">{point.text}</p>
    <Citations result={summary} index={index} onSource={onSource} />
  </li>)}</ul>;
}

function FeatureBody({ feature, onSource }: { feature: LearningFeature; onSource: (blockId: string) => void }) {
  const reveal = ["multiple_choice", "essay", "flashcards"].includes(feature.kind);
  return <ol className="space-y-4">{feature.items.map((item, index) => <li key={index} className="border-b border-border pb-4">
    <p className="whitespace-pre-wrap break-words text-[15px] font-medium leading-7">{index + 1}. {item.prompt}</p>
    {feature.kind === "multiple_choice" && <fieldset className="mt-2 space-y-1"><legend className="sr-only">Chọn đáp án câu {index + 1}</legend>
      {item.options.map((option, i) => <label key={i} className="flex min-h-10 items-start gap-2 text-sm leading-6"><input type="radio" name={`${feature.id}-${index}`} value={i} className="mt-1.5" />{String.fromCharCode(65 + i)}. {option}</label>)}
    </fieldset>}
    {reveal ? <details className="mt-2">
      <summary className="cursor-pointer text-sm text-info">{feature.kind === "flashcards" ? "Lật thẻ · Xem mặt sau" : "Xem đáp án & giải thích"}</summary>
      {item.correct_option !== null && <p className="mt-2 text-sm font-medium">Đáp án: {String.fromCharCode(65 + item.correct_option)}. {item.options[item.correct_option]}</p>}
      <p className="mt-2 whitespace-pre-wrap break-words text-[15px] leading-7">{item.answer}</p>
    </details> : <p className="mt-2 whitespace-pre-wrap break-words text-[15px] leading-7">{item.answer}</p>}
    <Citations result={feature} index={index} onSource={onSource} />
  </li>)}</ol>;
}

export function ResultBody({ result, onSource }: { result: CanvasResult; onSource: (blockId: string) => void }) {
  return <div className="ws-result-body">
    {!result.is_current && <p className="ws-note">Kết quả này thuộc phiên bản nguồn/cây cũ. Chỉ đọc; không mở được nguồn hiện tại.</p>}
    {result.is_current && isPolicyOld(result) && <p className="ws-note">Cùng nguồn · yêu cầu tạo đã cập nhật. Tạo lại để dùng yêu cầu mới.</p>}
    {"kind" in result ? <FeatureBody feature={result} onSource={onSource} /> : <SummaryBody summary={result} onSource={onSource} />}
    <p className="mt-3 text-xs leading-5 text-muted-foreground">AI tạo từ nguồn trích dẫn. Trích dẫn khớp văn bản chưa bảo đảm mọi diễn giải hoặc đáp án đều đúng.</p>
    <details className="mt-2 text-xs text-muted-foreground"><summary className="cursor-pointer">Thông tin kết quả</summary><p className="mt-2 break-words">{result.response_model} · {new Date(result.created_at).toLocaleString("vi-VN")}</p></details>
    <div className="ws-result-actions">
      {"kind" in result ? <NodeExportActions feature={result} /> : <NodeExportActions summary={result} />}
      <CanvasResultAction result={result} />
    </div>
  </div>;
}
