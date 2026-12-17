import React from 'react';

/** Lightweight zero-JS/zero-GPU archival paper backdrop (replaces heavy WebGL shader loops). */
export function AtlasWaterBackground({ className = 'atlas-water-background' }) {
  return <div className={className} aria-hidden="true" />;
}

export default AtlasWaterBackground;
