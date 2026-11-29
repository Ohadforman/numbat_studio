import type { PropsWithChildren, ReactNode } from "react";

import { cls } from "../../utils/format";

interface PanelProps extends PropsWithChildren {
  title?: string;
  eyebrow?: string;
  aside?: ReactNode;
  className?: string;
}

export function Panel({ title, eyebrow, aside, className, children }: PanelProps) {
  return (
    <section
      className={cls(
        "panel-content rounded-[24px] border border-white/10 bg-[color:var(--panel)] p-5 shadow-glow backdrop-blur-xl",
        "transition-colors dark:border-white/10",
        className,
      )}
    >
      {(title || aside || eyebrow) && (
        <header className="mb-4 flex items-start justify-between gap-4">
          <div>
            {eyebrow ? <p className="text-[11px] uppercase tracking-[0.28em] text-[color:var(--muted)]">{eyebrow}</p> : null}
            {title ? <h3 className="mt-1 text-lg font-semibold text-[color:var(--text)]">{title}</h3> : null}
          </div>
          {aside}
        </header>
      )}
      {children}
    </section>
  );
}
