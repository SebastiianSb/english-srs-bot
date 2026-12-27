import { Platform } from 'react-native';

export type ThemeMode = 'system' | 'light' | 'dark';
export type ResolvedTheme = 'light' | 'dark';
export type ModuleCategory = 'vocab' | 'quizzes' | 'speaking' | 'writing';

export interface Palette {
  isDark: boolean;
  background: string;
  surface: string;
  surfaceElevated: string;
  surfaceMuted: string;
  border: string;
  borderLip: string;
  textPrimary: string;
  textSecondary: string;
  textMuted: string;
  textInverse: string;
  tabBarBg: string;
  tabBarBorder: string;
  overlay: string;
  // Palette 04: Gaming Black (#0A0E27) · Daisy Bush (#5B36A6) · Cyber Cyan (#00F0FF)
  cobalt: string;
  cobaltLip: string;
  cobaltSoft: string;
  cobaltText: string;
  emerald: string;
  emeraldLip: string;
  emeraldSoft: string;
  emeraldText: string;
  amber: string;
  amberLip: string;
  amberSoft: string;
  amberText: string;
  coral: string;
  coralLip: string;
  coralSoft: string;
  coralText: string;
  violet: string;
  violetLip: string;
  violetSoft: string;
  violetText: string;
  sky: string;
  skyLip: string;
  skySoft: string;
  skyText: string;
  // Primary electric cyan action button text
  cyanOnSolid: string;
}

// Coordinated crisp WHITE light alternative preserving #5B36A6 Daisy Bush + Cyber Cyan identity
export const LIGHT_PALETTE: Palette = {
  isDark: false,
  background: '#F4F6FD',
  surface: '#FFFFFF',
  surfaceElevated: '#F8F9FE',
  surfaceMuted: '#ECEFF9',
  border: '#D9DFF2',
  borderLip: '#C2CBE8',
  textPrimary: '#0A0E27',
  textSecondary: '#3C466D',
  textMuted: '#637099',
  textInverse: '#FFFFFF',
  tabBarBg: '#FFFFFF',
  tabBarBorder: '#D9DFF2',
  overlay: 'rgba(10, 14, 39, 0.52)',

  // Deep Cyan-Teal primary (readable on white, paired with #00F0FF identity)
  cobalt: '#0097B2',
  cobaltLip: '#00738A',
  cobaltSoft: '#E3F9FC',
  cobaltText: '#00687C',

  // Mint-Teal Speaking & Success
  emerald: '#00B894',
  emeraldLip: '#008E72',
  emeraldSoft: '#E1FAF4',
  emeraldText: '#00755E',

  // Warm Amber Quizzes & Streak
  amber: '#F59E0B',
  amberLip: '#C67A04',
  amberSoft: '#FFF6E0',
  amberText: '#9B5F00',

  // Crisp Coral Errors & Boss
  coral: '#F43F5E',
  coralLip: '#C22241',
  coralSoft: '#FFE8EE',
  coralText: '#B41F3B',

  // Daisy Bush Violet (#5B36A6)
  violet: '#5B36A6',
  violetLip: '#40227D',
  violetSoft: '#EFEAFE',
  violetText: '#49278C',

  // Bright Cyber Sky accent
  sky: '#00B8D4',
  skyLip: '#00879E',
  skySoft: '#E0F9FD',
  skyText: '#006E82',

  cyanOnSolid: '#FFFFFF',
};

// Palette 04 Dark Mode: #0A0E27 · #5B36A6 · #00F0FF
export const DARK_PALETTE: Palette = {
  isDark: true,
  background: '#0A0E27',
  surface: '#141B3B',
  surfaceElevated: '#1A234B',
  surfaceMuted: '#101633',
  border: '#253063',
  borderLip: '#060919',
  textPrimary: '#F4F7FF',
  textSecondary: '#B8C4EB',
  textMuted: '#7E8CBA',
  textInverse: '#0A0E27',
  tabBarBg: '#0E1330',
  tabBarBorder: '#202957',
  overlay: 'rgba(5, 7, 20, 0.78)',

  // Cyber Cyan (#00F0FF) primary accent
  cobalt: '#00D9EB',
  cobaltLip: '#0095A8',
  cobaltSoft: '#0B2F4A',
  cobaltText: '#00F0FF',

  // Mint-Cyan Speaking & Success
  emerald: '#00DFAF',
  emeraldLip: '#009D7C',
  emeraldSoft: '#0A2E38',
  emeraldText: '#3CF5C9',

  // Amber Quizzes & Streak
  amber: '#FFB020',
  amberLip: '#B87400',
  amberSoft: '#2E2318',
  amberText: '#FFC95C',

  // Coral Errors & Boss
  coral: '#FF5C7C',
  coralLip: '#B82545',
  coralSoft: '#33152A',
  coralText: '#FF8CA2',

  // Daisy Bush (#5B36A6)
  violet: '#7649CC',
  violetLip: '#4A288C',
  violetSoft: '#24184E',
  violetText: '#C9B3FF',

  // Electric Cyan Sky
  sky: '#00F0FF',
  skyLip: '#009FB0',
  skySoft: '#0A2B46',
  skyText: '#7CF6FF',

  cyanOnSolid: '#071226',
};

export function getPalette(theme: ResolvedTheme): Palette {
  return theme === 'dark' ? DARK_PALETTE : LIGHT_PALETTE;
}

export interface CategoryTone {
  solid: string;
  lip: string;
  soft: string;
  text: string;
  label: string;
}

