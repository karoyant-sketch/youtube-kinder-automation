import React from "react";
import { Composition } from "remotion";
import { LabVideo } from "./LabVideo";

const sample = {
  fps: 30,
  brand: { name: "The Money Lab", avatar: null },
  music: null,
  scenes: [
    { id: "s1", type: "hook", onScreen: { headline: "$24K beats $72K?", sub: "A hypothetical experiment" }, pose: "curious", audio: null, frames: 120, captions: [{ text: "Two people invest the same amount.", start: 0.2, end: 3.8 }] },
    { id: "s2", type: "compound", onScreen: { label: "Hypothetical growth, 7% a year", annual_rate: 0.07, years: 40, start_age: 25, series: [{ label: "Alex", monthly: 200, start: 0, stop: 10 }, { label: "Jordan", monthly: 200, start: 10, stop: 40 }] }, audio: null, frames: 180, captions: [] },
  ],
};

const calc = ({ props }: any) => ({
  durationInFrames: Math.max(30, props.scenes.reduce((a: number, s: any) => a + s.frames, 0)),
  fps: props.fps || 30,
});

export const RemotionRoot: React.FC = () => (
  <>
    <Composition id="Main" component={LabVideo as any} width={1920} height={1080} fps={30}
      durationInFrames={300} defaultProps={sample as any} calculateMetadata={calc as any} />
    <Composition id="Short" component={LabVideo as any} width={1080} height={1920} fps={30}
      durationInFrames={300} defaultProps={sample as any} calculateMetadata={calc as any} />
  </>
);
