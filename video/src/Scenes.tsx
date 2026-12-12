import React from "react";
import { AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { C, body, fmtMoney, heading, useUnit } from "./theme";

const useIn = (delay = 0, damping = 15) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return spring({ frame: frame - delay, fps, config: { damping } });
};

const Stage: React.FC<{ children: React.ReactNode; hasAvatar?: boolean }> = ({ children, hasAvatar }) => {
  const { u, vertical } = useUnit();
  return (
    <AbsoluteFill style={{
      padding: vertical ? `${260 * u}px ${70 * u}px ${620 * u}px` : `${130 * u}px ${170 * u}px ${190 * u}px ${hasAvatar ? 470 * u : 170 * u}px`,
      display: "flex", flexDirection: "column", justifyContent: "center", color: C.text, fontFamily: body,
    }}>{children}</AbsoluteFill>
  );
};

const H: React.FC<{ children: React.ReactNode; size?: number; color?: string; delay?: number }> = ({ children, size = 72, color = C.text, delay = 0 }) => {
  const { u } = useUnit();
  const s = useIn(delay);
  return (
    <div style={{ fontFamily: heading, fontWeight: 900, fontSize: size * u, lineHeight: 1.08, color,
      transform: `translateY(${(1 - s) * 40 * u}px)`, opacity: s }}>{children}</div>
  );
};

const Chip: React.FC<{ text: string }> = ({ text }) => {
  const { u } = useUnit();
  if (!text) return null;
  return (
    <div style={{ alignSelf: "flex-start", marginTop: 26 * u, fontSize: 24 * u, fontWeight: 600, color: C.gold,
      border: `${2 * u}px solid ${C.gold}`, borderRadius: 999, padding: `${6 * u}px ${18 * u}px`, background: C.goldSoft }}>
      {text}
    </div>
  );
};

const Hook: React.FC<any> = ({ o, hasAvatar }) => {
  const { u } = useUnit();
  const line = useIn(18);
  return (
    <Stage hasAvatar={hasAvatar}>
      <H size={110}>{o.headline}</H>
      <div style={{ height: 8 * u, width: `${line * 60}%`, background: C.gold, borderRadius: 4 * u, margin: `${26 * u}px 0` }} />
      <H size={46} color={C.muted} delay={10}>{o.sub}</H>
    </Stage>
  );
};

const Title: React.FC<any> = ({ o }) => {
  const { u } = useUnit();
  return (
    <Stage>
      <H size={34} color={C.emerald}>{(o.kicker || "").toUpperCase()}</H>
      <div style={{ height: 18 * u }} />
      <H size={96} delay={6}>{o.title}</H>
    </Stage>
  );
};

const Bullets: React.FC<any> = ({ o, hasAvatar }) => {
  const { u } = useUnit();
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const items: string[] = o.items || [];
  return (
    <Stage hasAvatar={hasAvatar}>
      <H size={items.length ? 64 : 96}>{o.heading}</H>
      <div style={{ height: 36 * u }} />
      {items.map((it, i) => {
        const s = spring({ frame: frame - 14 - i * 12, fps, config: { damping: 16 } });
        return (
          <div key={i} style={{ display: "flex", alignItems: "center", gap: 22 * u, margin: `${12 * u}px 0`,
            opacity: s, transform: `translateX(${(1 - s) * 60 * u}px)` }}>
            <div style={{ width: 22 * u, height: 22 * u, borderRadius: "50%", background: C.emerald, boxShadow: `0 0 ${18 * u}px ${C.emerald}` }} />
            <div style={{ fontSize: 46 * u, fontWeight: 600 }}>{it}</div>
          </div>
        );
      })}
    </Stage>
  );
};

