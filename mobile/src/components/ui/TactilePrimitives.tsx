import * as Haptics from 'expo-haptics';
import {
  BookOpen,
  Bug,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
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
  Target,
  Timer,
  Volume2,
  Wand2,
  Waves,
  X,
  Zap,
} from 'lucide-react-native';
import React, { useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  Animated,
  Easing,
  LayoutAnimation,
  Platform,
  Pressable,
  StyleProp,
  StyleSheet,
  Text,
  UIManager,
  View,
  ViewStyle,
} from 'react-native';
import { getFeedbackPrefs, playSfx } from '../../services/soundEffects';

if (Platform.OS === 'android' && UIManager.setLayoutAnimationEnabledExperimental) {
  try {
    UIManager.setLayoutAnimationEnabledExperimental(true);
  } catch {
    // Fabric / New Arch handles LayoutAnimation automatically
  }
}

function animateLayoutSmooth(): void {
  try {
    LayoutAnimation.configureNext(LayoutAnimation.Presets.easeInEaseOut);
  } catch {
    // ignore if unsupported
  }
}
import { PracticeModuleSpec } from '../../data/modules';
import {
  MONO_FONT,
  ModuleCategory,
  Palette,
  RADIUS,
  SPACING,
  getCategoryTone,
  getReadableOnColor,
  hexToRgba,
  toSentenceCase,
} from '../../theme/colors';
import { ContentSection, SpoilerItem } from '../../types/api';

