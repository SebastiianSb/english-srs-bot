import * as Haptics from 'expo-haptics';
import {
  BookOpen,
  Bug,
  CheckCircle2,
  Compass,
  Eye,
  EyeOff,
  Flag,
  Flame,
  Headphones,
  HelpCircle,
  LifeBuoy,
  MessagesSquare,
  Mic,
  PenLine,
  Repeat,
  Rocket,
  Shuffle,
  Sparkles,
  Timer,
  Volume2,
  Wand2,
  Waves,
  X,
  Zap,
} from 'lucide-react-native';
import React, { useState } from 'react';
import {
  ActivityIndicator,
  Platform,
  Pressable,
  StyleProp,
  StyleSheet,
  Text,
  View,
  ViewStyle,
} from 'react-native';
import { PracticeModuleSpec } from '../../data/modules';
import {
  MONO_FONT,
  ModuleCategory,
  Palette,
  RADIUS,
  SPACING,
  getCategoryTone,
} from '../../theme/colors';
import { ContentSection, SpoilerItem } from '../../types/api';

export function triggerHaptic(kind: 'light' | 'medium' | 'success' | 'error' = 'light'): void {
  if (Platform.OS === 'web') return;
  try {
    if (kind === 'success') void Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
    else if (kind === 'error') void Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error);
    else if (kind === 'medium') void Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium);
    else void Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
  } catch {
    // ignore devices without haptics
  }
}

export type ButtonVariant =
  | 'primary'
  | 'success'
  | 'amber'
  | 'coral'
  | 'violet'
  | 'sky'
  | 'secondary'
  | 'ghost';

export function TactileButton({
  title,
  onPress,
  palette,
  variant = 'primary',
  icon,
  disabled = false,
  loading = false,
  fullWidth = false,
  compact = false,
  style,
}: {
  title: string;
  onPress: () => void;
  palette: Palette;
  variant?: ButtonVariant;
  icon?: React.ReactNode;
  disabled?: boolean;
  loading?: boolean;
  fullWidth?: boolean;
  compact?: boolean;
  style?: StyleProp<ViewStyle>;
}) {
  const [pressed, setPressed] = useState(false);

  const scheme = (() => {
    switch (variant) {
      case 'success':
        return { bg: palette.emerald, lip: palette.emeraldLip, fg: '#FFFFFF', border: palette.emeraldLip };
      case 'amber':
        return { bg: palette.amber, lip: palette.amberLip, fg: '#FFFFFF', border: palette.amberLip };
      case 'coral':
        return { bg: palette.coral, lip: palette.coralLip, fg: '#FFFFFF', border: palette.coralLip };
      case 'violet':
        return { bg: palette.violet, lip: palette.violetLip, fg: '#FFFFFF', border: palette.violetLip };
      case 'sky':
        return { bg: palette.sky, lip: palette.skyLip, fg: '#FFFFFF', border: palette.skyLip };
      case 'secondary':
        return { bg: palette.surface, lip: palette.borderLip, fg: palette.textPrimary, border: palette.border };
      case 'ghost':
        return { bg: 'transparent', lip: 'transparent', fg: palette.textSecondary, border: 'transparent' };
      case 'primary':
      default:
        return { bg: palette.cobalt, lip: palette.cobaltLip, fg: '#FFFFFF', border: palette.cobaltLip };
    }
  })();

  const isGhost = variant === 'ghost';
  const lipHeight = isGhost ? 0 : compact ? 3 : 4;

  return (
    <Pressable
      disabled={disabled || loading}
      onPressIn={() => setPressed(true)}
      onPressOut={() => setPressed(false)}
      onPress={() => {
        triggerHaptic('light');
        onPress();
      }}
      style={[
        fullWidth ? { width: '100%' } : undefined,
        style,
        disabled ? { opacity: 0.45 } : undefined,
      ]}
    >
      <View
        style={[
          styles.buttonBase,
          {
            backgroundColor: scheme.bg,
            borderColor: scheme.border,
            borderWidth: isGhost ? 0 : 1.5,
            borderBottomWidth: pressed ? Math.min(1, lipHeight) : lipHeight,
            marginTop: pressed && !isGhost ? Math.max(0, lipHeight - 1) : 0,
            paddingVertical: compact ? 10 : 14,
            paddingHorizontal: compact ? 14 : 20,
          },
        ]}
      >
        {loading ? (
          <ActivityIndicator size="small" color={scheme.fg} />
        ) : (
          <View style={styles.buttonInner}>
            {icon ? <View style={styles.buttonIcon}>{icon}</View> : null}
            <Text
              numberOfLines={1}
              style={[
                styles.buttonText,
                { color: scheme.fg, fontSize: compact ? 13 : 15 },
              ]}
            >
              {title}
            </Text>
          </View>
        )}
      </View>
    </Pressable>
  );
}