export function getCategoryTone(category: ModuleCategory, p: Palette): CategoryTone {
  switch (category) {
    case 'vocab':
      return { solid: p.cobalt, lip: p.cobaltLip, soft: p.cobaltSoft, text: p.cobaltText, label: 'Vocabulary' };
    case 'quizzes':
      return { solid: p.amber, lip: p.amberLip, soft: p.amberSoft, text: p.amberText, label: 'Quizzes & speed' };
    case 'speaking':
      return { solid: p.emerald, lip: p.emeraldLip, soft: p.emeraldSoft, text: p.emeraldText, label: 'Speaking & ear' };
    case 'writing':
      return { solid: p.violet, lip: p.violetLip, soft: p.violetSoft, text: p.violetText, label: 'Writing & drills' };
  }
}

export interface AmbientGlowPair {
  primary: string;
  secondary: string;
}

// Subtle, distinct ambient blurred glow per screen & module
export function getAmbientGlow(key: string): AmbientGlowPair {
  switch (key) {
    // Core tabs
    case 'today':    return { primary: '#5B36A6', secondary: '#00F0FF' };
    case 'modules':  return { primary: '#00D9EB', secondary: '#5B36A6' };
    case 'read':     return { primary: '#00B894', secondary: '#0096FF' };
    case 'bank':     return { primary: '#5B36A6', secondary: '#00B8D4' };
    case 'progress': return { primary: '#0096FF', secondary: '#5B36A6' };

    // Vocabulary
    case 'new':      return { primary: '#00F0FF', secondary: '#5B36A6' };
    case 'street':   return { primary: '#FF5C7C', secondary: '#5B36A6' };
    case 'review':   return { primary: '#5B36A6', secondary: '#0096FF' };
    case 'check':    return { primary: '#00B8D4', secondary: '#3B82F6' };
    case 'hard':     return { primary: '#F43F5E', secondary: '#7649CC' };

    // Quizzes & Speed
    case 'flash':    return { primary: '#FFB020', secondary: '#00D9EB' };
    case 'quiz':     return { primary: '#FFB020', secondary: '#5B36A6' };
    case 'mix':      return { primary: '#F59E0B', secondary: '#00F0FF' };
    case 'preps':    return { primary: '#38BDF8', secondary: '#F59E0B' };
    case 'weak':     return { primary: '#FF5C7C', secondary: '#FFB020' };

    // Speaking & Ear
    case 'listen':   return { primary: '#0096FF', secondary: '#00DFAF' };
    case 'shadow':   return { primary: '#00DFAF', secondary: '#00F0FF' };
    case 'link':     return { primary: '#00B8D4', secondary: '#00DFAF' };
    case 'fluent':   return { primary: '#10B981', secondary: '#FFB020' };
    case 'debate':   return { primary: '#7649CC', secondary: '#00DFAF' };

    // Writing & Drills
    case 'rewrite':    return { primary: '#7649CC', secondary: '#00F0FF' };
    case 'production': return { primary: '#5B36A6', secondary: '#FF5C7C' };
    case 'bugs':       return { primary: '#F43F5E', secondary: '#5B36A6' };
    case 'write':      return { primary: '#6D28D9', secondary: '#00B8D4' };

    default:           return { primary: '#5B36A6', secondary: '#00F0FF' };
  }
}

const PRESERVED_ACRONYMS = new Set([
  'FSRS',
  'SRS',
  'IPA',
  'C1',
  'C2',
  'B1',
  'B2',
  'A1',
  'A2',
  'HVPT',
  'MCQ',
  'MCQs',
  'TTS',
  'SFX',
  'URL',
  'CAF',
  'UK',
  'US',
  'AU',
  'CA',
  'AI',
  'ES',
  'EN',
  'ES→EN',
  'ES->EN',
  'AM',
  'PM',
  'UTC-5',
  'API',
  'APK',
  'PDF',
  'WAV',
  'PNG',
  'ID',
  'OK',
  'I',
]);

/**
 * Converts ALL-CAPS or noisy titles/labels into clean Sentence case:
 * only the first letter capitalized, rest natural, real acronyms preserved.
 */
export function toSentenceCase(raw: string): string {
  const trimmed = String(raw || '').trim();
  if (!trimmed) return '';
  const words = trimmed.split(/\s+/);
  return words
    .map((word, idx) => {
      const bare = word.replace(/^[^A-Za-z0-9]+|[^A-Za-z0-9→\->]+$/g, '');
      const upper = bare.toUpperCase();
      if (PRESERVED_ACRONYMS.has(upper) || PRESERVED_ACRONYMS.has(bare)) {
        return word.replace(bare, upper === 'MCQS' ? 'MCQs' : bare.toUpperCase());
      }
      if (/^(?:A|B|C|D)\/(?:A|B|C|D)$/i.test(bare)) return word.toUpperCase();
      if (/^\d+\/\d+$/.test(bare)) return word;
      if (/^\d+d$/i.test(bare)) return word.toLowerCase();
      // Leave mixed-case brand words like "YouTube" or "English" natural when not all caps
      const isAllCaps = bare.length > 1 && bare === bare.toUpperCase() && /[A-Z]/.test(bare);
      const lowered = isAllCaps || idx > 0 ? word.toLowerCase() : word.toLowerCase();
      if (idx === 0) {
        return lowered.replace(/^([^a-zA-ZÀ-ÿ]*)([a-zA-ZÀ-ÿ])/, (_, pre, ch) => `${pre}${ch.toUpperCase()}`);
      }
      // Keep Spanish/English acronyms untouched, otherwise lowercase
      return isAllCaps ? lowered : word.length > 0 && word === word.toUpperCase() ? lowered : word;
    })
    .join(' ');
}

export const MONO_FONT = Platform.select({
  ios: 'Menlo',
  android: 'monospace',
  default: 'monospace',
});

export const SPACING = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  xxl: 24,
  xxxl: 32,
} as const;

export const RADIUS = {
  sm: 10,
  md: 14,
  lg: 18,
  xl: 22,
  pill: 999,
} as const;
