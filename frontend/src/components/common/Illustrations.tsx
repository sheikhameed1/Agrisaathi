import React from "react";

/** Clean Agrisaathi leaf emblem (inspired by natural organic warmth). */
export const LeafLogo: React.FC<{ className?: string }> = ({ className = "h-7 w-7" }) => (
  <svg viewBox="0 0 36 36" fill="none" className={className} aria-hidden="true">
    <path
      d="M7 27C7 15.5 16.5 7 29 7C29 19.5 20.5 29 9 29C7.9 29 7 28.1 7 27Z"
      fill="#1C6B37"
    />
    <path
      d="M9 27C13 21 19 16 26 11"
      stroke="#EEF6EF"
      strokeWidth="2.2"
      strokeLinecap="round"
    />
  </svg>
);

/** Friendly custom farmer + wheat hero illustration for Start screen. */
export const FarmerHeroIllustration: React.FC<{ className?: string }> = ({ className = "h-44 w-44" }) => (
  <svg viewBox="0 0 200 180" fill="none" className={className} aria-hidden="true">
    <circle cx="100" cy="96" r="70" fill="#E8F2E8" />
    {/* Wheat stalks on right */}
    <g stroke="#8A6C26" strokeWidth="2.5" strokeLinecap="round">
      <path d="M138 148C138 118 142 96 154 74" />
      <path d="M144 148C148 122 156 102 168 88" />
      <path d="M130 148C128 124 128 106 135 84" />
    </g>
    <g fill="#E4B14A">
      <ellipse cx="152" cy="78" rx="5" ry="9" transform="rotate(28 152 78)" />
      <ellipse cx="144" cy="92" rx="5" ry="8" transform="rotate(-24 144 92)" />
      <ellipse cx="163" cy="92" rx="4.5" ry="8" transform="rotate(38 163 92)" />
      <ellipse cx="134" cy="89" rx="4.5" ry="8" transform="rotate(-12 134 89)" />
      <ellipse cx="138" cy="108" rx="5" ry="8" transform="rotate(20 138 108)" />
      <ellipse cx="155" cy="106" rx="4.5" ry="8" transform="rotate(34 155 106)" />
    </g>
    {/* Farmer shoulders / kurta */}
    <path d="M44 158C44 128 60 112 86 112C112 112 126 128 126 158" fill="#F8EBD4" stroke="#8C6A45" strokeWidth="2.5" />
    <path d="M86 114V146" stroke="#D3BD9B" strokeWidth="2" />
    {/* Head */}
    <circle cx="86" cy="82" r="24" fill="#E3A876" stroke="#8C5932" strokeWidth="2" />
    {/* Turban */}
    <path d="M58 76C58 54 74 44 92 46C106 48 116 58 114 74C104 65 72 64 58 76Z" fill="#EE7422" stroke="#9E4B0B" strokeWidth="2" />
    <path d="M62 66C78 55 98 56 111 66" stroke="#FFD2AD" strokeWidth="2.5" strokeLinecap="round" />
    <path d="M60 72L52 96C56 97 62 93 64 85" fill="#DC6014" stroke="#9E4B0B" strokeWidth="1.5" />
    {/* Eyes, moustache, smile */}
    <circle cx="77" cy="81" r="2.2" fill="#2A2018" />
    <circle cx="95" cy="81" r="2.2" fill="#2A2018" />
    <path d="M75 91C80 87 84 87 86 90C88 87 92 87 97 91" stroke="#3B2B1F" strokeWidth="3.2" strokeLinecap="round" />
    <path d="M81 96C84 99 88 99 91 96" stroke="#7A3C1E" strokeWidth="2" strokeLinecap="round" />
    {/* Phone in hand */}
    <rect x="97" y="114" width="22" height="32" rx="4" fill="#324B5C" stroke="#1E2C36" strokeWidth="2" />
    <rect x="100" y="118" width="16" height="22" rx="2" fill="#6BB385" />
    <circle cx="88" cy="134" r="9" fill="#E3A876" stroke="#8C5932" strokeWidth="2" />
  </svg>
);

