/* Shared modal shell (same look as OverrideButton): click-outside / Esc close. */
import { useEffect, type ReactNode } from "react";

export default function Modal({
  title,
  onClose,
  children,
  width = "max-w-lg",
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  width?: string;
}) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        className="absolute inset-0 bg-ink/30 backdrop-blur-[1px]"
        onClick={onClose}
        role="button"
        aria-label="close dialog"
      />
      <div
        role="dialog"
        aria-label={title}
        className={`relative max-h-[90vh] w-full ${width} overflow-y-auto border border-hairline bg-panel p-4`}
      >
        <div className="mb-3 flex items-center justify-between">
          <div className="label-micro text-faint">{title}</div>
          <button type="button" onClick={onClose} className="text-[12px] text-faint hover:text-ink" aria-label="close">
            ✕
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function Field({ label, hint, children }: { label: string; hint?: ReactNode; children: ReactNode }) {
  return (
    <label className="block">
      <span className="label-micro mb-1 block text-faint">{label}</span>
      {children}
      {hint && <span className="mt-0.5 block text-[10px] text-faint">{hint}</span>}
    </label>
  );
}
