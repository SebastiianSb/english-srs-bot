import { setAudioModeAsync, useAudioPlayer, useAudioPlayerStatus } from 'expo-audio';
import { Pause, Play, RotateCcw, Volume2 } from 'lucide-react-native';
import React, { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { useApp } from '../../context/AppContext';
import { claimActiveTts, releaseActiveTts } from '../../services/activeAudioBus';
import { MONO_FONT, Palette, RADIUS, SPACING } from '../../theme/colors';
import { ProgressBar, triggerHaptic } from '../ui/TactilePrimitives';

function formatSecs(sec: number): string {
  if (!Number.isFinite(sec) || sec < 0) return '0:00';
  const total = Math.floor(sec);
  const m = Math.floor(total / 60);
  const s = total % 60;
  return `${m}:${s < 10 ? '0' : ''}${s}`;
}

export function AudioPlayChip({
  label = 'Listen',
  kind,
  term = '',
  palette,
  accentColor,
}: {
  label?: string;
  kind: 'challenge' | 'reading' | 'pronounce' | 'smart' | 'term' | 'c1_upgrade';
  term?: string;
  palette: Palette;
  accentColor?: string;
}) {
  const { fetchAudioUri } = useApp();
  const player = useAudioPlayer(null, { updateInterval: 200 });
  const status = useAudioPlayerStatus(player);
  const [loading, setLoading] = useState(false);
  const [loadedKey, setLoadedKey] = useState('');
  const busTokenRef = useRef<number>(0);

  const currentKey = `${kind}:${term}`;
  const fg = accentColor ?? palette.cobaltText;
  const bg = accentColor ? `${accentColor}1E` : palette.cobaltSoft;

  useEffect(() => {
    if (!status.playing && busTokenRef.current) {
      releaseActiveTts(busTokenRef.current);
      busTokenRef.current = 0;
    }
  }, [status.playing]);

  useEffect(() => {
    return () => {
      try {
        player.pause();
      } catch {
        // ignore
      }
      if (busTokenRef.current) {
        releaseActiveTts(busTokenRef.current);
        busTokenRef.current = 0;
      }
    };
  }, [player]);

  const handlePress = async () => {
    triggerHaptic('light');
    if (loading) return;
    if (loadedKey === currentKey && status.isLoaded) {
      if (status.playing) {
        player.pause();
        if (busTokenRef.current) {
          releaseActiveTts(busTokenRef.current);
          busTokenRef.current = 0;
        }
      } else {
        if (status.duration > 0 && status.currentTime >= status.duration - 0.3) {
          await player.seekTo(0);
        }
        busTokenRef.current = claimActiveTts(() => {
          try {
            player.pause();
          } catch {
            // ignore
          }
        });
        player.play();
      }
      return;
    }

    setLoading(true);
    try {
      await setAudioModeAsync({ playsInSilentMode: true, allowsRecording: false });
      const uri = await fetchAudioUri(kind, term);
      if (!uri) return;
      player.replace({ uri });
      setLoadedKey(currentKey);
      busTokenRef.current = claimActiveTts(() => {
        try {
          player.pause();
        } catch {
          // ignore
        }
      });
      player.play();
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setLoadedKey('');
  }, [kind, term]);

  return (
    <Pressable
      onPress={handlePress}
      style={[
        styles.chip,
        { backgroundColor: bg, borderColor: accentColor ?? palette.cobalt },
      ]}
    >
      {loading ? (
        <ActivityIndicator size="small" color={fg} />
      ) : status.playing && loadedKey === currentKey ? (
        <Pause size={15} color={fg} strokeWidth={2.6} />
      ) : (
        <Volume2 size={15} color={fg} strokeWidth={2.5} />
      )}
      <Text style={[styles.chipText, { color: fg }]}>
        {status.playing && loadedKey === currentKey ? 'Pause' : label}
      </Text>
    </Pressable>
  );
}

export function AudioDeckPlayer({
  title,
  kind,
  term = '',
  palette,
}: {
  title: string;
  kind: 'reading' | 'challenge' | 'smart';
  term?: string;
  palette: Palette;
}) {
  const { fetchAudioUri } = useApp();
  const player = useAudioPlayer(null, { updateInterval: 250 });
  const status = useAudioPlayerStatus(player);
  const [loading, setLoading] = useState(false);
  const [loadedKey, setLoadedKey] = useState('');
  const [rate, setRate] = useState<number>(1.0);
  const busTokenRef = useRef<number>(0);
  const currentKey = `${kind}:${term}:${title}`;

  useEffect(() => {
    setLoadedKey('');
  }, [currentKey]);

  useEffect(() => {
    if (!status.playing && busTokenRef.current) {
      releaseActiveTts(busTokenRef.current);
      busTokenRef.current = 0;
    }
  }, [status.playing]);

  useEffect(() => {
    return () => {
      try {
        player.pause();
      } catch {
        // ignore
      }
      if (busTokenRef.current) {
        releaseActiveTts(busTokenRef.current);
        busTokenRef.current = 0;
      }
    };
  }, [player]);

  const togglePlay = async () => {
    triggerHaptic('light');
    if (loading) return;
    if (loadedKey === currentKey && status.isLoaded) {
      if (status.playing) {
        player.pause();
        if (busTokenRef.current) {
          releaseActiveTts(busTokenRef.current);
          busTokenRef.current = 0;
        }
      } else {
        if (status.duration > 0 && status.currentTime >= status.duration - 0.3) {
          await player.seekTo(0);
        }
        busTokenRef.current = claimActiveTts(() => {
          try {
            player.pause();
          } catch {
            // ignore
          }
        });
        player.setPlaybackRate(rate, 'high');
        player.play();
      }
      return;
    }

    setLoading(true);
    try {
      await setAudioModeAsync({ playsInSilentMode: true, allowsRecording: false });
      const uri = await fetchAudioUri(kind, term);
      if (!uri) return;
      player.replace({ uri });
      setLoadedKey(currentKey);
      busTokenRef.current = claimActiveTts(() => {
        try {
          player.pause();
        } catch {
          // ignore
        }
      });
      player.setPlaybackRate(rate, 'high');
      player.play();
    } finally {
      setLoading(false);
    }
  };

  const restart = async () => {
    triggerHaptic('light');
    if (loadedKey === currentKey && status.isLoaded) {
      await player.seekTo(0);
      player.play();
    }
  };

  const cycleRate = () => {
    triggerHaptic('light');
    const next = rate === 1.0 ? 0.85 : rate === 0.85 ? 1.15 : 1.0;
    setRate(next);
    if (status.isLoaded) {
      player.setPlaybackRate(next, 'high');
    }
  };

  const progress =
    loadedKey === currentKey && status.duration > 0
      ? status.currentTime / status.duration
      : 0;

  return (
    <View
      style={[
        styles.deckCard,
        {
          backgroundColor: palette.emeraldSoft,
          borderColor: palette.emerald,
          borderBottomColor: palette.emeraldLip,
        },
      ]}
    >
      <View style={styles.deckRow}>
        <Pressable
          onPress={togglePlay}
          style={[
            styles.playCircle,
            { backgroundColor: palette.emerald, borderBottomColor: palette.emeraldLip },
          ]}
        >
          {loading ? (
            <ActivityIndicator size="small" color="#FFFFFF" />
          ) : status.playing && loadedKey === currentKey ? (
            <Pause size={22} color="#FFFFFF" fill="#FFFFFF" />
          ) : (
            <Play size={22} color="#FFFFFF" fill="#FFFFFF" style={{ marginLeft: 2 }} />
          )}
        </Pressable>

        <View style={styles.deckMeta}>
          <Text numberOfLines={1} style={[styles.deckTitle, { color: palette.textPrimary }]}>
            {title}
          </Text>
          <View style={styles.deckTimeRow}>
            <Text style={[styles.deckTime, { color: palette.emeraldText }]}>
              {loadedKey === currentKey
                ? `${formatSecs(status.currentTime)} / ${formatSecs(status.duration)}`
                : 'HVPT Neural Audio · US / UK / AU'}
            </Text>
          </View>
        </View>

        <View style={styles.deckActions}>
          <Pressable
            onPress={cycleRate}
            style={[styles.ratePill, { backgroundColor: palette.surface, borderColor: palette.border }]}
          >
            <Text style={[styles.rateText, { color: palette.textPrimary }]}>
              {rate.toFixed(rate === 1 ? 0 : 2)}x
            </Text>
          </Pressable>
          {loadedKey === currentKey && status.isLoaded ? (
            <Pressable
              onPress={restart}
              style={[styles.miniIconBtn, { backgroundColor: palette.surface, borderColor: palette.border }]}
            >
              <RotateCcw size={15} color={palette.textSecondary} strokeWidth={2.5} />
            </Pressable>
          ) : null}
        </View>
      </View>

      <View style={{ marginTop: SPACING.md }}>
        <ProgressBar progress={progress} palette={palette} color={palette.emerald} height={10} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  chip: {
    flexDirection: 'row',
    alignItems: 'center',
    alignSelf: 'flex-start',
    gap: 6,
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: RADIUS.pill,
    borderWidth: 1.5,
  },
  chipText: {
    fontSize: 12.5,
    fontWeight: '800',
  },
  deckCard: {
    borderRadius: RADIUS.xl,
    borderWidth: 1.5,
    borderBottomWidth: 4,
    padding: SPACING.md,
  },
  deckRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.md,
  },
  playCircle: {
    width: 48,
    height: 48,
    borderRadius: RADIUS.pill,
    borderBottomWidth: 3.5,
    alignItems: 'center',
    justifyContent: 'center',
  },
  deckMeta: {
    flex: 1,
    gap: 2,
  },
  deckTitle: {
    fontSize: 14.5,
    fontWeight: '800',
  },
  deckTimeRow: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  deckTime: {
    fontSize: 12,
    fontWeight: '700',
    fontFamily: MONO_FONT,
  },
  deckActions: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  ratePill: {
    borderWidth: 1.5,
    borderRadius: RADIUS.pill,
    paddingHorizontal: 9,
    paddingVertical: 5,
  },
  rateText: {
    fontSize: 11.5,
    fontWeight: '800',
    fontFamily: MONO_FONT,
  },
  miniIconBtn: {
    width: 30,
    height: 30,
    borderRadius: RADIUS.pill,
    borderWidth: 1.5,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
