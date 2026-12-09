import { Composition } from "remotion";
import { HSGConnect, DURATION, FPS } from "./HSGConnect";

export const Root = () => (
  <Composition id="HSGConnect" component={HSGConnect} durationInFrames={DURATION} fps={FPS} width={1920} height={1080} />
);
