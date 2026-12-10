import type {FC} from 'react';
import {Composition, type CalculateMetadataFunction} from 'remotion';
import defaultPropsJson from '../fixtures/props.json';
import {ReelComposition} from './ReelComposition';
import {
  FPS,
  HEIGHT,
  WIDTH,
  parseReelProps,
  planFrameCount,
  type ReelProps,
} from './lib/timeline';

const defaultProps: ReelProps = parseReelProps(defaultPropsJson);

const calculateMetadata: CalculateMetadataFunction<ReelProps> = ({props}) => {
  const validated = parseReelProps(props);
  return {
    durationInFrames: planFrameCount(validated.plan),
    fps: FPS,
    width: WIDTH,
    height: HEIGHT,
    props: validated,
  };
};

export const Root: FC = () => {
  return (
    <Composition
      id="Reel"
      component={ReelComposition}
      durationInFrames={planFrameCount(defaultProps.plan)}
      fps={FPS}
      width={WIDTH}
      height={HEIGHT}
      defaultProps={defaultProps}
      calculateMetadata={calculateMetadata}
    />
  );
};
