"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { GraduationCap, X } from "lucide-react";
import { getReviewCards } from "@/lib/api";
import { isDue, rateCard, recordQuiz, schedule, useStudy, type Rating } from "@/lib/study-progress";
import type { LearningFeature } from "@/types/documents";

type Card = { key: string; kind: "multiple_choice" | "flashcards"; nodeId: string; nodeTitle: string; item: LearningFeature["items"][number] };
const letter = (n: number) => String.fromCharCode(65 + n);
const RATINGS: { rating: Rating; label: string }[] = [{ rating: "again", label: "Quên" }, { rating: "hard", label: "Khó" }, { rating: "good", label: "Nhớ" }];

function cardsOf(features: LearningFeature[]): Card[] {
  return features.flatMap(f => f.kind === "multiple_choice" || f.kind === "flashcards"
    ? f.items.map((item, i) => ({ key: `${f.id}:${i}`, kind: f.kind as Card["kind"], nodeId: f.node_id, nodeTitle: f.node_title, item })) : []);
}

function inDays(ms: number) {
  const days = Math.round(ms / 86_400_000);
  return days < 1 ? "1 phút" : `${days} ngày`;
}

/** The header's "Ôn tập": due count at a glance, and a session that walks through due quiz questions and flashcards. */
export function ReviewButton({ documentId, refreshKey, onOpenSection }: { documentId: string; refreshKey: number; onOpenSection: (nodeId: string) => void }) {
  const study = useStudy(documentId);
  const [features, setFeatures] = useState<LearningFeature[] | null>(null);
  const [error, setError] = useState("");
  const [open, setOpen] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const controller = new AbortController();
    getReviewCards(documentId, controller.signal).then(setFeatures, e => { if (!controller.signal.aborted) setError(e instanceof Error ? e.message : "Chưa tải được thẻ ôn tập."); });
    return () => controller.abort();
  }, [documentId, refreshKey, open]);

  const cards = useMemo(() => cardsOf(features ?? []), [features]);
  const due = cards.filter(c => isDue(study.cards[c.key])).length;
  useEffect(() => { if (open && dialog.current && !dialog.current.open) dialog.current.showModal(); }, [open]);

  return <>
    <button type="button" className="ws-icon-button ws-review-toggle" aria-label={`Ôn tập${due ? ` · ${due} thẻ đến hạn` : ""}`} title="Ôn tập thẻ đã tạo" onClick={() => setOpen(true)}>
      <GraduationCap size={16} aria-hidden="true" /><span>Ôn tập</span>{due > 0 && <b className="ws-review-count">{due}</b>}
    </button>
    {open && <dialog ref={dialog} className="review-dialog" aria-label="Ôn tập" onClose={() => setOpen(false)}>
      <Session key={features ? "ready" : "loading"} documentId={documentId} cards={cards} loading={!features && !error} error={error}
        onClose={() => dialog.current?.close()} onOpenSection={id => { dialog.current?.close(); onOpenSection(id); }} />
    </dialog>}
  </>;
}

