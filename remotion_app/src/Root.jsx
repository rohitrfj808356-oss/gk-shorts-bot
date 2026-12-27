import React from 'react';
import { Composition } from 'remotion';
import { ExplainerReel } from './ExplainerReel.jsx';
export function RemotionRoot() { return React.createElement(Composition, { id: 'ExplainerReel', component: ExplainerReel, durationInFrames: 1200, fps: 30, width: 1080, height: 1920, defaultProps: { badge: 'GK EXPRESS', category: 'GK', title: 'Bharat GK', subtitle: 'Animated Reel', caption: '', template: 'hook_cards', bigStat: '7', statLabel: 'Facts', chartItems: [], themeIndex: 0 } }); }
