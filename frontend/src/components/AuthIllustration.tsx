import { ShieldCheck, Zap } from 'lucide-react'

export function AuthShell({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <div className="min-h-screen grid lg:grid-cols-12 bg-[#F8FAFC]">
      {/* Left SaaS Brand & Smart Grid Illustration Panel */}
      <div className="hidden lg:flex lg:col-span-6 xl:col-span-7 flex-col justify-between bg-gradient-to-br from-[#111827] via-[#172554] to-[#0F172A] text-white p-12 relative overflow-hidden">
        {/* Subtle grid & radial accent */}
        <div
          className="absolute inset-0 opacity-20 pointer-events-none"
          style={{
            backgroundImage:
              'radial-gradient(circle at 18% 22%, #2563EB 0%, transparent 45%), radial-gradient(circle at 82% 78%, #7C3AED 0%, transparent 42%)',
          }}
        />
        <div
          className="absolute inset-0 opacity-[0.06] pointer-events-none"
          style={{
            backgroundImage:
              'linear-gradient(to right, #94A3B8 1px, transparent 1px), linear-gradient(to bottom, #94A3B8 1px, transparent 1px)',
            backgroundSize: '42px 42px',
          }}
        />

        {/* Top Brand */}
        <div className="relative z-10 flex items-center gap-3">
          <div className="h-11 w-11 rounded-2xl bg-[#2563EB] flex items-center justify-center shadow-lg shadow-blue-950/50">
            <Zap className="h-6 w-6 text-white" />
          </div>
          <div>
            <div className="font-bold text-xl tracking-tight text-white">TransformerGuard AI</div>
            <div className="text-xs font-medium text-blue-200 tracking-wide">
              AI-Powered Predictive Maintenance Platform
            </div>
          </div>
        </div>

        {/* Center Hero + Custom Smart Grid SVG Illustration */}
        <div className="relative z-10 max-w-xl my-auto space-y-6">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/10 border border-white/15 px-3 py-1 text-xs font-medium text-blue-100 mb-4">
              <ShieldCheck className="h-3.5 w-3.5 text-blue-300" />
              Enterprise Grid Asset Intelligence
            </span>
            <h1 className="text-4xl font-bold leading-tight tracking-tight text-white">
              Predict Failures. Prevent Outages. Power Reliability.
            </h1>
            <p className="text-slate-300 text-sm leading-relaxed mt-3">
              Monitor distribution transformer health in real time, forecast thermal &amp; load-driven
              failure risks with explainable Machine Learning, and dispatch preventive maintenance before breakdowns occur.
            </p>
          </div>

          {/* Custom Smart Grid & Transformer Telemetry SVG Illustration */}
          <div className="rounded-2xl bg-white/[0.04] border border-white/10 p-5 backdrop-blur-sm">
            <svg viewBox="0 0 520 200" className="w-full h-auto" role="img" aria-label="Smart grid predictive telemetry illustration">
              <defs>
                <linearGradient id="tgLineGrad" x1="0" y1="0" x2="1" y2="0">
                  <stop offset="0%" stopColor="#60A5FA" />
                  <stop offset="55%" stopColor="#2563EB" />
                  <stop offset="100%" stopColor="#7C3AED" />
                </linearGradient>
                <linearGradient id="tgAreaGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#2563EB" stopOpacity="0.35" />
                  <stop offset="100%" stopColor="#2563EB" stopOpacity="0" />
                </linearGradient>
              </defs>

              {/* Left Substation Transformer Icon Node */}
              <rect x="16" y="34" width="128" height="132" rx="14" fill="#0F172A" stroke="#334155" strokeWidth="1.5" />
              <text x="30" y="56" fill="#94A3B8" fontSize="10" fontWeight="600">SUBSTATION NODE</text>
              {/* Transformer coils */}
              <rect x="44" y="72" width="72" height="52" rx="8" fill="#1E293B" stroke="#2563EB" strokeWidth="1.5" />
              <line x1="60" y1="64" x2="60" y2="72" stroke="#60A5FA" strokeWidth="2.5" strokeLinecap="round" />
              <line x1="80" y1="64" x2="80" y2="72" stroke="#60A5FA" strokeWidth="2.5" strokeLinecap="round" />
              <line x1="100" y1="64" x2="100" y2="72" stroke="#60A5FA" strokeWidth="2.5" strokeLinecap="round" />
              <path d="M68 86 L62 98 L72 98 L66 110" fill="none" stroke="#60A5FA" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
              <circle cx="94" cy="98" r="10" fill="none" stroke="#16A34A" strokeWidth="2" />
              <path d="M89 98 L93 102 L100 94" fill="none" stroke="#16A34A" strokeWidth="2" strokeLinecap="round" />
              <text x="30" y="148" fill="#E2E8F0" fontSize="11" fontWeight="700">11kV / 415V Unit</text>

              {/* Transmission Flow Connector */}
              <path d="M144 100 L194 100" stroke="#38BDF8" strokeWidth="2" strokeDasharray="4 4" />
              <circle cx="169" cy="100" r="4" fill="#60A5FA" />

              {/* Right Live Predictive Analytics Panel */}
              <rect x="194" y="20" width="310" height="160" rx="14" fill="#0F172A" stroke="#334155" strokeWidth="1.5" />
              <text x="212" y="42" fill="#93C5FD" fontSize="10" fontWeight="600">PREDICTIVE LOAD &amp; RISK TELEMETRY</text>

              {/* Grid lines */}
              <line x1="212" y1="65" x2="486" y2="65" stroke="#1E293B" strokeWidth="1" />
              <line x1="212" y1="95" x2="486" y2="95" stroke="#1E293B" strokeWidth="1" />
              <line x1="212" y1="125" x2="486" y2="125" stroke="#1E293B" strokeWidth="1" />

              {/* Area & Curve */}
              <path
                d="M212 124 C245 118, 268 106, 298 110 C332 114, 355 80, 392 78 C428 76, 452 60, 486 52 L486 140 L212 140 Z"
                fill="url(#tgAreaGrad)"
              />
              <path
                d="M212 124 C245 118, 268 106, 298 110 C332 114, 355 80, 392 78 C428 76, 452 60, 486 52"
                fill="none"
                stroke="url(#tgLineGrad)"
                strokeWidth="2.5"
                strokeLinecap="round"
              />
              <circle cx="392" cy="78" r="4.5" fill="#7C3AED" stroke="#FFFFFF" strokeWidth="1.5" />
              <circle cx="486" cy="52" r="4.5" fill="#DC2626" stroke="#FFFFFF" strokeWidth="1.5" />

              {/* Status Pills inside SVG */}
              <rect x="212" y="148" width="84" height="20" rx="6" fill="#16A34A" fillOpacity="0.18" />
              <text x="224" y="161" fill="#4ADE80" fontSize="9.5" fontWeight="600">LOW: 0–39</text>

              <rect x="304" y="148" width="88" height="20" rx="6" fill="#7C3AED" fillOpacity="0.22" />
              <text x="314" y="161" fill="#C4B5FD" fontSize="9.5" fontWeight="600">MED: 40–69</text>

              <rect x="400" y="148" width="86" height="20" rx="6" fill="#DC2626" fillOpacity="0.22" />
              <text x="410" y="161" fill="#FCA5A5" fontSize="9.5" fontWeight="600">HIGH: 70+</text>
            </svg>
          </div>
        </div>

        {/* Footer */}
        <div className="relative z-10 flex items-center justify-between text-xs text-slate-400">
          <span>TransformerGuard AI • Utility Operations Suite</span>
          <span>Secure Role-Based Access</span>
        </div>
      </div>

      {/* Right Auth Form Column */}
      <div className="lg:col-span-6 xl:col-span-5 flex items-center justify-center p-5 sm:p-10">
        <div className="w-full max-w-md">{children}</div>
      </div>
    </div>
  )
}
