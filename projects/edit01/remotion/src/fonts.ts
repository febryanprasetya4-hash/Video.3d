import { loadFont } from "@remotion/fonts";
import { staticFile } from "remotion";

export const FONT = "InterLocal";

export const fontsReady = Promise.all([
  loadFont({ family: FONT, url: staticFile("Inter-Black.otf"), weight: "900" }),
  loadFont({ family: FONT, url: staticFile("Inter-ExtraBold.otf"), weight: "800" }),
]);
