import { useVideoConfig } from "remotion";
import { loadFont as loadMontserrat } from "@remotion/google-fonts/Montserrat";
import { loadFont as loadInter } from "@remotion/google-fonts/Inter";

export const heading = loadMontserrat("normal", { weights: ["700", "800", "900"], subsets: ["latin"] }).fontFamily;
export const body = loadInter("normal", { weights: ["400", "500", "600", "700"], subsets: ["latin"] }).fontFamily;

export const C = {
  bg: "#15181C",
  bg2: "#1D2126",
  grid: "rgba(255,255,255,0.045)",
  emerald: "#10B981",
  emeraldDeep: "#0B7A57",
  emeraldGlow: "rgba(16,185,129,0.35)",
  gold: "#D4AF37",
  goldSoft: "rgba(212,175,55,0.18)",
  text: "#F3F3EE",
  muted: "#9AA3AD",
  danger: "#E0795E",
};

export const fmtMoney = (v: number, unit = "$") => {
  if (unit !== "$") return `${Math.round(v).toLocaleString("en-US")}${unit}`;
  if (Math.abs(v) >= 1_000_000) return `$${(v / 1_000_000).toFixed(2)}M`;
  if (Math.abs(v) >= 10_000) return `$${Math.round(v / 1000)}K`;
  return `$${Math.round(v).toLocaleString("en-US")}`;
};

export const useUnit = () => {
  const { width, height } = useVideoConfig();
  const vertical = height > width;
  return { u: Math.min(width, height) / 1080, vertical, width, height };
};
