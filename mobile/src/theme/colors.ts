import { Platform } from 'react-native';

export type ThemeMode = 'system' | 'light' | 'dark';
export type ResolvedTheme = 'light' | 'dark';
export type ModuleCategory = 'vocab' | 'quizzes' | 'speaking' | 'writing';
export type ThemeStyleId = 'fitness' | 'crypto' | 'ai' | 'gaming' | 'music' | 'fintech';

export interface ThemeStyleMeta {
  id: ThemeStyleId;
  code: string;
  name: string;
  tagline: string;
  swatches: [string, string, string];
  glow: AmbientGlowPair;
  dark: Omit<Palette, 'styleId'>;
  light: Omit<Palette, 'styleId'>;
}

export interface Palette {
  isDark: boolean;
  styleId: ThemeStyleId;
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
  // Auto-contrasting foreground for solid primary (cobalt) fills
  cyanOnSolid: string;
}

export function hexToRgba(hex: string, alpha: number): string {
  const clean = hex.replace('#', '');
  const full = clean.length === 3 ? clean.split('').map((c) => c + c).join('') : clean;
  if (!/^[0-9a-fA-F]{6}$/.test(full)) return hex;
  const r = parseInt(full.slice(0, 2), 16);
  const g = parseInt(full.slice(2, 4), 16);
  const b = parseInt(full.slice(4, 6), 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

/**
 * Returns a high-contrast dark or white foreground color for any solid hex background.
 */
export function getReadableOnColor(hex: string): string {
  const clean = hex.replace('#', '');
  const full = clean.length === 3 ? clean.split('').map((c) => c + c).join('') : clean;
  if (!/^[0-9a-fA-F]{6}$/.test(full)) return '#FFFFFF';
  const toLinear = (v: number) => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  };
  const r = toLinear(parseInt(full.slice(0, 2), 16));
  const g = toLinear(parseInt(full.slice(2, 4), 16));
  const b = toLinear(parseInt(full.slice(4, 6), 16));
  const lum = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  return lum > 0.36 ? '#0A0E1A' : '#FFFFFF';
}

// 01 Fitness Tech: #C8FF3D Electric Lime · #808080 Steel Gray · #1955A1 Cobalt Blue
const FITNESS_DARK: Omit<Palette, 'styleId'> = {
  isDark: true,
  background: '#111418',
  surface: '#1A1F26',
  surfaceElevated: '#232A33',
  surfaceMuted: '#15191F',
  border: '#343C47',
  borderLip: '#080A0D',
  textPrimary: '#F4F7F2',
  textSecondary: '#C2C9D2',
  textMuted: '#8B94A0',
  textInverse: '#111418',
  tabBarBg: '#14181D',
  tabBarBorder: '#2C333D',
  overlay: 'rgba(8, 10, 14, 0.78)',
  cobalt: '#C8FF3D',
  cobaltLip: '#8FBF18',
  cobaltSoft: '#263310',
  cobaltText: '#C8FF3D',
  emerald: '#4ADE80',
  emeraldLip: '#1F9E4F',
  emeraldSoft: '#122E1E',
  emeraldText: '#86EFAC',
  amber: '#FBBF24',
  amberLip: '#B87D0A',
  amberSoft: '#2F2510',
  amberText: '#FDE047',
  coral: '#FB7185',
  coralLip: '#B82E46',
  coralSoft: '#33161E',
  coralText: '#FDA4AF',
  violet: '#1955A1',
  violetLip: '#103B73',
  violetSoft: '#132744',
  violetText: '#7AB3FF',
  sky: '#60A5FA',
  skyLip: '#2563EB',
  skySoft: '#142642',
  skyText: '#93C5FD',
  cyanOnSolid: getReadableOnColor('#C8FF3D'),
};

const FITNESS_LIGHT: Omit<Palette, 'styleId'> = {
  isDark: false,
  background: '#F3F5F8',
  surface: '#FFFFFF',
  surfaceElevated: '#F7F9FB',
  surfaceMuted: '#E7EBEF',
  border: '#D0D6DF',
  borderLip: '#B5BECB',
  textPrimary: '#14191F',
  textSecondary: '#47515E',
  textMuted: '#6C7582',
  textInverse: '#FFFFFF',
  tabBarBg: '#FFFFFF',
  tabBarBorder: '#D0D6DF',
  overlay: 'rgba(20, 25, 31, 0.5)',
  cobalt: '#1955A1',
  cobaltLip: '#103B73',
  cobaltSoft: '#E4EEFA',
  cobaltText: '#144583',
  emerald: '#5F9300',
  emeraldLip: '#426600',
  emeraldSoft: '#EEFBD0',
  emeraldText: '#446B00',
  amber: '#D97706',
  amberLip: '#A35600',
  amberSoft: '#FEF3C7',
  amberText: '#92400E',
  coral: '#E11D48',
  coralLip: '#AE1235',
  coralSoft: '#FFE4EA',
  coralText: '#BE123C',
  violet: '#5C6470',
  violetLip: '#3E454E',
  violetSoft: '#ECEFF2',
  violetText: '#3F4650',
  sky: '#2563EB',
  skyLip: '#1D4ED8',
  skySoft: '#E8F0FE',
  skyText: '#1E40AF',
  cyanOnSolid: getReadableOnColor('#1955A1'),
};

// 02 Crypto & NFTs: #2B0F37 Hait · #9400D3 Holographic Purple · #FF9900 Bitcoin Orange
const CRYPTO_DARK: Omit<Palette, 'styleId'> = {
  isDark: true,
  background: '#180720',
  surface: '#2B0F37',
  surfaceElevated: '#381548',
  surfaceMuted: '#200A2B',
  border: '#52226A',
  borderLip: '#0E0414',
  textPrimary: '#FBF5FF',
  textSecondary: '#D8BFE8',
  textMuted: '#A182B5',
  textInverse: '#180720',
  tabBarBg: '#1D0927',
  tabBarBorder: '#431A57',
  overlay: 'rgba(12, 3, 18, 0.8)',
  cobalt: '#FF9900',
  cobaltLip: '#BD6E00',
  cobaltSoft: '#3B230B',
  cobaltText: '#FFB84D',
  emerald: '#2EE6A6',
  emeraldLip: '#149E6F',
  emeraldSoft: '#0E332C',
  emeraldText: '#6DF2C2',
  amber: '#FFB833',
  amberLip: '#B87A00',
  amberSoft: '#3A260D',
  amberText: '#FFD170',
  coral: '#FF4D8D',
  coralLip: '#B82159',
  coralSoft: '#3A1128',
  coralText: '#FF85B3',
  violet: '#9400D3',
  violetLip: '#660094',
  violetSoft: '#340E49',
  violetText: '#DD94FF',
  sky: '#C084FC',
  skyLip: '#8B45D6',
  skySoft: '#2E184A',
  skyText: '#D8B4FE',
  cyanOnSolid: getReadableOnColor('#FF9900'),
};

const CRYPTO_LIGHT: Omit<Palette, 'styleId'> = {
  isDark: false,
  background: '#F9F2FE',
  surface: '#FFFFFF',
  surfaceElevated: '#FCF8FF',
  surfaceMuted: '#EFE3F8',
  border: '#DEC6EE',
  borderLip: '#C7A3E0',
  textPrimary: '#2B0F37',
  textSecondary: '#583469',
  textMuted: '#7E5A91',
  textInverse: '#FFFFFF',
  tabBarBg: '#FFFFFF',
  tabBarBorder: '#DEC6EE',
  overlay: 'rgba(43, 15, 55, 0.5)',
  cobalt: '#D97700',
  cobaltLip: '#A45700',
  cobaltSoft: '#FFF2DF',
  cobaltText: '#A85800',
  emerald: '#0D946F',
  emeraldLip: '#086B50',
  emeraldSoft: '#E2F9F1',
  emeraldText: '#096E52',
  amber: '#F59E0B',
  amberLip: '#C47704',
  amberSoft: '#FFF7E0',
  amberText: '#9B5F00',
  coral: '#E11D62',
  coralLip: '#AB1248',
  coralSoft: '#FFE5EE',
  coralText: '#B3154D',
  violet: '#9400D3',
  violetLip: '#680096',
  violetSoft: '#F5E1FF',
  violetText: '#7200A6',
  sky: '#8B5CF6',
  skyLip: '#6D28D9',
  skySoft: '#F1EAFE',
  skyText: '#5B21B6',
  cyanOnSolid: getReadableOnColor('#D97700'),
};

// 03 AI & ML: #333333 AI Gray · #0077B6 Algorithm Blue · #FFD700 Robotic Yellow
const AI_DARK: Omit<Palette, 'styleId'> = {
  isDark: true,
  background: '#191A1D',
  surface: '#26282C',
  surfaceElevated: '#333333',
  surfaceMuted: '#202125',
  border: '#444850',
  borderLip: '#0E0F11',
  textPrimary: '#F5F7FA',
  textSecondary: '#C7CDD6',
  textMuted: '#8F96A2',
  textInverse: '#191A1D',
  tabBarBg: '#1D1E22',
  tabBarBorder: '#373A41',
  overlay: 'rgba(10, 10, 12, 0.78)',
  cobalt: '#0091DB',
  cobaltLip: '#006399',
  cobaltSoft: '#0E2D3F',
  cobaltText: '#5CC3F7',
  emerald: '#14B8A6',
  emeraldLip: '#0D8275',
  emeraldSoft: '#10312E',
  emeraldText: '#5EEAD4',
  amber: '#FFD700',
  amberLip: '#B89B00',
  amberSoft: '#342D0B',
  amberText: '#FFE44D',
  coral: '#F87171',
  coralLip: '#B93838',
  coralSoft: '#361919',
  coralText: '#FCA5A5',
  violet: '#0077B6',
  violetLip: '#00517D',
  violetSoft: '#0E283A',
  violetText: '#66C2F0',
  sky: '#38BDF8',
  skyLip: '#0284C7',
  skySoft: '#102C3D',
  skyText: '#7DD3FC',
  cyanOnSolid: getReadableOnColor('#0091DB'),
};

const AI_LIGHT: Omit<Palette, 'styleId'> = {
  isDark: false,
  background: '#F4F6F8',
  surface: '#FFFFFF',
  surfaceElevated: '#F8FAFC',
  surfaceMuted: '#E9EDF2',
  border: '#D2D8E0',
  borderLip: '#B6C0CC',
  textPrimary: '#222428',
  textSecondary: '#4B525C',
  textMuted: '#6E7682',
  textInverse: '#FFFFFF',
  tabBarBg: '#FFFFFF',
  tabBarBorder: '#D2D8E0',
  overlay: 'rgba(34, 36, 40, 0.5)',
  cobalt: '#0077B6',
  cobaltLip: '#005380',
  cobaltSoft: '#E2F3FB',
  cobaltText: '#005A8C',
  emerald: '#0D9488',
  emeraldLip: '#0A6E65',
  emeraldSoft: '#E2F7F5',
  emeraldText: '#0A6E65',
  amber: '#E5B800',
  amberLip: '#AB8700',
  amberSoft: '#FFF9D6',
  amberText: '#856900',
  coral: '#DC2626',
  coralLip: '#A31C1C',
  coralSoft: '#FEE2E2',
  coralText: '#B91C1C',
  violet: '#333333',
  violetLip: '#1A1A1A',
  violetSoft: '#EAECEF',
  violetText: '#333333',
  sky: '#0284C7',
  skyLip: '#0369A1',
  skySoft: '#E0F2FE',
  skyText: '#0369A1',
  cyanOnSolid: getReadableOnColor('#0077B6'),
};

// 04 Gaming / Esports (Default): #0A0E27 Gaming Black · #5B36A6 Daisy Bush · #00F0FF Cyber Cyan
const GAMING_DARK: Omit<Palette, 'styleId'> = {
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
  cobalt: '#00D9EB',
  cobaltLip: '#0095A8',
  cobaltSoft: '#0B2F4A',
  cobaltText: '#00F0FF',
  emerald: '#00DFAF',
  emeraldLip: '#009D7C',
  emeraldSoft: '#0A2E38',
  emeraldText: '#3CF5C9',
  amber: '#FFB020',
  amberLip: '#B87400',
  amberSoft: '#2E2318',
  amberText: '#FFC95C',
  coral: '#FF5C7C',
  coralLip: '#B82545',
  coralSoft: '#33152A',
  coralText: '#FF8CA2',
  violet: '#7649CC',
  violetLip: '#4A288C',
  violetSoft: '#24184E',
  violetText: '#C9B3FF',
  sky: '#00F0FF',
  skyLip: '#009FB0',
  skySoft: '#0A2B46',
  skyText: '#7CF6FF',
  cyanOnSolid: '#071226',
};

const GAMING_LIGHT: Omit<Palette, 'styleId'> = {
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
  cobalt: '#0097B2',
  cobaltLip: '#00738A',
  cobaltSoft: '#E3F9FC',
  cobaltText: '#00687C',
  emerald: '#00B894',
  emeraldLip: '#008E72',
  emeraldSoft: '#E1FAF4',
  emeraldText: '#00755E',
  amber: '#F59E0B',
  amberLip: '#C67A04',
  amberSoft: '#FFF6E0',
  amberText: '#9B5F00',
  coral: '#F43F5E',
  coralLip: '#C22241',
  coralSoft: '#FFE8EE',
  coralText: '#B41F3B',
  violet: '#5B36A6',
  violetLip: '#40227D',
  violetSoft: '#EFEAFE',
  violetText: '#49278C',
  sky: '#00B8D4',
  skyLip: '#00879E',
  skySoft: '#E0F9FD',
  skyText: '#006E82',
  cyanOnSolid: '#FFFFFF',
};

// 05 Music & Streaming: #030405 Stage Black · #FF007F Neon Pink · #0096FF Amplifier Blue
const MUSIC_DARK: Omit<Palette, 'styleId'> = {
  isDark: true,
  background: '#030405',
  surface: '#11141C',
  surfaceElevated: '#1A1F2B',
  surfaceMuted: '#0B0D13',
  border: '#283042',
  borderLip: '#000000',
  textPrimary: '#F7F9FC',
  textSecondary: '#B9C1D4',
  textMuted: '#7F889E',
  textInverse: '#030405',
  tabBarBg: '#080A0E',
  tabBarBorder: '#202636',
  overlay: 'rgba(2, 3, 5, 0.84)',
  cobalt: '#0096FF',
  cobaltLip: '#0066B8',
  cobaltSoft: '#0B243D',
  cobaltText: '#52B7FF',
  emerald: '#00D68F',
  emeraldLip: '#009664',
  emeraldSoft: '#0A2E25',
  emeraldText: '#4DF0B8',
  amber: '#FFB020',
  amberLip: '#B87700',
  amberSoft: '#2E220D',
  amberText: '#FFCA66',
  coral: '#FF3D71',
  coralLip: '#B81C48',
  coralSoft: '#351020',
  coralText: '#FF7FA0',
  violet: '#FF007F',
  violetLip: '#B50059',
  violetSoft: '#380A24',
  violetText: '#FF6BB5',
  sky: '#38B6FF',
  skyLip: '#0082CC',
  skySoft: '#0B2840',
  skyText: '#80D1FF',
  cyanOnSolid: getReadableOnColor('#0096FF'),
};

const MUSIC_LIGHT: Omit<Palette, 'styleId'> = {
  isDark: false,
  background: '#F5F6FA',
  surface: '#FFFFFF',
  surfaceElevated: '#FAFBFD',
  surfaceMuted: '#EAEDF5',
  border: '#D5DAE6',
  borderLip: '#BAC2D4',
  textPrimary: '#080A0F',
  textSecondary: '#3E4659',
  textMuted: '#687085',
  textInverse: '#FFFFFF',
  tabBarBg: '#FFFFFF',
  tabBarBorder: '#D5DAE6',
  overlay: 'rgba(3, 4, 5, 0.54)',
  cobalt: '#0074CC',
  cobaltLip: '#005294',
  cobaltSoft: '#E2F2FF',
  cobaltText: '#005B9E',
  emerald: '#009E6B',
  emeraldLip: '#00704C',
  emeraldSoft: '#E0F7EE',
  emeraldText: '#00704B',
  amber: '#D97706',
  amberLip: '#A35600',
  amberSoft: '#FEF3C7',
  amberText: '#92400E',
  coral: '#E11D48',
  coralLip: '#B01235',
  coralSoft: '#FFE4EA',
  coralText: '#B81439',
  violet: '#D9006C',
  violetLip: '#9E004E',
  violetSoft: '#FFE3F1',
  violetText: '#AD0056',
  sky: '#0096FF',
  skyLip: '#006EBF',
  skySoft: '#E3F4FF',
  skyText: '#0063AD',
  cyanOnSolid: getReadableOnColor('#0074CC'),
};

// 06 FinTech & Banking: #2C3E50 Trust Navy · #009688 FinTech Teal · #FF6600 Blaze Orange
const FINTECH_DARK: Omit<Palette, 'styleId'> = {
  isDark: true,
  background: '#17222D',
  surface: '#223140',
  surfaceElevated: '#2C3E50',
  surfaceMuted: '#1B2834',
  border: '#3C5166',
  borderLip: '#0D141B',
  textPrimary: '#F3F7FA',
  textSecondary: '#B9C8D6',
  textMuted: '#8397AA',
  textInverse: '#17222D',
  tabBarBg: '#1A2733',
  tabBarBorder: '#324557',
  overlay: 'rgba(12, 18, 26, 0.8)',
  cobalt: '#00B5A5',
  cobaltLip: '#008074',
  cobaltSoft: '#0D3332',
  cobaltText: '#4FE0D1',
  emerald: '#009688',
  emeraldLip: '#00695F',
  emeraldSoft: '#0F2E2D',
  emeraldText: '#5AD4C7',
  amber: '#FF944D',
  amberLip: '#BA5E1F',
  amberSoft: '#352216',
  amberText: '#FFB480',
  coral: '#F43F5E',
  coralLip: '#B0203A',
  coralSoft: '#361622',
  coralText: '#FB7A90',
  violet: '#FF6600',
  violetLip: '#B84900',
  violetSoft: '#382012',
  violetText: '#FF9E5C',
  sky: '#38BDF8',
  skyLip: '#0284C7',
  skySoft: '#133042',
  skyText: '#7DD3FC',
  cyanOnSolid: getReadableOnColor('#00B5A5'),
};

const FINTECH_LIGHT: Omit<Palette, 'styleId'> = {
  isDark: false,
  background: '#F1F5F8',
  surface: '#FFFFFF',
  surfaceElevated: '#F7FAFC',
  surfaceMuted: '#E4ECF1',
  border: '#CBD7E0',
  borderLip: '#B0C0CD',
  textPrimary: '#2C3E50',
  textSecondary: '#4A5F73',
  textMuted: '#6D8296',
  textInverse: '#FFFFFF',
  tabBarBg: '#FFFFFF',
  tabBarBorder: '#CBD7E0',
  overlay: 'rgba(44, 62, 80, 0.52)',
  cobalt: '#00796B',
  cobaltLip: '#00564C',
  cobaltSoft: '#DFF5F2',
  cobaltText: '#005D52',
  emerald: '#009688',
  emeraldLip: '#006B61',
  emeraldSoft: '#E0F5F2',
  emeraldText: '#00695E',
  amber: '#EA580C',
  amberLip: '#B44006',
  amberSoft: '#FFEDE0',
  amberText: '#B44006',
  coral: '#DC2626',
  coralLip: '#A31B1B',
  coralSoft: '#FEE2E2',
  coralText: '#B91C1C',
  violet: '#FF6600',
  violetLip: '#BF4C00',
  violetSoft: '#FFEBE0',
  violetText: '#BD4B00',
  sky: '#0284C7',
  skyLip: '#0369A1',
  skySoft: '#E0F2FE',
  skyText: '#0369A1',
  cyanOnSolid: getReadableOnColor('#00796B'),
};

export const THEME_STYLES: ThemeStyleMeta[] = [
  {
    id: 'fitness',
    code: '01',
    name: 'Fitness tech',
    tagline: 'Electric lime & cobalt',
    swatches: ['#C8FF3D', '#808080', '#1955A1'],
    glow: { primary: '#C8FF3D', secondary: '#1955A1' },
    dark: FITNESS_DARK,
    light: FITNESS_LIGHT,
  },
  {
    id: 'crypto',
    code: '02',
    name: 'Crypto & NFTs',
    tagline: 'Hait purple & bitcoin orange',
    swatches: ['#2B0F37', '#9400D3', '#FF9900'],
    glow: { primary: '#9400D3', secondary: '#FF9900' },
    dark: CRYPTO_DARK,
    light: CRYPTO_LIGHT,
  },
  {
    id: 'ai',
    code: '03',
    name: 'AI & ML',
    tagline: 'Algorithm blue & robotic gold',
    swatches: ['#333333', '#0077B6', '#FFD700'],
    glow: { primary: '#0077B6', secondary: '#FFD700' },
    dark: AI_DARK,
    light: AI_LIGHT,
  },
  {
    id: 'gaming',
    code: '04',
    name: 'Gaming / Esports',
    tagline: 'Daisy bush & cyber cyan',
    swatches: ['#0A0E27', '#5B36A6', '#00F0FF'],
    glow: { primary: '#5B36A6', secondary: '#00F0FF' },
    dark: GAMING_DARK,
    light: GAMING_LIGHT,
  },
  {
    id: 'music',
    code: '05',
    name: 'Music & streaming',
    tagline: 'Neon pink & amplifier blue',
    swatches: ['#030405', '#FF007F', '#0096FF'],
    glow: { primary: '#FF007F', secondary: '#0096FF' },
    dark: MUSIC_DARK,
    light: MUSIC_LIGHT,
  },
  {
    id: 'fintech',
    code: '06',
    name: 'FinTech & banking',
    tagline: 'Trust navy, teal & blaze',
    swatches: ['#2C3E50', '#009688', '#FF6600'],
    glow: { primary: '#009688', secondary: '#FF6600' },
    dark: FINTECH_DARK,
    light: FINTECH_LIGHT,
  },
];

export const DEFAULT_THEME_STYLE: ThemeStyleId = 'gaming';

export function getThemeStyleMeta(styleId: ThemeStyleId = DEFAULT_THEME_STYLE): ThemeStyleMeta {
  return THEME_STYLES.find((s) => s.id === styleId) ?? THEME_STYLES[3];
}

export const LIGHT_PALETTE: Palette = { ...GAMING_LIGHT, styleId: 'gaming' };
export const DARK_PALETTE: Palette = { ...GAMING_DARK, styleId: 'gaming' };

export function getPalette(theme: ResolvedTheme, styleId: ThemeStyleId = DEFAULT_THEME_STYLE): Palette {
  const meta = getThemeStyleMeta(styleId);
  const base = theme === 'dark' ? meta.dark : meta.light;
  return { ...base, styleId: meta.id };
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

// Distinct ambient glow per screen & module, anchored in the active App Style
export function getAmbientGlow(key: string, styleId: ThemeStyleId = DEFAULT_THEME_STYLE): AmbientGlowPair {
  const styleGlow = getThemeStyleMeta(styleId).glow;
  switch (key) {
    // Core tabs reflect the active style's signature glow
    case 'today':    return { primary: styleGlow.primary, secondary: styleGlow.secondary };
    case 'modules':  return { primary: styleGlow.secondary, secondary: styleGlow.primary };
    case 'bank':     return { primary: styleGlow.primary, secondary: styleGlow.secondary };
    case 'progress': return { primary: styleGlow.secondary, secondary: styleGlow.primary };
    case 'read':     return { primary: '#00B894', secondary: styleGlow.secondary };

    // Vocabulary
    case 'new':      return { primary: styleGlow.secondary, secondary: styleGlow.primary };
    case 'street':   return { primary: '#FF5C7C', secondary: styleGlow.primary };
    case 'review':   return { primary: styleGlow.primary, secondary: styleGlow.secondary };
    case 'check':    return { primary: '#00B8D4', secondary: styleGlow.primary };
    case 'hard':     return { primary: '#F43F5E', secondary: styleGlow.primary };

    // Quizzes & Speed
    case 'flash':    return { primary: '#FFB020', secondary: styleGlow.secondary };
    case 'quiz':     return { primary: '#FFB020', secondary: styleGlow.primary };
    case 'mix':      return { primary: '#F59E0B', secondary: styleGlow.secondary };
    case 'preps':    return { primary: '#38BDF8', secondary: '#F59E0B' };
    case 'weak':     return { primary: '#FF5C7C', secondary: '#FFB020' };

    // Speaking & Ear
    case 'listen':   return { primary: '#0096FF', secondary: '#00DFAF' };
    case 'shadow':   return { primary: '#00DFAF', secondary: styleGlow.secondary };
    case 'link':     return { primary: '#00B8D4', secondary: '#00DFAF' };
    case 'fluent':   return { primary: '#10B981', secondary: '#FFB020' };
    case 'debate':   return { primary: styleGlow.primary, secondary: '#00DFAF' };

    // Writing & Drills
    case 'rewrite':    return { primary: styleGlow.primary, secondary: styleGlow.secondary };
    case 'production': return { primary: styleGlow.primary, secondary: '#FF5C7C' };
    case 'bugs':       return { primary: '#F43F5E', secondary: styleGlow.primary };
    case 'write':      return { primary: styleGlow.primary, secondary: '#00B8D4' };

    default:           return { primary: styleGlow.primary, secondary: styleGlow.secondary };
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

const PROPER_NOUNS: Record<string, string> = {
  spanish: 'Spanish',
  english: 'English',
  colombia: 'Colombia',
  colombian: 'Colombian',
  bogota: 'Bogota',
  azure: 'Azure',
};

/**
 * Converts ALL-CAPS or noisy titles/labels into clean Sentence case:
 * only the first letter capitalized, rest natural, real acronyms & proper nouns preserved.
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
      const proper = PROPER_NOUNS[bare.toLowerCase()];
      if (proper) return word.replace(bare, proper);
      // Leave mixed-case brand words like "YouTube" natural when not all caps
      const isAllCaps = bare.length > 1 && bare === bare.toUpperCase() && /[A-Z]/.test(bare);
      const lowered = isAllCaps || idx > 0 ? word.toLowerCase() : word.toLowerCase();
      if (idx === 0) {
        return lowered.replace(/^([^a-zA-ZÀ-ÿ]*)([a-zA-ZÀ-ÿ])/, (_, pre, ch) => `${pre}${ch.toUpperCase()}`);
      }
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
