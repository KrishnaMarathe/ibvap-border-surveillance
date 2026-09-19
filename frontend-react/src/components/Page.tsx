import type { ReactNode } from "react";

export function Page({ eyebrow, title, children }: { eyebrow: string; title: string; children: ReactNode }) {
  return (
    <>
      <div className="mb-7">
        <p className="text-xs font-black tracking-[.22em] text-teal">{eyebrow}</p>
        <h1 className="mt-2 text-3xl font-black tracking-tight sm:text-4xl">{title}</h1>
      </div>
      {children}
    </>
  );
}
