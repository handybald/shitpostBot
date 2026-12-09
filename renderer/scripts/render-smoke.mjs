import {spawnSync} from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const MAX_FIXTURE_BYTES = 200 * 1024;
const DURATION_TOLERANCE_SEC = 1 / 30 + 1e-9;

const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const rendererDir = path.resolve(scriptDir, '..');
const fixturesDir = path.join(rendererDir, 'fixtures');
const propsPath = path.join(fixturesDir, 'props.json');
const outDir = path.join(rendererDir, 'out');
const outputPath = path.join(outDir, 'smoke.mp4');

function fail(message) {
  console.error(`render:smoke failed: ${message}`);
  process.exit(1);
}

function sumDirectoryBytes(dirPath) {
  let total = 0;
  for (const entry of fs.readdirSync(dirPath, {withFileTypes: true})) {
    const fullPath = path.join(dirPath, entry.name);
    if (entry.isDirectory()) {
      total += sumDirectoryBytes(fullPath);
    } else if (entry.isFile()) {
      total += fs.statSync(fullPath).size;
    }
  }
  return total;
}

function resolveRemotion() {
  const envNpx = process.env.NPX_BIN?.trim();
  if (envNpx) {
    return {cmd: envNpx, prefixArgs: ['remotion']};
  }
  const localCli = path.join(
    rendererDir,
    'node_modules',
    '@remotion',
    'cli',
    'remotion-cli.js',
  );
  if (fs.existsSync(localCli)) {
    return {cmd: process.execPath, prefixArgs: [localCli]};
  }
  return {cmd: 'npx', prefixArgs: ['remotion']};
}

function resolveFfprobe(remotionTool) {
  const envBin = process.env.FFPROBE_BIN?.trim();
  if (envBin) {
    return {cmd: envBin, prefixArgs: []};
  }
  const pathCheck = spawnSync('ffprobe', ['-version'], {
    cwd: rendererDir,
    stdio: 'ignore',
    shell: false,
  });
  if (!pathCheck.error && pathCheck.status === 0) {
    return {cmd: 'ffprobe', prefixArgs: []};
  }
  return {
    cmd: remotionTool.cmd,
    prefixArgs: [...remotionTool.prefixArgs, 'ffprobe'],
  };
}

function parseFfprobeJson(stdout) {
  const trimmed = stdout.trim();
  try {
    return JSON.parse(trimmed);
  } catch {
    const firstBrace = trimmed.indexOf('{');
    const lastBrace = trimmed.lastIndexOf('}');
    if (firstBrace >= 0 && lastBrace > firstBrace) {
      return JSON.parse(trimmed.slice(firstBrace, lastBrace + 1));
    }
    throw new Error(`Unable to parse ffprobe JSON output: ${trimmed.slice(0, 200)}`);
  }
}

// 1. Check checked-in fixture total byte budget (< 200 KB).
if (!fs.existsSync(fixturesDir)) {
  fail(`fixtures directory not found: ${fixturesDir}`);
}
const fixtureBytes = sumDirectoryBytes(fixturesDir);
if (fixtureBytes >= MAX_FIXTURE_BYTES) {
  fail(
    `fixtures/ total size is ${fixtureBytes} bytes, which is >= ${MAX_FIXTURE_BYTES} bytes (200 KB)`,
  );
}

// Load expected plan duration from fixtures/props.json.
const propsData = JSON.parse(fs.readFileSync(propsPath, 'utf8'));
const expectedDurationSec = propsData?.plan?.duration_sec;
if (typeof expectedDurationSec !== 'number' || !Number.isFinite(expectedDurationSec)) {
  fail(`invalid plan.duration_sec in ${propsPath}`);
}

// 2. Render smoke MP4 into renderer/out/smoke.mp4.
fs.mkdirSync(outDir, {recursive: true});
const remotionTool = resolveRemotion();
const renderArgs = [
  ...remotionTool.prefixArgs,
  'render',
  'src/index.ts',
  'Reel',
  'out/smoke.mp4',
  `--props=${propsPath}`,
  '--public-dir=fixtures/assets',
  '--codec=h264',
  '--pixel-format=yuv420p',
  '--color-space=bt709',
  '--audio-codec=aac',
  '--enforce-audio-track',
];

