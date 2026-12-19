/**
 * =============================================================================
 * HubMark — the ResourceBook logo mark for each commodity hub
 * =============================================================================
 *
 * Review: Gold hub asked for a coin closer to a maple-leaf bullion example:
 * reeded edge, raised rim, matte metal, a large relief leaf, arc lettering,
 * and small marks at the bottom. This is an original ResourceBook coin, not a
 * copy of any mint design.
 *
 * Every hub shares the same coin body, struck in that hub's metal:
 *   - gold: maple leaf, GOLD on the upper rim, RB at the lower rim
 *   - other hubs: their hallmark (Ag, Cu, atom, drop, flame, battery)
 *
 * Palettes stay brighter than page accents so the metal reads as metal.
 * A real coin looks the same in light and dark mode.
 *
 * Drawn on a 32 x 32 grid; `size` scales the whole thing.
 */

import type { CommodityThemeId } from "@/lib/commodity-theme";

type HubMarkProps = {
  slug: CommodityThemeId;
  /** Rendered width and height in pixels. */
  size?: number;
  className?: string;
};

type Palette = {
  shine: string;
  light: string;
  base: string;
  shade: string;
  deep: string;
};

const PALETTES: Record<CommodityThemeId, Palette> = {
  gold: { shine: "#f8ecc0", light: "#e8c98a", base: "#c9a15a", shade: "#9a7434", deep: "#6b4e22" },
  silver: { shine: "#ffffff", light: "#e2e8f0", base: "#cbd5e1", shade: "#94a3b8", deep: "#334155" },
  copper: { shine: "#ffedd5", light: "#fdba74", base: "#ea8a4c", shade: "#c2410c", deep: "#7c2d12" },
  uranium: { shine: "#f7fee7", light: "#d9f99d", base: "#a3e635", shade: "#65a30d", deep: "#365314" },
  oil: { shine: "#fde68a", light: "#d97706", base: "#b45309", shade: "#78350f", deep: "#2a1203" },
  gas: { shine: "#f0f9ff", light: "#bae6fd", base: "#7dd3fc", shade: "#0284c7", deep: "#0c4a6e" },
  "battery-metals": { shine: "#eef2ff", light: "#c7d2fe", base: "#a5b4fc", shade: "#6366f1", deep: "#312e81" },
};

const LABELS: Record<CommodityThemeId, string> = {
  gold: "ResourceBook gold coin",
  silver: "ResourceBook silver coin",
  copper: "ResourceBook copper coin",
  uranium: "ResourceBook uranium coin",
  oil: "ResourceBook oil coin",
  gas: "ResourceBook gas coin",
  "battery-metals": "ResourceBook battery metals coin",
};

const CENTER = 16;
const EDGE_RADIUS = 15.6;
const RIM_INNER = 13.15;
const FACE_RADIUS = 12.55;
const REEDS = 84;

/** Original 5-lobe maple silhouette in leaf-local units — not a mint tracing. */
const MAPLE_LEAF =
  "M-2.6 29.0 L-5.6 30.8 L-6.8 28.2 L-11.2 29.4 L-10.6 26.4 L-15.4 27.2 L-13.4 23.6 L-17.8 22.4 L-13.8 19.2 L-17.6 17.8 L-13.8 14.6 L-9.0 11.2 L-14.6 8.4 L-22.4 8.6 L-21.0 5.4 L-28.6 4.6 L-25.4 1.6 L-31.2 -1.2 L-23.6 -3.0 L-26.8 -6.4 L-20.0 -7.0 L-22.6 -10.6 L-16.8 -10.4 L-18.8 -14.0 L-13.6 -13.2 L-15.2 -17.0 L-10.4 -14.6 L-4.0 -12.0 L-6.6 -15.2 L-3.2 -17.4 L-6.0 -20.2 L-2.6 -22.0 L-4.8 -24.8 L-1.4 -26.2 L-3.0 -28.4 L0.0 -33.0 L3.0 -28.4 L1.4 -26.2 L4.8 -24.8 L2.6 -22.0 L6.0 -20.2 L3.2 -17.4 L6.6 -15.2 L4.0 -12.0 L10.4 -14.6 L15.2 -17.0 L13.6 -13.2 L18.8 -14.0 L16.8 -10.4 L22.6 -10.6 L20.0 -7.0 L26.8 -6.4 L23.6 -3.0 L31.2 -1.2 L25.4 1.6 L28.6 4.6 L21.0 5.4 L22.4 8.6 L14.6 8.4 L9.0 11.2 L13.8 14.6 L17.6 17.8 L13.8 19.2 L17.8 22.4 L13.4 23.6 L15.4 27.2 L10.6 26.4 L11.2 29.4 L6.8 28.2 L5.6 30.8 L2.6 29.0 L1.3 30.6 L1.1 30.6 L1.4 36.4 L1.7 39.6 L0.6 41.0 L-0.3 40.2 L-1.1 36.6 L-1.1 30.6 Z";

