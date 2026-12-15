// Ilustración del inicio de sesión: una persona graduada con toga, birrete y diploma. Es un
// dibujo propio en SVG (sin archivos externos ni escudo oficial) y es decorativo: el nombre de la
// universidad y del sistema están en el texto de la página.

export function IlustracionGraduacion({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 400 440" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id="ilustracion-toga" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#2a0c13" />
          <stop offset="1" stopColor="#160609" />
        </linearGradient>
        <linearGradient id="ilustracion-dorado" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#e3c766" />
          <stop offset="1" stopColor="#b88f1c" />
        </linearGradient>
      </defs>

      {/* Halo */}
      <circle cx="200" cy="236" r="176" fill="#ffffff" fillOpacity="0.05" />
      <circle cx="200" cy="236" r="150" fill="none" stroke="#c9a227" strokeOpacity="0.45" strokeWidth="1.5" />
      <circle cx="200" cy="236" r="190" fill="none" stroke="#c9a227" strokeOpacity="0.18" strokeWidth="1" strokeDasharray="2 8" />

      {/* Toga */}
      <path d="M78 440c4-92 34-146 122-154 88 8 118 62 122 154z" fill="url(#ilustracion-toga)" />
      <path d="M124 330c-10 30-14 70-14 110M276 330c10 30 14 70 14 110" stroke="#3d1520" strokeWidth="3" fill="none" />

      {/* Cuello y camisa */}
      <path d="M186 246h28v36l-14 10-14-10z" fill="#b98262" />
      <path d="M178 286l22 40 22-40-22 8z" fill="#f5efe4" />

      {/* Estola dorada */}
      <path d="M170 288l20 20-16 132h-30z" fill="url(#ilustracion-dorado)" />
      <path d="M230 288l-20 20 16 132h30z" fill="url(#ilustracion-dorado)" />

      {/* Cabeza */}
      <ellipse cx="200" cy="216" rx="34" ry="40" fill="#cf9a74" />
      <path d="M164 214c-2-30 14-48 36-48s38 18 36 48c-6-14-18-22-36-22s-30 8-36 22z" fill="#2b1813" />

      {/* Birrete */}
      <path d="M166 178v18c18 12 50 12 68 0v-18z" fill="#24090f" />
      <path d="M200 138l86 30-86 30-86-30z" fill="#1d070c" />
      <path d="M114 168l86 30 86-30" fill="none" stroke="#4a1a25" strokeWidth="2" />
      <circle cx="200" cy="168" r="4.5" fill="#e3c766" />
      <path d="M200 168l64 12v34" fill="none" stroke="#e3c766" strokeWidth="2.5" strokeLinecap="round" />
      <path d="M258 212h12l3 28h-18z" fill="url(#ilustracion-dorado)" />

      {/* Diploma */}
      <g transform="rotate(-14 200 360)">
        <rect x="140" y="348" width="120" height="24" rx="12" fill="#f7f1e3" />
        <ellipse cx="258" cy="360" rx="5" ry="12" fill="#e6dcc6" />
        <rect x="192" y="346" width="16" height="28" fill="#8a1c2e" />
        <path d="M196 374l-6 20 10-6 10 6-6-20" fill="#8a1c2e" />
      </g>
      <circle cx="152" cy="376" r="13" fill="#cf9a74" />
      <circle cx="246" cy="350" r="13" fill="#cf9a74" />

      {/* Destellos */}
      <path d="M70 120l4 10 10 4-10 4-4 10-4-10-10-4 10-4z" fill="#e3c766" fillOpacity="0.8" />
      <path d="M332 88l3 7 7 3-7 3-3 7-3-7-7-3 7-3z" fill="#e3c766" fillOpacity="0.6" />
      <path d="M344 300l2.5 6 6 2.5-6 2.5-2.5 6-2.5-6-6-2.5 6-2.5z" fill="#ffffff" fillOpacity="0.5" />
    </svg>
  );
}
