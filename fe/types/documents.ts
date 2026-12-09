export type DocumentRecord = {
  id: string;
  user_id: string | null;
  filename: string;
  file_type: string;
  storage_url: string;
  status: string;
  profile: FileProfile | null;
  router_decision: RouterDecision | null;
  created_at: string;
  updated_at: string;
};

export type DocumentJob = {
  id: string;
  document_id: string;
  job_type: string;
  status: string;
  current_step: string | null;
  options?: ProcessingOptions | null;
  attempts?: EngineAttempt[] | null;
  error_message: string | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
};

export type EngineName = "mineru" | "paddleocr" | "chandra" | "vintern";
export type ProcessingOptions = {
  engine: "auto" | EngineName;
  content_hint: "auto" | "printed" | "handwritten" | "mixed";
  fallback_engine: EngineName | null;
};
export type EngineInfo = {
  name: EngineName;
  role: string;
  input_types: string[];
  available: boolean;
  unavailable_reason: string | null;
};
export type EngineAttempt = {
  engine: string;
  status: string;
  started_at: string;
  finished_at?: string;
  error_message?: string | null;
  output_id?: string;
};

export type FileProfile = {
  file_type: string;
  size_bytes: number;
  text_layer_ratio: number | null;
  scan_score: number | null;
  handwriting_score: number | null;
  classification?: string;
  profile_version?: string;
  warnings?: string[];
  page_count: number | null;
};

export type RouterDecision = {
  engine: string;
  reason: string;
  fallback_engine: string | null;
};

export type UploadResponse = {
  document: DocumentRecord;
  job: DocumentJob;
};

export type DocumentStatusResponse = {
  document_id: string;
  status: string;
  profile: FileProfile | null;
  router_decision: RouterDecision | null;
  latest_job: DocumentJob | null;
};

export type DocumentPreviewPage = {
  page_number: number;
  width: number | null;
  height: number | null;
  rotation?: 0 | 90 | 180 | 270 | null;
  image_url?: string | null;
  raw_text: string | null;
};

export type DocumentSpan = {
  id: string;
  document_id: string;
  block_id: string;
  parse_run_id: string | null;
  page_number: number;
  reading_order: number;
  span_type: string;
  text: string | null;
  bbox: number[] | null;
  coordinate_system: "normalized_0_1" | null;
  confidence: number | null;
};

export type DocumentPreviewBlock = {
  id: string;
  parse_run_id?: string | null;
  source_fingerprint?: string | null;
  correction_revision?: number;
  corrected_text?: string | null;
  corrected_block_type?: string | null;
  original_text?: string | null;
  original_block_type?: string;
  heading_level?: number | null;
  is_handwritten?: boolean | null;
  needs_review?: boolean;
  review_reasons?: string[];
  quality_score?: number | null;
  spans?: Pick<DocumentSpan, "reading_order" | "span_type" | "text" | "bbox" | "coordinate_system">[];
  page_number: number;
  block_type: string;
  text: string | null;
  bbox: number[] | null;
  reading_order: number | null;
  confidence: number | null;
  source_engine: string | null;
  coordinate_system: string | null;
};

export type DocumentPreviewResponse = {
  document: DocumentRecord;
  pages: DocumentPreviewPage[];
  blocks: DocumentPreviewBlock[];
  source_engine: string | null;
  parse_run_id?: string | null;
};

export type DocumentTreeNode = {
  id: string;
  parent_id: string | null;
  node_type: string;
  title: string;
  content: string | null;
  page_start: number | null;
  page_end: number | null;
  block_ids: string[];
  level: number;
  order_index: number;
  heading_level: number | null;
  heading_basis: string | null;
};

export type DocumentTree = {
  document_id: string;
  status: "not_built" | "ready" | "stale";
  builder_version: string;
  source_output_id: string | null;
  source_fingerprint: string;
  built_source_fingerprint: string | null;
  tree_fingerprint: string | null;
  tree_revision: number;
  has_manual_edits: boolean;
  root_id: string | null;
  block_count: number;
  heading_count: number;
  nodes: DocumentTreeNode[];
  warnings: string[];
};

export type TreeNodeDetail = {
  node: DocumentTreeNode;
  source_fingerprint: string;
  source_output_id: string | null;
  tree_fingerprint: string;
  source_block_ids: string[];
  source_blocks: DocumentPreviewBlock[];
};

export type TreeNodeUpdate = {
  expected_source_fingerprint: string;
  expected_tree_fingerprint: string;
  title: string;
  parent_id: string | null;
};
