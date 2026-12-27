import React from 'react';
import {
  AbsoluteFill,
  Img,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';

const FONT = "'Noto Sans Devanagari', 'Montserrat', sans-serif";

function BarChartScene({ items = [], frame, fps }) {
  const colors = ['#ff8a00', '#ffd000', '#ff4d4d', '#2ecc71', '#b8e1ff', '#5b7cfa', '#9b59b6'];
  return (
    <div style={{ width: '100%', padding: '30px 40px', display: 'flex', flexDirection: 'column', gap: 22 }}>
      <div style={{ alignSelf: 'center', background: '#ff8a00', color: '#fff', padding: '10px 34px', borderRadius: 40, fontSize: 30, fontWeight: 900, marginBottom: 10 }}>
        आकार की तुलना
      </div>
      {items.map((it, i) => {
        const anim = spring({ frame: frame - i * 6, fps, config: { damping: 15, stiffness: 110 } });
        const widthPct = Math.max(12, Math.min(95, (it.value || 100 - i * 13) * anim));
        return (
          <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 18 }}>
            <div style={{ width: 190, fontSize: 28, fontWeight: 800, color: '#fff', textAlign: 'right' }}>
              {it.label}
            </div>
            <div style={{ flex: 1, height: 42, display: 'flex', alignItems: 'center' }}>
              <div
                style={{
                  width: widthPct + '%',
                  height: '100%',
                  borderRadius: 12,
                  background: colors[i % colors.length],
                  boxShadow: '0 6px 18px rgba(0,0,0,0.35)',
                }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

function GlobeScene({ title, subtitle, frame }) {
  const rot = interpolate(frame, [0, 180], [0, 360]);
  return (
    <div style={{ width: '100%', height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', position: 'relative' }}>
      <div
        style={{
          width: 440,
          height: 440,
          borderRadius: '50%',
          background: 'radial-gradient(circle at 32% 30%, #2b6cb0 0%, #0f2964 60%, #061333 100%)',
          boxShadow: 'inset -30px -30px 60px rgba(0,0,0,0.6), 0 0 60px rgba(59,130,246,0.45)',
          border: '3px solid rgba(147,197,253,0.45)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          transform: `rotate(${rot * 0.12}deg)`,
          position: 'relative',
          overflow: 'hidden',
        }}
      >
        <div
          style={{
            position: 'absolute',
            width: 520,
            height: 180,
            borderRadius: '50%',
            border: '2px solid rgba(255,255,255,0.2)',
            transform: `rotate(${rot * 0.25}deg)`,
          }}
        />
        <div
          style={{
            position: 'absolute',
            width: 240,
            height: 440,
            borderRadius: '50%',
            border: '2px solid rgba(255,255,255,0.2)',
          }}
        />
        <div style={{ fontSize: 160, transform: `scale(${1 + Math.sin(frame / 15) * 0.04})` }}>🌍</div>
      </div>
      <div
        style={{
          position: 'absolute',
          right: 45,
          top: '35%',
          background: '#ff8a00',
          color: '#fff',
          padding: '12px 28px',
          borderRadius: 40,
          fontSize: 30,
          fontWeight: 900,
          boxShadow: '0 8px 25px rgba(255,138,0,0.4)',
        }}
      >
        {title}
      </div>
    </div>
  );
}

function IntroPillsScene({ pills = [], frame, fps }) {
  const colors = ['#16a34a', '#d97706', '#2563eb', '#9333ea', '#0284c7'];
  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 26, width: '100%' }}>
      {pills.map((p, i) => {
        const s = spring({ frame: frame - i * 10, fps, config: { damping: 14, stiffness: 120 } });
        return (
          <div
            key={i}
            style={{
              transform: `scale(${s}) translateY(${interpolate(s, [0, 1], [30, 0])}px)`,
              opacity: s,
              background: colors[i % colors.length],
              color: '#fff',
              padding: '16px 48px',
              borderRadius: 50,
              fontSize: 38,
              fontWeight: 900,
              boxShadow: '0 10px 28px rgba(0,0,0,0.4)',
              border: '2px solid rgba(255,255,255,0.3)',
            }}
          >
            {p}
          </div>
        );
      })}
    </div>
  );
}

export function Gk3DReel({
  badge = 'GK EXPRESS',
  category = 'विश्व भूगोल',
  title = 'Bharat GK',
  subtitle = '3D Animated Reel',
  caption = '',
  imageUrl = '',
  template = 'card3d',
  chartItems = [],
  pills = ['द्वीप', 'महाद्वीप', 'प्रायद्वीप', 'स्थलडमरूमध्य'],
}) {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 120 } });
  const zoom = interpolate(frame, [0, durationInFrames], [1.0, 1.1]);
  const cardY = interpolate(enter, [0, 1], [35, 0]);
  const opacity = interpolate(enter, [0, 1], [0, 1]);

  const renderCenter = () => {
    if (template === 'bar_chart' && chartItems.length > 0) {
      return <BarChartScene items={chartItems} frame={frame} fps={fps} />;
    }
    if (template === 'globe_spin') {
      return <GlobeScene title={title} subtitle={subtitle} frame={frame} />;
    }
    if (template === 'intro_pills') {
      return <IntroPillsScene pills={pills} frame={frame} fps={fps} />;
    }
    return imageUrl ? (
      <Img
        src={imageUrl}
        style={{
          width: '100%',
          height: '100%',
          objectFit: 'cover',
          transform: `scale(${zoom})`,
        }}
      />
    ) : (
      <GlobeScene title={title} subtitle={subtitle} frame={frame} />
    );
  };

  return (
    <AbsoluteFill
      style={{
        background: 'radial-gradient(circle at 50% 25%, #0d2252 0%, #050f29 65%, #020714 100%)',
        fontFamily: FONT,
        padding: '55px 52px 45px 52px',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        color: '#ffffff',
      }}
    >
      {/* Top Bar */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div
          style={{
            padding: '10px 26px',
            borderRadius: 40,
            border: '2px solid rgba(255,255,255,0.28)',
            background: 'rgba(255,255,255,0.06)',
            fontSize: 28,
            fontWeight: 800,
            letterSpacing: 1,
          }}
        >
          {badge}
        </div>
        <div
          style={{
            padding: '10px 28px',
            borderRadius: 40,
            border: '2px solid #ffc400',
            color: '#ffc400',
            fontSize: 28,
            fontWeight: 800,
          }}
        >
          {category}
        </div>
      </div>

      {/* Main Headline */}
      <div
        style={{
          textAlign: 'center',
          fontSize: 60,
          fontWeight: 900,
          lineHeight: 1.25,
          marginTop: 18,
          opacity,
          transform: `translateY(${cardY}px)`,
        }}
      >
        {title}
      </div>

      {/* Center Animated Container */}
      <div
        style={{
          flex: 1,
          margin: '24px 0',
          borderRadius: 34,
          border: '2px solid rgba(110,150,255,0.38)',
          background: 'rgba(8,22,58,0.75)',
          boxShadow: 'inset 0 0 50px rgba(0,0,0,0.45), 0 25px 60px rgba(0,0,0,0.5)',
          overflow: 'hidden',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        {renderCenter()}
      </div>

      {/* Bottom Summary Card */}
      <div
        style={{
          borderRadius: 28,
          border: '3px solid #ffc400',
          background: 'rgba(7,19,48,0.92)',
          padding: '28px 36px',
          textAlign: 'center',
          boxShadow: '0 10px 35px rgba(255,196,0,0.16)',
          opacity,
          transform: `translateY(${cardY}px)`,
        }}
      >
        <div style={{ color: '#ffc400', fontSize: 40, fontWeight: 900, lineHeight: 1.35 }}>
          {subtitle}
        </div>
      </div>

      {/* Clean Bottom Caption */}
      {caption ? (
        <div
          style={{
            textAlign: 'center',
            fontSize: 34,
            fontWeight: 800,
            color: '#ffffff',
            marginTop: 18,
            textShadow: '0 3px 12px rgba(0,0,0,0.8)',
          }}
        >
          {caption}
        </div>
      ) : null}
    </AbsoluteFill>
  );
}