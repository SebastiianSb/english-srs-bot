import { Clock, Trash2 } from 'lucide-react-native';
import React, { useMemo, useState } from 'react';
import {
  Alert,
  Pressable,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  View,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import {
  SessionTopBar,
  TactileButton,
  TactileCard,
  triggerHaptic,
} from '../components/ui/TactilePrimitives';
import { useApp } from '../context/AppContext';
import { MONO_FONT, RADIUS, SPACING } from '../theme/colors';
import { ScheduleItem, ScheduleModuleSpec } from '../types/api';

const FALLBACK_MODULES: ScheduleModuleSpec[] = [
  { id: 'review', cmd: '/review', label: 'Spaced Review', note: '4 steps • Retrieval-First' },
  { id: 'quiz', cmd: '/quiz', label: 'Contextual Recall Quiz', note: '10 MCQs (tap A–D)' },
  { id: 'mix', cmd: '/mix', label: 'Adaptive Mix Quiz', note: '10 varied MCQs' },
  { id: 'weak', cmd: '/weak', label: 'Rescue Drill (Weak)', note: '5-question leech drill' },
  { id: 'new', cmd: '/new', label: 'Daily Vocabulary', note: '3 terms • 7 steps' },
  { id: 'street', cmd: '/street', label: 'Street English', note: '3 terms • 7 steps' },
  { id: 'read', cmd: '/read', label: 'Context Reading', note: 'Article + Audio + Quiz' },
  { id: 'listen', cmd: '/listen', label: 'Listening-First Reading', note: 'Audio + Quiz before text' },
  { id: 'shadow', cmd: '/shadow', label: 'Shadowing Drill', note: 'Azure Phoneme Score' },
  { id: 'flash', cmd: '/flash', label: 'Lightning Flashcards', note: '5 quick FSRS cards' },
  { id: 'rewrite', cmd: '/rewrite', label: 'Sentence Upgrade', note: '3 steps' },
  { id: 'link', cmd: '/link', label: 'Connected Speech Lab', note: 'Natural speed linking' },
  { id: 'write', cmd: '/write', label: 'Writing Challenge', note: 'Structured essay prompt' },
  { id: 'production', cmd: '/production', label: 'Active Recall Production', note: '3 steps' },
  { id: 'hard', cmd: '/hard', label: 'Hard Terms Check-in', note: 'Multi-select rescue' },
  { id: 'bugs', cmd: '/bugs', label: 'Hunt Your Own Bug', note: 'ES→EN error traps' },
  { id: 'check', cmd: '/check', label: 'Midday Recall Check', note: '4 steps • Quick recall' },
  { id: 'fluent', cmd: '/fluent', label: 'Fluency Sprint 4-3-2', note: 'Timed speaking' },
  { id: 'debate', cmd: '/debate', label: 'Micro-Debate', note: 'Take a stance & argue' },
];

const DAY_CHIPS = [
  { id: 'mon', label: 'Mon' },
  { id: 'tue', label: 'Tue' },
  { id: 'wed', label: 'Wed' },
  { id: 'thu', label: 'Thu' },
  { id: 'fri', label: 'Fri' },
  { id: 'sat', label: 'Sat' },
  { id: 'sun', label: 'Sun' },
] as const;

const GROUP_OPTIONS: { id: 'daily' | 'weekday' | 'consolidation'; label: string; hint: string }[] = [
  { id: 'daily', label: 'Daily', hint: 'Every day' },
  { id: 'weekday', label: 'Weekdays', hint: 'Skips holidays' },
  { id: 'consolidation', label: 'Weekend', hint: 'Sat/Sun/Hol.' },
];

const TIME_PRESETS = [
  { h: 7, m: 0, label: '07:00' },
  { h: 8, m: 0, label: '08:00' },
  { h: 9, m: 0, label: '09:00' },
  { h: 12, m: 0, label: '12:00' },
  { h: 14, m: 0, label: '14:00' },
  { h: 15, m: 10, label: '15:10' },
  { h: 18, m: 0, label: '18:00' },
  { h: 19, m: 30, label: '19:30' },
  { h: 21, m: 0, label: '21:00' },
];

function expandDays(expr?: string): string[] {
  const clean = String(expr || 'mon-fri').trim().toLowerCase();
  const order = DAY_CHIPS.map((d) => d.id);
  if (!clean || clean === 'mon-sun' || clean === 'all') return [...order];
  if (clean === 'mon-fri' || clean === 'weekdays') return ['mon', 'tue', 'wed', 'thu', 'fri'];
  if (clean === 'sat,sun' || clean === 'weekends') return ['sat', 'sun'];
  const set = new Set<string>();
  clean.split(',').forEach((part) => {
    const p = part.trim();
    if (p.includes('-')) {
      const [a, b] = p.split('-');
      const i0 = order.indexOf(a as (typeof order)[number]);
      const i1 = order.indexOf(b as (typeof order)[number]);
      if (i0 >= 0 && i1 >= 0) {
        if (i0 <= i1) {
          for (let i = i0; i <= i1; i++) set.add(order[i]);
        }
      }
    } else if (order.includes(p as (typeof order)[number])) {
      set.add(p);
    }
  });
  return set.size ? order.filter((d) => set.has(d)) : ['mon', 'tue', 'wed', 'thu', 'fri'];
}

function formatTime12h(hour: number, minute: number): string {
  const suffix = hour < 12 ? 'AM' : 'PM';
  const h12 = hour % 12 || 12;
  return `${String(h12).padStart(2, '0')}:${String(minute).padStart(2, '0')} ${suffix}`;
}

export function ScheduleEditorModal({ item }: { item?: ScheduleItem }) {
  const insets = useSafeAreaInsets();
  const { palette, state, runAction, busyAction, closeModal } = useApp();

  const isEdit = Boolean(item?.id);
  const modules = useMemo<ScheduleModuleSpec[]>(
    () => (state.schedule_data.modules?.length ? state.schedule_data.modules : FALLBACK_MODULES),
    [state.schedule_data.modules],
  );

  const initialMod = item?.module || 'review';
  const initialSpec = modules.find((m) => m.id === initialMod) || modules[0];

  const [moduleId, setModuleId] = useState(initialMod);
  const [group, setGroup] = useState<'daily' | 'weekday' | 'consolidation'>(
    item?.group === 'daily' || item?.group === 'consolidation' ? item.group : 'weekday',
  );
  const [hour, setHour] = useState(typeof item?.hour === 'number' ? item.hour : 18);
  const [minute, setMinute] = useState(typeof item?.minute === 'number' ? item.minute : 0);
  const [selectedDays, setSelectedDays] = useState<string[]>(expandDays(item?.days || (group === 'weekday' ? 'mon-fri' : 'mon-sun')));
  const [label, setLabel] = useState(item?.label || initialSpec?.label || 'Spaced Review');
  const [note, setNote] = useState(item?.raw_note ?? (item?.note || initialSpec?.note || ''));
  const [enabled, setEnabled] = useState(item?.enabled !== false);

  const saving = busyAction === 'action:schedule_add' || busyAction === 'action:schedule_update';
  const deleting = busyAction === 'action:schedule_delete';

  const shiftMinutes = (delta: number) => {
    triggerHaptic('light');
    const total = ((hour * 60 + minute + delta) % 1440 + 1440) % 1440;
    setHour(Math.floor(total / 60));
    setMinute(total % 60);
  };

  const toggleDay = (dayId: string) => {
    triggerHaptic('light');
    setSelectedDays((prev) => {
      if (prev.includes(dayId)) {
        return prev.length > 1 ? prev.filter((d) => d !== dayId) : prev;
      }
      const order = DAY_CHIPS.map((d) => d.id);
      return order.filter((d) => prev.includes(d) || d === dayId);
    });
  };

  const handleSelectModule = (spec: ScheduleModuleSpec) => {
    triggerHaptic('light');
    setModuleId(spec.id);
    if (!isEdit) {
      setLabel(spec.label);
      setNote(spec.note);
    }
  };

  const handleSelectGroup = (nextGrp: 'daily' | 'weekday' | 'consolidation') => {
    triggerHaptic('light');
    setGroup(nextGrp);
    if (!isEdit) {
      setSelectedDays(nextGrp === 'weekday' ? ['mon', 'tue', 'wed', 'thu', 'fri'] : ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']);
    }
  };

  const handleSave = async () => {
    triggerHaptic('medium');
    const daysExpr = selectedDays.join(',');
    const payload = isEdit
      ? {
          action: 'schedule_update',
          id: item?.id,
          module: moduleId,
          group,
          hour,
          minute,
          days: daysExpr,
          label: label.trim() || initialSpec?.label || moduleId,
          note: note.trim(),
          enabled,
        }
      : {
          action: 'schedule_add',
          module: moduleId,
          group,
          hour,
          minute,
          days: daysExpr,
          label: label.trim() || initialSpec?.label || moduleId,
          note: note.trim(),
          enabled,
        };
    const res = await runAction(payload);
    if (res) {
      triggerHaptic('success');
      closeModal();
    }
  };

  const handleDelete = () => {
    if (!item?.id) return;
    Alert.alert(
      'Delete Schedule Slot',
      `Remove "${item.label}" (${item.time}) from all platforms?`,
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Delete',
          style: 'destructive',
          onPress: () => {
            void (async () => {
              const res = await runAction({ action: 'schedule_delete', id: item.id });
              if (res) {
                triggerHaptic('success');
                closeModal();
              }
            })();
          },
        },
      ],
    );
  };

  return (
    <View style={[styles.root, { backgroundColor: palette.background, paddingTop: insets.top, paddingBottom: insets.bottom }]}>
      <SessionTopBar
        title={isEdit ? 'Edit Schedule Slot' : 'Add Schedule Slot'}
        palette={palette}
        onClose={closeModal}
      />

      <ScrollView contentContainerStyle={styles.content} showsVerticalScrollIndicator={false}>
        {/* Time Picker Card */}
        <TactileCard palette={palette} accentColor={palette.cobalt} lipColor={palette.cobaltLip}>
          <View style={styles.rowBetween}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
              <Clock size={18} color={palette.cobalt} strokeWidth={2.5} />
              <Text style={[styles.cardTitle, { color: palette.textPrimary }]}>Time (Bogota UTC-5)</Text>
            </View>
            <Switch
              value={enabled}
              onValueChange={setEnabled}
              trackColor={{ false: palette.surfaceMuted, true: palette.emerald }}
            />
          </View>

          <View style={[styles.timeDisplayBox, { backgroundColor: palette.surfaceElevated, borderColor: palette.border }]}>
            <Text style={[styles.timeBig, { color: enabled ? palette.textPrimary : palette.textMuted }]}>
              {String(hour).padStart(2, '0')}:{String(minute).padStart(2, '0')}
            </Text>
            <Text style={[styles.timeSub, { color: palette.cobaltText }]}>
              {formatTime12h(hour, minute)} {enabled ? '· ACTIVE' : '· PAUSED'}
            </Text>
          </View>

          <View style={styles.stepperRow}>
            {[
              { label: '-1h', d: -60 },
              { label: '-15m', d: -15 },
              { label: '-5m', d: -5 },
              { label: '+5m', d: 5 },
              { label: '+15m', d: 15 },
              { label: '+1h', d: 60 },
            ].map((btn) => (
              <Pressable
                key={btn.label}
                onPress={() => shiftMinutes(btn.d)}
                style={[styles.stepBtn, { backgroundColor: palette.surfaceMuted, borderColor: palette.border }]}
              >
                <Text style={[styles.stepBtnText, { color: palette.textPrimary }]}>{btn.label}</Text>
              </Pressable>
            ))}
          </View>

          <View style={styles.chipWrap}>
            {TIME_PRESETS.map((p) => {
              const active = hour === p.h && minute === p.m;
              return (
                <Pressable
                  key={p.label}
                  onPress={() => {
                    triggerHaptic('light');
                    setHour(p.h);
                    setMinute(p.m);
                  }}
                  style={[
                    styles.presetChip,
                    {
                      backgroundColor: active ? palette.cobalt : palette.surfaceElevated,
                      borderColor: active ? palette.cobaltLip : palette.border,
                    },
                  ]}
                >
                  <Text style={[styles.presetText, { color: active ? '#FFFFFF' : palette.textSecondary }]}>
                    {p.label}
                  </Text>
                </Pressable>
              );
            })}
          </View>
        </TactileCard>

        {/* Group & Days Card */}
        <TactileCard palette={palette}>
          <Text style={[styles.cardTitle, { color: palette.textPrimary, marginBottom: SPACING.sm }]}>
            Schedule Group & Days
          </Text>
          <View style={styles.groupRow}>
            {GROUP_OPTIONS.map((g) => {
              const active = group === g.id;
              return (
                <Pressable
                  key={g.id}
                  onPress={() => handleSelectGroup(g.id)}
                  style={[
                    styles.groupBtn,
                    {
                      backgroundColor: active ? palette.cobaltSoft : palette.surfaceElevated,
                      borderColor: active ? palette.cobalt : palette.border,
                    },
                  ]}
                >
                  <Text style={[styles.groupLbl, { color: active ? palette.cobaltText : palette.textPrimary }]}>
                    {g.label}
                  </Text>
                  <Text style={[styles.groupHint, { color: palette.textMuted }]}>{g.hint}</Text>
                </Pressable>
              );
            })}
          </View>

          <View style={[styles.chipWrap, { marginTop: SPACING.md }]}>
            {DAY_CHIPS.map((d) => {
              const active = selectedDays.includes(d.id);
              return (
                <Pressable
                  key={d.id}
                  onPress={() => toggleDay(d.id)}
                  style={[
                    styles.dayChip,
                    {
                      backgroundColor: active ? palette.emerald : palette.surfaceElevated,
                      borderColor: active ? palette.emeraldLip : palette.border,
                    },
                  ]}
                >
                  <Text style={[styles.dayText, { color: active ? '#FFFFFF' : palette.textSecondary }]}>
                    {d.label}
                  </Text>
                </Pressable>
              );
            })}
          </View>
        </TactileCard>

        {/* Module Picker Card */}
        <TactileCard palette={palette}>
          <Text style={[styles.cardTitle, { color: palette.textPrimary, marginBottom: SPACING.sm }]}>
            Module
          </Text>
          <View style={styles.chipWrap}>
            {modules.map((m) => {
              const active = moduleId === m.id;
              return (
                <Pressable
                  key={m.id}
                  onPress={() => handleSelectModule(m)}
                  style={[
                    styles.modChip,
                    {
                      backgroundColor: active ? palette.violet : palette.surfaceElevated,
                      borderColor: active ? palette.violetLip : palette.border,
                    },
                  ]}
                >
                  <Text style={[styles.modChipText, { color: active ? '#FFFFFF' : palette.textPrimary }]}>
                    {m.cmd}
                  </Text>
                </Pressable>
              );
            })}
          </View>
        </TactileCard>

        {/* Custom Title / Note */}
        <TactileCard palette={palette}>
          <Text style={[styles.fieldLbl, { color: palette.textSecondary }]}>LABEL</Text>
          <TextInput
            value={label}
            onChangeText={setLabel}
            maxLength={80}
            placeholder="e.g. Evening Spaced Review"
            placeholderTextColor={palette.textMuted}
            style={[styles.input, { backgroundColor: palette.background, borderColor: palette.border, color: palette.textPrimary }]}
          />
          <Text style={[styles.fieldLbl, { color: palette.textSecondary, marginTop: SPACING.md }]}>NOTE (OPTIONAL)</Text>
          <TextInput
            value={note}
            onChangeText={setNote}
            maxLength={100}
            placeholder="e.g. 4 steps • Peek Card"
            placeholderTextColor={palette.textMuted}
            style={[styles.input, { backgroundColor: palette.background, borderColor: palette.border, color: palette.textPrimary }]}
          />
        </TactileCard>

        {/* Actions */}
        <View style={{ gap: SPACING.sm }}>
          <TactileButton
            title={isEdit ? 'Save Changes' : 'Add to Schedule'}
            variant="success"
            fullWidth
            loading={saving}
            palette={palette}
            onPress={() => void handleSave()}
          />
          {isEdit ? (
            <TactileButton
              title="Delete Slot"
              variant="coral"
              fullWidth
              loading={deleting}
              palette={palette}
              icon={<Trash2 size={16} color="#FFFFFF" strokeWidth={2.5} />}
              onPress={handleDelete}
            />
          ) : null}
        </View>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  content: { padding: SPACING.lg, gap: SPACING.md, paddingBottom: SPACING.xxxl },
  rowBetween: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  cardTitle: { fontSize: 15.5, fontWeight: '900' },
  timeDisplayBox: {
    marginTop: SPACING.md,
    borderRadius: RADIUS.lg,
    borderWidth: 1.5,
    paddingVertical: SPACING.md,
    alignItems: 'center',
    gap: 2,
  },
  timeBig: { fontSize: 34, fontWeight: '900', fontFamily: MONO_FONT, letterSpacing: 1 },
  timeSub: { fontSize: 12, fontWeight: '800', fontFamily: MONO_FONT },
  stepperRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: SPACING.md, justifyContent: 'space-between' },
  stepBtn: {
    flex: 1,
    minWidth: 46,
    borderWidth: 1.5,
    borderRadius: RADIUS.md,
    paddingVertical: 8,
    alignItems: 'center',
  },
  stepBtnText: { fontSize: 12, fontWeight: '800', fontFamily: MONO_FONT },
  chipWrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: SPACING.md },
  presetChip: {
    borderWidth: 1.5,
    borderRadius: RADIUS.pill,
    paddingHorizontal: 10,
    paddingVertical: 5,
  },
  presetText: { fontSize: 11.5, fontWeight: '800', fontFamily: MONO_FONT },
  groupRow: { flexDirection: 'row', gap: SPACING.xs + 2 },
  groupBtn: {
    flex: 1,
    borderWidth: 1.5,
    borderRadius: RADIUS.md,
    paddingVertical: SPACING.sm,
    alignItems: 'center',
    gap: 2,
  },
  groupLbl: { fontSize: 12.5, fontWeight: '900' },
  groupHint: { fontSize: 10, fontWeight: '700' },
  dayChip: {
    borderWidth: 1.5,
    borderRadius: RADIUS.pill,
    paddingHorizontal: 11,
    paddingVertical: 6,
  },
  dayText: { fontSize: 12, fontWeight: '800' },
  modChip: {
    borderWidth: 1.5,
    borderRadius: RADIUS.pill,
    paddingHorizontal: 11,
    paddingVertical: 6,
  },
  modChipText: { fontSize: 12, fontWeight: '800', fontFamily: MONO_FONT },
  fieldLbl: { fontSize: 11, fontWeight: '800', letterSpacing: 0.6, marginBottom: 6 },
  input: {
    borderWidth: 1.5,
    borderRadius: RADIUS.md,
    paddingHorizontal: SPACING.md,
    paddingVertical: 10,
    fontSize: 14.5,
    fontWeight: '600',
  },
});
