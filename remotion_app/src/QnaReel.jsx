import React from 'react';
import {
  AbsoluteFill,
  Img,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';

const FONT = "'Montserrat', 'Inter', 'Arial', sans-serif";

export function QnaReel({
  badge = 'TRADING QUIZ',
  symbol = 'BTC/USDT',
  question = 'Support Zone par khada hai! Aage BUY ya SELL?',
  verdict = 'BREAKDOWN / DOWN!',
  explanation = 'Support tootne ke baad sellers ne control le liya aur volume spike hua.',
  beforeImg = '',
  afterImg = '',
  pauseStartSec = 3,
  timerSec = 5,
}) {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const pauseStart = Math.round(pauseStartSec * fps);
  const revealStart = pauseStart + Math.round(timerSec * fps);

  const isTimer = frame >= pauseStart && frame < revealStart;
  const isReveal = frame >= revealStart;
  const remaining = Math.max(1, Math.ceil((revealStart - frame) / fps));

  const progressPct = interpolate(frame, [0, durationInFrames], [0, 100]);
  const pop = spring({ frame: isReveal ? frame - revealStart : frame, fps, config: { damping: 14, stiffness: 120 } });

  const currentImg = isReveal ? afterImg : beforeImg;

  return (
    <AbsoluteFill
      style={{
        background: 'radial-gradient(circle at 50% 25%, #0d2252 0%, #050f29 65%, #020714 100%)',
        fontFamily: FONT,
        padding: '48px 46px',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        color: '#ffffff',
      }}
    >
      {/* Top Progress Bar */}
      <div style={{ position: 'absolute', top: 0, left: 0, width: `${progressPct}%`, height: 10, background: isReveal ? '#00e676' : '#ff9d00' }} />

      {/* Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ padding: '10px 26px', borderRadius: 40, border: '2px solid rgba(255,255,255,0.3)', background: 'rgba(255,255,255,0.08)', fontSize: 28, fontWeight: 900 }}>
          {badge}
        </div>
        <div style={{ padding: '10px 28px', borderRadius: 40, border: '2px solid #ffd000', color: '#ffd000', fontSize: 28, fontWeight: 900 }}>
          {symbol}
        </div>
      </div>

      {/* Question / Result Title */}
      <div style={{ textAlign: 'center', fontSize: 48, fontWeight: 900, lineHeight: 1.25, color: isReveal ? '#00e676' : '#ffd000' }}>
        {isReveal ? `RESULT: ${verdict}` : question}
      </div>

      {/* Chart Container */}
      <div
        style={{
          position: 'relative',
          flex: 1,
          margin: '24px 0',
          borderRadius: 30,
          border: `3px solid ${isReveal ? '#00e676' : '#ff9d00'}`,
          overflow: 'hidden',
          background: '#091633',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        {currentImg ? (
          <Img src={currentImg} style={{ width: '100%', height: '100%', objectFit: 'contain' }} />
        ) : (
          <div style={{ fontSize: 40, color: '#94a3b8' }}>Loading Chart...</div>
        )}

        {/* 5-Second Pause Overlay Timer */}
        {isTimer && (
          <div
            style={{
              position: 'absolute',
              inset: 0,
              background: 'rgba(2, 7, 20, 0.62)',
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              gap: 20,
            }}
          >
            <div
              style={{
                width: 220,
                height: 220,
                borderRadius: '50%',
                border: '10px solid #ff9d00',
                background: 'rgba(13, 34, 82, 0.92)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontSize: 120,
                fontWeight: 900,
                color: '#ffd000',
                boxShadow: '0 0 50px rgba(255,157,0,0.5)',
              }}
            >
              {remaining}
            </div>
            <div style={{ fontSize: 38, fontWeight: 900, color: '#ffffff' }}>
              COMMENT KARO: BUY ya SELL?
            </div>
          </div>
        )}
      </div>

      {/* Bottom Analysis Box */}
      <div
        style={{
          borderRadius: 26,
          border: `3px solid ${isReveal ? '#00e676' : 'rgba(255,255,255,0.28)'}`,
          background: 'rgba(7,19,48,0.92)',
          padding: '28px 34px',
          textAlign: 'center',
          transform: `scale(${0.95 + pop * 0.05})`,
        }}
      >
        <div style={{ fontSize: 36, fontWeight: 800, color: '#ffffff', lineHeight: 1.35 }}>
          {isReveal ? explanation : 'Socho aur 5 second mein apna answer comment karo!'}
        </div>
      </div>
    </AbsoluteFill>
  );
}