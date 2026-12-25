import {
  requestRecordingPermissionsAsync,
  setAudioModeAsync,
  useAudioPlayer,
  useAudioPlayerStatus,
  useAudioStream,
} from 'expo-audio';
import { Mic, Pause, Play, Send, Square, Trash2 } from 'lucide-react-native';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Platform, Pressable, StyleSheet, Text, View } from 'react-native';
import { readLocalFileAsBase64 } from '../../services/api';
import { setMicRecordingActive } from '../../services/activeAudioBus';
import { playSfx } from '../../services/soundEffects';
import { MONO_FONT, Palette, RADIUS, SPACING } from '../../theme/colors';
import { triggerHaptic } from '../ui/TactilePrimitives';

const MAX_SECONDS = 29;
const BAR_COUNT = 22;

export function VoiceRecorderBar({
  palette,
  disabled = false,
  sending = false,
  prominent = false,
  onSendAudio,
  onError,
  onPhaseChange,
}: {
  palette: Palette;
  disabled?: boolean;
  sending?: boolean;
  prominent?: boolean;
  onSendAudio: (audioB64: string, durationSec: number) => Promise<void>;
  onError: (msg: string) => void;
  onPhaseChange?: (phase: 'idle' | 'recording' | 'preview') => void;
}) {
  const [phase, setPhase] = useState<'idle' | 'recording' | 'preview'>('idle');

  useEffect(() => {
    onPhaseChange?.(phase);
  }, [onPhaseChange, phase]);
  const [elapsed, setElapsed] = useState(0);
  const [recordedUri, setRecordedUri] = useState<string | null>(null);
  const [recordedDuration, setRecordedDuration] = useState(0);
  const [levels, setLevels] = useState<number[]>(() => Array(BAR_COUNT).fill(0.14));
  const [preparing, setPreparing] = useState(false);

  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const startedAtRef = useRef<number>(0);
  const stoppingRef = useRef(false);

  const previewPlayer = useAudioPlayer(null, { updateInterval: 150 });
  const previewStatus = useAudioPlayerStatus(previewPlayer);

  const { stream } = useAudioStream({
    sampleRate: 16000,
    channels: 1,
    encoding: 'int16',
    onBuffer: (buf) => {
      try {
        const samples = new Int16Array(buf.data);
        if (!samples.length) return;
        let sumSq = 0;
        const step = Math.max(1, Math.floor(samples.length / 64));
        let count = 0;
        for (let i = 0; i < samples.length; i += step) {
          const norm = samples[i] / 32768;
          sumSq += norm * norm;
          count++;
        }
        const rms = Math.sqrt(sumSq / Math.max(1, count));
        const level = Math.max(0.12, Math.min(1, rms * 4.5));
        setLevels((prev) => [...prev.slice(1), level]);
      } catch {
        // ignore metering jitter
      }
    },
  });

  const clearTimer = () => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
  };

  const stopRecording = useCallback(async () => {
    if (stoppingRef.current) return;
    stoppingRef.current = true;
    clearTimer();
    try {
      const result = await stream.stopFileRecordingAsync();
      stream.stop();
      const dur = Math.max(1, Math.min(MAX_SECONDS, Math.round(result.duration || (Date.now() - startedAtRef.current) / 1000)));
      setRecordedUri(result.uri);
      setRecordedDuration(dur);
      setPhase('preview');
      setMicRecordingActive(false);
      await setAudioModeAsync({ allowsRecording: false, playsInSilentMode: true });
      previewPlayer.replace({ uri: result.uri });
      triggerHaptic('medium');
      playSfx('rec_stop');
    } catch (err) {
      setMicRecordingActive(false);
      try {
        stream.stop();
      } catch {
        // ignore
      }
      setPhase('idle');
      onError(err instanceof Error ? err.message : 'Could not save voice recording.');
    } finally {
      stoppingRef.current = false;
    }
  }, [onError, previewPlayer, stream]);

  useEffect(() => {
    return () => {
      clearTimer();
      setMicRecordingActive(false);
      try {
        if (stream.isStreaming) stream.stop();
      } catch {
        // ignore cleanup error
      }
    };
  }, [stream]);

  const startRecording = async () => {
    if (Platform.OS === 'web') {
      onError('WAV voice recording for Azure Speech is available on iOS and Android.');
      return;
    }
    if (disabled || preparing) return;
    setPreparing(true);
    try {
      const perm = await requestRecordingPermissionsAsync();
      if (!perm.granted) {
        onError('Microphone permission is required for speaking practice.');
        return;
      }
      setMicRecordingActive(true);
      playSfx('rec_start');
      await setAudioModeAsync({ allowsRecording: true, playsInSilentMode: true });
      await stream.start();
      await stream.startFileRecordingAsync({ format: 'wav', directory: 'cache' });
      setLevels(Array(BAR_COUNT).fill(0.14));
      startedAtRef.current = Date.now();
      setElapsed(0);
      setPhase('recording');
      triggerHaptic('medium');

      clearTimer();
      timerRef.current = setInterval(() => {
        const secs = (Date.now() - startedAtRef.current) / 1000;
        setElapsed(Math.min(MAX_SECONDS, secs));
        if (secs >= MAX_SECONDS) {
          void stopRecording();
        }
      }, 150);
    } catch (err) {
      setMicRecordingActive(false);
      setPhase('idle');
      onError(err instanceof Error ? err.message : 'Unable to start microphone.');
    } finally {
      setPreparing(false);
    }
  };

  const discardPreview = () => {
    triggerHaptic('light');
    try {
      previewPlayer.pause();
    } catch {
      // ignore
    }
    setRecordedUri(null);
    setRecordedDuration(0);
    setElapsed(0);
    setPhase('idle');
  };

  const togglePreviewPlay = async () => {
    triggerHaptic('light');
    if (!recordedUri) return;
    if (previewStatus.playing) {
      previewPlayer.pause();
    } else {
      if (previewStatus.duration > 0 && previewStatus.currentTime >= previewStatus.duration - 0.2) {
        await previewPlayer.seekTo(0);
      }
      previewPlayer.play();
    }
  };

  const handleSend = async () => {
    if (!recordedUri || sending) return;
    triggerHaptic('light');
    playSfx('send');
    try {
      previewPlayer.pause();
      const b64 = await readLocalFileAsBase64(recordedUri);
      await onSendAudio(b64, recordedDuration);
      setRecordedUri(null);
      setRecordedDuration(0);
      setElapsed(0);
      setPhase('idle');
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Failed to send audio.');
    }
  };

  if (phase === 'recording') {
    const remaining = Math.max(0, MAX_SECONDS - Math.floor(elapsed));
    return (
      <View
        style={[
          styles.activeBox,
          { backgroundColor: palette.coralSoft, borderColor: palette.coral },
        ]}
      >
        <View style={styles.waveRow}>
          {levels.map((lv, idx) => (
            <View
              key={idx}
              style={{
                width: 4,
                height: Math.round(6 + lv * 26),
                borderRadius: RADIUS.pill,
                backgroundColor: palette.coral,
                opacity: 0.45 + lv * 0.55,
              }}
            />
          ))}
        </View>
        <View style={styles.recFooter}>
          <View style={styles.recBadge}>
            <View style={[styles.liveDot, { backgroundColor: palette.coral }]} />
            <Text style={[styles.timerText, { color: palette.coralText }]}>
              {remaining}s left · WAV 16kHz
            </Text>
          </View>
          <Pressable
            onPress={stopRecording}
            style={[
              styles.stopBtn,
              { backgroundColor: palette.coral, borderBottomColor: palette.coralLip },
            ]}
          >
            <Square size={14} color="#FFFFFF" fill="#FFFFFF" />
            <Text style={styles.stopBtnText}>Stop</Text>
          </Pressable>
        </View>
      </View>
    );
  }

  if (phase === 'preview' && recordedUri) {
    return (
      <View
        style={[
          styles.activeBox,
          { backgroundColor: palette.emeraldSoft, borderColor: palette.emerald },
        ]}
      >
        <View style={styles.previewRow}>
          <Pressable
            onPress={togglePreviewPlay}
            style={[
              styles.roundAction,
              { backgroundColor: palette.emerald, borderBottomColor: palette.emeraldLip },
            ]}
          >
            {previewStatus.playing ? (
              <Pause size={18} color="#FFFFFF" fill="#FFFFFF" />
            ) : (
              <Play size={18} color="#FFFFFF" fill="#FFFFFF" style={{ marginLeft: 2 }} />
            )}
          </Pressable>
          <View style={{ flex: 1 }}>
            <Text style={[styles.previewTitle, { color: palette.textPrimary }]}>
              Voice ready ({recordedDuration}s WAV)
            </Text>
            <Text style={[styles.previewSub, { color: palette.emeraldText }]}>
              Tap play to check, or send to Azure Speech
            </Text>
          </View>
          <Pressable
            onPress={discardPreview}
            disabled={sending}
            style={[styles.trashBtn, { backgroundColor: palette.surface, borderColor: palette.border }]}
          >
            <Trash2 size={16} color={palette.coral} strokeWidth={2.4} />
          </Pressable>
          <Pressable
            onPress={handleSend}
            disabled={sending}
            style={[
              styles.sendBtn,
              { backgroundColor: palette.cobalt, borderBottomColor: palette.cobaltLip },
            ]}
          >
            {sending ? (
              <ActivityIndicator size="small" color="#FFFFFF" />
            ) : (
              <>
                <Send size={15} color="#FFFFFF" strokeWidth={2.5} />
                <Text style={styles.stopBtnText}>Send</Text>
              </>
            )}
          </Pressable>
        </View>
      </View>
    );
  }

  if (prominent) {
    return (
      <Pressable
        disabled={disabled || preparing}
        onPress={startRecording}
        style={[
          styles.prominentMic,
          {
            backgroundColor: palette.emerald,
            borderBottomColor: palette.emeraldLip,
            opacity: disabled ? 0.5 : 1,
          },
        ]}
      >
        {preparing ? (
          <ActivityIndicator size="small" color="#FFFFFF" />
        ) : (
          <Mic size={22} color="#FFFFFF" strokeWidth={2.5} />
        )}
        <Text style={styles.prominentText}>Tap to Record (up to 29s)</Text>
      </Pressable>
    );
  }

  return (
    <Pressable
      disabled={disabled || preparing}
      onPress={startRecording}
      style={[
        styles.compactMic,
        {
          backgroundColor: palette.emerald,
          borderBottomColor: palette.emeraldLip,
          opacity: disabled ? 0.5 : 1,
        },
      ]}
    >
      {preparing ? (
        <ActivityIndicator size="small" color="#FFFFFF" />
      ) : (
        <Mic size={20} color="#FFFFFF" strokeWidth={2.5} />
      )}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  activeBox: {
    borderWidth: 1.5,
    borderRadius: RADIUS.lg,
    padding: SPACING.md,
    gap: SPACING.sm,
  },
  waveRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    height: 36,
    paddingHorizontal: 4,
  },
  recFooter: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  recBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 7,
  },
  liveDot: {
    width: 9,
    height: 9,
    borderRadius: RADIUS.pill,
  },
  timerText: {
    fontSize: 12.5,
    fontWeight: '800',
    fontFamily: MONO_FONT,
  },
  stopBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: RADIUS.md,
    borderBottomWidth: 3,
  },
  stopBtnText: {
    color: '#FFFFFF',
    fontSize: 13,
    fontWeight: '800',
  },
  previewRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
  },
  roundAction: {
    width: 40,
    height: 40,
    borderRadius: RADIUS.pill,
    borderBottomWidth: 3,
    alignItems: 'center',
    justifyContent: 'center',
  },
  previewTitle: {
    fontSize: 13.5,
    fontWeight: '800',
  },
  previewSub: {
    fontSize: 11.5,
    fontWeight: '600',
  },
  trashBtn: {
    width: 36,
    height: 36,
    borderRadius: RADIUS.md,
    borderWidth: 1.5,
    alignItems: 'center',
    justifyContent: 'center',
  },
  sendBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 12,
    paddingVertical: 9,
    borderRadius: RADIUS.md,
    borderBottomWidth: 3,
  },
  prominentMic: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 10,
    borderRadius: RADIUS.lg,
    borderBottomWidth: 4,
    paddingVertical: 15,
    paddingHorizontal: 20,
    width: '100%',
  },
  prominentText: {
    color: '#FFFFFF',
    fontSize: 15,
    fontWeight: '800',
  },
  compactMic: {
    width: 46,
    height: 46,
    borderRadius: RADIUS.lg,
    borderBottomWidth: 3.5,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