export function TactileCard({
  children,
  palette,
  onPress,
  accentColor,
  lipColor,
  style,
  padding = SPACING.lg,
}: {
  children: React.ReactNode;
  palette: Palette;
  onPress?: () => void;
  accentColor?: string;
  lipColor?: string;
  style?: StyleProp<ViewStyle>;
  padding?: number;
}) {
  const [pressed, setPressed] = useState(false);

  const cardStyle: ViewStyle = {
    backgroundColor: palette.surface,
    borderColor: accentColor ?? palette.border,
    borderWidth: 1.5,
    borderBottomColor: lipColor ?? accentColor ?? palette.borderLip,
    borderBottomWidth: pressed && onPress ? 1.5 : 4,
    borderRadius: RADIUS.xl,
    padding,
    marginTop: pressed && onPress ? 2.5 : 0,
  };

  if (!onPress) {
    return <View style={[cardStyle, style]}>{children}</View>;
  }

  return (
    <Pressable
      onPressIn={() => setPressed(true)}
      onPressOut={() => setPressed(false)}
      onPress={() => {
        triggerHaptic('light');
        onPress();
      }}
      style={style}
    >
      <View style={cardStyle}>{children}</View>
    </Pressable>
  );
}

export function ModuleIcon({
  name,
  size = 22,
  color = '#FFFFFF',
}: {
  name: PracticeModuleSpec['icon'];
  size?: number;
  color?: string;
}) {
  const props = { size, color, strokeWidth: 2.3 };
  switch (name) {
    case 'sparkles': return <Sparkles {...props} />;
    case 'flame': return <Flame {...props} />;
    case 'repeat': return <Repeat {...props} />;
    case 'check-circle': return <CheckCircle2 {...props} />;
    case 'zap': return <Zap {...props} />;
    case 'help-circle': return <HelpCircle {...props} />;
    case 'shuffle': return <Shuffle {...props} />;
    case 'compass': return <Compass {...props} />;
    case 'life-buoy': return <LifeBuoy {...props} />;
    case 'flag': return <Flag {...props} />;
    case 'book-open': return <BookOpen {...props} />;
    case 'headphones': return <Headphones {...props} />;
    case 'mic': return <Mic {...props} />;
    case 'waves': return <Waves {...props} />;
    case 'timer': return <Timer {...props} />;
    case 'messages-square': return <MessagesSquare {...props} />;
    case 'wand-2': return <Wand2 {...props} />;
    case 'rocket': return <Rocket {...props} />;
    case 'bug': return <Bug {...props} />;
    case 'pen-line': return <PenLine {...props} />;
  }
}

export function CategoryTile({
  category,
  icon,
  palette,
  size = 46,
}: {
  category: ModuleCategory;
  icon: PracticeModuleSpec['icon'];
  palette: Palette;
  size?: number;
}) {
  const tone = getCategoryTone(category, palette);
  return (
    <View
      style={{
        width: size,
        height: size,
        borderRadius: Math.round(size * 0.3),
        backgroundColor: tone.solid,
        borderBottomWidth: 3.5,
        borderBottomColor: tone.lip,
        alignItems: 'center',
        justifyContent: 'center',
      }}
    >
      <ModuleIcon name={icon} size={Math.round(size * 0.48)} color="#FFFFFF" />
    </View>
  );
}

