export function CodeViewer({ code }: { code: string }) {
  return (
    <pre className="max-h-[70vh] overflow-auto rounded-[22px] border border-white/10 bg-slate-950/90 p-5 font-mono text-sm leading-6 text-cyan-100">
      <code>{code}</code>
    </pre>
  );
}
