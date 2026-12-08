interface Props {
  onGetStarted: () => void;
}

export function HeroBanner({ onGetStarted }: Props) {
  return (
    <section className="relative overflow-hidden bg-[#4E0401] text-[#FEFBF3]">
      {/* Subtle geometric chart & grid lines */}
      <svg
        aria-hidden="true"
        className="absolute inset-0 w-full h-full opacity-20 pointer-events-none"
        viewBox="0 0 1200 400"
        preserveAspectRatio="none"
      >
        <defs>
          <pattern id="hero-grid" width="48" height="48" patternUnits="userSpaceOnUse">
            <path d="M 48 0 L 0 0 0 48" fill="none" stroke="#FEFBF3" strokeWidth="0.6" strokeOpacity="0.25" />
          </pattern>
        </defs>
        <rect width="1200" height="400" fill="url(#hero-grid)" />
        <line x1="95" y1="55" x2="95" y2="345" stroke="#FEFBF3" strokeWidth="1" strokeOpacity="0.4" />
        <line x1="95" y1="345" x2="1120" y2="345" stroke="#FEFBF3" strokeWidth="1" strokeOpacity="0.4" />
        <polyline
          fill="none"
          stroke="#E88C2B"
          strokeWidth="2.2"
          points="95,295 235,260 365,275 515,200 665,220 825,145 975,165 1120,95"
        />
        <polyline
          fill="none"
          stroke="#FEFBF3"
          strokeWidth="1.3"
          strokeOpacity="0.5"
          points="95,320 235,300 365,240 515,260 665,185 825,205 975,120 1120,140"
        />
      </svg>

      <div className="relative max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-16 sm:py-24 text-center space-y-5">
        <h1 className="text-4xl sm:text-5xl md:text-6xl font-bold tracking-tight text-[#FEFBF3]">
          SheetPulse Audit Agent
        </h1>
        <p className="text-base sm:text-xl font-medium text-[#FEFBF3]/90 max-w-2xl mx-auto">
          Automated Spreadsheet Auditing. Let the Agent Do the Math.
        </p>
        <div className="pt-2">
          <button
            type="button"
            onClick={onGetStarted}
            className="inline-flex items-center justify-center px-8 py-3 rounded-sm bg-[#E88C2B] hover:bg-[#d87e20] text-[#FEFBF3] text-sm font-semibold tracking-wide shadow-md transition-colors"
          >
            Get Started
          </button>
        </div>
      </div>
    </section>
  );
}
