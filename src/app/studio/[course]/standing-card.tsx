"use client";

import { Component, createRef, useEffect, useState, type ReactNode } from "react";

/**
 * The card at the top of a course's page. When a save changes how tall it is, the field that someone
 * types in below stays where it is on the screen. A class, because only a class can measure just
 * before the page changes.
 */
export class StandingCard extends Component<{ children: ReactNode }> {
  card = createRef<HTMLElement>();
  inUse = () => document.querySelector("input:focus, .standing button:is(:focus, :active)");

  getSnapshotBeforeUpdate() {
    return this.inUse()?.getBoundingClientRect().top ?? null;
  }

  componentDidUpdate(_props: unknown, _state: unknown, before: number | null) {
    const card = this.card.current;
    const field = this.inUse();
    if (!card) return;
    card.style.paddingBlockEnd = "";
    if (before === null || !field) return;
    const moved = () => field.getBoundingClientRect().top - before;
    if (moved()) scrollBy({ top: moved(), behavior: "instant" });
    // At the top of the page there is nothing to scroll back to, so the card stays as tall as it was.
    const missing = -moved();
    if (missing > 0.5) card.style.paddingBlockEnd = `calc(${getComputedStyle(card).paddingBlockEnd} + ${missing}px)`;
  }

  render() {
    return (
      <section className="card standing" aria-label="What learners see" ref={this.card}>
        {this.props.children}
      </section>
    );
  }
}

const TAP = 400; // milliseconds. On a phone, a tap's click comes a moment after the finger is gone.

type ReviewProps = { canReview: boolean; isLeaving: boolean; onReview: () => void; children: ReactNode };

/** It doesn't vanish while someone presses it or has moved to it with the keyboard. Pressing it then says why. */
export function ReviewButton({ canReview, isLeaving, onReview, children }: ReviewProps) {
  const [hasFocus, setFocus] = useState(false);
  const [isPressed, setPressed] = useState(false);

  useEffect(() => {
    if (!isPressed) return;
    let timer: ReturnType<typeof setTimeout>;
    const hold = () => clearTimeout(timer);
    const letGo = () => {
      timer = setTimeout(() => setPressed(false), TAP);
    };
    addEventListener("pointerdown", hold);
    addEventListener("pointerup", letGo);
    addEventListener("pointercancel", letGo);
    return () => {
      hold();
      removeEventListener("pointerdown", hold);
      removeEventListener("pointerup", letGo);
      removeEventListener("pointercancel", letGo);
    };
  }, [isPressed]);

  if (!canReview && !hasFocus && !isPressed) return null;
  return (
    <button
      type="button"
      className={canReview ? undefined : "quiet"}
      aria-disabled={isLeaving} // A disabled button would lose the focus.
      onClick={() => !isLeaving && onReview()}
      onPointerDown={() => setPressed(true)}
      onFocus={() => setFocus(true)}
      onBlur={() => setFocus(false)}
    >
      {children}
    </button>
  );
}