/** Small circular farmer avatar for the top-right profile icon. */
export const FarmerAvatar: React.FC<{ className?: string }> = ({ className = "h-10 w-10" }) => (
  <svg viewBox="0 0 48 48" fill="none" className={className} aria-hidden="true">
    <circle cx="24" cy="24" r="23" fill="#EEF6EF" stroke="#1C6B37" strokeWidth="1.5" />
    <path d="M11 43C11 33 17 29 24 29C31 29 37 33 37 43" fill="#1C6B37" />
    <circle cx="24" cy="21" r="9" fill="#E3A876" />
    <path d="M14 19C14 11 19 8 25 8C30 8 34 11 34 19C29 15 19 15 14 19Z" fill="#EE7422" />
    <circle cx="21" cy="20.5" r="1.2" fill="#2A2018" />
    <circle cx="27" cy="20.5" r="1.2" fill="#2A2018" />
    <path d="M20 25C22 23.5 26 23.5 28 25" stroke="#3B2B1F" strokeWidth="1.8" strokeLinecap="round" />
  </svg>
);

/** Isometric plot cards for Bigha setup step. */
export const PlotPuccaIcon: React.FC<{ className?: string }> = ({ className = "h-14 w-16" }) => (
  <svg viewBox="0 0 72 60" fill="none" className={className} aria-hidden="true">
    <path d="M36 10L64 25L36 42L8 25L36 10Z" fill="#8BC367" stroke="#5A8C3E" strokeWidth="2" />
    <path d="M8 25V33L36 50V42L8 25Z" fill="#A47449" />
    <path d="M64 25V33L36 50V42L64 25Z" fill="#7C5332" />
    <path d="M36 13L59 25L36 39L13 25L36 13Z" stroke="#EEF6EF" strokeWidth="1.5" strokeDasharray="3 2" />
    <path d="M10 19L10 27M36 6L36 14M62 19L62 27" stroke="#7A5633" strokeWidth="2" strokeLinecap="round" />
  </svg>
);

export const PlotKachchaIcon: React.FC<{ className?: string }> = ({ className = "h-14 w-16" }) => (
  <svg viewBox="0 0 72 60" fill="none" className={className} aria-hidden="true">
    <path d="M36 15L58 27L36 40L14 27L36 15Z" fill="#C9A26B" stroke="#8C6A3D" strokeWidth="2" />
    <path d="M36 15L47 21L25 33L14 27L36 15Z" fill="#8BC367" opacity="0.9" />
    <path d="M14 27V33L36 46V40L14 27Z" fill="#9A6D44" />
    <path d="M58 27V33L36 46V40L58 27Z" fill="#754F2E" />
  </svg>
);

export const PlotUnknownIcon: React.FC<{ className?: string }> = ({ className = "h-14 w-16" }) => (
  <svg viewBox="0 0 72 60" fill="none" className={className} aria-hidden="true">
    <path d="M36 14L58 26L36 39L14 26L36 14Z" fill="#DCEBD2" stroke="#6E9E56" strokeWidth="2" />
    <path d="M14 26V32L36 45V39L14 26Z" fill="#A9825A" />
    <path d="M58 26V32L36 45V39L58 26Z" fill="#856241" />
    <text x="36" y="33" textAnchor="middle" fill="#1C6B37" fontSize="24" fontWeight="800">?</text>
  </svg>
);

/** Subtle animated waveform bars for voice button & confirmation card. */
export const WaveformBars: React.FC<{ color?: string; active?: boolean; className?: string }> = ({
  color = "currentColor",
  active = false,
  className = "h-5",
}) => (
  <div className={`flex items-center gap-[3px] ${className}`} aria-hidden="true">
    {[0.45, 0.85, 0.6, 1, 0.55].map((h, i) => (
      <span
        key={i}
        className={active ? "wave-bar rounded-full" : "rounded-full"}
        style={{
          width: "3px",
          height: `${Math.round(h * 18)}px`,
          backgroundColor: color,
          animationDelay: active ? `${i * 0.12}s` : undefined,
        }}
      />
    ))}
  </div>
);