const Stat: React.FC<any> = ({ o }) => {
  const { u } = useUnit();
  const frame = useCurrentFrame();
  const m = String(o.value || "").match(/^([^\d-]*)(-?[\d,.]+)(.*)$/);
  let shown = o.value;
  if (m) {
    const target = parseFloat(m[2].replace(/,/g, ""));
    const dec = (m[2].split(".")[1] || "").length;
    const v = interpolate(frame, [6, 40], [0, target], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    shown = `${m[1]}${v.toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec })}${m[3]}`;
  }
  return (
    <Stage>
      <div style={{ fontFamily: heading, fontWeight: 900, fontSize: 230 * u, color: C.gold, lineHeight: 1,
        textShadow: `0 0 ${50 * u}px rgba(212,175,55,0.35)` }}>{shown}</div>
      <div style={{ height: 20 * u }} />
      <H size={52} delay={10}>{o.label}</H>
      <Chip text={o.source_label} />
    </Stage>
  );
};

function balances(o: any) {
  const r = (o.annual_rate ?? 0.07) / 12;
  const years = o.years ?? 30;
  const series = (o.series && o.series.length ? o.series : [{ label: "", monthly: o.monthly ?? 100, start: 0, stop: years }]);
  return series.map((s: any) => {
    let bal = 0;
    const path = [0];
    for (let m = 0; m < years * 12; m++) {
      bal *= 1 + r;
      if (m >= (s.start ?? 0) * 12 && m < (s.stop ?? years) * 12) bal += s.monthly ?? 0;
      if ((m + 1) % 12 === 0) path.push(bal);
    }
    return { label: s.label, path };
  });
}

const Compound: React.FC<any> = ({ o }) => {
  const { u, vertical } = useUnit();
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const data = balances(o);
  const years = o.years ?? 30;
  const maxV = Math.max(...data.flatMap((d: any) => d.path)) * 1.08 || 1;
  const W = (vertical ? 940 : 1500) * u, Hh = (vertical ? 760 : 600) * u;
  const progress = interpolate(frame, [10, Math.max(40, durationInFrames * 0.75)], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const colors = [C.emerald, C.gold, "#7DD3FC"];
  const x = (i: number) => (i / years) * W;
  const y = (v: number) => Hh - (v / maxV) * Hh;
  const startAge = o.start_age;
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => Math.round(t * years));
  return (
    <Stage>
      <H size={46}>{o.label}</H>
      <div style={{ height: 30 * u }} />
      <svg width={W + 140 * u} height={Hh + 70 * u} style={{ overflow: "visible" }}>
        <g transform={`translate(${110 * u},10)`}>
          {[0.25, 0.5, 0.75, 1].map((t) => (
            <g key={t}>
              <line x1={0} x2={W} y1={y(maxV * t / 1.08)} y2={y(maxV * t / 1.08)} stroke="rgba(255,255,255,0.08)" />
              <text x={-16 * u} y={y(maxV * t / 1.08) + 8 * u} fill={C.muted} fontSize={22 * u} textAnchor="end" fontFamily={body}>{fmtMoney(maxV * t / 1.08)}</text>
            </g>
          ))}
          <line x1={0} x2={W} y1={Hh} y2={Hh} stroke="rgba(255,255,255,0.25)" />
          {ticks.map((t) => (
            <text key={t} x={x(t)} y={Hh + 40 * u} fill={C.muted} fontSize={22 * u} textAnchor="middle" fontFamily={body}>
              {startAge != null ? `Age ${startAge + t}` : `Year ${t}`}
            </text>
          ))}
          {data.map((d: any, k: number) => {
            const pts = d.path.map((v: number, i: number) => `${x(i)},${y(v)}`).join(" ");
            const len = 4 * (W + Hh);
            const idx = Math.min(d.path.length - 1, Math.floor(progress * (d.path.length - 1)));
            return (
              <g key={k}>
                <polyline points={pts} fill="none" stroke={colors[k % 3]} strokeWidth={7 * u} strokeLinejoin="round"
                  strokeDasharray={len} strokeDashoffset={len * (1 - progress)} style={{ filter: `drop-shadow(0 0 ${10 * u}px ${colors[k % 3]})` }} />
                <circle cx={x(idx)} cy={y(d.path[idx])} r={11 * u} fill={colors[k % 3]} />
                <text x={x(idx) + 18 * u} y={y(d.path[idx]) - 16 * u} fill={colors[k % 3]} fontSize={30 * u} fontWeight={800} fontFamily={heading}>
                  {d.label ? `${d.label} ` : ""}{fmtMoney(d.path[idx])}
                </text>
              </g>
            );
          })}
        </g>
      </svg>
      <Chip text="Hypothetical illustration, not a forecast" />
    </Stage>
  );
};

const Card: React.FC<{ side: any; from: number; accent: string }> = ({ side, from, accent }) => {
  const { u } = useUnit();
  const s = useIn(from === -1 ? 4 : 12);
  return (
    <div style={{ flex: 1, background: C.bg2, borderRadius: 26 * u, padding: 44 * u, border: `${3 * u}px solid ${accent}`,
      boxShadow: `0 0 ${40 * u}px rgba(0,0,0,0.4)`, transform: `translateX(${from * (1 - s) * 200 * u}px)`, opacity: s }}>
      <div style={{ fontFamily: heading, fontWeight: 900, fontSize: 56 * u, color: accent }}>{side?.title}</div>
      <div style={{ height: 20 * u }} />
      {(side?.points || []).map((p: string, i: number) => (
        <div key={i} style={{ fontSize: 38 * u, margin: `${12 * u}px 0`, fontWeight: 500 }}>• {p}</div>
      ))}
    </div>
  );
};

const Comparison: React.FC<any> = ({ o }) => {
  const { u, vertical } = useUnit();
  const vs = useIn(20, 9);
  return (
    <Stage>
      <div style={{ display: "flex", flexDirection: vertical ? "column" : "row", gap: 60 * u, alignItems: "stretch", position: "relative" }}>
        <Card side={o.left} from={-1} accent={C.emerald} />
        <Card side={o.right} from={1} accent={C.gold} />
        <div style={{ position: "absolute", left: "50%", top: "50%", transform: `translate(-50%,-50%) scale(${vs})`,
          width: 110 * u, height: 110 * u, borderRadius: "50%", background: C.bg, border: `${4 * u}px solid ${C.text}`,
          display: "flex", alignItems: "center", justifyContent: "center", fontFamily: heading, fontWeight: 900, fontSize: 40 * u }}>VS</div>
      </div>
    </Stage>
  );
};

const Steps: React.FC<any> = ({ o }) => {
  const { u } = useUnit();
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const steps: string[] = o.steps || [];
  const gap = Math.max(12, Math.floor((durationInFrames * 0.7) / Math.max(steps.length, 1)));
  return (
    <Stage>
      <H size={62}>{o.heading}</H>
      <div style={{ height: 40 * u }} />
      {steps.map((st, i) => {
        const s = spring({ frame: frame - 10 - i * gap, fps, config: { damping: 15 } });
        return (
          <div key={i} style={{ display: "flex", alignItems: "center", gap: 28 * u, margin: `${14 * u}px 0`, opacity: 0.25 + 0.75 * s }}>
            <div style={{ width: 72 * u, height: 72 * u, borderRadius: 18 * u, background: s > 0.5 ? C.emerald : C.bg2,
              color: C.bg, display: "flex", alignItems: "center", justifyContent: "center",
              fontFamily: heading, fontWeight: 900, fontSize: 38 * u, transform: `scale(${0.8 + 0.2 * s})` }}>{i + 1}</div>
            <div style={{ fontSize: 44 * u, fontWeight: 600 }}>{st}</div>
          </div>
        );
      })}
    </Stage>
  );
};

const Definition: React.FC<any> = ({ o, hasAvatar }) => {
  const { u } = useUnit();
  const s = useIn(4);
  return (
    <Stage hasAvatar={hasAvatar}>
      <div style={{ background: C.bg2, borderLeft: `${10 * u}px solid ${C.emerald}`, borderRadius: 22 * u, padding: `${48 * u}px ${56 * u}px`,
        transform: `scale(${0.94 + 0.06 * s})`, opacity: s }}>
        <div style={{ fontSize: 26 * u, letterSpacing: 4 * u, color: C.emerald, fontWeight: 700 }}>LAB DEFINITION</div>
        <div style={{ height: 14 * u }} />
        <div style={{ fontFamily: heading, fontWeight: 900, fontSize: 84 * u }}>{o.term}</div>
        {o.meaning ? <div style={{ fontSize: 44 * u, marginTop: 20 * u, color: C.muted, lineHeight: 1.3 }}>{o.meaning}</div> : null}
      </div>
    </Stage>
  );
};

const Bars: React.FC<any> = ({ o }) => {
  const { u } = useUnit();
  const frame = useCurrentFrame();
  const items: any[] = o.items || [];
  const max = Math.max(...items.map((i) => Math.abs(i.value)), 1);
  const colors = [C.emerald, C.gold, "#7DD3FC", "#C4B5FD"];
  return (
    <Stage>
      <H size={58}>{o.heading}</H>
      <div style={{ height: 40 * u }} />
      {items.map((it, i) => {
        const p = interpolate(frame, [12 + i * 8, 50 + i * 8], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        return (
          <div key={i} style={{ margin: `${18 * u}px 0` }}>
            <div style={{ fontSize: 34 * u, fontWeight: 600, marginBottom: 10 * u }}>{it.label}</div>
            <div style={{ display: "flex", alignItems: "center", gap: 22 * u }}>
              <div style={{ height: 64 * u, width: `${(Math.abs(it.value) / max) * 70 * p}%`, background: colors[i % 4], borderRadius: 12 * u,
                boxShadow: `0 0 ${20 * u}px ${colors[i % 4]}55` }} />
              <div style={{ fontFamily: heading, fontWeight: 900, fontSize: 46 * u, color: colors[i % 4] }}>{fmtMoney(it.value * p, o.unit || "$")}</div>
            </div>
          </div>
        );
      })}
      <Chip text={o.source_label} />
    </Stage>
  );
};

const Broll: React.FC<any> = ({ o, scene }) => {
  const { u } = useUnit();
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const z = interpolate(frame, [0, durationInFrames], [1.05, 1.18]);
  return (
    <AbsoluteFill>
      {scene.image ? <Img src={staticFile(scene.image)} style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${z})` }} /> : null}
      <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(21,24,28,0.35), rgba(21,24,28,0.85))" }} />
      <Stage><H size={80}>{o.caption}</H></Stage>
      {scene.imageCredit ? <div style={{ position: "absolute", right: 30 * u, top: 34 * u, fontSize: 18 * u, color: C.muted }}>{scene.imageCredit}</div> : null}
    </AbsoluteFill>
  );
};

const Cta: React.FC<any> = ({ o, hasAvatar }) => {
  const { u } = useUnit();
  const s = useIn(14, 10);
  return (
    <Stage hasAvatar={hasAvatar}>
      <H size={84}>{o.line}</H>
      <div style={{ height: 40 * u }} />
      <div style={{ alignSelf: "flex-start", transform: `scale(${s})`, background: C.emerald, color: C.bg, fontFamily: heading,
        fontWeight: 900, fontSize: 40 * u, padding: `${20 * u}px ${44 * u}px`, borderRadius: 999, boxShadow: `0 0 ${40 * u}px ${C.emeraldGlow}` }}>
        SUBSCRIBE · THE MONEY LAB
      </div>
    </Stage>
  );
};

export const SceneBody: React.FC<{ scene: any; hasAvatar: boolean }> = ({ scene, hasAvatar }) => {
  const o = scene.onScreen || {};
  switch (scene.type) {
    case "hook": return <Hook o={o} hasAvatar={hasAvatar} />;
    case "title": return <Title o={o} />;
    case "stat": return <Stat o={o} />;
    case "compound": return <Compound o={o} />;
    case "comparison": return <Comparison o={o} />;
    case "steps": return <Steps o={o} />;
    case "definition": return <Definition o={o} hasAvatar={hasAvatar} />;
    case "bars": return <Bars o={o} />;
    case "broll": return <Broll o={o} scene={scene} />;
    case "cta": return <Cta o={o} hasAvatar={hasAvatar} />;
    default: return <Bullets o={o} hasAvatar={hasAvatar} />;
  }
};
