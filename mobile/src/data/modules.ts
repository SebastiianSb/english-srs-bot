import { ModuleCategory } from '../theme/colors';

export type SessionCommand =
  | 'new'
  | 'street'
  | 'review'
  | 'check'
  | 'flash'
  | 'quiz'
  | 'mix'
  | 'preps'
  | 'weak'
  | 'hard'
  | 'read'
  | 'listen'
  | 'shadow'
  | 'link'
  | 'fluent'
  | 'debate'
  | 'rewrite'
  | 'production'
  | 'bugs'
  | 'write';

export interface PracticeModuleSpec {
  command: SessionCommand;
  title: string;
  subtitle: string;
  description: string;
  badge: string;
  category: ModuleCategory;
  icon:
    | 'sparkles'
    | 'flame'
    | 'repeat'
    | 'check-circle'
    | 'zap'
    | 'help-circle'
    | 'shuffle'
    | 'compass'
    | 'life-buoy'
    | 'flag'
    | 'book-open'
    | 'headphones'
    | 'mic'
    | 'waves'
    | 'timer'
    | 'messages-square'
    | 'wand-2'
    | 'rocket'
    | 'bug'
    | 'pen-line';
  launchTarget: 'session' | 'flash' | 'vquiz' | 'read';
  voiceFirst?: boolean;
  stepsLabel: string;
  backendSessionType?: string;
}

export const MODULE_CATEGORIES: { id: ModuleCategory; title: string; subtitle: string }[] = [
  { id: 'vocab', title: 'Core vocabulary', subtitle: 'FSRS acquisition & spaced recall' },
  { id: 'quizzes', title: 'Quizzes & speed', subtitle: 'Active recognition & rapid rescue' },
  { id: 'speaking', title: 'Speaking & ear', subtitle: 'HVPT audio, shadowing & Azure scoring' },
  { id: 'writing', title: 'Writing & drills', subtitle: 'Anti-calque upgrades & deep output' },
];

