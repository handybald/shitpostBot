import type {CSSProperties, FC} from 'react';
import {
  AbsoluteFill,
  Audio,
  Img,
  OffthreadVideo,
  Sequence,
  staticFile,
  useCurrentFrame,
} from 'remotion';
import {
  activeLineAt,
  activeEditHookAt, activeEditPunchlineAt, buildEditCaptionTimeline,
  editHookBox, editPunchlineBox, fitEditHook, EDIT_FONT_STACK,
  captionTextBox,
  fitTextToBox,
  groupWordsIntoLines,
  onScreenTextBox,
  safeAreaRect,
  textRegionContainment,
  type SafeAreaRect,
} from './lib/captions';
import {gradeFilter} from './lib/grades';
import {motionTransform} from './lib/motion';
import {
  FADE_FRAMES,
  FPS,
  assetKind,
  shouldUseSceneVideoAudio,
  flashOpacity,
  musicVolume,
  planFrameCount,
  sceneFrameRanges,
  transitionInOpacity,
  type ReelProps,
  type Scene,
} from './lib/timeline';

const MEDIA_COVER_STYLE: CSSProperties = {
  position: 'absolute',
  top: 0,
  left: 0,
  width: '100%',
  height: '100%',
  objectFit: 'cover',
};

const FONT_STACK =
  'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif';

type SceneLayerProps = {
  scene: Scene;
  sceneIndex: number;
  sceneDuration: number;
  planSeed: number;
  safeRect: SafeAreaRect;
  muteVideoAudio: boolean;
  showOnScreenText: boolean;
};

const SceneLayer: FC<SceneLayerProps> = ({
  scene,
  sceneIndex,
  sceneDuration,
  planSeed,
  safeRect,
  muteVideoAudio,
  showOnScreenText,
}) => {
  const localFrame = useCurrentFrame();
  const progress =
    sceneDuration <= 1 ? 1 : Math.min(1, localFrame / (sceneDuration - 1));
  const sceneSeed =
    ((planSeed >>> 0) + Math.imul(sceneIndex + 1, 2654435761)) >>> 0;
  const transform = motionTransform(scene.motion_preset, progress, sceneSeed);
  const opacity = transitionInOpacity(
    scene.transition,
    localFrame,
    sceneIndex === 0,
  );
  const filter = gradeFilter(scene.color_grade);
  const kind = assetKind(scene.asset_path);
  const mediaSrc = staticFile(scene.asset_path);
  const onScreenText = scene.on_screen_text?.trim() ?? '';
  const onScreenLayout =
    onScreenText.length > 0
      ? fitTextToBox(onScreenText, onScreenTextBox(safeRect))
      : null;
  const onScreenStyles =
    onScreenLayout !== null ? textRegionContainment(onScreenLayout) : null;

  return (
    <AbsoluteFill style={{overflow: 'hidden', opacity}}>
      <AbsoluteFill style={{filter}}>
        <AbsoluteFill
          style={{
            transform: `translate(${transform.translateX}px, ${transform.translateY}px) scale(${transform.scale})`,
            transformOrigin: 'center center',
            willChange: 'transform',
          }}
        >
          {kind === 'image' ? (
            <Img src={mediaSrc} style={MEDIA_COVER_STYLE} />
          ) : (
            <OffthreadVideo muted={muteVideoAudio} src={mediaSrc} style={MEDIA_COVER_STYLE} />
          )}
        </AbsoluteFill>
      </AbsoluteFill>

      {showOnScreenText && onScreenLayout !== null && onScreenStyles !== null ? (
        <Sequence from={0} durationInFrames={sceneDuration}>
          <div
            style={{
              ...onScreenStyles.outer,
              display: 'flex',
              justifyContent: 'center',
              alignItems: 'flex-start',
              pointerEvents: 'none',
            }}
          >
            <div
              style={{
                ...onScreenStyles.pill,
                backgroundColor: 'rgba(0, 0, 0, 0.45)',
                borderRadius: 16,
              }}
            >
              <div
                style={{
                  ...onScreenStyles.innerText,
                  color: '#FFFFFF',
                  fontFamily: FONT_STACK,
                  fontWeight: 800,
                  textAlign: 'center',
                  textShadow: '0 4px 16px rgba(0, 0, 0, 0.85)',
                }}
              >
                {onScreenLayout.text}
              </div>
            </div>
          </div>
        </Sequence>
      ) : null}
    </AbsoluteFill>
  );
};

