/** An on-screen test scale. It sends lines in the same style a real scale does, so the whole path (reading, parsing, steady-weight) is the one real scales use. */
export class SimScale {
  private grams = 0;
  private changedAt = 0;
  private timer: ReturnType<typeof setInterval> | null = null;
  private emit: (line: string) => void;
  constructor(emit: (line: string) => void) { this.emit = emit; }

  start() {
    this.stop();
    this.timer = setInterval(() => {
      const steady = Date.now() - this.changedAt > 700;                    // a real pan wobbles for a moment after a change
      const g = steady ? this.grams : Math.max(0, this.grams + Math.round((Math.random() - 0.5) * 60));
      const kg = `${Math.floor(g / 1000)}.${String(g % 1000).padStart(3, "0")}`;
      this.emit(`${steady ? "ST" : "US"},GS,${kg.padStart(8)} kg`);
    }, 250);
  }
  stop() { if (this.timer) clearInterval(this.timer); this.timer = null; }
  add(g: number) { this.grams = Math.max(0, this.grams + g); this.changedAt = Date.now(); }
  clear() { this.grams = 0; this.changedAt = Date.now(); }
  get weight() { return this.grams; }
}