export function triggerHaptic(kind: 'light' | 'medium' | 'success' | 'error' = 'light'): void {
  if (Platform.OS === 'web') return;
  if (!getFeedbackPrefs().hapticsEnabled) return;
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
  const pressAnim = useRef(new Animated.Value(0)).current;

  const animatePress = (toValue: number) => {
    Animated.spring(pressAnim, {
      toValue,
      friction: 7,
      tension: 260,
      useNativeDriver: true,
    }).start();
  };

  const scheme = (() => {
    switch (variant) {
      case 'success':
        return { bg: palette.emerald, lip: palette.emeraldLip, fg: getReadableOnColor(palette.emerald), border: palette.emeraldLip };
      case 'amber':
        return { bg: palette.amber, lip: palette.amberLip, fg: getReadableOnColor(palette.amber), border: palette.amberLip };
      case 'coral':
        return { bg: palette.coral, lip: palette.coralLip, fg: getReadableOnColor(palette.coral), border: palette.coralLip };
      case 'violet':
        return { bg: palette.violet, lip: palette.violetLip, fg: getReadableOnColor(palette.violet), border: palette.violetLip };
      case 'sky':
        return { bg: palette.sky, lip: palette.skyLip, fg: getReadableOnColor(palette.sky), border: palette.skyLip };
      case 'secondary':
        return { bg: palette.surface, lip: palette.borderLip, fg: palette.textPrimary, border: palette.border };
      case 'ghost':
        return { bg: 'transparent', lip: 'transparent', fg: palette.textSecondary, border: 'transparent' };
      case 'primary':
      default:
        return { bg: palette.cobalt, lip: palette.cobaltLip, fg: getReadableOnColor(palette.cobalt), border: palette.cobaltLip };
    }
  })();

  const isGhost = variant === 'ghost';
  const lipHeight = isGhost ? 0 : compact ? 3 : 4;
  const translateY = pressAnim.interpolate({
    inputRange: [0, 1],
    outputRange: [0, isGhost ? 0 : Math.max(1.5, lipHeight - 1)],
  });
  const scale = pressAnim.interpolate({
    inputRange: [0, 1],
    outputRange: [1, 0.985],
  });

  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={title}
      disabled={disabled || loading}
      onPressIn={() => animatePress(1)}
      onPressOut={() => animatePress(0)}
      onPress={() => {
        triggerHaptic('light');
        playSfx('tap');
        onPress();
      }}
      style={[
        fullWidth ? { width: '100%' } : undefined,
        style,
        disabled ? { opacity: 0.45 } : undefined,
      ]}
    >
      <Animated.View
        style={[
          styles.buttonBase,
          {
            backgroundColor: scheme.bg,
            borderColor: scheme.border,
            borderWidth: isGhost ? 0 : 1.5,
            borderBottomWidth: lipHeight,
            paddingVertical: compact ? 10 : 14,
            paddingHorizontal: compact ? 14 : 20,
            transform: [{ translateY }, { scale }],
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
      </Animated.View>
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
  const anim = useRef(new Animated.Value(clamped)).current;

  useEffect(() => {
    Animated.timing(anim, {
      toValue: clamped,
      duration: 360,
      easing: Easing.out(Easing.cubic),
      useNativeDriver: false,
    }).start();
  }, [clamped, anim]);

  const widthPct = anim.interpolate({
    inputRange: [0, 1],
    outputRange: ['0%', '100%'],
  });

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
      <Animated.View
        style={{
          height: '100%',
          width: widthPct,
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
      </Animated.View>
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
      accessibilityRole="button"
      accessibilityLabel={revealed ? `Hide ${label}` : `Reveal ${label}`}
      onPress={() => {
        triggerHaptic('light');
        playSfx('flip');
        animateLayoutSmooth();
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
          {revealed ? toSentenceCase(label) : toSentenceCase(`Tap to reveal ${label}`)}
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
    <View style={styles.topBar}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel="Close"
        onPress={() => {
          triggerHaptic('light');
          playSfx('tap');
          onClose();
        }}
        hitSlop={10}
        style={[
          styles.closeCircle,
          {
            backgroundColor: hexToRgba(palette.surface, palette.isDark ? 0.56 : 0.74),
            borderColor: hexToRgba(palette.border, palette.isDark ? 0.72 : 0.88),
          },
        ]}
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

const RAW_EMOJI_PREFIX_RE =
  /^[\s\uFE0F\u200D🔊🔈🔉🔇🇪🇸🇺🇸🇬🇧🇨🇦🇦🇺📖📚📘📗📙📕📓🎯🔄🔁🌐🌍🌎🌏🗺️📅📆📌✍️✏️🧩⚡⚠️🔥💡✅❌🏆📊🎙️🗣️💬🧠🚀📝🔗⚙️🟢🟡🔴⚔️🛡️👁️👀📐📏📱📲💻🎭🏟️💼🎧🎤🌊🔍🛠️•·\-─=]+/u;

function stripLeadingDecor(raw: string): string {
  return raw.replace(RAW_EMOJI_PREFIX_RE, '').replace(/^[\s:]+/, '').trim();
}

function cleanInlineEmoji(raw: string): string {
  return raw
    .replace(/\((?:[🇺🇸🇬🇧🇨🇦🇦🇺🇮🇪🇳🇿\s]+)\)/gu, '')
    .replace(/[\u{1F1E6}-\u{1F1FF}]{2}/gu, '')
    .replace(/[📱📲💻🗣️🎭🏟️💼🎧🎤📘📗📙📕📓🎯👁️🌊🔍🛠️🏆]\uFE0F?/gu, '')
    .replace(/\s{2,}/g, ' ')
    .replace(/\s+([.,;!?])/g, '$1')
    .trim();
}

export function ExamplesAccordion({
  title,
  lines,
  palette,
}: {
  title: string;
  lines: string[];
  palette: Palette;
}) {
  const [open, setOpen] = useState(false);
  const count = lines.length;
  return (
    <View
      style={[
        styles.accordionWrap,
        {
          backgroundColor: palette.surface,
          borderColor: open ? palette.violet : palette.border,
          borderBottomColor: open ? palette.violetLip : palette.borderLip,
        },
      ]}
    >
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={open ? `Hide ${count} examples` : `Show ${count} examples`}
        onPress={() => {
          triggerHaptic('light');
          playSfx('tap');
          animateLayoutSmooth();
          setOpen((v) => !v);
        }}
        style={styles.accordionHeader}
      >
        <View style={[styles.accordionIconBox, { backgroundColor: palette.violetSoft }]}>
          <BookOpen size={15} color={palette.violetText} strokeWidth={2.5} />
        </View>
        <Text style={[styles.accordionTitle, { color: palette.textPrimary }]}>
          {open ? `Hide ${count} examples` : title || `Show ${count} examples`}
        </Text>
        <View style={[styles.accordionCountPill, { backgroundColor: palette.violetSoft }]}>
          <Text style={[styles.accordionCountText, { color: palette.violetText }]}>{count}</Text>
        </View>
        {open ? (
          <ChevronUp size={18} color={palette.violetText} strokeWidth={2.6} />
        ) : (
          <ChevronDown size={18} color={palette.textSecondary} strokeWidth={2.6} />
        )}
      </Pressable>
      {open ? (
        <View style={[styles.accordionBody, { borderTopColor: palette.border }]}>
          {lines.map((line, idx) => {
            const cleaned = line.replace(/^\d+\.\s*/, '').trim();
            return (
              <View
                key={idx}
                style={[
                  styles.exampleItem,
                  { backgroundColor: palette.surfaceElevated, borderLeftColor: palette.violet },
                ]}
              >
                <Text style={[styles.exampleNum, { color: palette.violetText }]}>{idx + 1}</Text>
                <Text style={[styles.exampleText, { color: palette.textPrimary }]}>{cleaned}</Text>
              </View>
            );
          })}
        </View>
      ) : null}
    </View>
  );
}

type ParsedBlock =
  | { kind: 'step_header'; title: string; step: number; total: number }
  | { kind: 'term_intro'; index?: string; term: string; badge?: string }
  | { kind: 'term_pron'; term: string; ipa: string; guide?: string }
  | { kind: 'focus_sound'; badge: string; title: string; ipas: string[]; tip: string }
  | { kind: 'score_strip'; items: { label: string; score: number; outOf: number }[] }
  | { kind: 'audio_instruction'; text: string }
  | { kind: 'target_term'; eyebrow: string; terms: string[]; round?: string; isBoss?: boolean }
  | { kind: 'boss_alert'; text: string }
  | { kind: 'meta_badges'; items: string[] }
  | { kind: 'field'; label: string; value: string; isSpoiler?: boolean; spoilerText?: string; isMono?: boolean }
  | { kind: 'challenge'; label: string; body: string }
  | { kind: 'context_shift'; label: string; body: string; contextBadge?: string }
  | { kind: 'tip'; text: string }
  | { kind: 'grammar'; label: string; lines: string[] }
  | { kind: 'examples'; label: string; lines: string[] }
  | { kind: 'paragraph'; text: string };

const KNOWN_FIELD_LABELS = [
  'PRONUNCIATION',
  'SPANISH MEANING',
  'MEANING',
  'DEFINITION',
  'PRIMARY CONTEXT',
  'OTHER CONTEXT',
  'GLOBAL ENGLISH',
  'REGIONAL USAGE',
  'NEXT REVIEW',
  'COLLOCATIONS',
  'SYNONYMS',
  'USAGE',
  'REGISTER',
  'SOCIAL REGISTER',
];

function parseNativeSectionBlocks(
  rawTitle: string,
  rawBody: string,
  spoilers: SpoilerItem[],
  spoilerIndices: number[],
): { blocks: ParsedBlock[]; consumedSpoilerIdxs: Set<number> } {
  const consumed = new Set<number>();
  const availableSpoilers = spoilerIndices.filter((si) => Boolean(spoilers[si]));
  let spoilerCursor = 0;

  const takeNextSpoiler = (): { idx: number; item: SpoilerItem } | null => {
    while (spoilerCursor < availableSpoilers.length) {
      const idx = availableSpoilers[spoilerCursor++];
      if (spoilers[idx]) {
        consumed.add(idx);
        return { idx, item: spoilers[idx] };
      }
    }
    return null;
  };

  const blocks: ParsedBlock[] = [];
  const normalizedBody = String(rawBody || '')
    .replace(/\\n\\n/g, '\n\n')
    .replace(/\\n/g, '\n')
    .replace(/(?<!\w)\/nn(?!\w)/gi, '\n\n');
  const cleanTitle = stripLeadingDecor((rawTitle || '').replace(/\\n/g, ' '));
  const titleUpper = cleanTitle.toUpperCase();
  let stepHeader: { kind: 'step_header'; title: string; step: number; total: number } | null = null;
  const targetTermBlocks: ParsedBlock[] = [];

  const titleStepMatch = cleanTitle.match(/^(.*?)\s*[—\-–]\s*STEP\s+(\d+)\s*(?:OF|\/)\s*(\d+)\b/i);
  if (titleStepMatch) {
    stepHeader = {
      kind: 'step_header',
      title: titleStepMatch[1].replace(/\[[●○\s]+\]/g, '').trim() || 'Practice Step',
      step: parseInt(titleStepMatch[2], 10),
      total: parseInt(titleStepMatch[3], 10),
    };
  }

  // Standalone EXAMPLES (N) section
  if (/^EXAMPLES\s*(\(\d+\))?/i.test(titleUpper)) {
    const exLines = rawBody
      .split(/\n+/)
      .map((l) => l.trim())
      .filter((l) => l.length > 0);
    if (exLines.length > 0) {
      blocks.push({ kind: 'examples', label: `Show ${exLines.length} examples`, lines: exLines });
      return { blocks, consumedSpoilerIdxs: consumed };
    }
  }

  // Standalone GRAMMAR section
  if (titleUpper.includes('GRAMMAR')) {
    const gLines = rawBody
      .split(/\n+/)
      .map((l) => l.replace(/^[•·\-]\s*/, '').trim())
      .filter((l) => l.length > 0);
    if (gLines.length > 0) {
      blocks.push({ kind: 'grammar', label: 'Grammar Bonus (Optional)', lines: gLines });
      return { blocks, consumedSpoilerIdxs: consumed };
    }
  }

  // Parse body line-by-line / paragraph-by-paragraph for flat Telegram-style sections
  const paragraphs = normalizedBody
    .split(/\n\s*\n/)
    .map((p) => p.replace(/^[\s\\n]+|[\s\\n]+$/g, '').trim())
    .filter((p) => p.length > 0 && !/^(?:\\n|\s|─|=|-)+$/.test(p));

  let inGrammar = false;
  let grammarLines: string[] = [];
  let inExamples = false;
  let exampleLines: string[] = [];
  const metaBadges: string[] = [];

  const flushGrammar = () => {
    if (grammarLines.length > 0) {
      blocks.push({ kind: 'grammar', label: 'Grammar Bonus (Optional)', lines: grammarLines });
      grammarLines = [];
    }
    inGrammar = false;
  };

  const flushExamples = () => {
    if (exampleLines.length > 0) {
      blocks.push({ kind: 'examples', label: `Show ${exampleLines.length} examples`, lines: exampleLines });
      exampleLines = [];
    }
    inExamples = false;
  };

  for (const para of paragraphs) {
    const stripped = stripLeadingDecor(para);
    const upper = stripped.toUpperCase();

    if (/^EXAMPLES\s*(\(\d+\))?/i.test(upper)) {
      flushGrammar();
      inExamples = true;
      const afterLines = para
        .split(/\n+/)
        .slice(1)
        .map((l) => l.trim())
        .filter(Boolean);
      if (afterLines.length) exampleLines.push(...afterLines);
      continue;
    }

    if (inExamples) {
      const exCandidates = para
        .split(/\n+/)
        .map((l) => l.trim())
        .filter(Boolean);
      if (exCandidates.every((c) => /^\d+\.\s/.test(c))) {
        exampleLines.push(...exCandidates);
        continue;
      }
      flushExamples();
    }

    const bodyStepMatch = stripped.match(/^(.*?)\s*[—\-–]\s*STEP\s+(\d+)\s*(?:OF|\/)\s*(\d+)\b/i);
    if (bodyStepMatch) {
      stepHeader = {
        kind: 'step_header',
        title: bodyStepMatch[1].replace(/\[[●○\s]+\]/g, '').trim() || 'Practice step',
        step: parseInt(bodyStepMatch[2], 10),
        total: parseInt(bodyStepMatch[3], 10),
      };
      continue;
    }

    // Score strip (e.g. "Spelling 8/10 • Naturalness 7/10 • 🌊 Flow 7/10")
    if (/[•·|]/.test(stripped) && /\b\d+(?:\.\d+)?\s*\/\s*10\b/.test(stripped)) {
      const scoreParts = stripped
        .split(/\s*[•·|]\s*/)
        .map((part) => stripLeadingDecor(cleanInlineEmoji(part)))
        .map((part) => part.match(/^([A-Za-zÀ-ÿ\s&]+?)\s+(\d+(?:\.\d+)?)\s*\/\s*(\d+)$/))
        .filter((m): m is RegExpMatchArray => Boolean(m));
      if (scoreParts.length >= 2) {
        blocks.push({
          kind: 'score_strip',
          items: scoreParts.map((m) => ({
            label: toSentenceCase(m[1].trim()),
            score: Number(m[2]),
            outOf: Number(m[3]),
          })),
        });
        continue;
      }
    }

    // Focus sound card (Shadowing / Connected speech)
    const focusSoundMatch = stripped.match(/^FOCUS\s+SOUND(?:\s+(\d+))?\s*:\s*(.+)$/i);
    if (focusSoundMatch) {
      const badge = focusSoundMatch[1] ? `Focus sound ${focusSoundMatch[1]}` : 'Focus sound';
      let rest = cleanInlineEmoji(focusSoundMatch[2].trim());
      let tip = '';
      const dashSplit = rest.split(/\s*[—–]\s+/);
      if (dashSplit.length >= 2) {
        rest = dashSplit[0].trim();
        tip = dashSplit.slice(1).join(' — ').trim();
      }
      const ipaBlockMatch = rest.match(/\[IPA:\s*([^\]]+)\]/i);
      const ipas = ipaBlockMatch
        ? ipaBlockMatch[1].split(',').map((s) => s.trim()).filter(Boolean)
        : [];
      const title = rest.replace(/\[IPA:\s*[^\]]+\]/i, '').trim();
      blocks.push({ kind: 'focus_sound', badge, title, ipas, tip });
      continue;
    }

    // Term + IPA + optional guide (Active recall card line: "FRIVOLOUS /ˈfrɪvələs/ (FRIV-uh-lus)")
    const termPronMatch = stripped.match(/^([A-Za-z0-9'’\-.,!? ]{2,48}?)\s+(\/[^/]+\/)(?:\s*\(([^)]+)\))?\s*$/);
    if (termPronMatch && !/^[A-Z]+:/.test(stripped)) {
      blocks.push({
        kind: 'term_pron',
        term: toSentenceCase(cleanInlineEmoji(termPronMatch[1].trim())),
        ipa: termPronMatch[2].trim(),
        guide: termPronMatch[3]?.trim(),
      });
      continue;
    }

    // Shadowing audio instruction line
    if (/^listen to the audio\b/i.test(stripped)) {
      blocks.push({ kind: 'audio_instruction', text: cleanInlineEmoji(stripped) });
      continue;
    }

    if (upper.startsWith('PRACTICE —') || upper.startsWith('PRACTICE -') || upper.startsWith('STEP ')) {
      const cleanStep = stripped.replace(/\s*\[[●○\s]+\]\s*/g, '').trim();
      if (cleanStep) metaBadges.push(cleanStep);
      continue;
    }

    // Split multi-line paragraphs where a label like TARGET TERM / CONTEXT sits on its own line
    const expandedLines = para
      .split(/\n+/)
      .map((l) => l.trim())
      .filter(Boolean);
    const hasSplitLabel =
      expandedLines.length > 1 &&
      expandedLines.some((ln) => {
        const u = stripLeadingDecor(ln).toUpperCase();
        return (
          u.startsWith('TARGET TERM:') ||
          u.startsWith('BONUS TARGET TERM:') ||
          /^TURN\s+\d+\s+TARGET TERM:/i.test(u) ||
          u.startsWith('COMBINE TERMS:') ||
          u.startsWith('CONTEXT:') ||
          u.startsWith('CONTEXT & SCENARIO:') ||
          u.startsWith('CONTEXT AND SCENARIO:') ||
          u.startsWith('SCENARIO:') ||
          u.startsWith('CONTEXT SHIFT:') ||
          u.startsWith('BOSS TERM:') ||
          u.startsWith('CHALLENGE:')
        );
      });
    const units = hasSplitLabel ? expandedLines : [para];

    for (const unit of units) {
      const uStripped = stripLeadingDecor(unit);
      const uUpper = uStripped.toUpperCase();

      const targetMatch = uStripped.match(/^(BONUS TARGET TERM|TURN\s+\d+\s+TARGET TERM|TARGET TERM|COMBINE TERMS)\s*:\s*(.+)$/i);
      if (targetMatch) {
        flushGrammar();
        const eyebrowRaw = targetMatch[1].toUpperCase();
        const rest = targetMatch[2].trim();
        const isBoss = /\bBOSS\b/i.test(rest);
        const roundMatch = rest.match(/ROUND\s+\d+\s*\/\s*\d+/i);
        const round = roundMatch ? roundMatch[0].toUpperCase().replace(/\s+/g, ' ') : undefined;
        const cleanedTermText = rest
          .replace(/ROUND\s+\d+\s*\/\s*\d+/gi, '')
          .replace(/[⚔️🛡️]*\s*\bBOSS\b/gi, '')
          .replace(/[•·]+/g, ' ')
          .replace(/\s{2,}/g, ' ')
          .trim();
        const terms = eyebrowRaw === 'COMBINE TERMS'
          ? cleanedTermText.split(/\s*\+\s*|\s*,\s*/).map((t) => t.trim()).filter(Boolean)
          : cleanedTermText ? [cleanedTermText] : [];
        if (terms.length > 0) {
          targetTermBlocks.push({
            kind: 'target_term',
            eyebrow: eyebrowRaw,
            terms,
            round,
            isBoss,
          });
        }
        continue;
      }

      if (uUpper.startsWith('BOSS TERM:')) {
        flushGrammar();
        blocks.push({ kind: 'boss_alert', text: cleanInlineEmoji(uStripped.slice('BOSS TERM:'.length).trim()) });
        continue;
      }

      if (uUpper.startsWith('CONTEXT SHIFT:')) {
        flushGrammar();
        const body = uStripped.slice('CONTEXT SHIFT:'.length).trim();
        blocks.push({ kind: 'context_shift', label: 'Context shift', body: cleanInlineEmoji(body) });
        continue;
      }

      const scenarioMatch = uStripped.match(/^(?:CONTEXT\s*(?:&|AND)\s*SCENARIO|SCENARIO|CONTEXT)\s*:\s*(.+)$/i);
      if (scenarioMatch) {
        flushGrammar();
        const rawBody = cleanInlineEmoji(scenarioMatch[1].trim());
        const badgeM = rawBody.match(/\s*\((Primary Context|Other Context|Secondary Context)\)\s*$/i);
        const contextBadge = badgeM ? toSentenceCase(badgeM[1]) : undefined;
        const body = badgeM ? rawBody.slice(0, badgeM.index).trim() : rawBody;
        const label = /scenario/i.test(uStripped.split(':')[0] || '') ? 'Context & scenario' : 'Context';
        blocks.push({ kind: 'context_shift', label, body, contextBadge });
        continue;
      }

      // Numbered term intro card (e.g. "1. PLAY DEVIL'S ADVOCATE • [FULL IDIOM]")
      const termIntroMatch = uStripped.match(/^(?:(\d+)\.\s+)?(.+?)\s*[•·]\s*\[([^\]]+)\]\s*$/);
      if (termIntroMatch && !/STEP|TERMS|MIN/i.test(termIntroMatch[3])) {
        flushGrammar();
        blocks.push({
          kind: 'term_intro',
          index: termIntroMatch[1],
          term: toSentenceCase(cleanInlineEmoji(termIntroMatch[2])),
          badge: toSentenceCase(termIntroMatch[3].trim()),
        });
        continue;
      }

      if (uUpper.startsWith('RETRIEVAL-FIRST:')) {
        flushGrammar();
        const cleanedTip = cleanInlineEmoji(uStripped.replace(/👁️?/gu, '').replace(/\s{2,}/g, ' ').trim());
        blocks.push({ kind: 'tip', text: cleanedTip });
        continue;
      }

      if (uUpper.startsWith('CHALLENGE:') || uUpper === 'CHALLENGE') {
        flushGrammar();
        const body = uStripped.replace(/^CHALLENGE\s*:?\s*/i, '').trim();
        blocks.push({ kind: 'challenge', label: 'Challenge', body: cleanInlineEmoji(body) });
        continue;
      }

      if (hasSplitLabel) {
        const cleanUnit = cleanInlineEmoji(uStripped.replace(/••••/g, '').trim());
        if (cleanUnit) {
          blocks.push({ kind: 'paragraph', text: cleanUnit });
        }
      }
    }

    if (
      hasSplitLabel ||
      /^(BONUS TARGET TERM|TURN\s+\d+\s+TARGET TERM|TARGET TERM|COMBINE TERMS)\s*:/i.test(stripped) ||
      /^(?:CONTEXT\s*(?:&|AND)\s*SCENARIO|SCENARIO|CONTEXT SHIFT|CONTEXT|BOSS TERM|RETRIEVAL-FIRST)\s*:/i.test(stripped) ||
      /^(?:\d+\.\s+)?.+?\s*[•·]\s*\[([^\]]+)\]\s*$/.test(stripped) && !/STEP|TERMS|MIN/i.test(stripped) ||
      upper.startsWith('CHALLENGE:') ||
      upper === 'CHALLENGE'
    ) {
      continue;
    }

    if (
      upper.startsWith('GRAMMAR BONUS') ||
      upper.startsWith('SUGGESTED GRAMMAR') ||
      upper.startsWith('GRAMMAR EXAMPLES')
    ) {
      inGrammar = true;
      const linesInPara = para
        .split(/\n+/)
        .map((l) => l.replace(/^[•·\-]\s*/, '').trim())
        .filter(Boolean);
      const firstClean = stripLeadingDecor(linesInPara[0] || '');
      // Keep inline value after colon on the header line (e.g. "SUGGESTED GRAMMAR (...): MIXED CONDITIONALS (If + ...)")
      const afterColonMatch = firstClean.match(/^(?:SUGGESTED GRAMMAR|GRAMMAR BONUS)(?:\s*\([^)]*\))?\s*:\s*(.+)$/i);
      if (afterColonMatch && afterColonMatch[1].trim()) {
        grammarLines.push(`Structure: ${afterColonMatch[1].trim()}`);
      }
      if (linesInPara.length > 1) {
        grammarLines.push(...linesInPara.slice(1));
      }
      continue;
    }

    if (
      upper.startsWith('HOW IT WORKS:') ||
      upper.startsWith('EASY STARTER') ||
      upper.startsWith('KEY RULE:') ||
      upper.startsWith('DE QUÉ TRATA:') ||
      upper.startsWith('DE QUE TRATA:')
    ) {
      inGrammar = true;
      const gLines = para
        .split(/\n+/)
        .map((l) => l.replace(/^[•·\-]\s*/, '').trim())
        .filter(Boolean);
      grammarLines.push(...gLines);
      continue;
    }

    if (inGrammar) {
      const gCandidates = para
        .split(/\n+/)
        .map((l) => l.replace(/^[•·\-]\s*/, '').trim())
        .filter(Boolean);
      if (
        gCandidates.every(
          (c) =>
            /^(Structure|Formula|Starter|Easy starter|Example|How it works|De qu[eé] trata|Key rule|Explanation|Tip)/i.test(
              stripLeadingDecor(c),
            ) || para.startsWith('•'),
        )
      ) {
        grammarLines.push(...gCandidates);
        continue;
      }
      flushGrammar();
    }

    const matchedField = KNOWN_FIELD_LABELS.find((lbl) => upper.startsWith(`${lbl}:`));
    if (matchedField) {
      const rawVal = stripped.slice(matchedField.length + 1).trim();
      const hasSpoilerMarker = rawVal.includes('••••') || matchedField === 'SPANISH MEANING';
      if (hasSpoilerMarker) {
        const sp = takeNextSpoiler();
        if (sp) {
          blocks.push({
            kind: 'field',
            label: matchedField,
            value: '',
            isSpoiler: true,
            spoilerText: sp.item.text,
          });
          continue;
        }
        const cleanedFallback = rawVal.replace(/••••/g, '').trim();
        if (cleanedFallback) {
          blocks.push({ kind: 'field', label: matchedField, value: cleanInlineEmoji(cleanedFallback) });
        } else {
          blocks.push({
            kind: 'field',
            label: matchedField,
            value: 'Tap Peek Card or open Word Details to see the meaning.',
          });
        }
        continue;
      }
      blocks.push({
        kind: 'field',
        label: matchedField,
        value: cleanInlineEmoji(rawVal.replace(/••••/g, '').trim()),
        isMono: matchedField === 'PRONUNCIATION',
      });
      continue;
    }

    const cleanPara = cleanInlineEmoji(stripped.replace(/••••/g, '').trim());
    if (cleanPara) {
      blocks.push({ kind: 'paragraph', text: cleanPara });
    }
  }

  flushGrammar();
  flushExamples();

  if (metaBadges.length > 0) {
    blocks.unshift({ kind: 'meta_badges', items: metaBadges });
  }
  if (targetTermBlocks.length > 0) {
    blocks.unshift(...targetTermBlocks);
  }
  if (stepHeader) {
    blocks.unshift(stepHeader);
  }

  return { blocks, consumedSpoilerIdxs: consumed };
}

function parseGrammarBonusFields(lines: string[]): {
  structure: string;
  formula: string;
  starter: string;
  keyRule: string;
  spanishTip: string;
  extras: string[];
} {
  let structure = '';
  let formula = '';
  let starter = '';
  let keyRule = '';
  let spanishTip = '';
  const extras: string[] = [];

  for (const raw of lines) {
    const clean = stripLeadingDecor(raw.replace(/^[•·\-]\s*/, '').trim());
    if (!clean) continue;
    if (/^structure\s*:/i.test(clean)) {
      const val = clean.replace(/^structure\s*:\s*/i, '').trim();
      // Split inline formula if formatted as "Name (If + ...)"
      if (!formula && val.includes('(') && val.endsWith(')')) {
        const parenIdx = val.indexOf('(');
        structure = val.slice(0, parenIdx).trim();
        formula = val.slice(parenIdx + 1, -1).trim();
      } else {
        structure = val;
      }
    } else if (/^formula\s*:/i.test(clean)) {
      formula = clean.replace(/^formula\s*:\s*/i, '').trim();
    } else if (/^(?:easy\s+)?starter(?:\s*\([^)]*\))?\s*:/i.test(clean)) {
      starter = clean.replace(/^(?:easy\s+)?starter(?:\s*\([^)]*\))?\s*:\s*/i, '').trim();
    } else if (/^(?:key rule|how it works)\s*:/i.test(clean)) {
      keyRule = clean.replace(/^(?:key rule|how it works)\s*:\s*/i, '').trim();
    } else if (/^de qu[eé] trata\s*:/i.test(clean)) {
      spanishTip = clean.replace(/^de qu[eé] trata\s*:\s*/i, '').trim();
    } else {
      extras.push(clean);
    }
  }

  return { structure, formula, starter, keyRule, spanishTip, extras };
}

function GrammarBonusCard({
  lines,
  palette,
}: {
  lines: string[];
  palette: Palette;
}) {
  const [detailsOpen, setDetailsOpen] = useState(false);
  const { structure, formula, starter, keyRule, spanishTip, extras } = parseGrammarBonusFields(lines);
  const hasDetails = Boolean(keyRule || spanishTip || extras.length > 0);
  const hasStructured = Boolean(structure || formula || starter || hasDetails);

  if (!hasStructured) {
    return null;
  }

  return (
    <View
      style={[
        styles.grammarCard,
        {
          backgroundColor: palette.violetSoft,
          borderColor: palette.violet,
        },
      ]}
    >
      {/* Header Row */}
      <View style={styles.grammarHeaderRow}>
        <View style={[styles.grammarBadgeIcon, { backgroundColor: palette.violet }]}>
          <Sparkles size={12} color="#FFFFFF" strokeWidth={2.6} />
        </View>
        <Text style={[styles.grammarEyebrow, { color: palette.violetText }]}>Grammar bonus</Text>
        <View style={[styles.grammarOptionalPill, { backgroundColor: palette.surface }]}>
          <Text style={[styles.grammarOptionalText, { color: palette.violetText }]}>Optional</Text>
        </View>
      </View>

      {/* Structure Title */}
      {structure ? (
        <Text style={[styles.grammarStructureTitle, { color: palette.textPrimary }]}>
          {toSentenceCase(structure)}
        </Text>
      ) : null}

      {/* Formula & Starter Clean Inset Strips */}
      {formula ? (
        <View style={[styles.grammarStrip, { backgroundColor: palette.surface, borderColor: palette.border }]}>
          <Text style={[styles.grammarStripLabel, { color: palette.violetText }]}>Formula</Text>
          <Text style={[styles.grammarFormulaText, { color: palette.textPrimary }]}>{formula}</Text>
        </View>
      ) : null}

      {starter ? (
        <View style={[styles.grammarStrip, { backgroundColor: palette.surface, borderColor: palette.border }]}>
          <Text style={[styles.grammarStripLabel, { color: palette.emeraldText }]}>Starter</Text>
          <Text style={[styles.grammarStarterText, { color: palette.textPrimary }]}>{starter}</Text>
        </View>
      ) : null}

      {/* Collapsible Explanation Drawer (Key Rule + Spanish Tip) */}
      {hasDetails ? (
        <View style={styles.grammarDetailsWrap}>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={detailsOpen ? 'Hide grammar explanation' : 'Show grammar explanation'}
            onPress={() => {
              triggerHaptic('light');
              playSfx('tap');
              animateLayoutSmooth();
              setDetailsOpen((v) => !v);
            }}
            style={[
              styles.grammarToggleBtn,
              {
                backgroundColor: palette.surface,
                borderColor: detailsOpen ? palette.violet : palette.border,
              },
            ]}
          >
            <HelpCircle size={14} color={palette.violetText} strokeWidth={2.4} />
            <Text style={[styles.grammarToggleText, { color: palette.violetText }]}>
              {detailsOpen
                ? 'Hide explanation'
                : spanishTip && keyRule
                  ? 'How it works (EN · ES)'
                  : 'How it works'}
            </Text>
            {detailsOpen ? (
              <ChevronUp size={16} color={palette.violetText} strokeWidth={2.6} />
            ) : (
              <ChevronDown size={16} color={palette.violetText} strokeWidth={2.6} />
            )}
          </Pressable>

          {detailsOpen ? (
            <View style={{ gap: SPACING.xs + 2, marginTop: SPACING.xs + 2 }}>
              {keyRule ? (
                <View style={[styles.grammarDetailBlock, { backgroundColor: palette.surface, borderLeftColor: palette.violet }]}>
                  <Text style={[styles.grammarStripLabel, { color: palette.violetText }]}>Key rule</Text>
                  <Text style={[styles.grammarDetailText, { color: palette.textPrimary }]}>{keyRule}</Text>
                </View>
              ) : null}
              {spanishTip ? (
                <View style={[styles.grammarDetailBlock, { backgroundColor: palette.surface, borderLeftColor: palette.cobalt }]}>
                  <Text style={[styles.grammarStripLabel, { color: palette.cobaltText }]}>Spanish tip</Text>
                  <Text style={[styles.grammarDetailText, { color: palette.textPrimary }]}>{spanishTip}</Text>
                </View>
              ) : null}
              {extras.map((ex, idx) => (
                <View key={idx} style={[styles.grammarDetailBlock, { backgroundColor: palette.surface, borderLeftColor: palette.borderLip }]}>
                  <Text style={[styles.grammarDetailText, { color: palette.textPrimary }]}>{ex}</Text>
                </View>
              ))}
            </View>
          ) : null}
        </View>
      ) : null}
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
        const rawCleanTitle = stripLeadingDecor(sec.title || '');
        const upperTitle = rawCleanTitle.toUpperCase();
        const isAzure =
          upperTitle.includes('AZURE') ||
          (sec.body.includes('Accuracy ') && sec.body.includes('Fluency '));
        const isUpgrade =
          upperTitle.includes('C1 UPGRADE') || upperTitle.includes('NATURAL POLISH');
        const isChallengeSec =
          upperTitle === 'CHALLENGE' || upperTitle.includes('YOUR TURN');
        const isPrudence =
          upperTitle.includes('SOCIAL') || upperTitle.includes('PRUDENCE');
        const isGoodFeedback =
          upperTitle.includes('WHAT YOU DID WELL') ||
          upperTitle === 'STRENGTHS' ||
          upperTitle.includes('GOOD JOB');
        const isFixFeedback =
          upperTitle.includes('WHAT TO FIX') ||
          upperTitle === 'FIXES' ||
          upperTitle.includes('COMMON MISTAKES') ||
          upperTitle.includes('TO IMPROVE');
        const isSuggestionFeedback =
          upperTitle === 'SUGGESTIONS' ||
          upperTitle.includes('SUGGESTION') ||
          upperTitle === 'TIPS';

        // Special styled feedback cards (What you did well / What to fix / Suggestions)
        if (isGoodFeedback || isFixFeedback || isSuggestionFeedback) {
          const accent = isGoodFeedback ? palette.emerald : isFixFeedback ? palette.amber : palette.cobalt;
          const softBg = isGoodFeedback ? palette.surface : isFixFeedback ? palette.surface : palette.surface;
          const iconBg = isGoodFeedback ? palette.emeraldSoft : isFixFeedback ? palette.amberSoft : palette.cobaltSoft;
          const labelColor = isGoodFeedback ? palette.emeraldText : isFixFeedback ? palette.amberText : palette.cobaltText;
          const FbIcon = isGoodFeedback ? CheckCircle2 : isFixFeedback ? PenLine : Sparkles;
          const cleanedFbBody = cleanInlineEmoji(
            sec.body
              .replace(/\\n\\n/g, '\n\n')
              .replace(/\\n/g, '\n')
              .replace(/••••/g, '')
              .trim(),
          );
          return (
            <View
              key={`${sec.title}-${i}`}
              style={[
                styles.sectionCard,
                { backgroundColor: softBg, borderColor: accent, borderLeftWidth: 4.5, gap: 6 },
              ]}
            >
              <View style={styles.contextHeaderRow}>
                <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, flex: 1 }}>
                  <View style={[styles.feedbackIconChip, { backgroundColor: iconBg }]}>
                    <FbIcon size={14} color={labelColor} strokeWidth={2.6} />
                  </View>
                  <Text style={[styles.feedbackCardTitle, { color: labelColor }]}>
                    {toSentenceCase(rawCleanTitle)}
                  </Text>
                </View>
              </View>
              {cleanedFbBody ? (
                <Text style={[styles.sectionBody, { color: palette.textPrimary }]}>
                  {cleanedFbBody}
                </Text>
              ) : null}
              {sec.quotes.length > 0 ? (
                <View style={{ gap: SPACING.xs + 2, marginTop: 2 }}>
                  {sec.quotes.map((q, qi) => (
                    <View
                      key={qi}
                      style={[
                        styles.quoteBox,
                        { backgroundColor: iconBg, borderLeftColor: accent, borderColor: palette.border },
                      ]}
                    >
                      <Text style={[styles.quoteText, { color: palette.textPrimary }]}>
                        {cleanInlineEmoji(q.replace(/\\n/g, ' '))}
                      </Text>
                    </View>
                  ))}
                </View>
              ) : null}
            </View>
          );
        }

        // Special styled feedback cards (Azure / Upgrade / Prudence)
        if (isAzure || isUpgrade || isPrudence) {
          const accent = isAzure ? palette.sky : isUpgrade ? palette.emerald : palette.amber;
          const softBg = isAzure ? palette.skySoft : isUpgrade ? palette.emeraldSoft : palette.amberSoft;
          const labelColor = isAzure ? palette.skyText : isUpgrade ? palette.emeraldText : palette.amberText;

          return (
            <View
              key={`${sec.title}-${i}`}
              style={[
                styles.sectionCard,
                { backgroundColor: softBg, borderColor: accent, borderLeftWidth: 4.5 },
              ]}
            >
              {rawCleanTitle ? (
                <Text style={[styles.sectionTitle, { color: labelColor }]}>{rawCleanTitle}</Text>
              ) : null}
              {sec.body ? (
                <Text style={[styles.sectionBody, { color: palette.textPrimary }]}>
                  {cleanInlineEmoji(sec.body.replace(/••••/g, '').trim())}
                </Text>
              ) : null}
              {sec.quotes.length > 0 ? (
                <View style={{ gap: SPACING.sm, marginTop: SPACING.sm }}>
                  {sec.quotes.map((q, qi) => (
                    <View
                      key={qi}
                      style={[
                        styles.quoteBox,
                        { backgroundColor: palette.surface, borderLeftColor: accent, borderColor: palette.border },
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
            </View>
          );
        }

        // Dedicated standalone Challenge section
        if (isChallengeSec) {
          return (
            <View
              key={`${sec.title}-${i}`}
              style={[
                styles.sectionCard,
                {
                  backgroundColor: palette.cobaltSoft,
                  borderColor: palette.cobalt,
                  borderLeftWidth: 5,
                },
              ]}
            >
              <Text style={[styles.sectionTitle, { color: palette.cobaltText }]}>
                {rawCleanTitle || 'CHALLENGE'}
              </Text>
              <Text style={[styles.challengeBodyText, { color: palette.textPrimary }]}>
                {cleanInlineEmoji(sec.body.replace(/••••/g, '').trim())}
              </Text>
            </View>
          );
        }

        // Smart native parser for vocab cards, practice steps, grammar bonus & examples
        const { blocks, consumedSpoilerIdxs } = parseNativeSectionBlocks(
          sec.title,
          sec.body,
          spoilers,
          sec.spoiler_indices,
        );
        const remainingSpoilers = sec.spoiler_indices.filter((si) => !consumedSpoilerIdxs.has(si));
        const hasTitleBadge =
          rawCleanTitle &&
          !/^EXAMPLES\s*(\(\d+\))?/i.test(upperTitle) &&
          !upperTitle.includes('GRAMMAR') &&
          !/[—\-–]\s*STEP\s+\d+\s*(?:OF|\/)\s*\d+/i.test(rawCleanTitle);

        const headerPartsMatch = rawCleanTitle.match(/^(?:(\d+)\.\s+)?(.+?)\s*[•·]\s*\[([^\]]+)\]\s*$/);
        const isHeaderTermIntro = Boolean(
          headerPartsMatch && !/STEP|TERMS|MIN/i.test(headerPartsMatch[3]),
        );
        const headerMainTitle = headerPartsMatch
          ? toSentenceCase(headerPartsMatch[2].trim())
          : toSentenceCase(rawCleanTitle);
        const headerMetaBadge = headerPartsMatch
          ? headerPartsMatch[3].replace(/\s*[•·]\s*/g, ' · ').toLowerCase().trim()
          : undefined;

        return (
          <View key={`${sec.title}-${i}`} style={{ gap: SPACING.sm + 3 }}>
            {hasTitleBadge ? (
              isHeaderTermIntro && headerPartsMatch ? (
                <View
                  style={[
                    styles.termIntroCard,
                    {
                      backgroundColor: palette.cobaltSoft,
                      borderColor: palette.cobalt,
                      borderBottomColor: palette.cobaltLip,
                    },
                  ]}
                >
                  <View style={styles.termIntroTop}>
                    {headerPartsMatch[1] ? (
                      <View style={[styles.termIndexPill, { backgroundColor: palette.cobalt }]}>
                        <Text style={[styles.termIndexText, { color: getReadableOnColor(palette.cobalt) }]}>
                          {`#${headerPartsMatch[1]}`}
                        </Text>
                      </View>
                    ) : null}
                    <BadgePill
                      label={toSentenceCase(headerPartsMatch[3].trim())}
                      bg={palette.surface}
                      fg={palette.violetText}
                    />
                  </View>
                  <Text style={[styles.termIntroTitle, { color: palette.textPrimary }]}>
                    {headerMainTitle}
                  </Text>
                </View>
              ) : (
                <View
                  style={[
                    styles.nativeHeaderStrip,
                    { backgroundColor: palette.surfaceElevated, borderColor: palette.border },
                  ]}
                >
                  <View style={[styles.nativeHeaderIcon, { backgroundColor: palette.cobaltSoft }]}>
                    <BookOpen size={14} color={palette.cobaltText} strokeWidth={2.5} />
                  </View>
                  <Text numberOfLines={1} style={[styles.nativeHeader, { color: palette.textPrimary }]}>
                    {headerMainTitle}
                  </Text>
                  {headerMetaBadge ? (
                    <BadgePill label={headerMetaBadge} bg={palette.cobaltSoft} fg={palette.cobaltText} mono />
                  ) : null}
                </View>
              )
            ) : null}

            {blocks.map((blk, bi) => {
              if (blk.kind === 'step_header') {
                const dotsCount = Math.min(10, Math.max(1, blk.total));
                return (
                  <View
                    key={bi}
                    style={[
                      styles.stepHeaderStrip,
                      {
                        backgroundColor: palette.cobaltSoft,
                        borderColor: palette.cobalt,
                      },
                    ]}
                  >
                    <View style={{ flex: 1, gap: 2 }}>
                      <Text style={[styles.stepHeaderEyebrow, { color: palette.cobaltText }]}>
                        {`Step ${blk.step} of ${blk.total}`}
                      </Text>
                      <Text numberOfLines={2} style={[styles.stepHeaderTitle, { color: palette.textPrimary }]}>
                        {toSentenceCase(blk.title)}
                      </Text>
                    </View>
                    <View style={styles.stepDotsRow}>
                      {Array.from({ length: dotsCount }).map((_, di) => {
                        const done = di < blk.step - 1;
                        const active = di === blk.step - 1;
                        return (
                          <View
                            key={di}
                            style={[
                              styles.stepDot,
                              active
                                ? { width: 16, backgroundColor: palette.cobalt }
                                : done
                                  ? { backgroundColor: palette.emerald }
                                  : { backgroundColor: palette.surface, borderWidth: 1.5, borderColor: palette.borderLip },
                            ]}
                          />
                        );
                      })}
                    </View>
                  </View>
                );
              }
              if (blk.kind === 'term_intro') {
                return (
                  <View
                    key={bi}
                    style={[
                      styles.termIntroCard,
                      {
                        backgroundColor: palette.cobaltSoft,
                        borderColor: palette.cobalt,
                        borderBottomColor: palette.cobaltLip,
                      },
                    ]}
                  >
                    <View style={styles.termIntroTop}>
                      {blk.index ? (
                        <View style={[styles.termIndexPill, { backgroundColor: palette.cobalt }]}>
                          <Text style={[styles.termIndexText, { color: getReadableOnColor(palette.cobalt) }]}>
                            {`#${blk.index}`}
                          </Text>
                        </View>
                      ) : null}
                      {blk.badge ? (
                        <BadgePill label={blk.badge} bg={palette.surface} fg={palette.violetText} />
                      ) : null}
                    </View>
                    <Text style={[styles.termIntroTitle, { color: palette.textPrimary }]}>
                      {blk.term}
                    </Text>
                  </View>
                );
              }
              if (blk.kind === 'term_pron') {
                return (
                  <View
                    key={bi}
                    style={[
                      styles.termIntroCard,
                      {
                        backgroundColor: palette.cobaltSoft,
                        borderColor: palette.cobalt,
                        borderBottomColor: palette.cobaltLip,
                      },
                    ]}
                  >
                    <Text style={[styles.termIntroTitle, { color: palette.textPrimary }]}>
                      {blk.term}
                    </Text>
                    <View style={styles.termPronMetaRow}>
                      <View style={[styles.ipaChip, { backgroundColor: palette.surface, borderColor: palette.border }]}>
                        <Volume2 size={12} color={palette.cobaltText} strokeWidth={2.5} />
                        <Text style={[styles.ipaChipText, { color: palette.cobaltText }]}>
                          {blk.ipa}
                        </Text>
                      </View>
                      {blk.guide ? (
                        <Text style={[styles.fieldSubGuide, { color: palette.textSecondary }]}>
                          {blk.guide}
                        </Text>
                      ) : null}
                    </View>
                  </View>
                );
              }
              if (blk.kind === 'focus_sound') {
                return (
                  <View
                    key={bi}
                    style={[
                      styles.focusSoundCard,
                      {
                        backgroundColor: palette.emeraldSoft,
                        borderColor: palette.emerald,
                        borderBottomColor: palette.emeraldLip,
                      },
                    ]}
                  >
                    <View style={styles.focusSoundTop}>
                      <View style={[styles.contextIconChip, { backgroundColor: palette.emerald }]}>
                        <Waves size={13} color={getReadableOnColor(palette.emerald)} strokeWidth={2.5} />
                      </View>
                      <BadgePill label={blk.badge} bg={palette.surface} fg={palette.emeraldText} />
                    </View>
                    <Text style={[styles.focusSoundTitle, { color: palette.textPrimary }]}>
                      {blk.title}
                    </Text>
                    {blk.ipas.length > 0 ? (
                      <View style={styles.ipaChipsWrap}>
                        {blk.ipas.map((ip, ii) => (
                          <View
                            key={ii}
                            style={[styles.ipaChip, { backgroundColor: palette.surface, borderColor: palette.border }]}
                          >
                            <Text style={[styles.ipaChipText, { color: palette.cobaltText }]}>{ip}</Text>
                          </View>
                        ))}
                      </View>
                    ) : null}
                    {blk.tip ? (
                      <Text style={[styles.focusSoundTip, { color: palette.textSecondary }]}>
                        {blk.tip}
                      </Text>
                    ) : null}
                  </View>
                );
              }
              if (blk.kind === 'score_strip') {
                return (
                  <View key={bi} style={styles.scoreStripRow}>
                    {blk.items.map((it, ii) => {
                      const ratio = it.score / Math.max(1, it.outOf);
                      const toneBg =
                        ratio >= 0.8 ? palette.emeraldSoft : ratio >= 0.65 ? palette.cobaltSoft : palette.coralSoft;
                      const toneBorder =
                        ratio >= 0.8 ? palette.emerald : ratio >= 0.65 ? palette.cobalt : palette.coral;
                      const toneText =
                        ratio >= 0.8 ? palette.emeraldText : ratio >= 0.65 ? palette.cobaltText : palette.coralText;
                      return (
                        <View
                          key={ii}
                          style={[
                            styles.scoreChipCard,
                            { backgroundColor: palette.surface, borderColor: toneBorder },
                          ]}
                        >
                          <Text numberOfLines={1} style={[styles.scoreChipLabel, { color: palette.textMuted }]}>
                            {it.label}
                          </Text>
                          <View style={[styles.scoreValuePill, { backgroundColor: toneBg }]}>
                            <Text style={[styles.scoreChipVal, { color: toneText }]}>
                              {`${it.score}/${it.outOf}`}
                            </Text>
                          </View>
                        </View>
                      );
                    })}
                  </View>
                );
              }
              if (blk.kind === 'audio_instruction') {
                return (
                  <View
                    key={bi}
                    style={[
                      styles.tipStrip,
                      { backgroundColor: palette.cobaltSoft, borderColor: palette.cobalt },
                    ]}
                  >
                    <Headphones size={14} color={palette.cobaltText} strokeWidth={2.5} style={{ marginTop: 2 }} />
                    <Text style={[styles.tipStripText, { color: palette.cobaltText }]}>
                      {blk.text}
                    </Text>
                  </View>
                );
              }
              if (blk.kind === 'target_term') {
                const isBoss = Boolean(blk.isBoss);
                const isCombined = blk.terms.length > 1;
                const accent = isBoss ? palette.coral : palette.emerald;
                const lip = isBoss ? palette.coralLip : palette.emeraldLip;
                const soft = isBoss ? palette.coralSoft : palette.emeraldSoft;
                const fg = isBoss ? palette.coralText : palette.emeraldText;
                return (
                  <View
                    key={bi}
                    style={[
                      styles.targetSpotlight,
                      {
                        backgroundColor: soft,
                        borderColor: accent,
                        borderBottomColor: lip,
                      },
                    ]}
                  >
                    <View style={styles.targetSpotlightTop}>
                      <View style={styles.targetSpotlightLabelRow}>
                        <View style={[styles.targetSpotlightIcon, { backgroundColor: accent }]}>
                          {isBoss ? (
                            <Flame size={14} color={getReadableOnColor(accent)} strokeWidth={2.6} />
                          ) : (
                            <Target size={14} color={getReadableOnColor(accent)} strokeWidth={2.6} />
                          )}
                        </View>
                        <Text style={[styles.targetSpotlightEyebrow, { color: fg }]}>
                          {toSentenceCase(blk.eyebrow)}
                        </Text>
                      </View>
                      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
                        {isBoss ? (
                          <BadgePill label="Boss" bg={palette.coral} fg="#FFFFFF" />
                        ) : null}
                        {blk.round ? (
                          <BadgePill label={toSentenceCase(blk.round)} bg={palette.surface} fg={palette.cobaltText} mono />
                        ) : null}
                      </View>
                    </View>
                    {isCombined ? (
                      <View style={styles.targetCombinedWrap}>
                        {blk.terms.map((t, ti) => (
                          <View
                            key={ti}
                            style={[
                              styles.targetCombinedChip,
                              { backgroundColor: palette.surface, borderColor: accent },
                            ]}
                          >
                            <Text style={[styles.targetCombinedText, { color: palette.textPrimary }]}>
                              {toSentenceCase(t)}
                            </Text>
                          </View>
                        ))}
                      </View>
                    ) : (
                      <Text style={[styles.targetSpotlightWord, { color: palette.textPrimary }]}>
                        {toSentenceCase(blk.terms[0])}
                      </Text>
                    )}
                  </View>
                );
              }
              if (blk.kind === 'boss_alert') {
                return (
                  <View
                    key={bi}
                    style={[
                      styles.tipStrip,
                      { backgroundColor: palette.coralSoft, borderColor: palette.coral },
                    ]}
                  >
                    <Flame size={14} color={palette.coralText} strokeWidth={2.5} style={{ marginTop: 2 }} />
                    <Text style={[styles.tipStripText, { color: palette.coralText }]}>
                      {`BOSS TERM: ${blk.text}`}
                    </Text>
                  </View>
                );
              }
              if (blk.kind === 'tip') {
                return (
                  <View
                    key={bi}
                    style={[
                      styles.tipStrip,
                      { backgroundColor: palette.amberSoft, borderColor: palette.amber },
                    ]}
                  >
                    <Eye size={14} color={palette.amberText} strokeWidth={2.5} style={{ marginTop: 2 }} />
                    <Text style={[styles.tipStripText, { color: palette.amberText }]}>
                      {blk.text}
                    </Text>
                  </View>
                );
              }
              if (blk.kind === 'meta_badges') {
                return (
                  <View key={bi} style={styles.metaBadgesWrap}>
                    {blk.items.map((lbl, li) => (
                      <BadgePill
                        key={li}
                        label={lbl}
                        bg={li === 0 ? palette.cobaltSoft : palette.surfaceMuted}
                        fg={li === 0 ? palette.cobaltText : palette.textSecondary}
                      />
                    ))}
                  </View>
                );
              }
              if (blk.kind === 'field') {
                if (blk.isSpoiler && blk.spoilerText) {
                  return (
                    <SpoilerReveal
                      key={bi}
                      label={toSentenceCase(blk.label)}
                      text={blk.spoilerText}
                      palette={palette}
                    />
                  );
                }
                const fieldMeta = (() => {
                  switch (blk.label) {
                    case 'PRONUNCIATION':
                      return { accent: palette.cobalt, fg: palette.cobaltText, icon: Volume2 };
                    case 'DEFINITION':
                      return { accent: palette.violet, fg: palette.violetText, icon: BookOpen };
                    case 'PRIMARY CONTEXT':
                      return { accent: palette.emerald, fg: palette.emeraldText, icon: Target };
                    case 'OTHER CONTEXT':
                      return { accent: palette.sky, fg: palette.skyText, icon: Repeat };
                    case 'GLOBAL ENGLISH':
                    case 'REGIONAL USAGE':
                      return { accent: palette.sky, fg: palette.skyText, icon: Compass };
                    case 'NEXT REVIEW':
                      return { accent: palette.amber, fg: palette.amberText, icon: Flag };
                    default:
                      return { accent: palette.cobalt, fg: palette.cobaltText, icon: Sparkles };
                  }
                })();
                const FieldIcon = fieldMeta.icon;
                const pronSplit = blk.isMono ? blk.value.match(/^(\/[^/]+\/)\s*\(([^)]+)\)\s*$/) : null;
                return (
                  <View
                    key={bi}
                    style={[
                      styles.fieldRow,
                      {
                        backgroundColor: palette.surfaceElevated,
                        borderColor: palette.border,
                        borderLeftColor: fieldMeta.accent,
                      },
                    ]}
                  >
                    <View style={styles.fieldLabelRow}>
                      <FieldIcon size={13} color={fieldMeta.fg} strokeWidth={2.5} />
                      <Text style={[styles.fieldLabel, { color: fieldMeta.fg }]}>
                        {toSentenceCase(blk.label)}
                      </Text>
                    </View>
                    {pronSplit ? (
                      <View style={{ gap: 2 }}>
                        <Text style={[styles.fieldValue, { color: palette.cobaltText, fontFamily: MONO_FONT, fontWeight: '800' }]}>
                          {pronSplit[1]}
                        </Text>
                        <Text style={[styles.fieldSubGuide, { color: palette.textSecondary }]}>
                          {pronSplit[2]}
                        </Text>
                      </View>
                    ) : (
                      <Text
                        style={[
                          styles.fieldValue,
                          { color: blk.isMono ? palette.cobaltText : palette.textPrimary },
                          blk.isMono ? { fontFamily: MONO_FONT, fontWeight: '800' } : undefined,
                        ]}
                      >
                        {blk.value}
                      </Text>
                    )}
                  </View>
                );
              }
              if (blk.kind === 'context_shift') {
                return (
                  <View
                    key={bi}
                    style={[
                      styles.sectionCard,
                      {
                        backgroundColor: palette.skySoft,
                        borderColor: palette.sky,
                        borderLeftWidth: 4,
                        gap: 6,
                      },
                    ]}
                  >
                    <View style={styles.contextHeaderRow}>
                      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 7, flex: 1 }}>
                        <View style={[styles.contextIconChip, { backgroundColor: palette.sky }]}>
                          <Compass size={13} color={getReadableOnColor(palette.sky)} strokeWidth={2.5} />
                        </View>
                        <Text style={[styles.sectionTitle, { color: palette.skyText, marginBottom: 0 }]}>
                          {toSentenceCase(blk.label)}
                        </Text>
                      </View>
                      {blk.contextBadge ? (
                        <BadgePill label={blk.contextBadge} bg={palette.surface} fg={palette.skyText} />
                      ) : null}
                    </View>
                    <Text style={[styles.contextBodyText, { color: palette.textPrimary }]}>
                      {blk.body}
                    </Text>
                  </View>
                );
              }
              if (blk.kind === 'challenge') {
                return (
                  <View
                    key={bi}
                    style={[
                      styles.sectionCard,
                      {
                        backgroundColor: palette.cobaltSoft,
                        borderColor: palette.cobalt,
                        borderLeftWidth: 5,
                      },
                    ]}
                  >
                    <Text style={[styles.sectionTitle, { color: palette.cobaltText }]}>
                      {toSentenceCase(blk.label)}
                    </Text>
                    <Text style={[styles.challengeBodyText, { color: palette.textPrimary }]}>
                      {blk.body}
                    </Text>
                  </View>
                );
              }
              if (blk.kind === 'grammar') {
                return <GrammarBonusCard key={bi} lines={blk.lines} palette={palette} />;
              }
              if (blk.kind === 'examples') {
                return (
                  <ExamplesAccordion
                    key={bi}
                    title={blk.label}
                    lines={blk.lines}
                    palette={palette}
                  />
                );
              }
              return (
                <Text key={bi} style={[styles.sectionBody, { color: palette.textPrimary }]}>
                  {blk.text}
                </Text>
              );
            })}

            {sec.quotes.length > 0 ? (
              <View style={{ gap: SPACING.sm }}>
                {sec.quotes.map((q, qi) => {
                  const cleanQ = cleanInlineEmoji(q.replace(/\\n/g, ' ').trim());
                  const numMatch = cleanQ.match(/^(\d+)\.\s*(.+)$/);
                  const indexNum = numMatch?.[1];
                  let body = numMatch ? numMatch[2].trim() : cleanQ;
                  const tagMatch = body.match(/\[([a-z][a-z\s\-]{1,18})\]/i);
                  const toneTag = tagMatch ? toSentenceCase(tagMatch[1].trim()) : undefined;
                  if (tagMatch) {
                    body = body.replace(tagMatch[0], '').replace(/\s{2,}/g, ' ').trim();
                  }
                  const isDrill = Boolean(indexNum || toneTag);

                  if (isDrill) {
                    const tokens = body.split(/(\s+)/);
                    return (
                      <View
                        key={qi}
                        style={[
                          styles.drillCard,
                          {
                            backgroundColor: palette.surfaceElevated,
                            borderColor: palette.border,
                            borderLeftColor: palette.cobalt,
                          },
                        ]}
                      >
                        <View style={styles.drillTopRow}>
                          {indexNum ? (
                            <View style={[styles.drillNumBadge, { backgroundColor: palette.cobalt }]}>
                              <Text style={[styles.drillNumText, { color: getReadableOnColor(palette.cobalt) }]}>
                                {indexNum}
                              </Text>
                            </View>
                          ) : null}
                          {toneTag ? (
                            <BadgePill label={toneTag} bg={palette.violetSoft} fg={palette.violetText} />
                          ) : null}
                        </View>
                        <Text style={[styles.drillSentence, { color: palette.textPrimary }]}>
                          {tokens.map((tok, ti) => {
                            const bare = tok.replace(/[^A-Za-z']/g, '');
                            const isStressed = bare.length >= 2 && bare === bare.toUpperCase() && /[A-Z]/.test(bare);
                            return (
                              <Text
                                key={ti}
                                style={
                                  isStressed
                                    ? { color: palette.cobaltText, fontWeight: '900' }
                                    : undefined
                                }
                              >
                                {tok}
                              </Text>
                            );
                          })}
                        </Text>
                      </View>
                    );
                  }

                  return (
                    <View
                      key={qi}
                      style={[
                        styles.quoteBox,
                        { backgroundColor: palette.surfaceElevated, borderLeftColor: palette.cobalt, borderColor: palette.border },
                      ]}
                    >
                      <Text style={[styles.quoteText, { color: palette.textPrimary }]}>{cleanQ}</Text>
                    </View>
                  );
                })}
              </View>
            ) : null}

            {remainingSpoilers.length > 0 ? (
              <View style={{ gap: SPACING.sm }}>
                {remainingSpoilers.map((si) => {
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
    paddingTop: SPACING.sm,
    paddingBottom: SPACING.sm + 2,
    backgroundColor: 'transparent',
    borderBottomWidth: 0,
    gap: SPACING.md,
  },
  closeCircle: {
    width: 38,
    height: 38,
    borderRadius: RADIUS.pill,
    borderWidth: 1,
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
  nativeHeaderStrip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    borderWidth: 1,
    borderRadius: RADIUS.lg,
    paddingHorizontal: SPACING.sm + 3,
    paddingVertical: SPACING.sm,
  },
  nativeHeaderIcon: {
    width: 26,
    height: 26,
    borderRadius: RADIUS.sm,
    alignItems: 'center',
    justifyContent: 'center',
  },
  nativeHeader: {
    flex: 1,
    fontSize: 15,
    fontWeight: '900',
    letterSpacing: -0.2,
  },
  termIntroCard: {
    borderWidth: 1.5,
    borderBottomWidth: 3.5,
    borderRadius: RADIUS.lg,
    paddingHorizontal: SPACING.md,
    paddingVertical: SPACING.md,
    gap: 6,
  },
  termIntroTop: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 7,
    flexWrap: 'wrap',
  },
  termIndexPill: {
    borderRadius: RADIUS.pill,
    paddingHorizontal: 9,
    paddingVertical: 3,
  },
  termIndexText: {
    fontSize: 11,
    fontWeight: '900',
    fontFamily: MONO_FONT,
  },
  termIntroTitle: {
    fontSize: 22,
    fontWeight: '900',
    letterSpacing: -0.3,
    lineHeight: 28,
  },
  termPronMetaRow: {
    flexDirection: 'row',
    alignItems: 'center',
    flexWrap: 'wrap',
    gap: 8,
    marginTop: 2,
  },
  ipaChipsWrap: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 6,
  },
  ipaChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    borderWidth: 1,
    borderRadius: RADIUS.sm,
    paddingHorizontal: 8,
    paddingVertical: 3,
  },
  ipaChipText: {
    fontSize: 12.5,
    fontWeight: '800',
    fontFamily: MONO_FONT,
  },
  focusSoundCard: {
    borderWidth: 1.5,
    borderBottomWidth: 3.5,
    borderRadius: RADIUS.lg,
    padding: SPACING.md,
    gap: 7,
  },
  focusSoundTop: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  focusSoundTitle: {
    fontSize: 15.5,
    fontWeight: '900',
    lineHeight: 21,
  },
  focusSoundTip: {
    fontSize: 13,
    lineHeight: 19,
    fontWeight: '600',
  },
  scoreStripRow: {
    flexDirection: 'row',
    gap: 7,
    flexWrap: 'wrap',
  },
  scoreChipCard: {
    flexBasis: '29%',
    flexGrow: 1,
    borderWidth: 1.5,
    borderRadius: RADIUS.md,
    paddingHorizontal: 8,
    paddingVertical: 7,
    alignItems: 'center',
    gap: 4,
  },
  scoreChipLabel: {
    fontSize: 10.5,
    fontWeight: '800',
  },
  scoreValuePill: {
    borderRadius: RADIUS.pill,
    paddingHorizontal: 9,
    paddingVertical: 2,
  },
  scoreChipVal: {
    fontSize: 13,
    fontWeight: '900',
    fontFamily: MONO_FONT,
  },
  feedbackIconChip: {
    width: 26,
    height: 26,
    borderRadius: RADIUS.sm,
    alignItems: 'center',
    justifyContent: 'center',
  },
  feedbackCardTitle: {
    fontSize: 14,
    fontWeight: '900',
    letterSpacing: -0.1,
  },
  drillCard: {
    borderWidth: 1,
    borderLeftWidth: 4,
    borderRadius: RADIUS.md,
    padding: SPACING.md,
    gap: 7,
  },
  drillTopRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  drillNumBadge: {
    width: 22,
    height: 22,
    borderRadius: RADIUS.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },
  drillNumText: {
    fontSize: 11.5,
    fontWeight: '900',
    fontFamily: MONO_FONT,
  },
  drillSentence: {
    fontSize: 14.5,
    lineHeight: 21.5,
    fontWeight: '600',
  },
  metaBadgesWrap: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 6,
    marginBottom: 2,
  },
  stepHeaderStrip: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.sm,
    borderWidth: 1.5,
    borderBottomWidth: 3,
    borderRadius: RADIUS.lg,
    paddingHorizontal: SPACING.md,
    paddingVertical: SPACING.sm + 2,
  },
  stepHeaderEyebrow: {
    fontSize: 10.5,
    fontWeight: '900',
    letterSpacing: 0.8,
    fontFamily: MONO_FONT,
  },
  stepHeaderTitle: {
    fontSize: 14.5,
    fontWeight: '900',
    letterSpacing: -0.2,
  },
  stepDotsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  stepDot: {
    width: 8,
    height: 8,
    borderRadius: RADIUS.pill,
  },
  targetSpotlight: {
    borderWidth: 1.5,
    borderBottomWidth: 3.5,
    borderRadius: RADIUS.lg,
    paddingHorizontal: SPACING.md,
    paddingVertical: SPACING.sm + 4,
    gap: SPACING.xs + 2,
  },
  targetSpotlightTop: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.xs,
    flexWrap: 'wrap',
  },
  targetSpotlightLabelRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 7,
  },
  targetSpotlightIcon: {
    width: 24,
    height: 24,
    borderRadius: RADIUS.sm,
    alignItems: 'center',
    justifyContent: 'center',
  },
  targetSpotlightEyebrow: {
    fontSize: 10.5,
    fontWeight: '900',
    letterSpacing: 0.8,
  },
  targetSpotlightWord: {
    fontSize: 22,
    fontWeight: '900',
    letterSpacing: 0.4,
    lineHeight: 27,
  },
  targetCombinedWrap: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 7,
    marginTop: 2,
  },
  targetCombinedChip: {
    borderWidth: 1.5,
    borderBottomWidth: 2.5,
    borderRadius: RADIUS.md,
    paddingHorizontal: 11,
    paddingVertical: 5,
  },
  targetCombinedText: {
    fontSize: 14.5,
    fontWeight: '900',
    letterSpacing: 0.4,
  },
  tipStrip: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 8,
    borderWidth: 1.5,
    borderRadius: RADIUS.md,
    paddingHorizontal: SPACING.sm + 3,
    paddingVertical: SPACING.sm,
  },
  tipStripText: {
    flex: 1,
    fontSize: 12.5,
    lineHeight: 17.5,
    fontWeight: '700',
  },
  fieldRow: {
    borderRadius: RADIUS.md,
    borderWidth: 1,
    borderLeftWidth: 3.5,
    paddingHorizontal: SPACING.md,
    paddingVertical: SPACING.sm + 3,
    gap: 4,
  },
  fieldLabelRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  fieldLabel: {
    fontSize: 11.5,
    fontWeight: '800',
    letterSpacing: 0.2,
  },
  fieldSubGuide: {
    fontSize: 12.5,
    fontWeight: '700',
    letterSpacing: 0.2,
  },
  fieldValue: {
    fontSize: 14.5,
    lineHeight: 20.5,
    fontWeight: '600',
  },
  contextHeaderRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 8,
    flexWrap: 'wrap',
  },
  contextIconChip: {
    width: 22,
    height: 22,
    borderRadius: RADIUS.sm,
    alignItems: 'center',
    justifyContent: 'center',
  },
  contextBodyText: {
    fontSize: 14.5,
    lineHeight: 20.5,
    fontWeight: '700',
  },
  challengeBodyText: {
    fontSize: 15.5,
    lineHeight: 22.5,
    fontWeight: '700',
  },
  grammarCard: {
    borderRadius: RADIUS.lg,
    borderWidth: 1.5,
    borderLeftWidth: 4.5,
    padding: SPACING.md,
    gap: SPACING.sm,
  },
  grammarHeaderRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 7,
  },
  grammarBadgeIcon: {
    width: 22,
    height: 22,
    borderRadius: RADIUS.sm,
    alignItems: 'center',
    justifyContent: 'center',
  },
  grammarEyebrow: {
    flex: 1,
    fontSize: 11.5,
    fontWeight: '900',
    letterSpacing: 0.7,
  },
  grammarOptionalPill: {
    borderRadius: RADIUS.pill,
    paddingHorizontal: 8,
    paddingVertical: 2,
  },
  grammarOptionalText: {
    fontSize: 10.5,
    fontWeight: '800',
  },
  grammarStructureTitle: {
    fontSize: 16,
    fontWeight: '900',
    lineHeight: 21,
    letterSpacing: -0.2,
  },
  grammarStrip: {
    borderRadius: RADIUS.md,
    borderWidth: 1,
    paddingHorizontal: SPACING.sm + 3,
    paddingVertical: SPACING.sm,
    gap: 2,
  },
  grammarStripLabel: {
    fontSize: 10,
    fontWeight: '900',
    letterSpacing: 0.6,
  },
  grammarFormulaText: {
    fontSize: 13.5,
    fontWeight: '700',
    fontFamily: MONO_FONT,
    lineHeight: 19,
  },
  grammarStarterText: {
    fontSize: 13.5,
    fontWeight: '600',
    lineHeight: 19,
  },
  grammarDetailsWrap: {
    marginTop: 2,
  },
  grammarToggleBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    borderWidth: 1,
    borderRadius: RADIUS.md,
    paddingHorizontal: SPACING.sm + 3,
    paddingVertical: SPACING.sm,
  },
  grammarToggleText: {
    flex: 1,
    fontSize: 12.5,
    fontWeight: '800',
  },
  grammarDetailBlock: {
    borderRadius: RADIUS.md,
    borderLeftWidth: 3.5,
    paddingHorizontal: SPACING.sm + 3,
    paddingVertical: SPACING.sm,
    gap: 3,
  },
  grammarDetailText: {
    fontSize: 13.5,
    lineHeight: 19.5,
    fontWeight: '500',
  },
  accordionWrap: {
    borderRadius: RADIUS.lg,
    borderWidth: 1.5,
    borderBottomWidth: 3.5,
    overflow: 'hidden',
  },
  accordionHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
    paddingHorizontal: SPACING.md,
    paddingVertical: SPACING.sm + 3,
  },
  accordionIconBox: {
    width: 30,
    height: 30,
    borderRadius: RADIUS.sm,
    alignItems: 'center',
    justifyContent: 'center',
  },
  accordionTitle: {
    flex: 1,
    fontSize: 13.5,
    fontWeight: '800',
  },
  accordionCountPill: {
    borderRadius: RADIUS.pill,
    paddingHorizontal: 8,
    paddingVertical: 2,
  },
  accordionCountText: {
    fontSize: 11.5,
    fontWeight: '900',
    fontFamily: MONO_FONT,
  },
  accordionBody: {
    borderTopWidth: 1,
    padding: SPACING.md,
    gap: SPACING.sm,
  },
  exampleItem: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: SPACING.sm,
    borderRadius: RADIUS.md,
    borderLeftWidth: 3.5,
    paddingHorizontal: SPACING.sm + 2,
    paddingVertical: SPACING.sm,
  },
  exampleNum: {
    fontSize: 12,
    fontWeight: '900',
    fontFamily: MONO_FONT,
    marginTop: 1,
  },
  exampleText: {
    flex: 1,
    fontSize: 13.5,
    lineHeight: 19.5,
    fontWeight: '500',
  },
});