export function HubMark({ slug, size = 40, className = "" }: HubMarkProps) {
  const colors = PALETTES[slug];
  const edgeId = `hubmark-edge-${slug}`;
  const faceId = `hubmark-face-${slug}`;
  const rimId = `hubmark-rim-${slug}`;
  const leafId = `hubmark-leaf-${slug}`;
  const arcId = `hubmark-arc-${slug}`;

  return (
    <svg
      viewBox="0 0 32 32"
      width={size}
      height={size}
      role="img"
      aria-label={LABELS[slug]}
      className={`shrink-0 ${className}`}
    >
      <defs>
        <linearGradient id={edgeId} x1="0.15" y1="0" x2="0.9" y2="1">
          <stop offset="0" stopColor={colors.shine} />
          <stop offset="0.45" stopColor={colors.base} />
          <stop offset="1" stopColor={colors.deep} />
        </linearGradient>
        <radialGradient id={faceId} cx="0.38" cy="0.32" r="0.78">
          <stop offset="0" stopColor={colors.light} />
          <stop offset="0.55" stopColor={colors.base} />
          <stop offset="1" stopColor={colors.shade} />
        </radialGradient>
        <linearGradient id={rimId} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor={colors.light} />
          <stop offset="1" stopColor={colors.shade} />
        </linearGradient>
        <linearGradient id={leafId} x1="0.3" y1="0" x2="0.7" y2="1">
          <stop offset="0" stopColor={colors.shine} />
          <stop offset="1" stopColor={colors.light} />
        </linearGradient>
        <path id={arcId} d="M5.6 16 A10.4 10.4 0 0 1 26.4 16" />
      </defs>

      <circle cx={CENTER} cy={CENTER} r={EDGE_RADIUS} fill={`url(#${edgeId})`} />
      <Reeding color={colors.deep} shine={colors.shine} />

      <circle cx={CENTER} cy={CENTER} r={RIM_INNER + 0.55} fill={`url(#${rimId})`} />
      <circle cx={CENTER} cy={CENTER} r={FACE_RADIUS} fill={`url(#${faceId})`} />
      <circle
        cx={CENTER}
        cy={CENTER}
        r={FACE_RADIUS}
        fill="none"
        stroke={colors.deep}
        strokeOpacity={0.4}
        strokeWidth={0.32}
      />

      {slug === "gold" ? (
        <GoldFace colors={colors} leafFill={`url(#${leafId})`} arcId={arcId} />
      ) : (
        <g transform="translate(16 15.2) scale(1.55)">{hallmark(slug, colors.deep)}</g>
      )}
    </svg>
  );
}

function GoldFace({
  colors,
  leafFill,
  arcId,
}: {
  colors: Palette;
  leafFill: string;
  arcId: string;
}) {
  return (
    <g>
      <text
        fontSize={2.15}
        fontWeight={700}
        letterSpacing={0.42}
        fill={colors.deep}
        fontFamily="Georgia, 'Times New Roman', serif"
      >
        <textPath href={`#${arcId}`} startOffset="50%" textAnchor="middle">
          GOLD
        </textPath>
      </text>

      <g transform="translate(16 16.05) scale(0.268)">
        <g transform="translate(1.4 1.6)" opacity={0.28}>
          <path d={MAPLE_LEAF} fill={colors.deep} />
        </g>
        <path d={MAPLE_LEAF} fill={leafFill} />
        <MapleVeins color={colors.shade} />
      </g>

      <RimMarks color={colors.deep} />
    </g>
  );
}