const renderResult = spawnSync(remotionTool.cmd, renderArgs, {
  cwd: rendererDir,
  stdio: 'inherit',
  shell: false,
});

if (renderResult.error) {
  fail(`failed to invoke ${remotionTool.cmd}: ${renderResult.error.message}`);
}
if (renderResult.status !== 0) {
  fail(`remotion render exited with status ${renderResult.status}`);
}
if (!fs.existsSync(outputPath)) {
  fail(`expected rendered file not found: ${outputPath}`);
}

// 3. Probe rendered output with ffprobe.
const probeTool = resolveFfprobe(remotionTool);
const probeArgs = [
  ...probeTool.prefixArgs,
  '-v',
  'error',
  '-print_format',
  'json',
  '-show_streams',
  '-show_format',
  outputPath,
];

const probeResult = spawnSync(probeTool.cmd, probeArgs, {
  cwd: rendererDir,
  encoding: 'utf8',
  stdio: ['ignore', 'pipe', 'pipe'],
  shell: false,
});

if (probeResult.error) {
  fail(`failed to invoke ffprobe (${probeTool.cmd}): ${probeResult.error.message}`);
}
if (probeResult.status !== 0) {
  fail(
    `ffprobe exited with status ${probeResult.status}: ${(probeResult.stderr || '').trim()}`,
  );
}

let probe;
try {
  probe = parseFfprobeJson(probeResult.stdout || '');
} catch (err) {
  fail(err instanceof Error ? err.message : String(err));
}

const streams = Array.isArray(probe.streams) ? probe.streams : [];
const videoStream = streams.find((s) => s.codec_type === 'video');
const audioStream = streams.find((s) => s.codec_type === 'audio');

if (!videoStream) {
  fail('no video stream found in rendered output');
}
if (!audioStream) {
  fail('no audio stream found in rendered output');
}

const checks = [
  [videoStream.width === 1080, `expected width=1080, got ${videoStream.width}`],
  [videoStream.height === 1920, `expected height=1920, got ${videoStream.height}`],
  [
    videoStream.r_frame_rate === '30/1',
    `expected r_frame_rate=30/1, got ${videoStream.r_frame_rate}`,
  ],
  [
    videoStream.codec_name === 'h264',
    `expected video codec_name=h264, got ${videoStream.codec_name}`,
  ],
  [
    videoStream.pix_fmt === 'yuv420p',
    `expected video pix_fmt=yuv420p, got ${videoStream.pix_fmt}`,
  ],
  [
    audioStream.codec_name === 'aac',
    `expected audio codec_name=aac, got ${audioStream.codec_name}`,
  ],
];

for (const [ok, errorMessage] of checks) {
  if (!ok) {
    fail(errorMessage);
  }
}

const videoDuration = Number(videoStream.duration);
const formatDuration = Number(probe.format?.duration);
const durationSec = Number.isFinite(videoDuration)
  ? videoDuration
  : formatDuration;
if (!Number.isFinite(durationSec)) {
  fail(
    `unable to parse duration from ffprobe output (stream=${String(videoStream.duration)}, format=${String(probe.format?.duration)})`,
  );
}
const durationDeltaSec = Math.abs(durationSec - expectedDurationSec);
if (durationDeltaSec > DURATION_TOLERANCE_SEC) {
  fail(
    `duration ${durationSec} s differs from expected ${expectedDurationSec} s by ${durationDeltaSec.toFixed(6)} s (> 1/30 s)`,
  );
}

const summary = {
  ok: true,
  fixtureBytes,
  output: 'out/smoke.mp4',
  width: videoStream.width,
  height: videoStream.height,
  r_frame_rate: videoStream.r_frame_rate,
  video_codec: videoStream.codec_name,
  pix_fmt: videoStream.pix_fmt,
  audio_codec: audioStream.codec_name,
  duration_sec: durationSec,
  expected_duration_sec: expectedDurationSec,
  duration_delta_sec: Number(durationDeltaSec.toFixed(6)),
};

console.log(JSON.stringify(summary));