export const PRACTICE_MODULES: PracticeModuleSpec[] = [
  // Core vocabulary
  {
    command: 'new',
    title: 'Daily C1',
    subtitle: '3 versatile terms with rotating connectors',
    description: 'Introduces 3 new C1 expressions matched to your context with examples, collocations, optional grammar bonus, and guided production.',
    badge: '7 steps',
    category: 'vocab',
    icon: 'sparkles',
    launchTarget: 'session',
    stepsLabel: '7 steps',
    backendSessionType: 'morning_new_terms',
  },
  {
    command: 'street',
    title: 'Street & raw',
    subtitle: 'Real slang, banter & social register lights',
    description: 'Covers everyday native slang, humor, dating and banter with clear social prudence badges so you know exactly when to use each phrase.',
    badge: '7 steps',
    category: 'vocab',
    icon: 'flame',
    launchTarget: 'session',
    stepsLabel: '7 steps',
    backendSessionType: 'morning_new_terms',
  },
  {
    command: 'review',
    title: 'Spaced review',
    subtitle: 'Retrieval-first recall with peek card',
    description: 'Prioritizes due FSRS terms in 4 active-recall steps. Reference cards stay tucked behind Peek card so your memory works first.',
    badge: '4 steps',
    category: 'vocab',
    icon: 'repeat',
    launchTarget: 'session',
    stepsLabel: '4 steps',
    backendSessionType: 'nightly_review',
  },
  {
    command: 'check',
    title: 'Quick check',
    subtitle: 'Intraday check on recently introduced terms',
    description: 'Short reinforcement check to lock in words introduced earlier today before they fade from short-term memory.',
    badge: 'Short',
    category: 'vocab',
    icon: 'check-circle',
    launchTarget: 'session',
    stepsLabel: '2–4 steps',
    backendSessionType: 'intraday_check',
  },
  {
    command: 'hard',
    title: 'Hard terms',
    subtitle: 'Multi-select check-in for stubborn cards',
    description: 'Reviews your leeches and terms flagged hard so you can prioritize them for extra spaced repetition.',
    badge: 'Rescue',
    category: 'vocab',
    icon: 'flag',
    launchTarget: 'session',
    stepsLabel: 'Check-in',
  },

  // Quizzes & speed
  {
    command: 'flash',
    title: 'Lightning flash',
    subtitle: '5 tactile FSRS cards with 4-grade rating',
    description: 'Fast flashcard sprint with smooth flip reveal, rich highlighted examples, pronunciation audio and Again/Hard/Good/Easy grading.',
    badge: '60s',
    category: 'quizzes',
    icon: 'zap',
    launchTarget: 'flash',
    stepsLabel: '5 cards',
  },
  {
    command: 'quiz',
    title: 'Context quiz',
    subtitle: '10 contextual MCQs (1-day quiz cap)',
    description: 'Multiple-choice recall quiz using real context clues. Select an option and confirm before submitting each answer.',
    badge: '10 MCQs',
    category: 'quizzes',
    icon: 'help-circle',
    launchTarget: 'vquiz',
    stepsLabel: '10 Qs',
  },
  {
    command: 'mix',
    title: 'Adaptive mix',
    subtitle: 'Context, prepositions, ES→EN traps & upgrades',
    description: 'Varied 10-question mix blending contextual meaning, preposition collocations, Spanish-to-English traps and C1 upgrades.',
    badge: '10 MCQs',
    category: 'quizzes',
    icon: 'shuffle',
    launchTarget: 'vquiz',
    stepsLabel: '10 Qs',
  },
  {
    command: 'preps',
    title: 'Prepositions drill',
    subtitle: 'Collocation & preposition accuracy quiz',
    description: 'Focused drill targeting tricky English prepositions and multi-word verb particles.',
    badge: 'Drill',
    category: 'quizzes',
    icon: 'compass',
    launchTarget: 'vquiz',
    stepsLabel: '10 Qs',
  },
  {
    command: 'weak',
    title: 'Leech rescue',
    subtitle: 'Targeted quiz on high-lapse & weak terms',
    description: 'Short 5-question rescue drill designed specifically around the words you miss most frequently.',
    badge: 'Rescue',
    category: 'quizzes',
    icon: 'life-buoy',
    launchTarget: 'vquiz',
    stepsLabel: '5 Qs',
  },

  // Speaking & ear
  {
    command: 'read',
    title: 'Deep reading',
    subtitle: 'Editorial article + HVPT audio + 3 MCQs',
    description: 'Long-form article integrating your active vocabulary and grammar bank, paired with neural audio and 3 comprehension questions.',
    badge: 'Read',
    category: 'speaking',
    icon: 'book-open',
    launchTarget: 'read',
    stepsLabel: 'Article + 3 Qs',
  },
  {
    command: 'listen',
    title: 'Listening-first',
    subtitle: 'Audio & quiz first, reveal transcript after',
    description: 'Ear-training challenge: listen to the full neural audio and answer comprehension questions before revealing the text.',
    badge: 'Audio',
    category: 'speaking',
    icon: 'headphones',
    launchTarget: 'read',
    stepsLabel: 'Audio + 3 Qs',
  },
  {
    command: 'shadow',
    title: 'Shadowing lab',
    subtitle: '4-step drills & twisters with Azure phoneme score',
    description: 'Voice-first pronunciation studio with model audio, 16 kHz WAV recording (up to 29s) and Azure Speech phoneme accuracy & fluency scoring.',
    badge: 'Voice',
    category: 'speaking',
    icon: 'mic',
    launchTarget: 'session',
    voiceFirst: true,
    stepsLabel: '4 steps',
    backendSessionType: 'shadowing_drill',
  },
  {
    command: 'link',
    title: 'Connected speech',
    subtitle: 'Linking, weak forms, flapping & elision',
    description: 'Train natural native rhythm by recording linked phrases, weak forms and elisions with Azure pronunciation feedback.',
    badge: 'Voice',
    category: 'speaking',
    icon: 'waves',
    launchTarget: 'session',
    voiceFirst: true,
    stepsLabel: 'Voice lab',
    backendSessionType: 'connected_speech',
  },
  {
    command: 'fluent',
    title: '4-3-2 sprint',
    subtitle: 'Timed voice fluency sprints under pressure',
    description: 'Speak quickly and clearly across timed rounds to build spontaneous C1 fluency without pausing to translate from Spanish.',
    badge: 'Sprint',
    category: 'speaking',
    icon: 'timer',
    launchTarget: 'session',
    voiceFirst: true,
    stepsLabel: 'Timed',
    backendSessionType: 'fluency_sprint',
  },

  // Writing & drills
  {
    command: 'rewrite',
    title: 'Sentence upgrade',
    subtitle: 'Elevate plain English into sharp C1 phrasing',
    description: 'Transform basic or Spanish-influenced sentences into crisp, natural native C1 alternatives.',
    badge: '3 steps',
    category: 'writing',
    icon: 'wand-2',
    launchTarget: 'session',
    stepsLabel: '3 steps',
    backendSessionType: 'weekend_rewrite',
  },
  {
    command: 'production',
    title: 'Active recall',
    subtitle: 'Nightly production across your active terms',
    description: 'Free-form production weaving older interleaving terms into cohesive, natural English sentences.',
    badge: '3 steps',
    category: 'writing',
    icon: 'rocket',
    launchTarget: 'session',
    stepsLabel: '3 steps',
    backendSessionType: 'weekend_production',
  },
  {
    command: 'debate',
    title: 'Micro-debate',
    subtitle: '2-turn persuasive argument sparring',
    description: 'Respond by voice or text to a sharp hot-take prompt across 2 persuasive turns using target C1 expressions.',
    badge: 'Voice/Text',
    category: 'writing',
    icon: 'messages-square',
    launchTarget: 'session',
    voiceFirst: true,
    stepsLabel: '2 turns',
    backendSessionType: 'micro_debate',
  },
  {
    command: 'bugs',
    title: 'Hunt your bug',
    subtitle: 'Delayed self-correction from real ES→EN logs',
    description: 'Spotting and fixing your own real recurring mistakes from past sessions so they stop fossilizing.',
    badge: 'ES→EN',
    category: 'writing',
    icon: 'bug',
    launchTarget: 'session',
    stepsLabel: 'Error drill',
    backendSessionType: 'bug_hunt',
  },
  {
    command: 'write',
    title: 'Weekly writing',
    subtitle: 'Long-form prompt with CAF evaluation',
    description: 'Structured writing challenge evaluated on Complexity, Accuracy and Fluency with targeted C1 upgrades.',
    badge: 'Sunday',
    category: 'writing',
    icon: 'pen-line',
    launchTarget: 'session',
    stepsLabel: 'Essay',
    backendSessionType: 'weekly_writing',
  },
];

