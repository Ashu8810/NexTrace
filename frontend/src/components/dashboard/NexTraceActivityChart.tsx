export function NexTraceActivityChart() {
  // Monthly data matching the 8 bars in screenshot (Jan -> Aug)
  const months = [
    { label: 'Jan', verifiedHeight: 48, totalHeight: 78 },
    { label: 'Feb', verifiedHeight: 52, totalHeight: 88 },
    { label: 'Mar', verifiedHeight: 44, totalHeight: 70 },
    { label: 'Apr', verifiedHeight: 56, totalHeight: 82 },
    { label: 'May', verifiedHeight: 65, totalHeight: 96 },
    { label: 'Jun', verifiedHeight: 72, totalHeight: 104 },
    { label: 'Jul', verifiedHeight: 42, totalHeight: 76 },
    { label: 'Aug', verifiedHeight: 58, totalHeight: 72 },
  ]

  return (
    <div className="bg-white dark:bg-[#181820] rounded-3xl p-6 shadow-sm border border-slate-100 dark:border-white/10 flex flex-col justify-between h-full">
      {/* Top Header */}
      <div>
        <div className="flex items-center justify-between mb-1">
          <h3 className="text-base sm:text-lg font-bold text-slate-900 dark:text-white tracking-tight">
            Network Intelligence
          </h3>
          <div className="flex items-center gap-1.5 text-xs text-slate-400">
            <span className="w-2 h-2 rounded-full bg-blue-500"></span>
            <span className="text-[11px] font-semibold text-slate-600 dark:text-slate-300">Verified</span>
            <span className="w-2 h-2 rounded-full bg-black dark:bg-slate-200 ml-1.5"></span>
            <span className="text-[11px] font-semibold text-slate-600 dark:text-slate-300">Signals</span>
          </div>
        </div>
        <p className="text-xs text-slate-400 mb-6">
          Intelligence observations and verified entity discovery over time
        </p>
      </div>

      {/* Stacked Bar Chart with SVG Pattern & Smooth Pills */}
      <div className="relative w-full h-56 flex flex-col justify-end">
        {/* SVG Definition for diagonal stripes */}
        <svg className="absolute w-0 h-0">
          <defs>
            <pattern
              id="diagonalStripes"
              width="6"
              height="6"
              patternTransform="rotate(45 0 0)"
              patternUnits="userSpaceOnUse"
            >
              <line
                x1="0"
                y1="0"
                x2="0"
                y2="6"
                stroke="#ff5a27"
                strokeWidth="3"
              />
              <line
                x1="3"
                y1="0"
                x2="3"
                y2="6"
                stroke="#ffe6db"
                strokeWidth="3"
              />
            </pattern>
          </defs>
        </svg>

        {/* Y Axis Guide Lines */}
        <div className="absolute inset-0 flex flex-col justify-between pointer-events-none text-[10px] text-slate-400 font-medium">
          <div className="border-b border-dashed border-slate-200/80 dark:border-white/10 pb-1">50k</div>
          <div className="border-b border-dashed border-slate-200/80 dark:border-white/10 pb-1">40k</div>
          <div className="border-b border-dashed border-slate-200/80 dark:border-white/10 pb-1">30k</div>
          <div className="border-b border-dashed border-slate-200/80 dark:border-white/10 pb-1">20k</div>
          <div className="border-b border-dashed border-slate-200/80 dark:border-white/10 pb-1">10k</div>
          <div className="pb-1 text-slate-400">00</div>
        </div>

        {/* 8 Stacked Bars */}
        <div className="grid grid-cols-8 gap-2 sm:gap-3.5 items-end h-44 pl-6 relative z-10">
          {months.map((m) => {
            const bottomBlackHeight = m.verifiedHeight
            const topOrangeHeight = m.totalHeight - m.verifiedHeight

            return (
              <div
                key={m.label}
                className="flex flex-col items-center group cursor-pointer"
              >
                {/* The Bar Capsule */}
                <div className="w-5 sm:w-6.5 rounded-full overflow-hidden flex flex-col-reverse shadow-xs transition-transform group-hover:scale-105 duration-200">
                  {/* Bottom Solid Black Pillar */}
                  <div
                    className="w-full bg-[#18181b] dark:bg-slate-200 transition-all duration-300"
                    style={{ height: `${bottomBlackHeight}px` }}
                  />

                  {/* Top Diagonal-striped Vibrant Orange Pillar */}
                  <div
                    className="w-full border-t border-white/20 transition-all duration-300 relative"
                    style={{
                      height: `${topOrangeHeight}px`,
                      backgroundImage:
                        'repeating-linear-gradient(45deg, #ff5a27, #ff5a27 3px, #ff845a 3px, #ff845a 6px)',
                    }}
                  />
                </div>

                {/* Month Label */}
                <span className="text-[11px] font-bold text-slate-500 dark:text-slate-400 mt-3 group-hover:text-slate-900 dark:group-hover:text-white transition-colors">
                  {m.label}
                </span>
              </div>
            )
          })}
        </div>
      </div>

      {/* Summary Footer */}
      <div className="mt-4 pt-4 border-t border-slate-100 dark:border-white/10 flex items-center justify-between text-xs">
        <div>
          <span className="text-slate-400 block text-[10px]">Net Discoveries</span>
          <span className="font-extrabold text-slate-800 dark:text-white text-sm">34,820 entities</span>
        </div>
        <div className="flex items-center gap-1 text-emerald-600 dark:text-emerald-400 font-semibold bg-emerald-50 dark:bg-emerald-500/15 px-2.5 py-1 rounded-full border border-emerald-100 dark:border-emerald-500/30">
          <span>+18.4%</span>
          <span className="text-[10px] text-emerald-500 dark:text-emerald-300 font-normal">pace</span>
        </div>
      </div>
    </div>
  )
}
