import { Pointer } from '../../core/pointer.js';
import { loadSensitivity, saveSensitivity } from '../../core/calibration.js';

export class RomMenuPointer {
  constructor(hand, speed, debug) {
    this.hand = hand;
    this.speed = speed;
    this.debug = debug;
    this.pointer = new Pointer();
    this.pointer.sensitivity = loadSensitivity() ?? 1;
    this.lastAt = -Infinity;
    this.speedUntil = 0;
    this.target = null;
    this.tile = null;
    this.resize();
  }

  resize() {
    this.pointer.setViewport(innerWidth, innerHeight);
  }

  sample(sample, now) {
    const dt = Number.isFinite(this.lastAt)
      ? Math.max(1 / 240, Math.min((now - this.lastAt) / 1000, 0.1)) : 1 / 60;
    this.pointer.update(sample, dt, now);
    this.lastAt = now;
  }

  center() {
    this.pointer.recentre();
    this.tile = null;
    this.setTarget(null);
  }

  changeSpeed(factor, now) {
    if (!Number.isFinite(factor) || factor <= 0) return;
    this.pointer.sensitivity = Math.max(0.2, Math.min(6, this.pointer.sensitivity * factor));
    saveSensitivity(this.pointer.sensitivity);
    this.speed.textContent = 'Pointer ' + Math.round(this.pointer.sensitivity * 100) + '%';
    this.speed.hidden = false;
    this.speedUntil = now + 1600;
  }

  reset() {
    this.pointer.live = false;
    this.lastAt = -Infinity;
    this.tile = null;
    this.hand.hidden = true;
    this.setTarget(null);
  }

  setTarget(target) {
    if (target === this.target) return;
    this.target?.classList.remove('phone-hover');
    target?.classList.add('phone-hover');
    this.target = target;
  }

  move(direction) {
    const tiles = [...document.querySelectorAll('#saved-roms .rom-tile:not(:disabled)')];
    if (!tiles.length) return;
    const current = tiles.indexOf(this.tile);
    const directionStep = direction === 'left' || direction === 'up' ? -1 : 1;
    const index = current < 0 ? 0 : (current + directionStep + tiles.length) % tiles.length;
    this.tile = tiles[index];
    this.tile.scrollIntoView({ block: 'nearest' });
    this.setTarget(this.tile);
  }

  select(now) {
    this.update(now, true);
    this.target?.click();
  }

  update(now, enabled) {
    if (now >= this.speedUntil) this.speed.hidden = true;
    const live = enabled && this.pointer.live && now - this.lastAt < 500;
    if (!live && now - this.lastAt >= 500) this.pointer.live = false;
    const aim = live ? this.pointer.sampleAt(now) : null;
    this.hand.hidden = !aim || !!this.tile;
    if (aim && !this.tile) {
      const x = Math.max(0, Math.min(innerWidth - 1, aim.x * innerWidth));
      const y = Math.max(0, Math.min(innerHeight - 1, aim.y * innerHeight));
      // Offset the image so its fingertip sits on the hit-test position.
      this.hand.style.transform = `translate(${x - 20}px, ${y - 6}px)`;
      const hit = document.elementFromPoint(x, y)?.closest('[data-phone-action]');
      this.setTarget(hit && !hit.matches(':disabled') ? hit : null);
    } else {
      if (!this.tile?.isConnected || this.tile.matches(':disabled')) this.tile = null;
      this.setTarget(enabled ? this.tile : null);
    }
    if (!this.debug.hidden) {
      const position = aim ? `${aim.x.toFixed(2)}, ${aim.y.toFixed(2)}` : 'idle';
      this.debug.textContent = `Pointer: ${position} · ${Math.round(this.pointer.sensitivity * 100)}%\n${this.pointer.describeMap()}`;
    }
  }
}
