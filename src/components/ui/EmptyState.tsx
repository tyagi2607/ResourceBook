/**
 * EmptyState — shared empty / error / “not yet” message for data panels.
 *
 * Prefer this over one-off muted paragraphs so empty screens stay consistent
 * and readable for non-mining investors (short title + plain reason).
 */

import type { ReactNode } from "react";

type EmptyStateProps = {
  /** Short headline, e.g. "No funds for this market yet". */
  title: string;
  /** One plain sentence explaining why or what happens next. */
  description?: ReactNode;
  /** Visually soft error style when data failed to load (not just empty). */
  tone?: "empty" | "error";
};

export function EmptyState({ title, description, tone = "empty" }: EmptyStateProps) {
  const toneClass =
    tone === "error"
      ? "border-border bg-zinc-50 dark:bg-zinc-900"
      : "border-dashed border-border bg-transparent";

  return (
    <div
      role="status"
      className={`rounded-lg border px-4 py-6 text-sm ${toneClass}`}
    >
      <p className="font-medium text-zinc-800 dark:text-zinc-200">{title}</p>
      {description && (
        <div className="mt-1.5 max-w-prose text-muted">{description}</div>
      )}
    </div>
  );
}

/** Shortcut when a whole data section failed to load. */
export function LoadErrorState({ what }: { what: string }) {
  return (
    <EmptyState
      tone="error"
      title={`${what} could not be loaded right now.`}
      description="Try refreshing in a minute. If this keeps happening, the daily data refresh may still be catching up."
    />
  );
}
