/**
 * The reader's own study record for one document, kept in this browser: which sections were read, how quizzes went,
 * and when each review card is due. Nothing here is sent to the server or holds source text.
 */
import { useSyncExternalStore } from "react";

export type Rating = "again" | "hard" | "good";
export type CardState = { box: number; due: number; reviews: number; lapses: number };
export type QuizScore = { right: number; total: number; at: number };
export type StudyRecord = { read: Record<string, number>; quiz: Record<string, QuizScore>; cards: Record<string, CardState> };
export type SectionStatus = "unread" | "read" | "mastered";

const EVENT = "scanofy-study";
const DAY = 86_400_000;
/** Days until the next review once a card is remembered, by box. Box 0 is a card still being learned. */
const INTERVALS = [0, 1, 3, 7, 16, 35];
const EMPTY: StudyRecord = { read: {}, quiz: {}, cards: {} };
export const MASTERY = 0.8;

const key = (documentId: string) => `scanofy.study.v1:${documentId}`;
const cache = new Map<string, { raw: string | null; value: StudyRecord }>();

function valid(data: unknown): data is StudyRecord {
  if (!data || typeof data !== "object") return false;
  const d = data as StudyRecord;
  return [d.read, d.quiz, d.cards].every(part => part && typeof part === "object" && !Array.isArray(part));
}

export function readStudy(documentId: string): StudyRecord {
  let raw: string | null = null;
  try { raw = localStorage.getItem(key(documentId)); } catch { /* Blocked storage: study as a fresh reader. */ }
  const hit = cache.get(documentId);
  if (hit && hit.raw === raw) return hit.value;
  let value = EMPTY;
  try { const parsed = raw ? JSON.parse(raw) : null; if (valid(parsed)) value = parsed; } catch { /* A corrupt record starts over. */ }
  cache.set(documentId, { raw, value });
  return value;
}

function write(documentId: string, change: (record: StudyRecord) => StudyRecord) {
  const next = change(readStudy(documentId));
  try { localStorage.setItem(key(documentId), JSON.stringify(next)); } catch { /* Progress just will not persist. */ }
  cache.delete(documentId);
  window.dispatchEvent(new Event(EVENT));
}

export function markRead(documentId: string, nodeId: string, read = true) {
  write(documentId, r => {
    const next = { ...r.read };
    if (read) next[nodeId] = next[nodeId] ?? Date.now(); else delete next[nodeId];
    return { ...r, read: next };
  });
}

/** Keeps the best score: one good attempt is enough to count a section as mastered. */
export function recordQuiz(documentId: string, nodeId: string, right: number, total: number) {
  if (total <= 0) return;
  write(documentId, r => {
    const old = r.quiz[nodeId];
    const better = !old || right / total >= old.right / old.total;
    return { ...r, read: { ...r.read, [nodeId]: r.read[nodeId] ?? Date.now() },
      quiz: better ? { ...r.quiz, [nodeId]: { right, total, at: Date.now() } } : r.quiz };
  });
}

/** Leitner boxes: "again" starts the card over and shows it again in this session, "hard" keeps its box, "good" moves it up. */
export function schedule(state: CardState | undefined, rating: Rating, now = Date.now()): CardState {
  const s = state ?? { box: 0, due: now, reviews: 0, lapses: 0 };
  if (rating === "again") return { box: 0, due: now + 60_000, reviews: s.reviews + 1, lapses: s.lapses + 1 };
  const box = rating === "good" ? Math.min(s.box + 1, INTERVALS.length - 1) : Math.max(s.box, 1);
  const days = rating === "hard" ? Math.max(1, Math.round(INTERVALS[box] / 2)) : INTERVALS[box];
  return { box, due: now + days * DAY, reviews: s.reviews + 1, lapses: s.lapses };
}

export function rateCard(documentId: string, cardKey: string, rating: Rating) {
  write(documentId, r => ({ ...r, cards: { ...r.cards, [cardKey]: schedule(r.cards[cardKey], rating) } }));
}

export const isDue = (state: CardState | undefined, now = Date.now()) => !state || state.due <= now;

export function sectionStatus(record: StudyRecord, nodeId: string): SectionStatus {
  const quiz = record.quiz[nodeId];
  if (quiz && quiz.right / quiz.total >= MASTERY) return "mastered";
  return record.read[nodeId] ? "read" : "unread";
}

export const STATUS_LABEL: Record<SectionStatus, string> = { unread: "Chưa đọc", read: "Đã đọc", mastered: "Đã nắm bài" };

function subscribe(callback: () => void) {
  const onStorage = (e: StorageEvent) => { if (!e.key || e.key.startsWith("scanofy.study.v1:")) callback(); };
  window.addEventListener(EVENT, callback);
  window.addEventListener("storage", onStorage);
  return () => { window.removeEventListener(EVENT, callback); window.removeEventListener("storage", onStorage); };
}

export function useStudy(documentId: string): StudyRecord {
  return useSyncExternalStore(subscribe, () => readStudy(documentId), () => EMPTY);
}