export function ProgressBar({
  progress,
  palette,
  color,
  height = 13,
}: {
  progress: number;
  palette: Palette;
  color?: string;
  height?: number;
}) {
  const clamped = Math.max(0, Math.min(1, progress));
  const fillColor = color ?? palette.emerald;
  return (
    <View
      style={{
        height,
        borderRadius: RADIUS.pill,
        backgroundColor: palette.surfaceMuted,
        overflow: 'hidden',
        width: '100%',
      }}
    >
      <View
        style={{
          height: '100%',
          width: `${Math.round(clamped * 100)}%`,
          backgroundColor: fillColor,
          borderRadius: RADIUS.pill,
          minWidth: clamped > 0 ? height : 0,
        }}
      >
        {/* Solid Duolingo-style inner flat highlight band */}
        <View
          style={{
            height: Math.max(2, Math.round(height * 0.28)),
            marginHorizontal: 6,
            marginTop: 2,
            borderRadius: RADIUS.pill,
            backgroundColor: 'rgba(255,255,255,0.3)',
          }}
        />
      </View>
    </View>
  );
}

export function BadgePill({
  label,
  bg,
  fg,
  mono = false,
}: {
  label: string;
  bg: string;
  fg: string;
  mono?: boolean;
}) {
  return (
    <View style={[styles.pill, { backgroundColor: bg }]}>
      <Text
        style={[
          styles.pillText,
          { color: fg },
          mono ? { fontFamily: MONO_FONT } : undefined,
        ]}
      >
        {label}
      </Text>
    </View>
  );
}

export function RegisterBadge({ text, palette }: { text: string; palette: Palette }) {
  if (!text) return null;
  if (text.includes('🔴')) {
    return <BadgePill label="Taboo · Caution" bg={palette.coralSoft} fg={palette.coralText} />;
  }
  if (text.includes('🟡')) {
    return <BadgePill label="Friends Only" bg={palette.amberSoft} fg={palette.amberText} />;
  }
  if (text.includes('🟢')) {
    return <BadgePill label="Casual · Safe" bg={palette.emeraldSoft} fg={palette.emeraldText} />;
  }
  return null;
}

export function SpoilerReveal({
  label = 'Spanish meaning',
  text,
  palette,
  initialRevealed = false,
}: {
  label?: string;
  text: string;
  palette: Palette;
  initialRevealed?: boolean;
}) {
  const [revealed, setRevealed] = useState(initialRevealed);
  return (
    <Pressable
      onPress={() => {
        triggerHaptic('light');
        setRevealed((v) => !v);
      }}
      style={[
        styles.spoilerBox,
        revealed
          ? {
              backgroundColor: palette.cobaltSoft,
              borderColor: palette.cobalt,
              borderStyle: 'solid',
            }
          : {
              backgroundColor: palette.surfaceMuted,
              borderColor: palette.borderLip,
              borderStyle: 'dashed',
            },
      ]}
    >
      <View style={styles.spoilerHeader}>
        {revealed ? (
          <EyeOff size={15} color={palette.cobaltText} strokeWidth={2.4} />
        ) : (
          <Eye size={15} color={palette.textSecondary} strokeWidth={2.4} />
        )}
        <Text
          style={[
            styles.spoilerLabel,
            { color: revealed ? palette.cobaltText : palette.textSecondary },
          ]}
        >
          {revealed ? label.toUpperCase() : `TAP TO REVEAL ${label.toUpperCase()}`}
        </Text>
      </View>
      {revealed ? (
        <Text style={[styles.spoilerText, { color: palette.textPrimary }]}>{text}</Text>
      ) : null}
    </Pressable>
  );
}

