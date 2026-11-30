"use client";

import { useEffect, useState } from "react";
import { getEngineCatalog } from "@/lib/api";
import type { EngineInfo, ProcessingOptions } from "@/types/documents";

export const defaultProcessingOptions: ProcessingOptions = { engine: "auto", content_hint: "auto", fallback_engine: null };
const labels: Record<string, string> = { mineru: "MinerU · cấu trúc tài liệu", paddleocr: "PaddleOCR · văn bản in", chandra: "Chandra · viết tay / bố cục phức tạp", vintern: "Vintern · tiếng Việt" };

export function ProcessingOptionsFields({ value, onChange, fileType, disabled = false }: {
  value: ProcessingOptions; onChange: (value: ProcessingOptions) => void; fileType?: string; disabled?: boolean;
}) {
  const [engines, setEngines] = useState<EngineInfo[]>([]);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let cancelled = false;
    getEngineCatalog().then((data) => { if (!cancelled) setEngines(data); })
      .catch(() => { if (!cancelled) setError("Không tải được danh sách engine; hãy tải lại trang."); });
    return () => { cancelled = true; };
  }, []);
  function unavailable(engine: EngineInfo) { return !engine.available || (!!fileType && !engine.input_types.includes(fileType)); }
  const control = "mt-2 h-10 w-full scanofy-control border border-border bg-background px-3 text-sm disabled:opacity-50";
  return <fieldset disabled={disabled} className="mt-4 space-y-3">
    <legend className="text-sm font-medium">Cách phân tích tài liệu</legend>
    <div className="grid gap-4 sm:grid-cols-2">
      <label className="text-xs text-muted-foreground">Engine xử lý
        <select className={control} value={value.engine} onChange={(event) => {
          const engine = event.target.value as ProcessingOptions["engine"];
          onChange({ ...value, engine, fallback_engine: value.fallback_engine === engine ? null : value.fallback_engine });
        }}><option value="auto">Tự động chọn</option>{engines.map((engine) => <option key={engine.name} value={engine.name} disabled={unavailable(engine)}>
          {labels[engine.name] ?? engine.name}{!engine.available ? " · chưa sẵn sàng" : fileType && !engine.input_types.includes(fileType) ? " · không hỗ trợ file này" : ""}
        </option>)}</select>
      </label>
      <label className="text-xs text-muted-foreground">Nội dung tài liệu
        <select className={control} value={value.content_hint} onChange={(event) => onChange({ ...value, content_hint: event.target.value as ProcessingOptions["content_hint"] })}>
          <option value="auto">Chưa xác định</option><option value="printed">Văn bản in</option><option value="handwritten">Chữ viết tay</option><option value="mixed">Có cả chữ in và viết tay</option>
        </select>
      </label>
    </div>
    <label className="block text-xs text-muted-foreground">Engine dự phòng khi xử lý lỗi
      <select className={control} value={value.fallback_engine ?? ""} onChange={(event) => onChange({ ...value, fallback_engine: event.target.value as ProcessingOptions["fallback_engine"] || null })}>
        <option value="">Không dùng dự phòng</option>{engines.filter((engine) => engine.name !== value.engine).map((engine) => <option key={engine.name} value={engine.name} disabled={unavailable(engine)}>{labels[engine.name]}{!engine.available ? " · chưa sẵn sàng" : ""}</option>)}
      </select>
    </label>
    <p className="text-xs leading-5 text-muted-foreground">Tự động ưu tiên MinerU cho PDF có text layer, PaddleOCR cho ảnh/scan và Chandra cho chữ viết tay. Engine dự phòng chỉ chạy khi lần trước lỗi, không tự đánh giá độ chính xác OCR.</p>
    {engines.some((engine) => !engine.available) && <details className="text-xs text-muted-foreground"><summary className="cursor-pointer">Engine chưa sẵn sàng</summary><ul className="mt-2 space-y-1">{engines.filter((engine) => !engine.available).map((engine) => <li key={engine.name}>{labels[engine.name]}: {engine.unavailable_reason}</li>)}</ul></details>}
    {error && <p role="alert" className="text-xs text-danger">{error}</p>}
  </fieldset>;
}
