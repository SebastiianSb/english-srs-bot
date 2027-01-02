import {
  CheckCircle2,
  ChevronRight,
  Clock,
  Coffee,
  Flame,
  History,
  Layers,
  Play,
  RefreshCw,
  Settings,
  Target,
} from 'lucide-react-native';
import React from 'react';
import { Alert, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';
import { AmbientGlow } from '../components/ui/AmbientGlow';
import { AudioPlayChip } from '../components/audio/AudioPlayerControls';
import {
  BadgePill,
  CategoryTile,
  ProgressBar,
  SpoilerReveal,
  TactileButton,
  TactileCard,
  triggerHaptic,
} from '../components/ui/TactilePrimitives';
import { useApp } from '../context/AppContext';
import { MODULE_BY_COMMAND, resolveCommandFromSchedule } from '../data/modules';
import { MONO_FONT, RADIUS, SPACING, getReadableOnColor, hexToRgba } from '../theme/colors';
import { ScheduleItem } from '../types/api';

const DAY_TAG_MAP: Record<string, number> = {
  sun: 0,
  mon: 1,
  tue: 2,
  wed: 3,
  thu: 4,
  fri: 5,
  sat: 6,
};

function parseScheduleMinutes(rawTime: string): number | null {
  const m = rawTime.match(/(\d{1,2}):(\d{2})\s*(AM|PM)/i);
  if (!m) return null;
  let hour = parseInt(m[1], 10);
  const minute = parseInt(m[2], 10);
  const ampm = m[3].toUpperCase();
  if (ampm === 'PM' && hour !== 12) hour += 12;
  if (ampm === 'AM' && hour === 12) hour = 0;
  return hour * 60 + minute;
}

function getBogotaNow(): { minutes: number; weekday: number } {
  const nowUtcMs = Date.now();
  const bogotaDate = new Date(nowUtcMs - 5 * 60 * 60 * 1000);
  return {
    minutes: bogotaDate.getUTCHours() * 60 + bogotaDate.getUTCMinutes(),
    weekday: bogotaDate.getUTCDay(),
  };
}

function pickNextScheduledItem(items: ScheduleItem[], bogotaMinutes: number, bogotaWeekday: number): { item: ScheduleItem; isTomorrow: boolean } | null {
  const parsed = items
    .map((item) => {
      const mins = parseScheduleMinutes(item.time);
      const dayMatch = item.time.match(/\((sun|mon|tue|wed|thu|fri|sat)\)/i);
      const requiredDay = dayMatch ? DAY_TAG_MAP[dayMatch[1].toLowerCase()] : null;
      return { item, mins, requiredDay };
    })
    .filter((x): x is { item: ScheduleItem; mins: number; requiredDay: number | null } => x.mins !== null)
    .filter((x) => x.requiredDay === null || x.requiredDay === bogotaWeekday)
    .sort((a, b) => a.mins - b.mins);

  if (parsed.length === 0) return null;
  const upcoming = parsed.find((x) => x.mins > bogotaMinutes);
  if (upcoming) return { item: upcoming.item, isTomorrow: false };
  return { item: parsed[0].item, isTomorrow: true };
}

export function TodayScreen() {
  const {
    palette,
    state,
    widget,
    isDemo,
    loading,
    busyAction,
    refreshAll,
    refreshWidget,
    startModule,
    runAction,
    openModal,
    setActiveTab,
  } = useApp();

  const activeGroups = state.schedule_data.groups.filter((g) => g.active_today);
  const todayItems = activeGroups.flatMap((g) => g.items);
  const bogotaNow = getBogotaNow();
  const isStreetDay = [2, 4, 6].includes(bogotaNow.weekday);

  const activeSession = state.active_challenge;
  const hasDueReviews = state.due_today > 0;
  const nextScheduled = pickNextScheduledItem(todayItems, bogotaNow.minutes, bogotaNow.weekday);
  const scheduledTimeClean = nextScheduled
    ? nextScheduled.item.time.replace(/\s*\([^)]*\)/g, '').trim()
    : '07:00 AM';
  const heroCommand = activeSession
    ? null
    : hasDueReviews
      ? 'review'
      : nextScheduled
        ? resolveCommandFromSchedule(nextScheduled.item.cmd, isStreetDay)
        : 'review';
  const heroMod = heroCommand ? MODULE_BY_COMMAND[heroCommand] : null;
  const pacing = state.pacing;
  const dayOffActive = Boolean(pacing?.day_off_active);
  const deferredCount = Number(pacing?.deferred_count ?? 0);
  const dailyCap = Number(pacing?.daily_cap ?? 8);

  const triggerDayOff = () => {
    Alert.alert(
      'Take a day off?',
      `Protects your ${state.streak_current}d streak, spreads today's pending terms across the next 3–7 days (max ${dailyCap}/day), and mutes automated challenges for today. Zero terms are lost.`,
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Activate Day off',
          onPress: () => {
            void runAction({ action: 'day_off' });
          },
        },
      ],
    );
  };

  return (
    <View style={{ flex: 1, backgroundColor: palette.background }}>
      <AmbientGlow tintKey="today" palette={palette} />
      <ScrollView
        style={{ flex: 1 }}
        contentContainerStyle={styles.content}
      refreshControl={
        <RefreshControl
          refreshing={loading}
          onRefresh={() => void refreshAll(false)}
          tintColor={palette.cobalt}
        />
      }
      showsVerticalScrollIndicator={false}
    >
      {/* Top App Bar + Demo Pill */}
      <View style={styles.headerRow}>
        <View>
          <Text style={[styles.eyebrow, { color: palette.textMuted }]}>
            {state.schedule_data.day_mode}
          </Text>
          <Text style={[styles.screenTitle, { color: palette.textPrimary }]}>
            English SRS
          </Text>
        </View>

        <View style={styles.headerActions}>
          {isDemo ? (
            <Pressable
              onPress={() => openModal({ type: 'settings' })}
              style={[styles.demoPill, { backgroundColor: palette.amberSoft, borderColor: palette.amber }]}
            >
              <Text style={[styles.demoPillText, { color: palette.amberText }]}>DEMO</Text>
            </Pressable>
          ) : null}
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={dayOffActive ? 'Day off active today' : 'Take a day off'}
            onPress={() => {
              triggerHaptic('light');
              if (dayOffActive) {
                Alert.alert(
                  'Day off active',
                  `Your ${state.streak_current}d streak is protected today and automated reminders are muted.`,
                );
              } else {
                triggerDayOff();
              }
            }}
            style={[
              styles.dayOffHeaderPill,
              {
                backgroundColor: dayOffActive ? palette.emeraldSoft : palette.surface,
                borderColor: dayOffActive ? palette.emerald : palette.border,
              },
            ]}
          >
            <Coffee
              size={14}
              color={dayOffActive ? palette.emeraldText : palette.amberText}
              strokeWidth={2.5}
            />
            <Text
              style={[
                styles.dayOffHeaderText,
                { color: dayOffActive ? palette.emeraldText : palette.textSecondary },
              ]}
            >
              {dayOffActive ? 'Off today' : 'Day off'}
            </Text>
          </Pressable>
          <Pressable
            onPress={() => {
              triggerHaptic('light');
              openModal({ type: 'settings' });
            }}
            style={[styles.iconCircle, { backgroundColor: palette.surface, borderColor: palette.border }]}
          >
            <Settings size={20} color={palette.textSecondary} strokeWidth={2.3} />
          </Pressable>
        </View>
      </View>

      {/* Compact KPI Strip */}
      <View style={styles.kpiRow}>
        <View style={[styles.kpiCard, { backgroundColor: palette.surface, borderColor: palette.border, borderBottomColor: palette.borderLip }]}>
          <View style={[styles.kpiIcon, { backgroundColor: palette.amberSoft }]}>
            <Flame size={16} color={palette.amber} strokeWidth={2.6} />
          </View>
          <Text style={[styles.kpiValue, { color: palette.textPrimary }]}>{state.streak_current}d</Text>
          <Text style={[styles.kpiLabel, { color: palette.textMuted }]}>Streak</Text>
        </View>

        <View style={[styles.kpiCard, { backgroundColor: palette.surface, borderColor: palette.border, borderBottomColor: palette.borderLip }]}>
          <View style={[styles.kpiIcon, { backgroundColor: palette.coralSoft }]}>
            <Target size={16} color={palette.coral} strokeWidth={2.6} />
          </View>
          <Text style={[styles.kpiValue, { color: palette.textPrimary }]}>{state.due_today}</Text>
          <Text style={[styles.kpiLabel, { color: palette.textMuted }]}>Due Today</Text>
        </View>

        <View style={[styles.kpiCard, { backgroundColor: palette.surface, borderColor: palette.border, borderBottomColor: palette.borderLip }]}>
          <View style={[styles.kpiIcon, { backgroundColor: palette.cobaltSoft }]}>
            <Layers size={16} color={palette.cobalt} strokeWidth={2.6} />
          </View>
          <Text style={[styles.kpiValue, { color: palette.textPrimary }]}>{state.stats.total}</Text>
          <Text style={[styles.kpiLabel, { color: palette.textMuted }]}>Bank</Text>
        </View>
      </View>

      {/* Stacked Pending Blue Cards OR All Caught Up */}
      {(() => {
        const pendingCards: {
          key: string;
          eyebrow: string;
          title: string;
          badge: string;
          subtitle?: string;
          progress?: number;
          cta: string;
          loading?: boolean;
          onPress: () => void;
        }[] = [];

        if (activeSession) {
          pendingCards.push({
            key: 'active-session',
            eyebrow: 'Active session',
            title: activeSession.session_title,
            badge: `Step ${activeSession.step}/${activeSession.total_steps}`,
            subtitle: activeSession.target_terms.length
              ? `Target: ${activeSession.target_terms.join(', ')}`
              : 'Pick up right where you left off.',
            progress: activeSession.step / Math.max(1, activeSession.total_steps),
            cta: 'Continue session',
            onPress: () => openModal({ type: 'session' }),
          });
        }

        if (state.vocab_quiz && !state.vocab_quiz.finished && state.vocab_quiz.current_index < state.vocab_quiz.total) {
          pendingCards.push({
            key: 'pending-vquiz',
            eyebrow: 'Quiz pending',
            title: state.vocab_quiz.title || 'Contextual recall quiz',
            badge: `Q ${state.vocab_quiz.current_index + 1}/${state.vocab_quiz.total}`,
            subtitle: `Score so far: ${state.vocab_quiz.score} correct`,
            progress: state.vocab_quiz.current_index / Math.max(1, state.vocab_quiz.total),
            cta: 'Resume quiz',
            onPress: () => openModal({ type: 'vquiz' }),
          });
        }

        if (state.flash_session && !state.flash_session.finished && state.flash_session.current_index < state.flash_session.total) {
          pendingCards.push({
            key: 'pending-flash',
            eyebrow: 'Flashcards pending',
            title: 'Lightning flashcards',
            badge: `${state.flash_session.current_index + 1}/${state.flash_session.total}`,
            subtitle: 'Tap to rate your queued recall cards.',
            progress: state.flash_session.current_index / Math.max(1, state.flash_session.total),
            cta: 'Resume flashcards',
            onPress: () => openModal({ type: 'flash' }),
          });
        }

        if (state.reading_quiz && !state.reading_quiz.finished && state.reading_quiz.current_index < state.reading_quiz.total) {
          pendingCards.push({
            key: 'pending-rquiz',
            eyebrow: 'Reading quiz pending',
            title: state.reading?.title || 'Context reading quiz',
            badge: `Q ${state.reading_quiz.current_index + 1}/${state.reading_quiz.total}`,
            subtitle: 'Finish your reading comprehension check.',
            progress: state.reading_quiz.current_index / Math.max(1, state.reading_quiz.total),
            cta: 'Open reading',
            onPress: () => setActiveTab('read'),
          });
        }

        if (hasDueReviews && activeSession?.session_type !== 'nightly_review') {
          pendingCards.push({
            key: 'due-review',
            eyebrow: 'Due for review',
            title: 'Spaced review',
            badge: `${state.due_today} due`,
            subtitle: 'Prioritized FSRS terms waiting for active recall.',
            cta: 'Start review',
            loading: busyAction === 'start:review',
            onPress: () => void startModule('review'),
          });
        }

        if (pendingCards.length === 0) {
          return (
            <View
              style={[
                styles.compactHeroCard,
                { backgroundColor: palette.emeraldSoft, borderColor: palette.emerald, borderBottomColor: palette.emeraldLip, borderWidth: 1.5 },
              ]}
            >
              <View style={styles.compactHeroTop}>
                <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, flex: 1 }}>
                  <View style={[styles.caughtUpIcon, { backgroundColor: palette.emerald }]}>
                    {dayOffActive ? (
                      <Coffee size={19} color={palette.cyanOnSolid} strokeWidth={2.5} />
                    ) : (
                      <CheckCircle2 size={20} color={palette.cyanOnSolid} strokeWidth={2.6} />
                    )}
                  </View>
                  <View style={{ flex: 1 }}>
                    <Text style={[styles.caughtUpEyebrow, { color: palette.emeraldText }]}>
                      {dayOffActive ? 'Day off active · Streak protected' : 'All caught up · Al día'}
                    </Text>
                    <Text numberOfLines={1} style={[styles.caughtUpTitle, { color: palette.textPrimary }]}>
                      {dayOffActive ? 'Enjoy your rest day' : 'Nothing pending right now'}
                    </Text>
                  </View>
                </View>
                <BadgePill label={scheduledTimeClean} bg={palette.surface} fg={palette.emeraldText} mono />
              </View>
              <Text style={[styles.caughtUpNote, { color: palette.textSecondary }]}>
                {dayOffActive
                  ? deferredCount > 0
                    ? `Automated reminders are muted today. ${deferredCount} terms are spread gently over the next 3–7 days (max ${dailyCap}/day).`
                    : 'Automated reminders are muted today. Your streak is safe!'
                  : nextScheduled?.isTomorrow
                    ? `Next session is ${heroMod?.title ?? 'Spaced Review'} tomorrow at ${scheduledTimeClean}. Want to jump ahead?`
                    : `Next scheduled: ${heroMod?.title ?? 'Spaced Review'} at ${scheduledTimeClean}. Want to start early?`}
              </Text>
              <View style={styles.compactHeroActions}>
                <TactileButton
                  title="Start Anyway"
                  variant="success"
                  compact
                  loading={busyAction === `start:${heroCommand ?? 'review'}`}
                  palette={palette}
                  style={{ flex: 1 }}
                  icon={<Play size={14} color={palette.cyanOnSolid} fill={palette.cyanOnSolid} />}
                  onPress={() => void startModule(heroCommand ?? 'review')}
                />
                <TactileButton
                  title="View History"
                  variant="secondary"
                  compact
                  palette={palette}
                  style={{ flex: 1 }}
                  icon={<History size={14} color={palette.textPrimary} strokeWidth={2.5} />}
                  onPress={() => openModal({ type: 'history' })}
                />
              </View>
            </View>
          );
        }

        return (
          <View style={{ gap: SPACING.sm }}>
            <View style={styles.pendingHeaderRow}>
              <Text style={[styles.pendingHeaderLabel, { color: palette.textMuted }]}>
                Pending ({pendingCards.length})
              </Text>
              <Pressable
                onPress={() => {
                  triggerHaptic('light');
                  openModal({ type: 'history' });
                }}
                style={[styles.historyPillBtn, { backgroundColor: palette.surface, borderColor: palette.border }]}
              >
                <History size={13} color={palette.textSecondary} strokeWidth={2.4} />
                <Text style={[styles.historyPillText, { color: palette.textSecondary }]}>History</Text>
              </Pressable>
            </View>
            {deferredCount > 0 ? (
              <Text style={[styles.pacingHintText, { color: palette.textMuted }]}>
                {`Daily cap: ${dailyCap}/day · ${deferredCount} extra term(s) spread gently over the next 3–7 days (nothing lost).`}
              </Text>
            ) : null}
            {pendingCards.map((card) => (
              <View
                key={card.key}
                style={[
                  styles.compactHeroCard,
                  {
                    backgroundColor: palette.surface,
                    borderWidth: 1.5,
                    borderColor: hexToRgba(palette.violet, palette.isDark ? 0.55 : 0.30),
                    borderBottomColor: palette.borderLip,
                  },
                ]}
              >
                <View style={styles.compactHeroTop}>
                  <View style={{ flex: 1, gap: 2 }}>
                    <Text style={[styles.compactHeroLabel, { color: palette.cobaltText }]}>
                      {card.eyebrow}
                    </Text>
                    <Text
                      numberOfLines={1}
                      style={[styles.compactHeroTitle, { color: palette.textPrimary }]}
                    >
                      {card.title}
                    </Text>
                  </View>
                  <BadgePill
                    label={card.badge}
                    bg={palette.cobaltSoft}
                    fg={palette.cobaltText}
                    mono
                  />
                </View>
                {card.subtitle ? (
                  <Text
                    numberOfLines={1}
                    style={[styles.compactHeroNote, { color: palette.textSecondary }]}
                  >
                    {card.subtitle}
                  </Text>
                ) : null}
                {typeof card.progress === 'number' ? (
                  <ProgressBar
                    progress={card.progress}
                    palette={palette}
                    color={palette.cobalt}
                    height={8}
                  />
                ) : null}
                <TactileButton
                  title={card.cta}
                  variant="violet"
                  compact
                  fullWidth
                  loading={card.loading}
                  palette={palette}
                  icon={
                    <Play
                      size={14}
                      color={getReadableOnColor(palette.violet)}
                      fill={getReadableOnColor(palette.violet)}
                    />
                  }
                  onPress={card.onPress}
                />
              </View>
            ))}
          </View>
        );
      })()}

      {/* Rescue Card (/widget) */}
      <TactileCard palette={palette}>
        <View style={styles.widgetHeader}>
          <BadgePill
            label={widget.priority_reason || 'Rescue Card'}
            bg={widget.is_leech ? palette.coralSoft : palette.cobaltSoft}
            fg={widget.is_leech ? palette.coralText : palette.cobaltText}
          />
          <Pressable
            onPress={() => {
              triggerHaptic('light');
              void refreshWidget(true, 'smart');
            }}
            style={[styles.shuffleBtn, { backgroundColor: palette.surfaceMuted }]}
          >
            <RefreshCw size={14} color={palette.textSecondary} strokeWidth={2.5} />
            <Text style={[styles.shuffleText, { color: palette.textSecondary }]}>Next</Text>
          </Pressable>
        </View>

        <View style={styles.widgetTermBlock}>
          <Text style={[styles.widgetTerm, { color: palette.textPrimary }]}>{widget.term}</Text>
          <View style={styles.widgetMetaRow}>
            {widget.pronunciation ? (
              <Text style={[styles.ipaText, { color: palette.cobaltText }]}>
                {widget.pronunciation}
              </Text>
            ) : null}
            {widget.type ? (
              <BadgePill label={widget.type} bg={palette.surfaceMuted} fg={palette.textSecondary} />
            ) : null}
          </View>
        </View>

        {widget.meaning ? (
          <View style={{ marginTop: SPACING.md }}>
            <SpoilerReveal label="Spanish meaning" text={widget.meaning} palette={palette} />
          </View>
        ) : null}

        {widget.collocations_short ? (
          <Text style={[styles.collocText, { color: palette.textSecondary }]}>
            Collocations: {widget.collocations_short}
          </Text>
        ) : null}

        <View style={styles.widgetFooter}>
          <AudioPlayChip
            label="Pronounce"
            kind="term"
            term={widget.term}
            palette={palette}
          />
          <Pressable
            onPress={() => openModal({ type: 'word', term: widget.term })}
            style={[styles.inspectLink, { backgroundColor: palette.surfaceMuted }]}
          >
            <Text style={[styles.inspectText, { color: palette.textPrimary }]}>Details</Text>
            <ChevronRight size={14} color={palette.textSecondary} strokeWidth={2.5} />
          </Pressable>
        </View>
      </TactileCard>

      {/* Daily Checklist (Colombia Schedule) */}
      <View style={styles.sectionHeaderRow}>
        <Text style={[styles.sectionTitle, { color: palette.textPrimary }]}>Today’s Checklist</Text>
        <View style={styles.tzRow}>
          <Clock size={13} color={palette.textMuted} strokeWidth={2.4} />
          <Text style={[styles.tzText, { color: palette.textMuted }]}>Bogota · UTC-5</Text>
        </View>
      </View>

      <View style={{ gap: SPACING.sm }}>
        {todayItems.map((item, idx) => {
          const cmd = resolveCommandFromSchedule(item.cmd, isStreetDay);
          const mod = MODULE_BY_COMMAND[cmd];
          return (
            <TactileCard
              key={`${item.time}-${item.cmd}-${idx}`}
              palette={palette}
              padding={SPACING.md}
              onPress={() => void startModule(cmd)}
            >
              <View style={styles.checkRow}>
                <CategoryTile
                  category={mod?.category ?? 'vocab'}
                  icon={mod?.icon ?? 'repeat'}
                  palette={palette}
                  size={42}
                />
                <View style={styles.checkMeta}>
                  <View style={styles.checkTopLine}>
                    <Text style={[styles.checkTime, { color: palette.cobaltText }]}>{item.time}</Text>
                    <Text style={[styles.checkCmd, { color: palette.textMuted }]}>{item.cmd}</Text>
                  </View>
                  <Text numberOfLines={1} style={[styles.checkTitle, { color: palette.textPrimary }]}>
                    {item.label}
                  </Text>
                  <Text numberOfLines={1} style={[styles.checkNote, { color: palette.textMuted }]}>
                    {item.note}
                  </Text>
                </View>
                <ChevronRight size={18} color={palette.textMuted} strokeWidth={2.5} />
              </View>
            </TactileCard>
          );
        })}
      </View>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  content: {
    padding: SPACING.lg,
    paddingBottom: SPACING.xxxl,
    gap: SPACING.lg,
  },
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  eyebrow: {
    fontSize: 11.5,
    fontWeight: '800',
    letterSpacing: 0.8,
  },
  screenTitle: {
    fontSize: 28,
    fontWeight: '900',
    letterSpacing: -0.5,
  },
  headerActions: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
  },
  demoPill: {
    borderWidth: 1.5,
    borderRadius: RADIUS.pill,
    paddingHorizontal: 10,
    paddingVertical: 5,
  },
  demoPillText: {
    fontSize: 11,
    fontWeight: '900',
    letterSpacing: 0.6,
  },
  iconCircle: {
    width: 40,
    height: 40,
    borderRadius: RADIUS.pill,
    borderWidth: 1.5,
    alignItems: 'center',
    justifyContent: 'center',
  },
  kpiRow: {
    flexDirection: 'row',
    gap: SPACING.sm,
  },
  kpiCard: {
    flex: 1,
    borderRadius: RADIUS.lg,
    borderWidth: 1.5,
    borderBottomWidth: 3.5,
    paddingVertical: SPACING.md,
    paddingHorizontal: SPACING.sm,
    alignItems: 'center',
    gap: 4,
  },
  kpiIcon: {
    width: 30,
    height: 30,
    borderRadius: RADIUS.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },
  kpiValue: {
    fontSize: 19,
    fontWeight: '900',
    fontFamily: MONO_FONT,
  },
  kpiLabel: {
    fontSize: 11.5,
    fontWeight: '700',
  },
  heroCard: {
    borderRadius: RADIUS.xl,
    borderBottomWidth: 5,
    padding: SPACING.xl,
  },
  compactHeroCard: {
    borderRadius: RADIUS.xl,
    borderBottomWidth: 4,
    padding: SPACING.md,
    gap: SPACING.md,
  },
  compactHeroTop: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.sm,
  },
  compactHeroLabel: {
    color: 'rgba(255,255,255,0.8)',
    fontSize: 10.5,
    fontWeight: '900',
    letterSpacing: 0.7,
  },
  compactHeroTitle: {
    color: '#FFFFFF',
    fontSize: 18,
    fontWeight: '900',
    letterSpacing: -0.2,
  },
  compactHeroNote: {
    color: 'rgba(255,255,255,0.88)',
    fontSize: 12.5,
    fontWeight: '600',
    lineHeight: 17,
  },
  compactHeroActions: {
    flexDirection: 'row',
    gap: SPACING.sm,
  },
  pendingHeaderRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 2,
  },
  pendingHeaderLabel: {
    fontSize: 11.5,
    fontWeight: '900',
    letterSpacing: 0.7,
  },
  historyPillBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    borderWidth: 1.5,
    borderRadius: RADIUS.pill,
    paddingHorizontal: 10,
    paddingVertical: 5,
  },
  historyPillText: {
    fontSize: 11.5,
    fontWeight: '800',
  },
  dayOffHeaderPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    borderWidth: 1.5,
    borderRadius: RADIUS.pill,
    paddingHorizontal: 10,
    height: 38,
  },
  dayOffHeaderText: {
    fontSize: 12,
    fontWeight: '800',
  },
  pacingHintText: {
    fontSize: 12,
    fontWeight: '600',
    paddingHorizontal: 2,
    lineHeight: 16,
  },
  caughtUpIcon: {
    width: 34,
    height: 34,
    borderRadius: RADIUS.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },
  caughtUpEyebrow: {
    fontSize: 10.5,
    fontWeight: '900',
    letterSpacing: 0.7,
  },
  caughtUpTitle: {
    fontSize: 17,
    fontWeight: '900',
  },
  caughtUpNote: {
    fontSize: 13,
    fontWeight: '600',
    lineHeight: 18,
  },
  heroTopRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: SPACING.md,
  },
  heroStep: {
    color: 'rgba(255,255,255,0.9)',
    fontSize: 12.5,
    fontWeight: '800',
    fontFamily: MONO_FONT,
  },
  heroTitle: {
    color: '#FFFFFF',
    fontSize: 24,
    fontWeight: '900',
    letterSpacing: -0.3,
  },
  heroSub: {
    color: 'rgba(255,255,255,0.88)',
    fontSize: 14.5,
    fontWeight: '600',
    marginTop: 4,
    lineHeight: 20,
  },
  widgetHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  shuffleBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: RADIUS.pill,
  },
  shuffleText: {
    fontSize: 12,
    fontWeight: '800',
  },
  widgetTermBlock: {
    marginTop: SPACING.md,
    gap: 6,
  },
  widgetTerm: {
    fontSize: 23,
    fontWeight: '900',
    letterSpacing: -0.3,
  },
  widgetMetaRow: {
    flexDirection: 'row',
    alignItems: 'center',
    flexWrap: 'wrap',
    gap: SPACING.sm,
  },
  ipaText: {
    fontSize: 13.5,
    fontWeight: '700',
    fontFamily: MONO_FONT,
  },
  collocText: {
    marginTop: SPACING.md,
    fontSize: 13.5,
    fontWeight: '600',
    lineHeight: 19,
  },
  widgetFooter: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginTop: SPACING.md,
  },
  inspectLink: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 3,
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: RADIUS.pill,
  },
  inspectText: {
    fontSize: 12.5,
    fontWeight: '800',
  },
  sectionHeaderRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginTop: SPACING.xs,
  },
  sectionTitle: {
    fontSize: 18,
    fontWeight: '900',
  },
  tzRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  tzText: {
    fontSize: 12,
    fontWeight: '700',
  },
  checkRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.md,
  },
  checkMeta: {
    flex: 1,
    gap: 2,
  },
  checkTopLine: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  checkTime: {
    fontSize: 11.5,
    fontWeight: '800',
    fontFamily: MONO_FONT,
  },
  checkCmd: {
    fontSize: 11,
    fontWeight: '700',
    fontFamily: MONO_FONT,
  },
  checkTitle: {
    fontSize: 14.5,
    fontWeight: '800',
  },
  checkNote: {
    fontSize: 12,
    fontWeight: '600',
  },
});