export function SessionTopBar({
  title,
  progress,
  progressLabel,
  palette,
  onClose,
  rightSlot,
  barColor,
}: {
  title?: string;
  progress?: number;
  progressLabel?: string;
  palette: Palette;
  onClose: () => void;
  rightSlot?: React.ReactNode;
  barColor?: string;
}) {
  return (
    <View style={[styles.topBar, { borderBottomColor: palette.border, backgroundColor: palette.surface }]}>
      <Pressable
        onPress={() => {
          triggerHaptic('light');
          onClose();
        }}
        hitSlop={10}
        style={[styles.closeCircle, { backgroundColor: palette.surfaceMuted }]}
      >
        <X size={20} color={palette.textPrimary} strokeWidth={2.5} />
      </Pressable>

      <View style={styles.topBarCenter}>
        {typeof progress === 'number' ? (
          <ProgressBar progress={progress} palette={palette} color={barColor ?? palette.emerald} height={14} />
        ) : title ? (
          <Text numberOfLines={1} style={[styles.topBarTitle, { color: palette.textPrimary }]}>
            {title}
          </Text>
        ) : null}
      </View>

      <View style={styles.topBarRight}>
        {rightSlot ? (
          rightSlot
        ) : progressLabel ? (
          <Text style={[styles.progressLabel, { color: palette.textSecondary }]}>{progressLabel}</Text>
        ) : (
          <View style={{ width: 34 }} />
        )}
      </View>
    </View>
  );
}

