import React from 'react';
import { Composition } from 'remotion';
import { ExplainerReel } from './ExplainerReel.jsx';
import { QnaReel } from './QnaReel.jsx';

export function RemotionRoot() {
  return (
    <>
      <Composition
        id="ExplainerReel"
        component={ExplainerReel}
        durationInFrames={1800}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={{
          badge: 'TRADING LAB',
          category: 'CRYPTO AND FINANCE',
          title: 'Market Analysis',
          subtitle: 'Data Breakdown',
          caption: '',
          template: 'hook_cards',
          bigStat: '5X',
          statLabel: 'RETURN',
          chartItems: [],
          themeIndex: 0,
        }}
      />
      <Composition
        id="ExplainerLong"
        component={ExplainerReel}
        durationInFrames={9000}
        fps={30}
        width={1920}
        height={1080}
        defaultProps={{
          badge: 'TRADING LAB',
          category: 'CASE STUDY',
          title: 'Market Analysis',
          subtitle: 'Full Breakdown',
          caption: '',
          template: 'hook_cards',
          bigStat: '5X',
          statLabel: 'RETURN',
          chartItems: [],
          themeIndex: 0,
        }}
      />
      <Composition
        id="QnaReel"
        component={QnaReel}
        durationInFrames={600}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={{
          badge: 'TRADING QUIZ',
          symbol: 'BTC/USDT',
          question: 'Support Zone par khada hai! Aage BUY ya SELL?',
          verdict: 'BREAKDOWN / DOWN!',
          explanation: 'Support tootne ke baad sellers ne control le liya.',
          beforeImg: '',
          afterImg: '',
          pauseStartSec: 3,
          timerSec: 5,
        }}
      />
    </>
  );
}