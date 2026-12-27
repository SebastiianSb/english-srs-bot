import { ChevronDown, ChevronRight, ChevronUp, Plus, RotateCcw, Search, Sparkles, Trash2 } from 'lucide-react-native';
import React, { useMemo, useState } from 'react';
import {
  Alert,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { AmbientGlow } from '../components/ui/AmbientGlow';
import { AudioPlayChip } from '../components/audio/AudioPlayerControls';
import {
  BadgePill,
  StructuredContent,
  TactileButton,
  TactileCard,
  triggerHaptic,
} from '../components/ui/TactilePrimitives';
import { useApp } from '../context/AppContext';
import { MONO_FONT, RADIUS, SPACING } from '../theme/colors';

type BankSection = 'words' | 'queue' | 'grammar' | 'topics';
type WordFilter = 'all' | 'learning' | 'reviewing' | 'mastered' | 'leech';

export function BankScreen() {
  const { palette, state, runAction, busyAction, openModal } = useApp();
  const [section, setSection] = useState<BankSection>('words');
  const [filter, setFilter] = useState<WordFilter>('all');
  const [query, setQuery] = useState('');
  const [newWord, setNewWord] = useState('');
  const [newTopic, setNewTopic] = useState('');
  const [topicQuery, setTopicQuery] = useState('');
  const [removedTopicsOpen, setRemovedTopicsOpen] = useState(false);
  const [grammarInput, setGrammarInput] = useState('');

  const filteredWords = useMemo(() => {
    const q = query.trim().toLowerCase();
    return state.stats.words.filter((w) => {
      if (filter === 'leech' && !w.is_leech) return false;
      if (filter !== 'all' && filter !== 'leech' && w.status !== filter) return false;
      if (!q) return true;
      return (
        w.term.toLowerCase().includes(q) ||
        w.meaning.toLowerCase().includes(q) ||
        w.type.toLowerCase().includes(q)
      );
    });
  }, [filter, query, state.stats.words]);

  const handleAddWord = async () => {
    const clean = newWord.trim();
    if (!clean) return;
    await runAction({ action: 'add_word', value: clean });
    setNewWord('');
  };

  const handleAddTopic = async () => {
    const clean = newTopic.trim();
    if (!clean) return;
    await runAction({ action: 'add_topic', value: clean });
    setNewTopic('');
  };

  const handleRemoveTopic = (topic: string, source: 'custom' | 'core' | 'open_world') => {
    Alert.alert(
      'Remove Topic',
      source === 'custom'
        ? `Delete custom topic "${topic}"?`
        : `Hide default topic "${topic}" from future /read & /listen? (You can restore it anytime.)`,
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Remove',
          style: 'destructive',
          onPress: () => {
            void runAction({ action: 'remove_topic', value: topic, source });
          },
        },
      ],
    );
  };

  const readingTopics = state.stats.reading_topics ?? {
    custom: state.stats.custom_topics,
    core: [],
    open_world: [],
    disabled: [],
  };
  const totalActiveTopics =
    readingTopics.custom.length + readingTopics.core.length + readingTopics.open_world.length;
  const topicQ = topicQuery.trim().toLowerCase();
  const filterTopics = (list: string[]) =>
    topicQ ? list.filter((t) => t.toLowerCase().includes(topicQ)) : list;

  const handleStudyGrammar = async () => {
    const clean = grammarInput.trim();
    if (!clean) return;
    await runAction({ action: 'grammar', value: clean }, 'action:grammar');
    setGrammarInput('');
  };

  const statusTone = (status: string, isLeech: boolean) => {
    if (isLeech) return { bg: palette.coralSoft, fg: palette.coralText, label: 'Leech' };
    if (status === 'mastered') return { bg: palette.emeraldSoft, fg: palette.emeraldText, label: 'Mastered' };
    if (status === 'reviewing') return { bg: palette.cobaltSoft, fg: palette.cobaltText, label: 'Reviewing' };
    return { bg: palette.amberSoft, fg: palette.amberText, label: 'Learning' };
  };

  return (
    <View style={{ flex: 1, backgroundColor: palette.background }}>
      <AmbientGlow tintKey="bank" palette={palette} />
      <ScrollView
        style={{ flex: 1 }}
        contentContainerStyle={styles.content}
      keyboardShouldPersistTaps="handled"
      showsVerticalScrollIndicator={false}
    >
      <View style={styles.header}>
        <Text style={[styles.eyebrow, { color: palette.textMuted }]}>Memory bank</Text>
        <Text style={[styles.title, { color: palette.textPrimary }]}>Your Knowledge</Text>
      </View>

      {/* Segmented Switch */}
      <View style={[styles.segmentBar, { backgroundColor: palette.surfaceMuted, borderColor: palette.border }]}>
        {(
          [
            { id: 'words', label: `Words (${state.stats.total})` },
            { id: 'queue', label: `Queue (${state.stats.custom_queue.length})` },
            { id: 'grammar', label: 'Grammar' },
            { id: 'topics', label: `Topics (${totalActiveTopics})` },
          ] as { id: BankSection; label: string }[]
        ).map((tab) => {
          const active = section === tab.id;
          return (
            <Pressable
              key={tab.id}
              onPress={() => {
                triggerHaptic('light');
                setSection(tab.id);
              }}
              style={[
                styles.segBtn,
                active
                  ? {
                      backgroundColor: palette.surface,
                      borderColor: palette.border,
                      borderBottomColor: palette.borderLip,
                      borderWidth: 1,
                      borderBottomWidth: 2.5,
                    }
                  : undefined,
              ]}
            >
              <Text
                numberOfLines={1}
                style={[
                  styles.segText,
                  { color: active ? palette.cobaltText : palette.textMuted },
                ]}
              >
                {tab.label}
              </Text>
            </Pressable>
          );
        })}
      </View>

      {section === 'words' ? (
        <>
          <View
            style={[
              styles.searchBox,
              { backgroundColor: palette.surface, borderColor: palette.border },
            ]}
          >
            <Search size={18} color={palette.textMuted} strokeWidth={2.4} />
            <TextInput
              value={query}
              onChangeText={setQuery}
              placeholder="Search term, meaning or type..."
              placeholderTextColor={palette.textMuted}
              style={[styles.searchInput, { color: palette.textPrimary }]}
            />
          </View>

          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.filterRow}>
            {(
              [
                { id: 'all', label: 'All' },
                { id: 'learning', label: 'Learning' },
                { id: 'reviewing', label: 'Reviewing' },
                { id: 'mastered', label: 'Mastered' },
                { id: 'leech', label: `Leeches (${state.stats.leeches_count})` },
              ] as { id: WordFilter; label: string }[]
            ).map((f) => {
              const active = filter === f.id;
              return (
                <Pressable
                  key={f.id}
                  onPress={() => {
                    triggerHaptic('light');
                    setFilter(f.id);
                  }}
                  style={[
                    styles.filterChip,
                    {
                      backgroundColor: active ? palette.cobalt : palette.surface,
                      borderColor: active ? palette.cobaltLip : palette.border,
                    },
                  ]}
                >
                  <Text
                    style={[
                      styles.filterText,
                      { color: active ? '#FFFFFF' : palette.textSecondary },
                    ]}
                  >
                    {f.label}
                  </Text>
                </Pressable>
              );
            })}
          </ScrollView>

          <View style={{ gap: SPACING.sm }}>
            {filteredWords.map((w) => {
              const st = statusTone(w.status, w.is_leech);
              return (
                <TactileCard
                  key={w.term}
                  palette={palette}
                  padding={SPACING.md}
                  onPress={() => openModal({ type: 'word', term: w.term })}
                >
                  <View style={styles.wordRow}>
                    <View style={{ flex: 1, gap: 3 }}>
                      <View style={styles.wordTitleLine}>
                        <Text style={[styles.wordTitle, { color: palette.textPrimary }]}>{w.term}</Text>
                        <BadgePill label={`${w.interval_days}d`} bg={palette.surfaceMuted} fg={palette.textSecondary} mono />
                      </View>
                      {w.pronunciation ? (
                        <Text style={[styles.wordIpa, { color: palette.cobaltText }]}>{w.pronunciation}</Text>
                      ) : null}
                      {w.meaning ? (
                        <Text numberOfLines={1} style={[styles.wordMeaning, { color: palette.textSecondary }]}>
                          {w.meaning}
                        </Text>
                      ) : null}
                    </View>
                    <View style={styles.wordRight}>
                      <BadgePill label={st.label} bg={st.bg} fg={st.fg} />
                      <ChevronRight size={16} color={palette.textMuted} strokeWidth={2.5} />
                    </View>
                  </View>
                </TactileCard>
              );
            })}
            {filteredWords.length === 0 ? (
              <TactileCard palette={palette}>
                <Text style={[styles.emptyMsg, { color: palette.textMuted }]}>
                  No words match this filter yet.
                </Text>
              </TactileCard>
            ) : null}
          </View>
        </>
      ) : null}

      {section === 'queue' ? (
        <View style={{ gap: SPACING.md }}>
          <TactileCard palette={palette}>
            <Text style={[styles.cardHead, { color: palette.textPrimary }]}>Add Words to Queue (/add)</Text>
            <Text style={[styles.cardSub, { color: palette.textMuted }]}>
              Separate multiple expressions with commas. They will be queued for future /new sessions.
            </Text>
            <View style={styles.addRow}>
              <TextInput
                value={newWord}
                onChangeText={setNewWord}
                placeholder="e.g. cut corners, bite the bullet"
                placeholderTextColor={palette.textMuted}
                style={[styles.input, { backgroundColor: palette.background, borderColor: palette.border, color: palette.textPrimary }]}
              />
              <TactileButton
                title="Add"
                compact
                palette={palette}
                loading={busyAction === 'action:add_word'}
                icon={<Plus size={15} color="#FFFFFF" strokeWidth={2.8} />}
                onPress={() => void handleAddWord()}
              />
            </View>
          </TactileCard>

          <View style={{ gap: SPACING.sm }}>
            {state.stats.custom_queue.map((item, i) => (
              <TactileCard key={`${item}-${i}`} palette={palette} padding={SPACING.md}>
                <View style={styles.queueRow}>
                  <Text style={[styles.queueText, { color: palette.textPrimary }]}>{item}</Text>
                  <AudioPlayChip label="Hear" kind="term" term={item} palette={palette} />
                </View>
              </TactileCard>
            ))}
            {state.stats.custom_queue.length === 0 ? (
              <TactileCard palette={palette}>
                <Text style={[styles.emptyMsg, { color: palette.textMuted }]}>Your custom word queue is empty.</Text>
              </TactileCard>
            ) : null}
          </View>
        </View>
      ) : null}

      {section === 'grammar' ? (
        <View style={{ gap: SPACING.md }}>
          <TactileCard palette={palette} accentColor={palette.violet} lipColor={palette.violetLip}>
            <Text style={[styles.cardHead, { color: palette.textPrimary }]}>Study Grammar (/grammar)</Text>
            <Text style={[styles.cardSub, { color: palette.textMuted }]}>
              Generate a masterclass for any B2/C1/C2 structure and save it to your bank.
            </Text>
            <View style={styles.addRow}>
              <TextInput
                value={grammarInput}
                onChangeText={setGrammarInput}
                placeholder="e.g. Mixed Conditionals"
                placeholderTextColor={palette.textMuted}
                style={[styles.input, { backgroundColor: palette.background, borderColor: palette.border, color: palette.textPrimary }]}
              />
              <TactileButton
                title="Learn"
                variant="violet"
                compact
                loading={busyAction === 'action:grammar'}
                palette={palette}
                icon={<Sparkles size={14} color="#FFFFFF" strokeWidth={2.5} />}
                onPress={() => void handleStudyGrammar()}
              />
            </View>
          </TactileCard>

          {state.last_grammar ? (
            <TactileCard palette={palette}>
              <BadgePill label="Latest lesson" bg={palette.violetSoft} fg={palette.violetText} />
              <Text style={[styles.grammarTitle, { color: palette.textPrimary }]}>
                {state.last_grammar.structure_name}
              </Text>
              {state.last_grammar.formula ? (
                <Text style={[styles.grammarFormula, { color: palette.violetText }]}>
                  {state.last_grammar.formula}
                </Text>
              ) : null}
              <View style={{ marginTop: SPACING.md }}>
                <StructuredContent
                  sections={state.last_grammar.sections}
                  spoilers={state.last_grammar.spoilers}
                  palette={palette}
                />
              </View>
            </TactileCard>
          ) : null}

          <View style={{ gap: SPACING.sm }}>
            {state.stats.grammar_bank.map((g, idx) => (
              <TactileCard key={`${g.name}-${idx}`} palette={palette} padding={SPACING.md}>
                <Text style={[styles.queueText, { color: palette.textPrimary }]}>{g.name}</Text>
                {g.formula ? (
                  <Text style={[styles.grammarItemFormula, { color: palette.violetText }]}>{g.formula}</Text>
                ) : null}
              </TactileCard>
            ))}
          </View>
        </View>
      ) : null}

      {section === 'topics' ? (
        <View style={{ gap: SPACING.md }}>
          <TactileCard palette={palette} accentColor={palette.emerald} lipColor={palette.emeraldLip}>
            <Text style={[styles.cardHead, { color: palette.textPrimary }]}>Add Reading Topics (/topic)</Text>
            <Text style={[styles.cardSub, { color: palette.textMuted }]}>
              Add custom subjects or manage every built-in topic used by /read and /listen.
            </Text>
            <View style={styles.addRow}>
              <TextInput
                value={newTopic}
                onChangeText={setNewTopic}
                placeholder="e.g. Champions League tactics"
                placeholderTextColor={palette.textMuted}
                style={[styles.input, { backgroundColor: palette.background, borderColor: palette.border, color: palette.textPrimary }]}
              />
              <TactileButton
                title="Add"
                variant="success"
                compact
                loading={busyAction === 'action:add_topic'}
                palette={palette}
                icon={<Plus size={15} color="#FFFFFF" strokeWidth={2.8} />}
                onPress={() => void handleAddTopic()}
              />
            </View>
          </TactileCard>

          <View style={[styles.searchBox, { backgroundColor: palette.surface, borderColor: palette.border }]}>
            <Search size={18} color={palette.textMuted} strokeWidth={2.4} />
            <TextInput
              value={topicQuery}
              onChangeText={setTopicQuery}
              placeholder={`Search ${totalActiveTopics} topics...`}
              placeholderTextColor={palette.textMuted}
              style={[styles.searchInput, { color: palette.textPrimary }]}
            />
          </View>

          {(
            [
              {
                key: 'custom' as const,
                title: 'Your custom topics',
                items: filterTopics(readingTopics.custom),
                bg: palette.emeraldSoft,
                fg: palette.emeraldText,
                accent: palette.emerald,
              },
              {
                key: 'core' as const,
                title: 'Core interest topics',
                items: filterTopics(readingTopics.core),
                bg: palette.cobaltSoft,
                fg: palette.cobaltText,
                accent: palette.cobalt,
              },
              {
                key: 'open_world' as const,
                title: 'Open world discovery',
                items: filterTopics(readingTopics.open_world),
                bg: palette.violetSoft,
                fg: palette.violetText,
                accent: palette.violet,
              },
            ]
          ).map((grp) => (
            <View key={grp.key} style={{ gap: SPACING.xs + 2 }}>
              <View style={styles.topicGroupHead}>
                <Text style={[styles.topicGroupTitle, { color: grp.fg }]}>{grp.title}</Text>
                <BadgePill label={String(grp.items.length)} bg={grp.bg} fg={grp.fg} mono />
              </View>
              {grp.items.length === 0 ? (
                <TactileCard palette={palette} padding={SPACING.md}>
                  <Text style={[styles.emptyMsg, { color: palette.textMuted }]}>
                    {topicQ
                      ? 'No matching topics.'
                      : grp.key === 'custom'
                        ? 'No custom topics yet — add one above.'
                        : 'No active topics in this group.'}
                  </Text>
                </TactileCard>
              ) : (
                grp.items.map((t, i) => (
                  <TactileCard key={`${grp.key}-${t}-${i}`} palette={palette} padding={SPACING.md} accentColor={grp.accent}>
                    <View style={styles.topicRow}>
                      <Text style={[styles.topicText, { color: palette.textPrimary }]}>{t}</Text>
                      <Pressable
                        onPress={() => {
                          triggerHaptic('light');
                          handleRemoveTopic(t, grp.key);
                        }}
                        hitSlop={8}
                        style={[styles.topicDeleteBtn, { backgroundColor: palette.coralSoft, borderColor: palette.coral }]}
                      >
                        <Trash2 size={14} color={palette.coralText} strokeWidth={2.5} />
                      </Pressable>
                    </View>
                  </TactileCard>
                ))
              )}
            </View>
          ))}

          {readingTopics.disabled.length > 0 ? (
            <TactileCard palette={palette} padding={SPACING.md}>
              <Pressable
                onPress={() => {
                  triggerHaptic('light');
                  setRemovedTopicsOpen((v) => !v);
                }}
                style={styles.topicRow}
              >
                <Text style={[styles.topicGroupTitle, { color: palette.textSecondary, flex: 1 }]}>
                  {`Removed default topics (${readingTopics.disabled.length})`}
                </Text>
                {removedTopicsOpen ? (
                  <ChevronUp size={18} color={palette.textSecondary} strokeWidth={2.5} />
                ) : (
                  <ChevronDown size={18} color={palette.textSecondary} strokeWidth={2.5} />
                )}
              </Pressable>
              {removedTopicsOpen ? (
                <View style={{ gap: SPACING.xs + 2, marginTop: SPACING.sm }}>
                  {readingTopics.disabled.map((t, i) => (
                    <View
                      key={`dis-${t}-${i}`}
                      style={[styles.removedTopicItem, { borderTopColor: palette.border }]}
                    >
                      <Text style={[styles.removedTopicText, { color: palette.textMuted }]}>{t}</Text>
                      <Pressable
                        onPress={() => {
                          triggerHaptic('light');
                          void runAction({ action: 'restore_topic', value: t });
                        }}
                        style={[styles.restoreBtn, { backgroundColor: palette.cobaltSoft, borderColor: palette.cobalt }]}
                      >
                        <RotateCcw size={13} color={palette.cobaltText} strokeWidth={2.5} />
                        <Text style={[styles.restoreBtnText, { color: palette.cobaltText }]}>Restore</Text>
                      </Pressable>
                    </View>
                  ))}
                </View>
              ) : null}
            </TactileCard>
          ) : null}
        </View>
      ) : null}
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
  header: { gap: 2 },
  eyebrow: {
    fontSize: 11.5,
    fontWeight: '800',
    letterSpacing: 0.8,
  },
  title: {
    fontSize: 28,
    fontWeight: '900',
    letterSpacing: -0.5,
  },
  segmentBar: {
    flexDirection: 'row',
    borderRadius: RADIUS.lg,
    borderWidth: 1.5,
    padding: 4,
    gap: 4,
  },
  segBtn: {
    flex: 1,
    paddingVertical: 9,
    paddingHorizontal: 4,
    borderRadius: RADIUS.md,
    alignItems: 'center',
  },
  segText: {
    fontSize: 11.5,
    fontWeight: '800',
  },
  searchBox: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
    borderWidth: 1.5,
    borderRadius: RADIUS.lg,
    paddingHorizontal: SPACING.md,
    height: 46,
  },
  searchInput: {
    flex: 1,
    fontSize: 15,
    fontWeight: '500',
  },
  filterRow: {
    gap: SPACING.xs,
    paddingRight: SPACING.md,
  },
  filterChip: {
    borderWidth: 1.5,
    borderRadius: RADIUS.pill,
    paddingHorizontal: 13,
    paddingVertical: 7,
  },
  filterText: {
    fontSize: 12.5,
    fontWeight: '800',
  },
  wordRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
  },
  wordTitleLine: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    flexWrap: 'wrap',
  },
  wordTitle: {
    fontSize: 16,
    fontWeight: '900',
  },
  wordIpa: {
    fontSize: 12.5,
    fontWeight: '700',
    fontFamily: MONO_FONT,
  },
  wordMeaning: {
    fontSize: 13,
    fontWeight: '600',
  },
  wordRight: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  emptyMsg: {
    fontSize: 14,
    fontWeight: '600',
    textAlign: 'center',
  },
  cardHead: {
    fontSize: 16.5,
    fontWeight: '900',
  },
  cardSub: {
    fontSize: 13,
    fontWeight: '600',
    lineHeight: 18,
    marginTop: 2,
    marginBottom: SPACING.md,
  },
  addRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
  },
  input: {
    flex: 1,
    height: 44,
    borderWidth: 1.5,
    borderRadius: RADIUS.md,
    paddingHorizontal: SPACING.md,
    fontSize: 14.5,
    fontWeight: '500',
  },
  queueRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.sm,
  },
  queueText: {
    fontSize: 15,
    fontWeight: '800',
    flex: 1,
  },
  grammarTitle: {
    fontSize: 19,
    fontWeight: '900',
    marginTop: SPACING.sm,
  },
  grammarFormula: {
    fontSize: 13,
    fontWeight: '700',
    fontFamily: MONO_FONT,
    marginTop: 4,
  },
  grammarItemFormula: {
    fontSize: 12,
    fontWeight: '700',
    fontFamily: MONO_FONT,
    marginTop: 3,
  },
  topicGroupHead: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 2,
    marginTop: 4,
  },
  topicGroupTitle: {
    fontSize: 11.5,
    fontWeight: '900',
    letterSpacing: 0.7,
  },
  topicRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
  },
  topicText: {
    flex: 1,
    fontSize: 14,
    lineHeight: 19,
    fontWeight: '700',
  },
  topicDeleteBtn: {
    width: 32,
    height: 32,
    borderRadius: RADIUS.md,
    borderWidth: 1.5,
    alignItems: 'center',
    justifyContent: 'center',
  },
  removedTopicItem: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
    borderTopWidth: 1,
    paddingTop: SPACING.sm,
  },
  removedTopicText: {
    flex: 1,
    fontSize: 12.5,
    fontWeight: '600',
  },
  restoreBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    borderWidth: 1.5,
    borderRadius: RADIUS.pill,
    paddingHorizontal: 10,
    paddingVertical: 5,
  },
  restoreBtnText: {
    fontSize: 11.5,
    fontWeight: '800',
  },
});
