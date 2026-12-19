import { Video } from "@remotion/media";
import {
  AbsoluteFill,
  Easing,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { FONT } from "./fonts";
import { YELLOW } from "./timeline";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const SNAP = Easing.bezier(0.16, 1, 0.3, 1);
const STROKE: React.CSSProperties = {
  WebkitTextStroke: "12px #000",
  paintOrder: "stroke fill",
  textShadow: "0 8px 24px rgba(0,0,0,0.5)",
};

// Exit envelope for the last `len` frames of the parent Sequence.
const useExit = (len = 6) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  return interpolate(frame, [durationInFrames - len, durationInFrames], [0, 1], {
    ...clamp,
    easing: Easing.in(Easing.cubic),
  });
};

const Letters: React.FC<{ text: string; delay?: number; stagger?: number; style?: React.CSSProperties }> = ({
  text,
  delay = 0,
  stagger = 1.2,
  style,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return (
    <span style={{ display: "inline-flex", ...style }}>
      {text.split("").map((ch, i) => {
        const s = spring({
          frame: frame - delay - i * stagger,
          fps,
          config: { damping: 12, stiffness: 240, mass: 0.6 },
        });
        return (
          <span
            key={i}
            style={{
              display: "inline-block",
              whiteSpace: "pre",
              opacity: interpolate(s, [0, 0.3], [0, 1], clamp),
              translate: `0px ${interpolate(s, [0, 1], [70, 0])}px`,
              rotate: `${interpolate(s, [0, 1], [-14, 0])}deg`,
              scale: String(interpolate(s, [0, 1], [0.6, 1])),
            }}
          >
            {ch}
          </span>
        );
      })}
    </span>
  );
};

/* ---------- "2 things you can't copy" ---------- */
export const TwoThingsCallout: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const exit = useExit(6);
  const badge = spring({ frame, fps, config: { damping: 10, stiffness: 200, mass: 0.7 } });
  return (
    <AbsoluteFill
      style={{
        top: "58%",
        alignItems: "center",
        fontFamily: FONT,
        fontWeight: 900,
        opacity: 1 - exit,
        scale: String(1 - 0.15 * exit),
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 34 }}>
        <div
          style={{
            width: 230,
            height: 230,
            borderRadius: 46,
            background: YELLOW,
            color: "#111",
            fontSize: 210,
            lineHeight: "230px",
            textAlign: "center",
            boxShadow: "0 20px 50px rgba(0,0,0,0.45)",
            scale: String(interpolate(badge, [0, 1], [0.2, 1])),
            rotate: `${interpolate(badge, [0, 1], [-25, -6])}deg`,
          }}
        >
          2
        </div>
        <div style={{ display: "flex", flexDirection: "column", fontSize: 84, lineHeight: 1.02, color: "white" }}>
          <Letters text="THINGS YOU" delay={4} style={STROKE} />
          <Letters text="CAN'T COPY" delay={10} style={{ ...STROKE, color: YELLOW }} />
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ---------- big keyword on a wiping highlight bar ---------- */
const KeywordCallout: React.FC<{ label: string; word: string; size?: number }> = ({ label, word, size = 124 }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const barIn = interpolate(frame, [0, 7], [0, 1], { ...clamp, easing: SNAP });
  const barOut = interpolate(frame, [durationInFrames - 7, durationInFrames - 1], [0, 1], {
    ...clamp,
    easing: Easing.in(Easing.cubic),
  });
  const chip = spring({ frame: frame - 2, fps, config: { damping: 11, stiffness: 220 } });
  const exit = useExit(5);
  return (
    <AbsoluteFill style={{ top: "57%", alignItems: "center", fontFamily: FONT, fontWeight: 900 }}>
      <div style={{ position: "relative", display: "flex", flexDirection: "column", alignItems: "center" }}>
        <div
          style={{
            alignSelf: "flex-start",
            marginLeft: 10,
            marginBottom: 14,
            padding: "8px 22px",
            background: "#111",
            color: YELLOW,
            fontSize: 46,
            borderRadius: 14,
            letterSpacing: 1,
            scale: String(chip * (1 - exit)),
            rotate: "-4deg",
            boxShadow: "0 10px 30px rgba(0,0,0,0.4)",
          }}
        >
          {label}
        </div>
        <div style={{ position: "relative", padding: "6px 34px" }}>
          <div
            style={{
              position: "absolute",
              inset: 0,
              background: YELLOW,
              transform: "skewX(-10deg)",
              borderRadius: 16,
              transformOrigin: barOut > 0 ? "right center" : "left center",
              scale: `${barOut > 0 ? 1 - barOut : barIn} 1`,
              boxShadow: "0 24px 60px rgba(0,0,0,0.45)",
            }}
          />
          <Letters
            text={word}
            delay={3}
            stagger={1}
            style={{
              position: "relative",
              color: "#111",
              fontSize: size,
              letterSpacing: -3,
              lineHeight: 1.1,
              opacity: 1 - exit,
              translate: `0px ${-40 * exit}px`,
            }}
          />
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const ConsistencyCallout: React.FC = () => <KeywordCallout label="#1" word="CONSISTENCY" size={118} />;
export const AuthorityCallout: React.FC<{ index: string }> = ({ index }) => (
  <KeywordCallout label={index} word="AUTHORITY" size={132} />
);

/* ---------- counter chip ---------- */
const fmt = (n: number) => Math.round(n).toLocaleString("id-ID");

const Counter: React.FC<{ to: number; prefix?: string; suffix?: string; label: string; icon: React.ReactNode }> = ({
  to,
  prefix = "",
  suffix = "",
  label,
  icon,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({ frame, fps, config: { damping: 13, stiffness: 210 } });
  const exit = useExit(5);
  const value = interpolate(frame, [2, 20], [0, to], { ...clamp, easing: Easing.out(Easing.cubic) });
  const done = frame >= 20;
  const bump = spring({ frame: frame - 20, fps, config: { damping: 8, stiffness: 300 } });
  return (
    <AbsoluteFill style={{ top: "58%", alignItems: "center", fontFamily: FONT, fontWeight: 900 }}>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 28,
          padding: "26px 44px 26px 26px",
          borderRadius: 40,
          background: "rgba(12,12,16,0.78)",
          border: "3px solid rgba(255,212,0,0.85)",
          boxShadow: "0 30px 70px rgba(0,0,0,0.5)",
          scale: String(interpolate(enter, [0, 1], [0.4, 1]) * (1 - 0.2 * exit) * (done ? 1 + 0.08 * (1 - bump) : 1)),
          translate: `0px ${interpolate(enter, [0, 1], [80, 0])}px`,
          opacity: interpolate(enter, [0, 0.3], [0, 1], clamp) * (1 - exit),
        }}
      >
        <div
          style={{
            width: 130,
            height: 130,
            borderRadius: 34,
            background: YELLOW,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          {icon}
        </div>
        <div style={{ display: "flex", flexDirection: "column" }}>
          <div style={{ fontSize: 104, color: "white", lineHeight: 1, letterSpacing: -3, fontVariantNumeric: "tabular-nums" }}>
            {prefix}
            {fmt(value)}
            <span style={{ color: YELLOW }}>{done ? suffix : ""}</span>
          </div>
          <div style={{ fontSize: 38, fontWeight: 800, color: YELLOW, letterSpacing: 3, marginTop: 6 }}>{label}</div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

const EyeIcon = (
  <svg width="84" height="84" viewBox="0 0 24 24" fill="none" stroke="#111" strokeWidth="2.4" strokeLinecap="round">
    <path d="M1.5 12S5.5 4.5 12 4.5 22.5 12 22.5 12 18.5 19.5 12 19.5 1.5 12 1.5 12Z" />
    <circle cx="12" cy="12" r="3.4" fill="#111" />
  </svg>
);
const CashIcon = (
  <svg width="84" height="84" viewBox="0 0 24 24" fill="none" stroke="#111" strokeWidth="2.4" strokeLinecap="round">
    <rect x="2" y="6" width="20" height="12" rx="2.5" />
    <circle cx="12" cy="12" r="2.8" />
    <path d="M6 9.5v5M18 9.5v5" />
  </svg>
);

export const ViewsCallout: React.FC = () => (
  <Counter to={10000000} suffix="+" label="PULUHAN JUTA VIEWS" icon={EyeIcon} />
);

/* ---------- B-roll cutaway with a whip-reveal ---------- */
export const BrollMoney: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const inK = interpolate(frame, [0, 8], [0, 1], { ...clamp, easing: SNAP });
  const outK = interpolate(frame, [durationInFrames - 7, durationInFrames], [0, 1], {
    ...clamp,
    easing: Easing.in(Easing.cubic),
  });
  return (
    <AbsoluteFill>
      <AbsoluteFill
        style={{
          clipPath: `inset(${(1 - inK) * 100}% 0% 0% 0% round ${(1 - inK) * 80}px)`,
          scale: String(interpolate(inK, [0, 1], [1.25, 1]) * (1 + 0.15 * outK)),
          filter: `blur(${(1 - inK) * 16 + outK * 14}px)`,
          opacity: 1 - outK,
        }}
      >
        <Video src={staticFile("broll.mp4")} muted />
        <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(0,0,0,0.15) 0%, rgba(0,0,0,0.0) 40%, rgba(0,0,0,0.45) 100%)" }} />
      </AbsoluteFill>
      <Counter to={10000} prefix="$" suffix="+" label="PULUHAN RIBU DOLAR" icon={CashIcon} />
    </AbsoluteFill>
  );
};