export const MODULE_BY_COMMAND: Record<string, PracticeModuleSpec> = Object.fromEntries(
  PRACTICE_MODULES.map((m) => [m.command, m]),
);

const SESSION_TYPE_TO_COMMAND: Record<string, SessionCommand> = {
  morning_new_terms: 'new',
  intraday_check: 'check',
  nightly_review: 'review',
  weekend_rewrite: 'rewrite',
  weekend_production: 'production',
  fluency_sprint: 'fluent',
  shadowing_drill: 'shadow',
  connected_speech: 'link',
  weekly_writing: 'write',
  micro_debate: 'debate',
  bug_hunt: 'bugs',
};

/**
 * Resolves a backend session_type string (e.g. "shadowing_drill") OR command name
 * (e.g. "shadow") into its PracticeModuleSpec so voice-first labs always activate.
 */
export function resolveModuleBySessionType(sessionTypeOrCmd?: string | null): PracticeModuleSpec | undefined {
  if (!sessionTypeOrCmd) return undefined;
  const key = sessionTypeOrCmd.trim().toLowerCase();
  if (key in MODULE_BY_COMMAND) return MODULE_BY_COMMAND[key];
  const mappedCmd = SESSION_TYPE_TO_COMMAND[key];
  if (mappedCmd) return MODULE_BY_COMMAND[mappedCmd];
  return undefined;
}

export function resolveCommandFromSchedule(rawCmd: string, isWeekendOrStreetDay?: boolean): SessionCommand {
  const clean = rawCmd.toLowerCase();
  if (clean.includes('/street') && clean.includes('/new')) {
    return isWeekendOrStreetDay ? 'street' : 'new';
  }
  const first = clean.split('·')[0].trim().replace(/^\//, '');
  if (first in MODULE_BY_COMMAND) {
    return first as SessionCommand;
  }
  return 'review';
}
