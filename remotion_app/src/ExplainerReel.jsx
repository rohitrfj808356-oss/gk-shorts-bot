import React from 'react';
import {
  AbsoluteFill,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';

const FONT = "'Montserrat', 'Inter', 'Arial', sans-serif";

const THEMES = [
  { bg: 'radial-gradient(circle at 50% 25%, #0d2252 0%, #050f29 65%, #020714 100%)', accent: '#ff9d00', secondary: '#ffd000', card: 'rgba(8, 22, 58, 0.82)', border: 'rgba(255, 157, 0, 0.55)' },
  { bg: 'radial-gradient(circle at 50% 25%, #0a2d36 0%, #04151a 65%, #01080a 100%)', accent: '#00e5ff', secondary: '#76ff03', card: 'rgba(5, 30, 38, 0.82)', border: 'rgba(0, 229, 255, 0.55)' },
  { bg: 'radial-gradient(circle at 50% 25%, #2b123f 0%, #12061c 65%, #07020b 100%)', accent: '#ff5252', secondary: '#ffd740', card: 'rgba(32, 12, 48, 0.82)', border: 'rgba(255, 82, 82, 0.55)' },
  { bg: 'radial-gradient(circle at 50% 25%, #0d3321 0%, #05170e 65%, #020a06 100%)', accent: '#ffc400', secondary: '#00e676', card: 'rgba(8, 36, 22, 0.82)', border: 'rgba(255, 196, 0, 0.55)' },
];

function KaraokeCaption({ text, frame, totalFrames, accent }) {
  if (!text) return null;
  const words = text.trim().split(/\s+/);
  const progress = Math.min(0.999, Math.max(0, frame / Math.max(1, totalFrames)));
  const activeIdx = Math.floor(progress * words.length);
  const chunkSize = 4;
  const chunkStart = Math.floor(activeIdx / chunkSize) * chunkSize;
  const visible = words.slice(chunkStart, chunkStart + chunkSize);

  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'center', gap: '12px 16px', padding: '0 20px', minHeight: 84, alignItems: 'center' }}>
      {visible.map((w, i) => {
        const isAct = chunkStart + i === activeIdx;
        return (
          <span
            key={i}
            style={{
              fontSize: isAct ? 52 : 46,
              fontWeight: 900,
              color: isAct ? accent : '#ffffff',
              textShadow: isAct ? `0 0 22px ${accent}99` : '0 4px 14px rgba(0,0,0,0.85)',
              transform: isAct ? 'scale(1.08)' : 'scale(1)',
            }}
          >
            {w}
          </span>
        );
      })}
    </div>
  );
}

function HookCardsScene({ title, subtitle, frame, fps, theme }) {
  const s1 = spring({ frame, fps, config: { damping: 14, stiffness: 110 } });
  const s2 = spring({ frame: frame - 18, fps, config: { damping: 14, stiffness: 110 } });
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 36, width: '100%', padding: '0 16px' }}>
      <div style={{ opacity: s1, transform: `translateY(${interpolate(s1, [0, 1], [40, 0])}px)`, borderRadius: 28, border: `3px solid ${theme.border}`, background: theme.card, padding: '38px 34px', display: 'flex', alignItems: 'center', gap: 28, boxShadow: '0 18px 45px rgba(0,0,0,0.45)' }}>
        <div style={{ fontSize: 82 }}>⚡</div>
        <div style={{ fontSize: 44, fontWeight: 900, color: theme.secondary, lineHeight: 1.3 }}>{title}</div>
      </div>
      <div style={{ opacity: s2, transform: `translateY(${interpolate(s2, [0, 1], [40, 0])}px)`, borderRadius: 28, border: '3px solid rgba(130,175,255,0.45)', background: theme.card, padding: '38px 34px', display: 'flex', alignItems: 'center', gap: 28, boxShadow: '0 18px 45px rgba(0,0,0,0.45)' }}>
        <div style={{ fontSize: 82 }}>📊</div>
        <div style={{ fontSize: 42, fontWeight: 900, color: '#ffffff', lineHeight: 1.3 }}>{subtitle}</div>
      </div>
    </div>
  );
}

