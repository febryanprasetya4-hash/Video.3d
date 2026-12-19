// All times in seconds (from work/words.json). Keep in sync with ../edit.py SFX cues.
export const FPS = 30;
export const DURATION_S = 36.1;
export const f = (s: number) => Math.round(s * FPS);

export const YELLOW = "#FFD400";
export const INK = "#0B0B0F";

// Camera punch-ins. Zoom is anchored at the burned-in title (50% 13%) so it is never cropped (safe up to ~1.12).
export type Punch = { at: number; end: number; zoom: number; shake?: boolean };
export const PUNCHES: Punch[] = [
  { at: 10.05, end: 12.5, zoom: 1.05 }, // "two things you cannot copy"
  { at: 12.58, end: 13.75, zoom: 1.11, shake: true }, // consistency
  { at: 14.04, end: 15.3, zoom: 1.11, shake: true }, // authority
  { at: 16.8, end: 17.8, zoom: 1.04 }, // "sh*t since"
  { at: 21.17, end: 22.85, zoom: 1.05 }, // "otoritas gue"
  { at: 29.07, end: 30.4, zoom: 1.04 }, // "karena I've done this"
  { at: 31.05, end: 32.9, zoom: 1.11, shake: true }, // authority (2nd)
  { at: 34.13, end: 36.1, zoom: 1.07 }, // outro "silahkan aja"
];

// Windows where the word captions hide because a callout takes the stage.
export const CALLOUT_WINDOWS: [number, number][] = [
  [10.02, 12.5],
  [12.55, 13.75],
  [14.0, 15.3],
  [22.88, 25.75],
  [31.0, 32.9],
];

export const BROLL = { at: 23.95, end: 25.75 };
