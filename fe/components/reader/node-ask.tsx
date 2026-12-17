"use client";

import { useRef, useState, type FormEvent } from "react";
import { LoaderCircle, MessageCircleQuestion, Send } from "lucide-react";
import { askNode } from "@/lib/api";
import type { NodeAnswer, NodeChunkSet } from "@/types/documents";

type Turn = { question: string; answer?: NodeAnswer; error?: string };

/**
 * A tutor chat about the selected section. It answers from general knowledge and from the section's text; points that
 * come from the document carry a [n] Tr. N citation that opens the source, the rest are marked as general knowledge.
 * The thread lives while this section stays selected and its last turns go with each question; nothing is stored.
 * Each send is one AI call.
 */
export function NodeAsk({ nodeTitle, disabled, ensureChunks, onSource, errorText }: {
  nodeTitle: string; disabled: boolean;
  ensureChunks: () => Promise<NodeChunkSet>;
  onSource: (scopeNodeId: string, blockId: string) => void;
  errorText: (reason: unknown, fallback: string) => string;
}) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const input = useRef<HTMLTextAreaElement>(null);

  async function send(event?: FormEvent) {
    event?.preventDefault();
    const text = question.trim();
    if (text.length < 2 || busy || disabled) return;
    setBusy(true); setQuestion("");
    setTurns(t => [...t, { question: text }]);
    const settle = (patch: Partial<Turn>) => setTurns(t => t.map((turn, i) => i === t.length - 1 ? { ...turn, ...patch } : turn));
    const history = turns.filter(t => t.answer).slice(-3).map(t => ({ question: t.question, answer: t.answer!.points.map(p => p.text).join("\n").slice(0, 1000) }));
    try { settle({ answer: await askNode(await ensureChunks(), text, history) }); }
    catch (reason) { settle({ error: errorText(reason, "Chưa trả lời được. Hãy thử lại.") }); }
    finally { setBusy(false); input.current?.focus(); }
  }

  return <section className="ws-ask" aria-label="Hỏi về mục này">
    <h3><MessageCircleQuestion size={15} aria-hidden="true" />Hỏi về mục này</h3>
    {turns.length > 0 && <ol className="ws-ask-thread" aria-live="polite">{turns.map((turn, i) => <li key={i}>
      <p className="ws-ask-q">{turn.question}</p>
      {turn.error ? <p className="ws-ask-error" role="alert">{turn.error}</p>
        : !turn.answer ? <p className="ws-ask-wait" role="status"><LoaderCircle className="animate-spin" size={14} aria-hidden="true" />Đang trả lời…</p>
        : <>{turn.answer.cited && turn.answer.scope_node_id !== turn.answer.node_id && <p className="ws-ask-wider">Mục này ít chữ nên phần trích dẫn lấy từ mục “{turn.answer.scope_title}” quanh nó.</p>}
        <ul className="ws-ask-a">{turn.answer.points.map((point, p) => <li key={p}>
            <span>{point.text}</span>{" "}
            {point.citations.length ? point.citations.map((cite, c) => <button type="button" key={c} className="ws-ask-cite" title={cite.quote}
              aria-label={`Mở nguồn ${c + 1}, trang ${cite.page_number}`} onClick={() => onSource(turn.answer!.scope_node_id, cite.block_id)}>[{c + 1}] Tr. {cite.page_number}</button>)
              : <span className="ws-ask-general" title="Ý này không lấy từ tài liệu">Kiến thức chung</span>}
          </li>)}</ul></>}
    </li>)}</ol>}
    <form className="ws-ask-form" onSubmit={send}>
      <textarea ref={input} rows={2} maxLength={500} value={question} disabled={disabled}
        placeholder={`Hỏi về “${nodeTitle}”…`} aria-label="Câu hỏi"
        onChange={e => setQuestion(e.target.value)}
        onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); void send(); } }} />
      <button type="submit" aria-label="Gửi câu hỏi" disabled={disabled || busy || question.trim().length < 2}>
        {busy ? <LoaderCircle className="animate-spin" size={16} aria-hidden="true" /> : <Send size={16} aria-hidden="true" />}</button>
    </form>
    <p className="ws-ask-note">Trả lời bằng kiến thức chung và nội dung mục này; ý lấy từ tài liệu có trang nguồn để đối chiếu. Câu hỏi không được lưu.</p>
  </section>;
}