function Session({ documentId, cards, loading, error, onClose, onOpenSection }: {
  documentId: string; cards: Card[]; loading: boolean; error: string; onClose: () => void; onOpenSection: (nodeId: string) => void;
}) {
  const study = useStudy(documentId);
  const [now] = useState(() => Date.now());
  // The queue is fixed when the session starts; cards marked "Quên" come back at its end.
  const [queue, setQueue] = useState<string[] | null>(null);
  const [done, setDone] = useState<Record<Rating, number>>({ again: 0, hard: 0, good: 0 });
  const [revealed, setRevealed] = useState(false);
  const [picked, setPicked] = useState<number | null>(null);
  const quiz = useRef<Record<string, { right: number; total: number }>>({});
  const byKey = useMemo(() => new Map(cards.map(c => [c.key, c])), [cards]);
  const dueKeys = cards.filter(c => isDue(study.cards[c.key], now)).map(c => c.key);
  const start = (keys: string[]) => { setQueue(keys); setDone({ again: 0, hard: 0, good: 0 }); setRevealed(false); setPicked(null); quiz.current = {}; };
  const card = queue?.length ? byKey.get(queue[0]) : undefined;
  const total = done.again + done.hard + done.good;

  function rate(rating: Rating) {
    if (!card || !queue) return;
    rateCard(documentId, card.key, rating);
    setDone(d => ({ ...d, [rating]: d[rating] + 1 }));
    const rest = queue.slice(1);
    const next = rating === "again" ? [...rest, card.key] : rest;
    setQueue(next); setRevealed(false); setPicked(null);
    if (!next.length) for (const [nodeId, s] of Object.entries(quiz.current)) recordQuiz(documentId, nodeId, s.right, s.total);
  }
  function pick(n: number) {
    if (!card || picked !== null) return;
    setPicked(n); setRevealed(true);
    const s = quiz.current[card.nodeId] ??= { right: 0, total: 0 };
    s.total++; if (n === card.item.correct_option) s.right++;
  }

  const head = <header className="review-head">
    <div><p className="review-kicker">Ôn tập</p><h2>{queue ? (card ? `Còn ${queue.length} thẻ` : "Xong phiên ôn") : "Thẻ từ Trắc nghiệm và Flashcards"}</h2></div>
    <button type="button" aria-label="Đóng ôn tập" onClick={onClose}><X size={18} /></button>
  </header>;

  if (loading) return <>{head}<p className="review-empty" role="status">Đang tải thẻ…</p></>;
  if (error) return <>{head}<p className="review-empty" role="alert">{error}</p></>;
  if (!cards.length) return <>{head}<p className="review-empty">Chưa có thẻ nào. Chọn một mục rồi tạo <b>Trắc nghiệm</b> hoặc <b>Flashcards</b> ở Bảng AI; các câu sẽ vào đây để ôn lại.</p></>;
  if (!queue) {
    const next = Math.min(...cards.map(c => study.cards[c.key]?.due ?? 0));
    return <>{head}<div className="review-start">
      <p><b>{dueKeys.length}</b> thẻ đến hạn trên tổng {cards.length} thẻ.</p>
      {dueKeys.length ? <button type="button" className="review-primary" onClick={() => start(dueKeys)}>Bắt đầu ôn {dueKeys.length} thẻ</button>
        : <p className="review-empty">Hết thẻ đến hạn. Lần ôn tiếp sau {inDays(next - now)}.</p>}
      <button type="button" className="review-secondary" onClick={() => start(cards.map(c => c.key))}>Ôn tất cả {cards.length} thẻ</button>
      <p className="review-note">Thẻ nhớ tốt sẽ quay lại thưa dần (1, 3, 7, 16 ngày); thẻ quên quay lại ngay trong phiên. Tiến độ lưu trên trình duyệt này.</p>
    </div></>;
  }
  if (!card) return <>{head}<div className="review-start" role="status">
    <p>Đã ôn {total} lượt: <b>{done.good}</b> nhớ · {done.hard} khó · {done.again} quên.</p>
    <button type="button" className="review-primary" onClick={onClose}>Xong</button>
  </div></>;

  const mc = card.kind === "multiple_choice";
  const verdict = picked === null ? null : picked === card.item.correct_option;
  return <>{head}
    <div className="review-progress" aria-hidden="true"><span style={{ width: `${(total / (total + queue.length)) * 100}%` }} /></div>
    <article className="review-card" aria-live="polite">
      <p className="review-meta"><span className={`review-kind kind-${card.kind}`}>{mc ? "Trắc nghiệm" : "Flashcard"}</span>
        <button type="button" className="review-section" onClick={() => onOpenSection(card.nodeId)} title="Mở mục này để đọc lại">{card.nodeTitle}</button></p>
      <p className="review-prompt">{card.item.prompt}</p>
      {mc && <div className="review-options">{card.item.options.map((o, n) => <button type="button" key={n} disabled={picked !== null}
        className={picked === null ? "" : n === card.item.correct_option ? "is-correct" : n === picked ? "is-wrong" : ""} onClick={() => pick(n)}><b>{letter(n)}</b>{o}</button>)}</div>}
      {revealed ? <div className="review-answer">
        {mc && <p className={verdict ? "is-right" : "is-miss"}>{verdict ? "Đúng." : card.item.correct_option !== null ? `Chưa đúng, đáp án ${letter(card.item.correct_option)}.` : ""}</p>}
        <p>{card.item.answer}</p>
      </div> : !mc && <button type="button" className="review-primary" onClick={() => setRevealed(true)}>Hiện đáp án</button>}
    </article>
    {revealed && <div className="review-rate" role="group" aria-label="Bạn nhớ thẻ này thế nào?">
      {(mc ? RATINGS.filter(r => verdict ? r.rating !== "again" : r.rating === "again") : RATINGS).map(({ rating, label }) =>
        <button type="button" key={rating} className={`rate-${rating}`} onClick={() => rate(rating)}>
          {mc && !verdict ? "Tiếp" : label}<small>{inDays(schedule(study.cards[card.key], rating, 0).due)}</small></button>)}
    </div>}
  </>;
}
