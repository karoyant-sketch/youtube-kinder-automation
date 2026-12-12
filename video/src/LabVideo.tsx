import React from "react";
import {
  AbsoluteFill, Audio, Easing, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig,
} from "remotion";
import { C, body, heading, useUnit } from "./theme";
import { SceneBody } from "./Scenes";

const AVATAR_TYPES = new Set(["hook", "definition", "cta"]);

const LabBackground: React.FC = () => {
  const frame = useCurrentFrame();
  const { u } = useUnit();
  const drift = (frame * 0.15) % (60 * u);
  const glowX = 50 + Math.sin(frame / 240) * 12;
  const glowY = 45 + Math.cos(frame / 300) * 8;
  return (
    <AbsoluteFill style={{ backgroundColor: C.bg }}>
      <AbsoluteFill style={{
        backgroundImage: `linear-gradient(${C.grid} 1px, transparent 1px), linear-gradient(90deg, ${C.grid} 1px, transparent 1px)`,
        backgroundSize: `${60 * u}px ${60 * u}px`, backgroundPosition: `${drift}px ${drift}px`,
      }} />
      <AbsoluteFill style={{
        background: `radial-gradient(circle at ${glowX}% ${glowY}%, ${C.emeraldGlow} 0%, rgba(16,185,129,0.08) 28%, transparent 60%)`,
      }} />
      <AbsoluteFill style={{ background: "radial-gradient(ellipse at center, transparent 55%, rgba(0,0,0,0.55) 100%)" }} />
    </AbsoluteFill>
  );
};

const BrandBug: React.FC<{ name: string }> = ({ name }) => {
  const { u } = useUnit();
  return (
    <div style={{ position: "absolute", top: 34 * u, left: 40 * u, display: "flex", alignItems: "center", gap: 12 * u, opacity: 0.9 }}>
      <svg width={30 * u} height={30 * u} viewBox="0 0 24 24">
        <path d="M9 2h6M10 2v6L4.5 18.5A2.3 2.3 0 0 0 6.5 22h11a2.3 2.3 0 0 0 2-3.5L14 8V2" fill="none" stroke={C.emerald} strokeWidth={1.8} strokeLinecap="round" />
        <path d="M7 15h10l2 3.5a1 1 0 0 1-.9 1.5H5.9A1 1 0 0 1 5 18.5z" fill={C.gold} opacity={0.85} />
      </svg>
      <span style={{ fontFamily: heading, fontWeight: 800, fontSize: 24 * u, letterSpacing: 3 * u, color: C.text }}>
        {name.toUpperCase()}
      </span>
    </div>
  );
};

const Captions: React.FC<{ captions: any[] }> = ({ captions }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { u, vertical } = useUnit();
  const t = frame / fps;
  const cur = captions.find((c) => t >= c.start && t < c.end + 0.05);
  if (!cur) return null;
  const local = (t - cur.start) * fps;
  const pop = interpolate(local, [0, 5], [0.92, 1], { extrapolateRight: "clamp" });
  return (
    <div style={{
      position: "absolute", left: 0, right: 0, bottom: vertical ? 300 * u : 70 * u, display: "flex", justifyContent: "center",
    }}>
      <div style={{
        transform: `scale(${pop})`, maxWidth: vertical ? "86%" : "70%", textAlign: "center",
        fontFamily: body, fontWeight: 700, fontSize: (vertical ? 50 : 40) * u, lineHeight: 1.25, color: C.text,
        background: "rgba(10,12,14,0.72)", padding: `${10 * u}px ${22 * u}px`, borderRadius: 14 * u,
        borderBottom: `${3 * u}px solid ${C.emerald}`,
      }}>{cur.text}</div>
    </div>
  );
};

