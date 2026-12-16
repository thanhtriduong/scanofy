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

export type ChunkReference = {
  block_id: string; page_number: number; block_type: string;
  block_start: number; block_end: number; chunk_start: number; chunk_end: number;
  source_text_sha256: string; source_fingerprint: string | null; correction_revision: number;
  bbox: number[] | null; coordinate_system: string | null;
};

export type NodeChunk = {
  id: string; document_id: string; node_id: string; current_node_id: string | null;
  node_title: string; section_id: string; section_title: string; set_id: string; ordinal: number;
  text: string; char_count: number; page_start: number; page_end: number; block_ids: string[];
  source_output_id: string | null; source_fingerprint: string; tree_fingerprint: string;
  chunker_version: string; max_chars: number; offset_unit: "unicode_codepoints";
  references: ChunkReference[]; is_current: boolean;
};

export type NodeChunkSet = {
  document_id: string; node_id: string; source_output_id: string | null;
  source_fingerprint: string; tree_fingerprint: string; chunker_version: string;
  max_chars: number; set_id: string; status: "not_built" | "ready" | "stale" | "empty";
  input_block_count: number; included_block_count: number; empty_block_count: number;
  chunks: NodeChunk[];
};

export type NodeSummary = {
  id: string; document_id: string; node_id: string; node_title: string;
  source_fingerprint: string; tree_fingerprint: string; chunk_set_id: string;
  requested_model: string; response_model: string; created_at: string; is_current: boolean;
  input_tokens: number | null; output_tokens: number | null;
  points: { text: string; citations: (ChunkReference & {
    chunk_id: string; quote: string; quote_block_start: number; quote_block_end: number;
  })[] }[];
};

export type NodeSummaries = {
  document_id: string; node_id: string; source_fingerprint: string; tree_fingerprint: string;
  configured: boolean; status: "not_built" | "ready" | "stale" | "empty"; summaries: NodeSummary[];
};

export type LearningKind = "translation" | "multiple_choice" | "essay" | "explanation" | "flashcards";
export type LearningFeature = Omit<NodeSummary, "points"> & {
  kind: LearningKind; target_language: "en" | "vi"; item_count: number;
  is_policy_current?: boolean;
  items: { prompt: string; answer: string; options: string[]; correct_option: number | null }[];
  points: NodeSummary["points"];
};
export type NodeLearning = {
  document_id: string; node_id: string; source_fingerprint: string; tree_fingerprint: string;
  configured: boolean; features: LearningFeature[];
};

/** An AI result on exactly the blocks a reader selected; it belongs to the document, not to a tree node. */
export type SelectionKind = "explanation" | "translation" | "summary";
export type SelectionResult = {
  id: string; document_id: string; kind: SelectionKind; target_language: "en" | "vi";
  block_ids: string[]; page_start: number; page_end: number; title: string;
  source_fingerprint: string; created_at: string; is_current: boolean; cached: boolean;
  response_model: string;
  points: NodeSummary["points"];
};
export type SelectionResults = { document_id: string; source_fingerprint: string; configured: boolean; min_text_chars: number; results: SelectionResult[] };

export type NodeAnswer = {
  document_id: string; node_id: string; node_title: string; question: string;
  /** The section that was read: the asked one, or the nearest enclosing one when it is mostly a figure. */
  scope_node_id: string; scope_title: string;
  /** True when at least one point is backed by a citation from the document. */
  cited: boolean;
  /** A point with no citations is general knowledge, not from the document. */
  points: { text: string; citations: NodeSummary["points"][number]["citations"] }[];
  response_model: string; input_tokens: number | null; output_tokens: number | null;
};
