import { describe, expect, it } from 'vitest';
import { isAllowedSupabaseUrl } from './supabase';

describe('Supabase URL security', () => {
  it('allows HTTPS Supabase endpoints', () => {
    expect(isAllowedSupabaseUrl('https://project.supabase.co')).toBe(true);
  });

  it('allows HTTP only for loopback integration fixtures', () => {
    expect(isAllowedSupabaseUrl('http://127.0.0.1:4174')).toBe(true);
    expect(isAllowedSupabaseUrl('http://localhost:4174')).toBe(true);
    expect(isAllowedSupabaseUrl('http://auth-fixture.example')).toBe(false);
  });

  it('rejects malformed and non-HTTP URLs', () => {
    expect(isAllowedSupabaseUrl('not a URL')).toBe(false);
    expect(isAllowedSupabaseUrl('ftp://project.supabase.co')).toBe(false);
  });
});
