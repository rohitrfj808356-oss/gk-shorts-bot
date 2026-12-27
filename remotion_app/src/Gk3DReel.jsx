import React from 'react';
import { AbsoluteFill, Img, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';

const FONT = "'Noto Sans Devanagari', 'Montserrat', sans-serif";

export function Gk3DReel({
  badge = 'GK EXPRESS',
  category = 'GK',
  title = 'Bharat GK',
  subtitle = '3D Animated Reel',
  imageUrl = '',
}) {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 120 } });
  const zoom = interpolate(frame, [0, durationInFrames], [1.0, 1.12]);
  const cardY = interpolate(enter, [0, 1], [40, 0]);
  const opacity = interpolate(enter, [0, 1], [0, 1]);

  return (
    <AbsoluteFill
      style={{
        background: 'radial-gradient(circle at 50% 25%, #0d2252 0%, #050f29 65%, #020714 100%)',
        fontFamily: FONT,
        padding: '60px 55px',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        color: '#ffffff',
      }}
    >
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

      <div
        style={{
          textAlign: 'center',
          fontSize: 64,
          fontWeight: 900,
          lineHeight: 1.25,
          marginTop: 20,
          marginBottom: 10,
          opacity,
          transform: 'translateY(' + cardY + 'px)',
        }}
      >
        {title}
      </div>

      <div
        style={{
          flex: 1,
          margin: '24px 0',
          borderRadius: 34,
          border: '2px solid rgba(110,150,255,0.35)',
          background: 'rgba(8,22,58,0.72)',
          boxShadow: 'inset 0 0 50px rgba(0,0,0,0.45), 0 25px 60px rgba(0,0,0,0.5)',
          overflow: 'hidden',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        {imageUrl ? (
          <Img
            src={imageUrl}
            style={{
              width: '100%',
              height: '100%',
              objectFit: 'cover',
              transform: 'scale(' + zoom + ')',
            }}
          />
        ) : (
          <div style={{ color: '#ffc400', fontSize: 180, fontWeight: 900, opacity: 0.9 }}>?</div>
        )}
      </div>

      <div
        style={{
          borderRadius: 28,
          border: '3px solid #ffc400',
          background: 'rgba(7,19,48,0.92)',
          padding: '34px 40px',
          textAlign: 'center',
          boxShadow: '0 10px 35px rgba(255,196,0,0.16)',
          opacity,
          transform: 'translateY(' + cardY + 'px)',
        }}
      >
        <div style={{ color: '#ffc400', fontSize: 44, fontWeight: 900, lineHeight: 1.35 }}>
          {subtitle}
        </div>
      </div>
    </AbsoluteFill>
  );
}