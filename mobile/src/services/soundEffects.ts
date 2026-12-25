import { AudioPlayer, createAudioPlayer } from 'expo-audio';
import { Platform } from 'react-native';
import { isAnyTtsPlaying, isMicRecordingActive } from './activeAudioBus';

export type SfxName =
  | 'tap'
  | 'correct'
  | 'wrong'
  | 'flip'
  | 'step_next'
  | 'send'
  | 'rec_start'
  | 'rec_stop'
  | 'complete';

export interface FeedbackPrefs {
  sfxEnabled: boolean;
  sfxVolume: number; // 0.0 to 1.0
  hapticsEnabled: boolean;
}

export const DEFAULT_FEEDBACK_PREFS: FeedbackPrefs = {
  sfxEnabled: true,
  sfxVolume: 0.7,
  hapticsEnabled: true,
};

// Static requires so Metro bundles every WAV into OTA updates (zero APK rebuild needed).
const SFX_SOURCES: Record<SfxName, number> = {
  tap: require('../../assets/sfx/tap.wav'),
  correct: require('../../assets/sfx/correct.wav'),
  wrong: require('../../assets/sfx/wrong.wav'),
  flip: require('../../assets/sfx/flip.wav'),
  step_next: require('../../assets/sfx/step_next.wav'),
  send: require('../../assets/sfx/send.wav'),
  rec_start: require('../../assets/sfx/rec_start.wav'),
  rec_stop: require('../../assets/sfx/rec_stop.wav'),
  complete: require('../../assets/sfx/complete.wav'),
};

let currentPrefs: FeedbackPrefs = { ...DEFAULT_FEEDBACK_PREFS };
const playerCache: Partial<Record<SfxName, AudioPlayer>> = {};

export function setFeedbackPrefs(next: FeedbackPrefs): void {
  currentPrefs = {
    sfxEnabled: Boolean(next.sfxEnabled),
    sfxVolume: Math.max(0, Math.min(1, Number(next.sfxVolume) || 0)),
    hapticsEnabled: Boolean(next.hapticsEnabled),
  };
  // Update cached player volumes immediately
  for (const key of Object.keys(playerCache) as SfxName[]) {
    const p = playerCache[key];
    if (p) {
      try {
        p.volume = currentPrefs.sfxVolume;
      } catch {
        // ignore disposed player
      }
    }
  }
}

export function getFeedbackPrefs(): FeedbackPrefs {
  return currentPrefs;
}

function getOrCreatePlayer(name: SfxName): AudioPlayer | null {
  if (Platform.OS === 'web') return null;
  const cached = playerCache[name];
  if (cached) return cached;
  try {
    const player = createAudioPlayer(SFX_SOURCES[name], { updateInterval: 500 });
    player.loop = false;
    player.volume = currentPrefs.sfxVolume;
    playerCache[name] = player;
    return player;
  } catch {
    return null;
  }
}

/**
 * Play a short UI sound effect independent from AI TTS / recorded voice.
 * Automatically muted while recording microphone audio so chimes never enter Azure Speech.
 */
export function playSfx(name: SfxName, opts?: { force?: boolean }): void {
  if (Platform.OS === 'web') return;
  if (!opts?.force && (!currentPrefs.sfxEnabled || currentPrefs.sfxVolume <= 0.01)) return;
  // Never beep while the microphone is recording (except rec_start / rec_stop confirmation pips)
  if (isMicRecordingActive() && name !== 'rec_start' && name !== 'rec_stop') return;
  // Skip tiny tap clicks while TTS pronunciation is speaking so speech stays crisp
  if (name === 'tap' && isAnyTtsPlaying() && !opts?.force) return;

  const player = getOrCreatePlayer(name);
  if (!player) return;
  try {
    player.volume = opts?.force ? Math.max(0.35, currentPrefs.sfxVolume) : currentPrefs.sfxVolume;
    void player.seekTo(0).then(() => {
      try {
        player.play();
      } catch {
        // ignore transient playback error
      }
    }).catch(() => {
      try {
        player.play();
      } catch {
        // ignore
      }
    });
  } catch {
    // never crash UI interactions because of audio
  }
}
