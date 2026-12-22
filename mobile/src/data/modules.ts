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
}

export const MODULE_CATEGORIES: { id: ModuleCategory; title: string; subtitle: string }[] = [
  { id: 'vocab', title: 'Core Vocabulary', subtitle: 'FSRS acquisition & spaced recall' },
  { id: 'quizzes', title: 'Quizzes & Speed', subtitle: 'Active recognition & rapid rescue' },
  { id: 'speaking', title: 'Speaking & Ear', subtitle: 'HVPT audio, shadowing & Azure scoring' },
  { id: 'writing', title: 'Writing & Drills', subtitle: 'Anti-calque upgrades & deep output' },
];

export const PRACTICE_MODULES: PracticeModuleSpec[] = [
  // Core Vocabulary (Cobalt)
  {
    command: 'new',
    title: 'Daily C1',
    subtitle: '3 versatile terms with rotating connectors',
    badge: '7 steps',
    category: 'vocab',
    icon: 'sparkles',
    launchTarget: 'session',
    stepsLabel: '7 steps',
  },
  {
    command: 'street',
    title: 'Street & Raw',
    subtitle: 'Real slang, banter & social register lights',
    badge: '7 steps',
    category: 'vocab',
    icon: 'flame',
    launchTarget: 'session',
    stepsLabel: '7 steps',
  },
  {
    command: 'review',
    title: 'Spaced Review',
    subtitle: 'Retrieval-First recall with Peek Card',
    badge: '4 steps',
    category: 'vocab',
    icon: 'repeat',
    launchTarget: 'session',
    stepsLabel: '4 steps',
  },
  {
    command: 'check',
    title: 'Quick Check',
    subtitle: 'Intraday check on recently introduced terms',
    badge: 'Short',
    category: 'vocab',
    icon: 'check-circle',
    launchTarget: 'session',
    stepsLabel: '2–3 steps',
  },
  {
    command: 'hard',
    title: 'Hard Terms',
    subtitle: 'Weekly multi-select check-in for stubborn cards',
    badge: 'Rescue',
    category: 'vocab',
    icon: 'flag',
    launchTarget: 'session',
    stepsLabel: 'Check-in',
  },

  // Quizzes & Speed (Amber)
  {
    command: 'flash',
    title: 'Lightning Flash',
    subtitle: '5 tactile FSRS cards with 4-grade rating',
    badge: '60s',
    category: 'quizzes',
    icon: 'zap',
    launchTarget: 'flash',
    stepsLabel: '5 cards',
  },
  {
    command: 'quiz',
    title: 'Context Quiz',
    subtitle: '10 contextual MCQs (1-day quiz cap)',
    badge: '10 MCQs',
    category: 'quizzes',
    icon: 'help-circle',
    launchTarget: 'vquiz',
    stepsLabel: '10 Qs',
  },
  {
    command: 'mix',
    title: 'Adaptive Mix',
    subtitle: 'Context, prepositions, ES→EN traps & upgrades',
    badge: '10 MCQs',
    category: 'quizzes',
    icon: 'shuffle',
    launchTarget: 'vquiz',
    stepsLabel: '10 Qs',
  },
  {
    command: 'preps',
    title: 'Prepositions Drill',
    subtitle: 'Collocation & preposition accuracy quiz',
    badge: 'Drill',
    category: 'quizzes',
    icon: 'compass',
    launchTarget: 'vquiz',
    stepsLabel: '10 Qs',
  },
  {
    command: 'weak',
    title: 'Leech Rescue',
    subtitle: 'Targeted quiz on high-lapse & weak terms',
    badge: 'Rescue',
    category: 'quizzes',
    icon: 'life-buoy',
    launchTarget: 'vquiz',
    stepsLabel: '5 Qs',
  },

  // Speaking & Ear (Emerald)
  {
    command: 'read',
    title: 'Deep Reading',
    subtitle: 'Editorial article + HVPT audio + 3 MCQs',
    badge: 'Read',
    category: 'speaking',
    icon: 'book-open',
    launchTarget: 'read',
    stepsLabel: 'Article + 3 Qs',
  },
  {
    command: 'listen',
    title: 'Listening-First',
    subtitle: 'Audio & quiz first, reveal transcript after',
    badge: 'Audio',
    category: 'speaking',
    icon: 'headphones',
    launchTarget: 'read',
    stepsLabel: 'Audio + 3 Qs',
  },
  {
    command: 'shadow',
    title: 'Shadowing Lab',
    subtitle: '4-step drills & twisters with Azure phoneme score',
    badge: 'Voice',
    category: 'speaking',
    icon: 'mic',
    launchTarget: 'session',
    voiceFirst: true,
    stepsLabel: '4 steps',
  },
  {
    command: 'link',
    title: 'Connected Speech',
    subtitle: 'Linking, weak forms, flapping & elision',
    badge: 'Voice',
    category: 'speaking',
    icon: 'waves',
    launchTarget: 'session',
    voiceFirst: true,
    stepsLabel: 'Voice lab',
  },
  {
    command: 'fluent',
    title: '4-3-2 Sprint',
    subtitle: 'Timed voice fluency sprints under pressure',
    badge: 'Sprint',
    category: 'speaking',
    icon: 'timer',
    launchTarget: 'session',
    voiceFirst: true,
    stepsLabel: 'Timed',
  },

  // Writing & Drills (Violet)
  {
    command: 'rewrite',
    title: 'Sentence Upgrade',
    subtitle: 'Elevate plain English into sharp C1 phrasing',
    badge: '3 steps',
    category: 'writing',
    icon: 'wand-2',
    launchTarget: 'session',
    stepsLabel: '3 steps',
  },
  {
    command: 'production',
    title: 'Active Recall',
    subtitle: 'Nightly production across your active terms',
    badge: '3 steps',
    category: 'writing',
    icon: 'rocket',
    launchTarget: 'session',
    stepsLabel: '3 steps',
  },
  {
    command: 'debate',
    title: 'Micro-Debate',
    subtitle: '2-turn persuasive argument sparring',
    badge: '2 turns',
    category: 'writing',
    icon: 'messages-square',
    launchTarget: 'session',
    stepsLabel: '2 turns',
  },
  {
    command: 'bugs',
    title: 'Hunt Your Bug',
    subtitle: 'Delayed self-correction from real ES→EN logs',
    badge: 'ES→EN',
    category: 'writing',
    icon: 'bug',
    launchTarget: 'session',
    stepsLabel: 'Error drill',
  },
  {
    command: 'write',
    title: 'Weekly Writing',
    subtitle: 'Long-form prompt with CAF evaluation',
    badge: 'Sunday',
    category: 'writing',
    icon: 'pen-line',
    launchTarget: 'session',
    stepsLabel: 'Essay',
  },
];

export const MODULE_BY_COMMAND: Record<string, PracticeModuleSpec> = Object.fromEntries(
  PRACTICE_MODULES.map((m) => [m.command, m]),
);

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
