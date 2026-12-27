import React from 'react';
import { Composition } from 'remotion';
import { Gk3DReel } from './Gk3DReel.jsx';
export function RemotionRoot() { return React.createElement(Composition, { id: 'Gk3DReel', component: Gk3DReel, durationInFrames: 900, fps: 30, width: 1080, height: 1920, defaultProps: { badge: 'GK EXPRESS', title: 'Bharat GK', subtitle: '3D Animated Reel', imageUrl: '', themeIndex: 0, template: 'card3d' } }); }