export function StructuredContent({
  sections,
  spoilers,
  palette,
  onPlayUpgrade,
}: {
  sections: ContentSection[];
  spoilers: SpoilerItem[];
  palette: Palette;
  onPlayUpgrade?: (text: string) => void;
}) {
  if (!sections.length) return null;

  return (
    <View style={{ gap: SPACING.md }}>
      {sections.map((sec, i) => {
        const upperTitle = (sec.title || '').toUpperCase();
        const isAzure = upperTitle.includes('AZURE') || sec.body.includes('Accuracy ') && sec.body.includes('Fluency ');
        const isUpgrade = upperTitle.includes('C1 UPGRADE') || upperTitle.includes('NATURAL POLISH');
        const isChallenge = upperTitle.includes('CHALLENGE') || upperTitle.includes('YOUR TURN');
        const isGrammar = upperTitle.includes('GRAMMAR');
        const isPrudence = upperTitle.includes('SOCIAL') || upperTitle.includes('PRUDENCE');

        const accent = isAzure
          ? palette.sky
          : isChallenge
            ? palette.cobalt
            : isGrammar
              ? palette.violet
              : isUpgrade
                ? palette.emerald
                : isPrudence
                  ? palette.amber
                  : palette.border;

        const softBg = isAzure
          ? palette.skySoft
          : isChallenge
            ? palette.cobaltSoft
            : isGrammar
              ? palette.violetSoft
              : isUpgrade
                ? palette.emeraldSoft
                : isPrudence
                  ? palette.amberSoft
                  : palette.surfaceElevated;

        const labelColor = isAzure
          ? palette.skyText
          : isChallenge
            ? palette.cobaltText
            : isGrammar
              ? palette.violetText
              : isUpgrade
                ? palette.emeraldText
                : isPrudence
                  ? palette.amberText
                  : palette.textSecondary;

        return (
          <View
            key={`${sec.title}-${i}`}
            style={[
              styles.sectionCard,
              {
                backgroundColor: softBg,
                borderColor: accent,
                borderLeftWidth: isChallenge || isAzure || isUpgrade || isGrammar || isPrudence ? 4.5 : 1.5,
              },
            ]}
          >
            {sec.title ? (
              <Text style={[styles.sectionTitle, { color: labelColor }]}>{sec.title}</Text>
            ) : null}

            {sec.body ? (
              <Text style={[styles.sectionBody, { color: palette.textPrimary }]}>
                {sec.body.replace(/••••/g, '—').trim()}
              </Text>
            ) : null}

            {sec.quotes.length > 0 ? (
              <View style={{ gap: SPACING.sm, marginTop: SPACING.sm }}>
                {sec.quotes.map((q, qi) => (
                  <View
                    key={qi}
                    style={[
                      styles.quoteBox,
                      {
                        backgroundColor: palette.surface,
                        borderLeftColor: palette.cobalt,
                        borderColor: palette.border,
                      },
                    ]}
                  >
                    <Text style={[styles.quoteText, { color: palette.textPrimary }]}>{q}</Text>
                    {isUpgrade && onPlayUpgrade ? (
                      <Pressable
                        onPress={() => onPlayUpgrade(q)}
                        style={[styles.inlineAudioBtn, { backgroundColor: palette.cobaltSoft }]}
                      >
                        <Volume2 size={14} color={palette.cobaltText} strokeWidth={2.4} />
                        <Text style={[styles.inlineAudioText, { color: palette.cobaltText }]}>Listen</Text>
                      </Pressable>
                    ) : null}
                  </View>
                ))}
              </View>
            ) : null}

            {sec.spoiler_indices.length > 0 ? (
              <View style={{ gap: SPACING.sm, marginTop: SPACING.sm }}>
                {sec.spoiler_indices.map((si) => {
                  const sp = spoilers[si];
                  if (!sp) return null;
                  return (
                    <SpoilerReveal
                      key={si}
                      label={sp.label}
                      text={sp.text}
                      palette={palette}
                    />
                  );
                })}
              </View>
            ) : null}
          </View>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  buttonBase: {
    borderRadius: RADIUS.lg,
    alignItems: 'center',
    justifyContent: 'center',
  },
  buttonInner: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
  },
  buttonIcon: {
    marginRight: 8,
  },
  buttonText: {
    fontWeight: '800',
    letterSpacing: 0.3,
  },
  pill: {
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: RADIUS.pill,
    alignSelf: 'flex-start',
  },
  pillText: {
    fontSize: 11,
    fontWeight: '800',
    letterSpacing: 0.3,
  },
  spoilerBox: {
    borderWidth: 1.5,
    borderRadius: RADIUS.md,
    padding: SPACING.md,
  },
  spoilerHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  spoilerLabel: {
    fontSize: 11,
    fontWeight: '800',
    letterSpacing: 0.5,
  },
  spoilerText: {
    marginTop: 6,
    fontSize: 15,
    fontWeight: '700',
    lineHeight: 21,
  },
  topBar: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: SPACING.lg,
    paddingVertical: SPACING.md,
    borderBottomWidth: 1.5,
    gap: SPACING.md,
  },
  closeCircle: {
    width: 36,
    height: 36,
    borderRadius: RADIUS.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },
  topBarCenter: {
    flex: 1,
    justifyContent: 'center',
  },
  topBarTitle: {
    fontSize: 16,
    fontWeight: '800',
  },
  topBarRight: {
    minWidth: 36,
    alignItems: 'flex-end',
  },
  progressLabel: {
    fontSize: 13,
    fontWeight: '800',
    fontFamily: MONO_FONT,
  },
  sectionCard: {
    borderRadius: RADIUS.lg,
    borderWidth: 1.5,
    padding: SPACING.md,
  },
  sectionTitle: {
    fontSize: 11.5,
    fontWeight: '800',
    letterSpacing: 0.7,
    marginBottom: 6,
  },
  sectionBody: {
    fontSize: 15,
    lineHeight: 22,
    fontWeight: '500',
  },
  quoteBox: {
    borderRadius: RADIUS.md,
    borderWidth: 1,
    borderLeftWidth: 3.5,
    padding: SPACING.md,
    gap: 8,
  },
  quoteText: {
    fontSize: 14.5,
    lineHeight: 21,
    fontStyle: 'italic',
  },
  inlineAudioBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    alignSelf: 'flex-start',
    gap: 6,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: RADIUS.pill,
  },
  inlineAudioText: {
    fontSize: 12,
    fontWeight: '800',
  },
});