const POSE: Record<string, { tilt: number; scale: number; mark: string }> = {
  neutral: { tilt: 0, scale: 1, mark: "" },
  curious: { tilt: -6, scale: 1.02, mark: "?" },
  surprised: { tilt: 4, scale: 1.08, mark: "!" },
  concerned: { tilt: -3, scale: 0.98, mark: "…" },
  confident: { tilt: 3, scale: 1.04, mark: "✓" },
};

const Avatar: React.FC<{ src: string; pose: string; frames: number }> = ({ src, pose, frames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { u, vertical } = useUnit();
  const p = POSE[pose] || POSE.neutral;
  const enter = spring({ frame, fps, config: { damping: 14 } });
  const exit = interpolate(frame, [frames - 10, frames], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const bob = Math.sin(frame / 9) * 6 * u;
  const size = (vertical ? 360 : 300) * u;
  return (
    <div style={{
      position: "absolute", left: vertical ? undefined : 70 * u, right: vertical ? 60 * u : undefined,
      bottom: vertical ? 520 * u : 150 * u, width: size, height: size,
      transform: `translateY(${(1 - enter) * 300 * u + bob}px) rotate(${p.tilt * enter}deg) scale(${p.scale})`, opacity: exit,
    }}>
      <div style={{ position: "absolute", inset: -14 * u, borderRadius: "50%", background: C.emeraldGlow, filter: `blur(${18 * u}px)` }} />
      <Img src={staticFile(src)} style={{
        width: "100%", height: "100%", objectFit: "cover", borderRadius: "50%", border: `${6 * u}px solid ${C.emerald}`,
      }} />
      {p.mark ? (
        <div style={{
          position: "absolute", top: -20 * u, right: -10 * u, width: 80 * u, height: 80 * u, borderRadius: "50%",
          background: C.gold, color: C.bg, fontFamily: heading, fontWeight: 900, fontSize: 52 * u,
          display: "flex", alignItems: "center", justifyContent: "center",
          transform: `scale(${spring({ frame: frame - 8, fps, config: { damping: 9 } })})`,
        }}>{p.mark}</div>
      ) : null}
    </div>
  );
};

const SceneFrame: React.FC<{ scene: any; brand: any }> = ({ scene, brand }) => {
  const frame = useCurrentFrame();
  const n = scene.frames;
  // "camera move" between scenes: push in on enter, drift and slight pull back on exit
  const enter = interpolate(frame, [0, 14], [0, 1], { extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
  const exit = interpolate(frame, [n - 10, n], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.in(Easing.cubic) });
  const scale = 1.1 - 0.1 * enter + 0.015 * (frame / n) - 0.05 * exit;
  const x = (1 - enter) * 120 - exit * 120;
  const showAvatar = brand.avatar && AVATAR_TYPES.has(scene.type);
  return (
    <AbsoluteFill>
      <AbsoluteFill style={{ transform: `translateX(${x}px) scale(${scale})`, opacity: enter * (1 - exit), filter: `blur(${(1 - enter) * 6 + exit * 6}px)` }}>
        <SceneBody scene={scene} hasAvatar={!!showAvatar} />
      </AbsoluteFill>
      {showAvatar ? <Avatar src={brand.avatar} pose={scene.pose} frames={n} /> : null}
      {scene.audio ? <Audio src={staticFile(scene.audio)} /> : null}
      <Captions captions={scene.captions || []} />
    </AbsoluteFill>
  );
};

export const LabVideo: React.FC<any> = (props) => {
  let from = 0;
  return (
    <AbsoluteFill style={{ backgroundColor: C.bg }}>
      <LabBackground />
      {props.music ? <Audio src={staticFile(props.music)} volume={0.35} /> : null}
      {props.scenes.map((s: any) => {
        const start = from;
        from += s.frames;
        return (
          <Sequence key={s.id} from={start} durationInFrames={s.frames} name={`${s.id}-${s.type}`}>
            <SceneFrame scene={s} brand={props.brand} />
          </Sequence>
        );
      })}
      <BrandBug name={props.brand?.name || "The Money Lab"} />
    </AbsoluteFill>
  );
};
