"use client";

import { useState } from "react";
import type { LearningFeature } from "@/types/documents";

export const EXERCISE_KINDS = ["multiple_choice", "flashcards", "essay"] as const;
export const isExercise = (r: object): r is LearningFeature => "kind" in r && (EXERCISE_KINDS as readonly string[]).includes((r as LearningFeature).kind);
const letter = (n: number) => String.fromCharCode(65 + n);

/** A saved quiz, flashcard set or essay prompt the reader can work through on the board. Nothing here calls AI.
 * `onScore` fires once every question of a quiz has an answer, for the reader's study progress. */
export function ExerciseCard({ result, onScore }: { result: LearningFeature; onScore?: (right: number, total: number) => void }) {
  if (!result.items.length) return <p className="canvas-card-content">Kết quả này không có câu nào.</p>;
  if (result.kind === "multiple_choice") return <Quiz result={result} onScore={onScore} />;
  if (result.kind === "flashcards") return <Flashcards result={result} />;
  return <Essay result={result} />;
}

function Quiz({ result, onScore }: { result: LearningFeature; onScore?: (right: number, total: number) => void }) {
  const [picked, setPicked] = useState<Record<number, number>>({});
  const answered = Object.keys(picked).length;
  const right = result.items.filter((item, i) => picked[i] !== undefined && picked[i] === item.correct_option).length;
  return <div className="canvas-exercise" role="group" aria-label="Bài tập trắc nghiệm">
    <p className="canvas-exercise-score" aria-live="polite">{answered ? `Đúng ${right}/${answered} câu đã làm · ${result.items.length} câu` : `${result.items.length} câu · bấm một đáp án`}</p>
    <ol>{result.items.map((item, i) => {
      const choice = picked[i], done = choice !== undefined;
      return <li key={i}>
        <p className="canvas-exercise-prompt">{item.prompt}</p>
        <div className="canvas-exercise-options">{item.options.map((option, n) => {
          const state = !done ? "" : n === item.correct_option ? "is-correct" : n === choice ? "is-wrong" : "";
          return <button type="button" key={n} className={state} aria-pressed={choice === n} disabled={done}
            onClick={() => {
              const next = { ...picked, [i]: n };
              setPicked(next);
              if (Object.keys(next).length === result.items.length) onScore?.(result.items.filter((it, k) => next[k] === it.correct_option).length, result.items.length);
            }}><b>{letter(n)}</b> {option}</button>;
        })}</div>
        {done && <p className="canvas-exercise-answer">{choice === item.correct_option ? "Đúng. " : item.correct_option !== null ? `Chưa đúng, đáp án ${letter(item.correct_option)}. ` : ""}{item.answer}</p>}
      </li>;
    })}</ol>
    {answered > 0 && <button type="button" className="canvas-exercise-reset" onClick={() => setPicked({})}>Làm lại</button>}
  </div>;
}

function Flashcards({ result }: { result: LearningFeature }) {
  const [index, setIndex] = useState(0), [flipped, setFlipped] = useState(false);
  const item = result.items[index], total = result.items.length;
  const go = (step: number) => { setIndex((index + step + total) % total); setFlipped(false); };
  return <div className="canvas-exercise" role="group" aria-label="Flashcards">
    <button type="button" className={`canvas-flashcard ${flipped ? "is-flipped" : ""}`} aria-pressed={flipped} onClick={() => setFlipped(!flipped)}>
      <span className="canvas-flashcard-side">{flipped ? "Mặt sau" : "Mặt trước · bấm để lật"}</span>
      <span>{flipped ? item.answer : item.prompt}</span>
    </button>
    <div className="canvas-exercise-nav">
      <button type="button" onClick={() => go(-1)} disabled={total < 2}>Trước</button>
      <span aria-live="polite">Thẻ {index + 1}/{total}</span>
      <button type="button" onClick={() => go(1)} disabled={total < 2}>Sau</button>
    </div>
  </div>;
}

function Essay({ result }: { result: LearningFeature }) {
  return <div className="canvas-exercise" role="group" aria-label="Bài tập tự luận">
    <ol>{result.items.map((item, i) => <li key={i}>
      <p className="canvas-exercise-prompt">{item.prompt}</p>
      <details><summary>Xem gợi ý đáp án</summary><p className="canvas-exercise-answer">{item.answer}</p></details>
    </li>)}</ol>
  </div>;
}
