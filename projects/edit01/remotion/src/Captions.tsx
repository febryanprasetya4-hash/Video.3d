import type { Caption } from "@remotion/captions";
import { useMemo } from "react";
import {
  AbsoluteFill,
  Easing,
  interpolate,
  Sequence,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import captionsJson from "../public/captions.json";
import { FONT } from "./fonts";
import { CALLOUT_WINDOWS, f, YELLOW } from "./timeline";

type Page = { startMs: number; endMs: number; words: Caption[] };

const MAX_WORDS = 3;
const MAX_CHARS = 16;

// Group words into short punchy pages: break on punctuation, pauses, length.
const buildPages = (caps: Caption[]): Page[] => {
  const pages: Page[] = [];
  let cur: Caption[] = [];
  const push = () => {
    if (cur.length) {
      pages.push({ startMs: cur[0].startMs, endMs: cur[cur.length - 1].endMs, words: cur });
    }
    cur = [];
  };
  caps.forEach((c, i) => {
    const prev = cur[cur.length - 1];
    const chars = cur.reduce((n, w) => n + w.text.trim().length, 0) + c.text.trim().length;
    if (cur.length && (cur.length >= MAX_WORDS || chars > MAX_CHARS || c.startMs - prev.endMs > 300)) {
      push();
    }
    cur.push(c);
    const next = caps[i + 1];
    if (/[,.!?]$/.test(c.text.trim()) || !next) {
      push();
    }
  });
  return pages;
};

const inCallout = (ms: number) =>
  CALLOUT_WINDOWS.some(([a, b]) => ms >= a * 1000 && ms < b * 1000);

const Word: React.FC<{ w: Caption; pageStartMs: number }> = ({ w, pageStartMs }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const nowMs = pageStartMs + (frame / fps) * 1000;
  const startF = ((w.startMs - pageStartMs) / 1000) * fps;
  const pop = spring({ frame: frame - startF, fps, config: { damping: 14, stiffness: 260, mass: 0.6 } });
  const k = interpolate(nowMs, [w.startMs - 20, w.startMs + 90, w.endMs + 60, w.endMs + 160], [0, 1, 1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });
  const active = k > 0.5;
  const shown = frame >= startF;
  const text = w.text.trim().toUpperCase();
  return (
    <span
      style={{
        display: "inline-block",
        position: "relative",
        margin: "0 20px",
        opacity: shown ? interpolate(pop, [0, 0.4], [0, 1], { extrapolateRight: "clamp" }) : 0,
        scale: String(interpolate(pop, [0, 1], [0.55, 1]) * (1 + 0.08 * k)),
        translate: `0px ${interpolate(pop, [0, 1], [26, 0])}px`,
        color: active ? INK_ON_YELLOW : "white",
      }}
    >
      {/* yellow pill behind the spoken word */}
      <span
        style={{
          position: "absolute",
          inset: "-6px -16px -2px -16px",
          background: YELLOW,
          borderRadius: 18,
          rotate: "-2deg",
          scale: `${k} ${interpolate(k, [0, 1], [0.6, 1])}`,
          opacity: Math.min(1, k * 2),
          boxShadow: "0 8px 24px rgba(0,0,0,0.35)",
          zIndex: -1,
        }}
      />
      <span
        style={{
          WebkitTextStroke: active ? "0px transparent" : "12px #000",
          paintOrder: "stroke fill",
          textShadow: active ? "none" : "0 6px 18px rgba(0,0,0,0.55)",
        }}
      >
        {text}
      </span>
    </span>
  );
};

const INK_ON_YELLOW = "#111";

const PageView: React.FC<{ page: Page; durF: number }> = ({ page, durF }) => {
  const frame = useCurrentFrame();
  const out = interpolate(frame, [durF - 3, durF], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.in(Easing.quad),
  });
  return (
    <AbsoluteFill style={{ alignItems: "center", top: "61%" }}>
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          maxWidth: 980,
          fontFamily: "InterLocal",
          fontWeight: 900,
          fontSize: 92,
          lineHeight: 1.12,
          letterSpacing: -1,
          opacity: out,
          scale: String(interpolate(out, [0, 1], [0.92, 1])),
          isolation: "isolate",
        }}
      >
        {page.words.map((w, i) => (
          <Word key={i} w={w} pageStartMs={page.startMs} />
        ))}
      </div>
    </AbsoluteFill>
  );
};

export const Captions: React.FC = () => {
  const { fps } = useVideoConfig();
  const pages = useMemo(() => {
    const caps = (captionsJson as Caption[]).filter((c) => !inCallout(c.startMs));
    return buildPages(caps);
  }, []);
  return (
    <AbsoluteFill name="Captions" style={{ fontFamily: FONT }}>
      {pages.map((p, i) => {
        const next = pages[i + 1];
        const from = Math.round((p.startMs / 1000) * fps);
        let end = Math.round((p.endMs / 1000) * fps) + 8;
        if (next) end = Math.min(end, Math.round((next.startMs / 1000) * fps) - 1);
        const nextCallout = CALLOUT_WINDOWS.map(([a]) => f(a)).find((a) => a > from);
        if (nextCallout !== undefined) end = Math.min(end, nextCallout);
        const durF = Math.max(2, end - from);
        return (
          <Sequence key={i} from={from} durationInFrames={durF} layout="none">
            <PageView page={p} durF={durF} />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