function Reeding({ color, shine }: { color: string; shine: string }) {
  return (
    <g>
      {Array.from({ length: REEDS }, (_, i) => {
        const angle = (i / REEDS) * 2 * Math.PI;
        const [x1, y1] = polar(EDGE_RADIUS - 1.15, angle);
        const [x2, y2] = polar(EDGE_RADIUS - 0.05, angle);
        const lit = Math.cos(angle - 0.7) > 0;
        return (
          <line
            key={i}
            x1={x1}
            y1={y1}
            x2={x2}
            y2={y2}
            stroke={lit ? shine : color}
            strokeOpacity={lit ? 0.55 : 0.5}
            strokeWidth={0.26}
          />
        );
      })}
    </g>
  );
}

function MapleVeins({ color }: { color: string }) {
  return (
    <g fill="none" stroke={color} strokeOpacity={0.7} strokeWidth={1.05} strokeLinecap="round">
      <path d="M0 30 V-29" />
      <path d="M0 -1 L26 -2" />
      <path d="M0 -1 L-26 -2" />
      <path d="M0 13 L12 26" />
      <path d="M0 13 L-12 26" />
      <path d="M0 -18 L7 -23" />
      <path d="M0 -18 L-7 -23" />
      <path d="M0 -1 L14 -12" />
      <path d="M0 -1 L-14 -12" />
      <path d="M0 13 L10 19" />
      <path d="M0 13 L-10 19" />
      <path d="M0 30 C0.2 34 0.1 37.5 0 39.8" />
    </g>
  );
}

function RimMarks({ color }: { color: string }) {
  const text = {
    textAnchor: "middle" as const,
    dominantBaseline: "central" as const,
    fontSize: 2.05,
    fontWeight: 700,
    fill: color,
    fontFamily: "Georgia, 'Times New Roman', serif",
  };
  return (
    <>
      <text {...text} x={9.3} y={24.7}>
        RB
      </text>
      <text {...text} x={22.7} y={24.7}>
        RB
      </text>
    </>
  );
}

function hallmark(slug: CommodityThemeId, color: string) {
  switch (slug) {
    case "gold":
      return null;
    case "silver":
      return <ElementSymbol symbol="Ag" color={color} />;
    case "copper":
      return <ElementSymbol symbol="Cu" color={color} />;
    case "uranium":
      return (
        <g fill="none" stroke={color} strokeWidth={0.4}>
          {[0, 60, 120].map((angle) => (
            <ellipse key={angle} rx={2.6} ry={0.95} transform={`rotate(${angle})`} />
          ))}
          <circle r={0.6} fill={color} stroke="none" />
        </g>
      );
    case "oil":
      return (
        <path
          d="M0 -2.4 C0 -2.4 -1.7 -0.4 -1.7 0.7 a1.7 1.7 0 0 0 3.4 0 C1.7 -0.4 0 -2.4 0 -2.4 Z"
          fill={color}
        />
      );
    case "gas":
      return (
        <>
          <path
            d="M0.1 -2.7 C0.6 -1.6 2 -0.9 2 0.8 a2 2 0 0 1 -4 0 C-2 -0.3 -1.5 -0.9 -1 -1.3 C-1 -0.6 -0.8 -0.2 -0.5 0 C-0.6 -1.2 -0.3 -2 0.1 -2.7 Z"
            fill={color}
          />
          <path d="M0.1 -0.4 C0.5 0.2 1 0.6 1 1.2 a1 1 0 0 1 -2 0 C-1 0.6 -0.4 0.2 0.1 -0.4 Z" fill="white" fillOpacity={0.85} />
        </>
      );
    case "battery-metals":
      return (
        <g fill="none" stroke={color} strokeWidth={0.4}>
          <rect x={-2.4} y={-1.2} width={4.4} height={2.4} rx={0.4} />
          <rect x={2.05} y={-0.5} width={0.5} height={1} fill={color} stroke="none" />
          <path d="M-0.1 -0.9 L-0.9 0.15 H0 L-0.35 0.95 L0.6 -0.15 H-0.3 Z" fill={color} stroke="none" />
        </g>
      );
  }
}

function ElementSymbol({ symbol, color }: { symbol: string; color: string }) {
  return (
    <text
      textAnchor="middle"
      dominantBaseline="central"
      fontSize={3.6}
      fontWeight={700}
      fill={color}
      style={{ letterSpacing: "0.02em" }}
    >
      {symbol}
    </text>
  );
}

function polar(radius: number, angle: number): [number, number] {
  return [round(CENTER + radius * Math.cos(angle)), round(CENTER + radius * Math.sin(angle))];
}

function round(value: number) {
  return Math.round(value * 1000) / 1000;
}
