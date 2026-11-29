import { ElementRef, provideZonelessChangeDetection, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { describe, expect, it } from 'vitest';
import { WaveBarStyleDirective } from './wave-bar-style.directive';

describe('WaveBarStyleDirective', () => {
  it('applies procedural height and animationDelay styles from appWaveBarIndex', () => {
    const el = document.createElement('div');
    TestBed.configureTestingModule({
      providers: [
        provideZonelessChangeDetection(),
        { provide: ElementRef, useValue: new ElementRef(el) },
      ],
    });

    const idx = signal(2);
    const directive = TestBed.runInInjectionContext(() => new WaveBarStyleDirective());
    Object.defineProperty(directive, 'appWaveBarIndex', { value: idx });

    TestBed.tick();
    expect(el.style.height).toBe(`${8 + ((2 * 17 + 2 * 2 * 3) % 27)}px`);
    expect(el.style.animationDelay).toBe('50ms');

    idx.set(4);
    TestBed.tick();
    expect(el.style.height).toBe(`${8 + ((4 * 17 + 4 * 4 * 3) % 27)}px`);
    expect(el.style.animationDelay).toBe('100ms');
  });
});