export const ReelComposition: FC<ReelProps> = ({
  plan,
  captions,
  maxWordsPerLine,
}) => {
  const frame = useCurrentFrame();
  const totalFrames = planFrameCount(plan);
  const ranges = sceneFrameRanges(plan);
  const transitions = plan.scenes.map((scene) => scene.transition);
  const safeRect = safeAreaRect();
  const useSceneAudio = shouldUseSceneVideoAudio(plan);
  const isEditStyle = plan.caption_style === 'edit';
  const editTimeline = buildEditCaptionTimeline(plan, safeRect);
  const hookCue = activeEditHookAt(editTimeline.hookCues, frame / FPS);
  const punchlineCue = activeEditPunchlineAt(editTimeline.punchlineCues, frame / FPS);
  const hookBox = editHookBox(safeRect);
  const punchlineBox = editPunchlineBox(safeRect);
  const hookLayout = hookCue ? fitEditHook(hookCue.text, hookBox) : null;
  const editTextStyle: CSSProperties = {
    position: 'absolute', display: 'flex', justifyContent: 'center',
    boxSizing: 'border-box', padding: '16px 28px', overflow: 'hidden',
    fontFamily: EDIT_FONT_STACK, fontWeight: 900, color: '#FFFFFF',
    textTransform: 'uppercase', textAlign: 'center', whiteSpace: 'pre-line',
    WebkitTextStroke: '14px #000000', paintOrder: 'stroke fill',
    textShadow: '0 8px 18px rgba(0, 0, 0, 0.9), 0 4px 10px rgba(0, 0, 0, 0.95)',
  };

  const lines =
    captions && captions.length > 0
      ? groupWordsIntoLines(captions, maxWordsPerLine)
      : [];
  const currentCaption =
    lines.length > 0 ? activeLineAt(lines, frame / FPS) : null;
  const captionLayout =
    currentCaption !== null
      ? fitTextToBox(currentCaption.text, captionTextBox(safeRect))
      : null;
  const captionStyles =
    captionLayout !== null ? textRegionContainment(captionLayout) : null;
  const flash = flashOpacity(frame, ranges, transitions);

  return (
    <AbsoluteFill style={{backgroundColor: '#000000'}}>
      {plan.scenes.map((scene, index) => {
        const range = ranges[index];
        const nextRange = ranges[index + 1];
        const nextScene = plan.scenes[index + 1];
        const sceneDuration = range.endFrame - range.startFrame;
        const overlapFrames =
          nextScene?.transition === 'fade' && nextRange
            ? Math.min(FADE_FRAMES, nextRange.endFrame - nextRange.startFrame)
            : 0;

        return (
          <Sequence
            key={scene.scene_id}
            from={range.startFrame}
            durationInFrames={sceneDuration + overlapFrames}
          >
            <SceneLayer
              scene={scene}
              sceneIndex={index}
              sceneDuration={sceneDuration}
              planSeed={plan.seed}
              safeRect={safeRect}
              muteVideoAudio={!useSceneAudio}
              showOnScreenText={!isEditStyle}
            />
          </Sequence>
        );
      })}

      {isEditStyle && hookLayout ? (
        <div style={{...editTextStyle, left: hookBox.x, top: hookBox.y,
          width: hookBox.maxWidth, height: hookBox.maxHeight,
          alignItems: 'flex-start', fontSize: hookLayout.fontSize, lineHeight: hookBox.lineHeight}}>
          {hookLayout.text}
        </div>
      ) : null}
      {isEditStyle && punchlineCue ? (
        <div style={{...editTextStyle, left: punchlineBox.x, top: punchlineBox.y,
          width: punchlineBox.maxWidth, height: punchlineBox.maxHeight,
          alignItems: 'center', fontSize: punchlineCue.fontSize, lineHeight: punchlineBox.lineHeight}}>
          {punchlineCue.word}
        </div>
      ) : null}
      {!isEditStyle && captionLayout !== null && captionStyles !== null ? (
        <div
          style={{
            ...captionStyles.outer,
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'flex-end',
            pointerEvents: 'none',
          }}
        >
          <div
            style={{
              ...captionStyles.pill,
              backgroundColor: 'rgba(0, 0, 0, 0.55)',
              borderRadius: 14,
            }}
          >
            <div
              style={{
                ...captionStyles.innerText,
                color: '#FFFFFF',
                fontFamily: FONT_STACK,
                fontWeight: 900,
                textAlign: 'center',
                textTransform: 'uppercase',
                letterSpacing: '0.02em',
                textShadow:
                  '0 4px 14px rgba(0, 0, 0, 0.95), 0 0 6px rgba(0, 0, 0, 0.9)',
              }}
            >
              {captionLayout.text}
            </div>
          </div>
        </div>
      ) : null}

      {flash > 0 ? (
        <AbsoluteFill
          style={{
            backgroundColor: '#FFFFFF',
            opacity: flash,
            pointerEvents: 'none',
          }}
        />
      ) : null}

      {plan.voiceover_audio_path ? (
        <Audio src={staticFile(plan.voiceover_audio_path)} />
      ) : null}

      {plan.music_path ? (
        <Audio
          loop
          src={staticFile(plan.music_path)}
          volume={(f) => musicVolume(f, totalFrames)}
        />
      ) : null}
    </AbsoluteFill>
  );
};
