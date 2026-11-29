import { TestBed } from '@angular/core/testing';
import {
  type ActivatedRouteSnapshot,
  provideRouter,
  Router,
  type RouterStateSnapshot,
  UrlTree,
} from '@angular/router';
import { describe, expect, it } from 'vitest';
import { adminAuthGuard } from './admin-auth.guard';
import { AdminStateService } from './admin-state.service';

describe('adminAuthGuard', () => {
  function runGuard(isAuthenticated: boolean): boolean | UrlTree {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        {
          provide: AdminStateService,
          useValue: { isAuthenticated: () => isAuthenticated },
        },
      ],
    });

    const route: ActivatedRouteSnapshot = Object.create(null);
    const state: RouterStateSnapshot = Object.create(null);

    return TestBed.runInInjectionContext(() => adminAuthGuard(route, state)) as boolean | UrlTree;
  }

  it('allows activation when admin is authenticated', () => {
    expect(runGuard(true)).toBe(true);
  });

  it('redirects to /admin/login when admin is not authenticated', () => {
    const result = runGuard(false);
    const router = TestBed.inject(Router);

    expect(result).toBeInstanceOf(UrlTree);
    expect(router.serializeUrl(result as UrlTree)).toBe('/admin/login');
  });
});