function DonutStatScene({ numberValue, label, subtitle, frame, fps, theme }) {
  const num = parseFloat(numberValue) || 60;
  const p = spring({ frame, fps, config: { damping: 16, stiffness: 90 } });
  const currentNum = Math.round(num * p);
  const r = 135;
  const circ = 2 * Math.PI * r;
  const dashOffset = circ * (1 - (Math.min(100, Math.max(0, num)) / 100) * p);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 36, width: '100%' }}>
      <div style={{ position: 'relative', width: 320, height: 320, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <svg width="320" height="320" style={{ transform: 'rotate(-90deg)' }}>
          <circle cx="160" cy="160" r={r} stroke="rgba(255,255,255,0.12)" strokeWidth="26" fill="none" />
          <circle cx="160" cy="160" r={r} stroke={theme.accent} strokeWidth="26" fill="none" strokeDasharray={circ} strokeDashoffset={dashOffset} strokeLinecap="round" />
        </svg>
        <div style={{ position: 'absolute', fontSize: 78, fontWeight: 900, color: theme.secondary }}>{currentNum}%</div>
      </div>
      <div style={{ borderRadius: 26, border: `3px solid ${theme.border}`, background: theme.card, padding: '26px 40px', textAlign: 'center', width: '92%' }}>
        <div style={{ fontSize: 36, color: '#cbd5e1', fontWeight: 700, marginBottom: 8 }}>{label}</div>
        <div style={{ fontSize: 46, color: theme.secondary, fontWeight: 900 }}>{subtitle}</div>
      </div>
    </div>
  );
}

function BarChartScene({ chartItems, frame, fps, theme }) {
  const colors = ['#ff8a00', '#ffd000', '#ff4d4d', '#2ecc71', '#38bdf8', '#818cf8', '#c084fc'];
  const items = chartItems && chartItems.length > 0 ? chartItems : [
    { label: 'Rank 1', value: 100 },
    { label: 'Rank 2', value: 78 },
    { label: 'Rank 3', value: 62 },
    { label: 'Rank 4', value: 48 },
  ];
  const maxV = Math.max(...items.map((x) => Number(x.value) || 1));
  return (
    <div style={{ width: '95%', borderRadius: 28, border: `2px solid ${theme.border}`, background: theme.card, padding: '36px 32px', display: 'flex', flexDirection: 'column', gap: 26 }}>
      <div style={{ alignSelf: 'center', background: theme.accent, color: '#000', padding: '8px 34px', borderRadius: 40, fontSize: 30, fontWeight: 900 }}>
        SIZE COMPARISON
      </div>
      {items.map((it, i) => {
        const s = spring({ frame: frame - i * 6, fps, config: { damping: 14, stiffness: 100 } });
        const pct = Math.max(12, ((Number(it.value) || 10) / maxV) * 100 * s);
        return (
          <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 18 }}>
            <div style={{ width: 200, fontSize: 30, fontWeight: 800, color: '#fff', textAlign: 'right' }}>{it.label}</div>
            <div style={{ flex: 1, height: 42, background: 'rgba(255,255,255,0.08)', borderRadius: 12, overflow: 'hidden' }}>
              <div style={{ width: `${pct}%`, height: '100%', background: colors[i % colors.length], borderRadius: 12 }} />
            </div>
            <div style={{ width: 90, fontSize: 28, fontWeight: 900, color: theme.secondary }}>{it.value}</div>
          </div>
        );
      })}
    </div>
  );
}

