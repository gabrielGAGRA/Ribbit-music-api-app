import { TestBed } from '@angular/core/testing';
import { describe, expect, it } from 'vitest';
import { ExploreFilterStateService } from './explore-filter-state.service';

describe('ExploreFilterStateService', () => {
  it('initializes with empty filter defaults and resets via clear()', () => {
    const service = TestBed.inject(ExploreFilterStateService);

    expect(service.album()).toBe('');
    expect(service.country()).toBe('');
    expect(service.minDuration()).toBeNull();
    expect(service.maxDuration()).toBeNull();

    service.album.set('Discovery');
    service.country.set('Brasil');
    service.minDuration.set(120);
    service.maxDuration.set(300);

    expect(service.album()).toBe('Discovery');
    expect(service.country()).toBe('Brasil');
    expect(service.minDuration()).toBe(120);
    expect(service.maxDuration()).toBe(300);

    service.clear();

    expect(service.album()).toBe('');
    expect(service.country()).toBe('');
    expect(service.minDuration()).toBeNull();
    expect(service.maxDuration()).toBeNull();
  });
});
