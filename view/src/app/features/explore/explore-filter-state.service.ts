import { Injectable, signal } from '@angular/core';

/** Holds extended catalog search filter signals shared between the filter modal and Explore. */
@Injectable({ providedIn: 'root' })
export class ExploreFilterStateService {
  readonly album = signal<string>('');
  readonly country = signal<string>('');
  readonly minDuration = signal<number | null>(null);
  readonly maxDuration = signal<number | null>(null);

  /** Resets all extended search filters to their default empty state. */
  clear(): void {
    this.album.set('');
    this.country.set('');
    this.minDuration.set(null);
    this.maxDuration.set(null);
  }
}
