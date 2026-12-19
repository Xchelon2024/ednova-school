import { useState } from "react";

const WHATSAPP_URL =
  "https://wa.me/2349073787055?text=Hi!%20I%20just%20explored%20your%20school%20portal%20demo%20and%20I%27d%20love%20to%20get%20this%20for%20my%20school.%20Please%20share%20pricing%20%26%20setup%20details.";

export default function FloatingCtaBadge({
  href = WHATSAPP_URL,
  label = "Get This Portal",
  sublabel = "Chat on WhatsApp",
}) {
  const [dismissed, setDismissed] = useState(false);

  if (dismissed) return null;

  return (
    <div className="fixed bottom-5 right-5 z-50 flex items-center gap-2 print:hidden">
      <a
        href={href}
        target="_blank"
        rel="noopener noreferrer"
        className="group relative flex items-center gap-3 rounded-full bg-gradient-to-r from-red-600 via-orange-500 to-amber-500 px-5 py-3 text-white shadow-xl shadow-orange-600/35 ring-2 ring-white/80 transition-all duration-200 hover:-translate-y-1 hover:scale-[1.02] hover:shadow-2xl hover:shadow-red-600/40 focus:outline-none focus:ring-4 focus:ring-orange-300"
      >
        {/* Subtle pulsing live dot */}
        <span className="relative flex h-3 w-3 shrink-0">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-white opacity-75" />
          <span className="relative inline-flex h-3 w-3 rounded-full bg-white" />
        </span>

        {/* Text stack */}
        <span className="flex flex-col leading-tight">
          <span className="text-[10px] font-bold uppercase tracking-wider text-orange-100">
            {sublabel}
          </span>
          <span className="text-sm font-extrabold tracking-tight">{label}</span>
        </span>

        {/* Arrow */}
        <span
          aria-hidden="true"
          className="ml-1 text-base font-bold transition-transform duration-200 group-hover:translate-x-1"
        >
          →
        </span>
      </a>

      <button
        type="button"
        onClick={() => setDismissed(true)}
        aria-label="Hide demo CTA"
        className="flex h-8 w-8 items-center justify-center rounded-full bg-white text-sm font-bold text-slate-950 shadow-md ring-1 ring-slate-200 transition hover:bg-red-50 hover:text-red-600"
      >
        ×
      </button>
    </div>
  );
}
