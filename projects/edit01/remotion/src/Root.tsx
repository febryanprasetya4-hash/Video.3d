import { Composition } from "remotion";
import { Edit01 } from "./Edit01";
import { DURATION_S, FPS } from "./timeline";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="Edit01"
      component={Edit01}
      durationInFrames={Math.round(DURATION_S * FPS)}
      fps={FPS}
      width={1080}
      height={1920}
    />
  );
};
