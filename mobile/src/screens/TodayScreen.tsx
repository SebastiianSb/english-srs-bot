import {
  ChevronRight,
  Clock,
  Flame,
  History,
  Layers,
  Play,
  RefreshCw,
  Settings,
  Target,
} from 'lucide-react-native';
import React from 'react';
import { Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';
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
import { MONO_FONT, RADIUS, SPACING } from '../theme/colors';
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
    openModal,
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

  return (
    <ScrollView
      style={{ flex: 1, backgroundColor: palette.background }}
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

      {/* Hero Action Card: Active Session OR Next Scheduled Session */}
      {activeSession ? (
        <View
          style={[
            styles.heroCard,
            { backgroundColor: palette.cobalt, borderBottomColor: palette.cobaltLip },
          ]}
        >
          <View style={styles.heroTopRow}>
            <BadgePill label="ACTIVE SESSION" bg="rgba(255,255,255,0.2)" fg="#FFFFFF" />
            <Text style={styles.heroStep}>
              Step {activeSession.step} / {activeSession.total_steps}
            </Text>
          </View>
          <Text style={styles.heroTitle}>{activeSession.session_title}</Text>
          <Text numberOfLines={2} style={styles.heroSub}>
            {activeSession.target_terms.length
              ? `Target: ${activeSession.target_terms.join(', ')}`
              : 'Pick up right where you left off.'}
          </Text>
          <View style={{ marginTop: SPACING.md, marginBottom: SPACING.lg }}>
            <ProgressBar
              progress={activeSession.step / Math.max(1, activeSession.total_steps)}
              palette={palette}
              color="#FFFFFF"
              height={11}
            />
          </View>
          <TactileButton
            title="Continue Session"
            variant="success"
            fullWidth
            palette={palette}
            icon={<Play size={16} color="#FFFFFF" fill="#FFFFFF" />}
            onPress={() => openModal({ type: 'session' })}
          />
        </View>
      ) : (
        <View
          style={[
            styles.compactHeroCard,
            { backgroundColor: palette.cobalt, borderBottomColor: palette.cobaltLip },
          ]}
        >
          <View style={styles.compactHeroTop}>
            <View style={{ flex: 1, gap: 2 }}>
              <Text style={styles.compactHeroLabel}>
                {hasDueReviews
                  ? 'DUE FOR REVIEW'
                  : nextScheduled?.isTomorrow
                    ? `ALL DONE TODAY · NEXT TOMORROW`
                    : 'UP NEXT · SCHEDULED'}
              </Text>
              <Text numberOfLines={1} style={styles.compactHeroTitle}>
                {heroMod?.title ?? 'Spaced Review'}
              </Text>
            </View>
            <BadgePill
              label={hasDueReviews ? `${state.due_today} due` : scheduledTimeClean}
              bg="rgba(255,255,255,0.2)"
              fg="#FFFFFF"
              mono
            />
          </View>
          {!hasDueReviews ? (
            <Text style={styles.compactHeroNote}>
              {nextScheduled?.isTomorrow
                ? `Scheduled for tomorrow at ${scheduledTimeClean} — want to start it early?`
                : `Scheduled for ${scheduledTimeClean} — want to start it now anyway?`}
            </Text>
          ) : null}
          <View style={styles.compactHeroActions}>
            <TactileButton
              title={hasDueReviews ? 'Start Review' : 'Start Anyway'}
              variant="success"
              compact
              loading={busyAction === `start:${heroCommand ?? 'review'}`}
              palette={palette}
              style={{ flex: 1 }}
              icon={<Play size={14} color="#FFFFFF" fill="#FFFFFF" />}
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
      )}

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