function BigCounterScene({ bigStat, label, subtitle, frame, fps, theme }) {
  const s = spring({ frame, fps, config: { damping: 14, stiffness: 100 } });
  const rot = interpolate(frame, [0, 180], [0, 360]);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 38, width: '100%' }}>
      <div style={{ position: 'relative', width: 320, height: 320, borderRadius: '50%', background: `radial-gradient(circle at 30% 30%, ${theme.accent}44, ${theme.card})`, border: `4px solid ${theme.accent}`, boxShadow: `0 0 60px ${theme.accent}44`, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', transform: `scale(${s})` }}>
        <div style={{ position: 'absolute', inset: -16, borderRadius: '50%', border: `3px dashed ${theme.secondary}66`, transform: `rotate(${rot * 0.2}deg)` }} />
        <div style={{ fontSize: 108, fontWeight: 900, color: theme.secondary, lineHeight: 1 }}>{bigStat}</div>
        <div style={{ fontSize: 30, fontWeight: 800, color: '#fff', marginTop: 10 }}>{label}</div>
      </div>
      <div style={{ borderRadius: 26, border: `3px solid ${theme.border}`, background: theme.card, padding: '26px 38px', textAlign: 'center', width: '92%' }}>
        <div style={{ fontSize: 42, fontWeight: 900, color: '#ffffff', lineHeight: 1.35 }}>{subtitle}</div>
      </div>
    </div>
  );
}

export function ExplainerReel({
  badge = 'GK EXPRESS',
  category = 'WORLD GEOGRAPHY',
  title = 'Interesting Fact',
  subtitle = 'Let us see',
  caption = '',
  template = 'hook_cards',
  bigStat = '7',
  statLabel = 'FACTS',
  chartItems = [],
  themeIndex = 0,
}) {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const theme = THEMES[themeIndex % THEMES.length];
  const progressPct = interpolate(frame, [0, durationInFrames], [0, 100]);
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 120 } });

  const renderScene = () => {
    if (template === 'donut_stat') {
      return <DonutStatScene numberValue={bigStat} label={statLabel} subtitle={subtitle} frame={frame} fps={fps} theme={theme} />;
    }
    if (template === 'bar_chart') {
      return <BarChartScene chartItems={chartItems} frame={frame} fps={fps} theme={theme} />;
    }
    if (template === 'big_counter') {
      return <BigCounterScene bigStat={bigStat} label={statLabel} subtitle={subtitle} frame={frame} fps={fps} theme={theme} />;
    }
    return <HookCardsScene title={title} subtitle={subtitle} frame={frame} fps={fps} theme={theme} />;
  };

  return (
    <AbsoluteFill style={{ background: theme.bg, fontFamily: FONT, padding: '48px 48px 42px 48px', display: 'flex', flexDirection: 'column', justifyContent: 'space-between', color: '#ffffff' }}>
      <div style={{ position: 'absolute', top: 0, left: 0, width: `${progressPct}%`, height: 10, background: theme.accent, boxShadow: `0 0 18px ${theme.accent}` }} />
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ padding: '10px 28px', borderRadius: 40, border: '2px solid rgba(255,255,255,0.32)', background: 'rgba(255,255,255,0.08)', fontSize: 28, fontWeight: 900, letterSpacing: 1 }}>
          {badge}
        </div>
        <div style={{ padding: '10px 30px', borderRadius: 40, border: `2px solid ${theme.secondary}`, color: theme.secondary, fontSize: 28, fontWeight: 900 }}>
          {category}
        </div>
      </div>
      <div style={{ textAlign: 'center', marginTop: 22, opacity: enter, transform: `translateY(${interpolate(enter, [0, 1], [25, 0])}px)` }}>
        <div style={{ fontSize: 58, fontWeight: 900, lineHeight: 1.25 }}>{title}</div>
      </div>
      <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '20px 0' }}>
        {renderScene()}
      </div>
      <div style={{ marginBottom: 12 }}>
        <KaraokeCaption text={caption || subtitle} frame={frame} totalFrames={durationInFrames} accent={theme.accent} />
      </div>
      <div style={{ textAlign: 'center', fontSize: 24, fontWeight: 700, color: 'rgba(255,255,255,0.55)', letterSpacing: 1 }}>
        {badge} • Daily GK Shorts
      </div>
    </AbsoluteFill>
  );
}