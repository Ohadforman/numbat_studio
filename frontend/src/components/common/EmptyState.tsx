import type { ReactNode } from "react";

export function EmptyState({ title, body, action }: { title: string; body: string; action?: ReactNode }) {
  return (
    <div className="rounded-[24px] border border-dashed border-white/10 bg-white/5 px-6 py-10 text-center">
      <h3 className="font-display text-xl text-[color:var(--text)]">{title}</h3>
      <p className="mx-auto mt-2 max-w-lg text-sm text-[color:var(--muted)]">{body}</p>
      {action ? <div className="mt-5">{action}</div> : null}
    </div>
  );
}
