/** The same rule the server uses to decide how many points a bill may use, so the screen never asks for more than the server accepts. */
export function maxRedeemable(balance: number, poolPaise: number, valuePaise: number, maxBp: number, minPoints: number): number {
  if (valuePaise <= 0 || balance <= 0 || poolPaise <= 0) return 0;
  const byShare = Math.floor(Math.floor((poolPaise * maxBp) / 10000) / valuePaise);
  const n = Math.min(balance, byShare, Math.floor(poolPaise / valuePaise));
  return n >= Math.max(minPoints, 1) ? n : 0;
}

/** Points a bill of this total earns. */
export const earnedPoints = (totalPaise: number, per100: number): number => (totalPaise <= 0 || per100 <= 0 ? 0 : Math.floor((totalPaise * per100) / 10000));
