// G165 (FU-3443) — a simulation as the route wrote one before it stopped asking for figures (W1019's capture, made up).
// Such a file is kept as it was and is still drawn; the route writes none like it now.
export const OLDER = {
  market_summary: 'W1019 made up: twelve village bakeries share two vans and one booking line.',
  projections: { year_1: 180000, year_3: 420000, year_5: 760000 },
  roi_analysis: 'W1019 made up: the vans pay back in the second year.',
  sim_results: {
    aro_efficiency: { resource_optimization_gain: 0.18 },
    bto_roadmap: { implementation_speed_multiplier: 1.5, milestone_confidence: 0.6 },
    drad_resilience: { adaptation_latency_ms: 120 },
    ese_adoption: {
      early_adopter: { market_share: 0.04, revenue: 90000 },
      fast_follower: { market_share: 0.03, revenue: 60000 },
      laggard: { market_share: 0.01, revenue: 30000 },
    },
  },
  timestamp: '2026-11-14T09:10:02.460224',
  title: 'W1019 made up: a bakery delivery cooperative',
};
