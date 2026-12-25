// Lightweight audio coordination bus so TTS clips never overlap
// and UI sound effects never leak into active microphone recordings.

type StopCallback = () => void;

let activeTtsId = 0;
let activeTtsStop: StopCallback | null = null;
let ttsPlaying = false;
let micRecording = false;

export function claimActiveTts(stopFn: StopCallback): number {
  if (activeTtsStop && activeTtsStop !== stopFn) {
    try {
      activeTtsStop();
    } catch {
      // ignore already-released players
    }
  }
  activeTtsId += 1;
  activeTtsStop = stopFn;
  ttsPlaying = true;
  return activeTtsId;
}

export function releaseActiveTts(id: number): void {
  if (id === activeTtsId) {
    activeTtsStop = null;
    ttsPlaying = false;
  }
}

export function stopAllTts(): void {
  if (activeTtsStop) {
    try {
      activeTtsStop();
    } catch {
      // ignore
    }
  }
  activeTtsStop = null;
  ttsPlaying = false;
}

export function isAnyTtsPlaying(): boolean {
  return ttsPlaying;
}

export function setMicRecordingActive(active: boolean): void {
  micRecording = active;
  if (active) {
    stopAllTts();
  }
}

export function isMicRecordingActive(): boolean {
  return micRecording;
}
