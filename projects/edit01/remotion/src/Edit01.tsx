import { Video } from "@remotion/media";
import {
  AbsoluteFill,
  Easing,
  interpolate,
  Sequence,
  staticFile,
  useCurrentFrame,
} from "remotion";
import { Captions } from "./Captions";
import {
  AuthorityCallout,
  BrollMoney,
  ConsistencyCallout,
  TwoThingsCallout,
  ViewsCallout,
} from "./Callouts";
import "./fonts";
import { BROLL, DURATION_S, f, PUNCHES, YELLOW } from "./timeline";

const EASE_IN = Easing.bezier(0.16, 1, 0.3, 1); // fast-out, soft landing
const EASE_OUT = Easing.bezier(0.65, 0, 0.35, 1);

// Camera zoom: smooth intro pull-back + eased punch-ins on key words + slow overall drift.
const cameraAt = (frame: number) => {
  let zoom = interpolate(frame, [0, f(DURATION_S)], [1.0, 1.03]);
  zoom *= interpolate(frame, [0, 16], [1.12, 1], {
    extrapolateRight: "clamp",
    easing: EASE_IN,
  });
  let shakeX = 0;
  let shakeY = 0;
  for (const p of PUNCHES) {
    const a = f(p.at);
    const b = f(p.end);
    const inLen = p.shake ? 5 : 9;
    const k = interpolate(frame, [a, a + inLen, b - 8, b], [0, 1, 1, 0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: (t) => (frame < a + inLen ? EASE_IN(t) : EASE_OUT(t)),
    });
    zoom *= 1 + (p.zoom - 1) * k;
    if (p.shake && frame >= a && frame < a + 12) {
      const d = interpolate(frame, [a, a + 12], [1, 0]);
      shakeX += Math.sin((frame - a) * 2.3) * 9 * d;
      shakeY += Math.cos((frame - a) * 1.7) * 6 * d;
    }
  }
  return { zoom, shakeX, shakeY };
};

const FLASHES = [0, 12.58, 14.04, BROLL.at, 31.05];

export const Edit01: React.FC = () => {
  const frame = useCurrentFrame();
  const cam = cameraAt(frame);
  const flash = Math.max(
    ...FLASHES.map((t) =>
      interpolate(frame, [f(t), f(t) + 6], [t === 0 ? 0.0 : 0.32, 0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      }) * (frame >= f(t) ? 1 : 0),
    ),
  );

  return (
    <AbsoluteFill style={{ backgroundColor: "black" }}>
      <AbsoluteFill
        name="Camera"
        style={{
          scale: String(cam.zoom),
          translate: `${cam.shakeX}px ${cam.shakeY}px`,
          transformOrigin: "50% 13%",
        }}
      >
        <Video src={staticFile("speaker.mp4")} muted />
      </AbsoluteFill>

      {/* soft vignette for depth + caption contrast */}
      <AbsoluteFill
        name="Vignette"
        style={{
          background:
            "radial-gradient(ellipse 85% 70% at 50% 42%, rgba(0,0,0,0) 55%, rgba(0,0,0,0.38) 100%)," +
            "linear-gradient(180deg, rgba(0,0,0,0) 52%, rgba(0,0,0,0.28) 100%)",
        }}
      />

      <Sequence name="B-roll" from={f(BROLL.at)} durationInFrames={f(BROLL.end) - f(BROLL.at)}>
        <BrollMoney />
      </Sequence>

      <Captions />

      <Sequence name="2 things" from={f(10.02)} durationInFrames={f(12.5) - f(10.02)}>
        <TwoThingsCallout />
      </Sequence>
      <Sequence name="#1 Consistency" from={f(12.55)} durationInFrames={f(13.75) - f(12.55)}>
        <ConsistencyCallout />
      </Sequence>
      <Sequence name="#2 Authority" from={f(14.0)} durationInFrames={f(15.3) - f(14.0)}>
        <AuthorityCallout index="#2" />
      </Sequence>
      <Sequence name="Views" from={f(22.88)} durationInFrames={f(23.95) - f(22.88)}>
        <ViewsCallout />
      </Sequence>
      <Sequence name="Authority again" from={f(31.0)} durationInFrames={f(32.9) - f(31.0)}>
        <AuthorityCallout index="I HAVE THE" />
      </Sequence>

      {/* retention progress bar */}
      <AbsoluteFill name="Progress" style={{ justifyContent: "flex-end" }}>
        <div
          style={{
            height: 10,
            width: `${(frame / f(DURATION_S)) * 100}%`,
            background: YELLOW,
            boxShadow: "0 0 18px rgba(255,212,0,0.7)",
          }}
        />
      </AbsoluteFill>

      <AbsoluteFill name="Flash" style={{ backgroundColor: "white", opacity: flash }} />
    </AbsoluteFill>
  );
};
