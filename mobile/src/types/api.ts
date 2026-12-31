export type TabId = 'today' | 'modules' | 'read' | 'bank' | 'progress';

export interface SpoilerItem {
  label: string;
  text: string;
}

export interface ContentSection {
  title: string;
  body: string;
  quotes: string[];
  spoiler_indices: number[];
}

export interface ActiveChallenge {
  session_type: string;
  session_title: string;
  step: number;
  total_steps: number;
  target_terms: string[];
  text: string;
  spoilers: SpoilerItem[];
  sections: ContentSection[];
  has_audio: boolean;
  audio_kind: 'challenge' | 'pronounce' | '';
  focus_rule: string;
  awaiting_final_choice: boolean;
  final_choice_text: string;
  has_hidden_card: boolean;
}

export interface ChatHistoryItem {
  id: number;
  role: 'user' | 'bot';
  kind: string;
  title: string;
  text: string;
  transcription: string;
  sections: ContentSection[];
  spoilers: SpoilerItem[];
  step: number;
  total_steps: number;
  session_type: string;
  session_title: string;
  target_terms: string[];
  srs_updates: string[];
  habit_events: string[];
  has_audio: boolean;
  audio_kind: string;
  c1_upgrade_text: string;
  time_label: string;
  timestamp: string;
}

export interface ReadingPayload {
  topic: string;
  title: string;
  listening_first: boolean;
  revealed: boolean;
  text: string;
  spoilers: SpoilerItem[];
  sections: ContentSection[];
  has_audio: boolean;
  timestamp: string;
}

export interface QuizAnswerRecord {
  q_index: number;
  selected_index: number;
  correct_index: number;
  is_correct: boolean;
}

export interface ReadingQuizPayload {
  quiz_id: string;
  title: string;
  current_index: number;
  total: number;
  score: number;
  finished: boolean;
  question: string;
  options: string[];
  answers: QuizAnswerRecord[];
}

export interface VocabQuizPayload {
  quiz_id: string;
  mode: 'quiz' | 'mix' | 'weak' | string;
  title: string;
  question_kind: string;
  current_index: number;
  total: number;
  score: number;
  finished: boolean;
  question: string;
  options: string[];
  answers: QuizAnswerRecord[];
}

export interface FlashCardExample {
  form: string;
  sentence: string;
}

export interface FlashCard {
  term: string;
  type: string;
  pronunciation: string;
  syllable_guide: string;
  meaning: string;
  definition: string;
  primary_context: string;
  other_context: string;
  regional_usage: string;
  social_register: string;
  context: string;
  collocations: string;
  synonyms: string;
  examples: FlashCardExample[];
  interval_days: number;
  next_review_date: string;
  status: 'learning' | 'reviewing' | 'mastered' | string;
  is_leech: boolean;
  user_flagged_hard: boolean;
}

export interface FlashResult {
  card_index: number;
  term: string;
  rating: number;
  emoji: string;
  label: string;
  old_interval: number;
  new_interval: number;
  next_review_date: string;
  next_review_pretty: string;
}

export interface FlashSessionPayload {
  session_id: string;
  current_index: number;
  total: number;
  finished: boolean;
  card: FlashCard | null;
  results: FlashResult[];
}

export interface LastFeedbackPayload {
  transcription: string;
  feedback_text: string;
  spoilers: SpoilerItem[];
  sections: ContentSection[];
  srs_updates: string[];
  habit_events: string[];
  completed: boolean;
  passed: boolean;
  toast_msg: string;
  c1_upgrade_text: string;
  completion_text: string;
  timestamp: string;
}

export interface GrammarLessonPayload {
  structure_name: string;
  formula: string;
  text: string;
  spoilers: SpoilerItem[];
  sections: ContentSection[];
  timestamp: string;
}

export interface ScheduleModuleSpec {
  id: string;
  cmd: string;
  label: string;
  note: string;
}

export interface ScheduleItem {
  id?: string;
  module?: string;
  group?: 'daily' | 'weekday' | 'consolidation' | string;
  hour?: number;
  minute?: number;
  days?: string;
  enabled?: boolean;
  time: string;
  cmd: string;
  label: string;
  note: string;
  raw_note?: string;
}

export interface ScheduleGroup {
  id: string;
  title: string;
  subtitle: string;
  active_today: boolean;
  items: ScheduleItem[];
}

export interface ScheduleData {
  time: string;
  day_mode: string;
  holiday_name: string;
  is_consolidation: boolean;
  editable?: boolean;
  groups: ScheduleGroup[];
  entries?: ScheduleItem[];
  modules?: ScheduleModuleSpec[];
}

export interface WordSummary {
  term: string;
  type: string;
  pronunciation: string;
  meaning: string;
  status: 'learning' | 'reviewing' | 'mastered' | string;
  interval_days: number;
  next_review_date: string;
  is_leech: boolean;
}

export interface GrammarBankEntry {
  name: string;
  formula: string;
}

export interface ReadingTopicsPayload {
  custom: string[];
  core: string[];
  open_world: string[];
  disabled: string[];
}

export interface StatsPayload {
  total: number;
  learning: number;
  reviewing: number;
  mastered: number;
  leeches_count: number;
  streak_best: number;
  custom_queue: string[];
  custom_topics: string[];
  reading_topics?: ReadingTopicsPayload;
  grammar_bank: GrammarBankEntry[];
  telemetry_text: string;
  words: WordSummary[];
}

export interface PacingPayload {
  daily_cap: number;
  day_off_active: boolean;
  day_off_date: string;
  deferred_count: number;
  last_moved_count: number;
  last_rebalance_date: string;
  due_today: number;
}

export interface DesktopState {
  ok: boolean;
  state_version: number;
  notify_event_id: number;
  notify_event: unknown;
  bar_label: string;
  has_active: boolean;
  due_today: number;
  streak_current: number;
  pacing?: PacingPayload;
  active_challenge: ActiveChallenge | null;
  chat_history: ChatHistoryItem[];
  reading: ReadingPayload | null;
  reading_quiz: ReadingQuizPayload | null;
  vocab_quiz: VocabQuizPayload | null;
  flash_session: FlashSessionPayload | null;
  last_feedback: LastFeedbackPayload | null;
  last_grammar: GrammarLessonPayload | null;
  bot_status_text: string;
  schedule_data: ScheduleData;
  stats: StatsPayload;
  action_note?: string;
}

export interface WidgetPayload {
  ok: boolean;
  due_today: number;
  total_terms: number;
  mastered_count: number;
  streak_current: number;
  updated_at: string;
  mode: string;
  term: string;
  type: string;
  pronunciation: string;
  meaning: string;
  meaning_short: string;
  collocations: string;
  collocations_short: string;
  synonyms: string;
  context: string;
  status: string;
  is_leech: boolean;
  priority_reason: string;
  pool_size: number;
}

export interface StatusPayload {
  ok: boolean;
  terms: string[];
  custom_queue: string[];
  custom_topics: string[];
  grammar_bank: string[];
  last_sync_status: string;
  diagnostics?: {
    commit: string;
    uptime_sec: number;
    bot_ready: boolean;
    scheduler_running: boolean;
    azure_speech_configured: boolean;
    azure_speech_region: string;
    last_bot_error: string | null;
  };
}

export interface ConnectionConfig {
  baseUrl: string;
  token: string;
  demoMode: boolean;
}
