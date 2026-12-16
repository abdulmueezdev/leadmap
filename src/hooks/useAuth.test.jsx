import { act, renderHook, waitFor } from '@testing-library/react';
import { useAuth } from './useAuth';

const mocks = vi.hoisted(() => ({
  clear: vi.fn(),
  getSession: vi.fn(),
  signOut: vi.fn(),
  onAuthStateChange: vi.fn(),
  authCallback: null,
}));

vi.mock('../lib/supabase', () => ({
  supabase: {
    auth: {
      getSession: mocks.getSession,
      signOut: mocks.signOut,
      onAuthStateChange: mocks.onAuthStateChange,
    },
  },
}));

vi.mock('../lib/queryClient', () => ({ queryClient: { clear: mocks.clear } }));

describe('useAuth cache isolation', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.getSession.mockResolvedValue({
      data: { session: { user: { id: 'user-a' }, access_token: 'token-a' } },
      error: null,
    });
    mocks.onAuthStateChange.mockImplementation((callback) => {
      mocks.authCallback = callback;
      return { data: { subscription: { unsubscribe: vi.fn() } } };
    });
    mocks.signOut.mockResolvedValue({ error: null });
  });

  it('clears cached data when the authenticated account changes', async () => {
    const { result } = renderHook(() => useAuth());
    await waitFor(() => expect(result.current.user?.id).toBe('user-a'));

    act(() => mocks.authCallback('SIGNED_IN', { user: { id: 'user-b' } }));

    expect(mocks.clear).toHaveBeenCalledTimes(1);
    expect(result.current.user.id).toBe('user-b');
  });

  it('does not clear the query cache on the first sign-in', async () => {
    mocks.getSession.mockResolvedValue({ data: { session: null }, error: null });
    const { result } = renderHook(() => useAuth());
    await waitFor(() => expect(result.current.loading).toBe(false));

    act(() => mocks.authCallback('SIGNED_IN', { user: { id: 'user-a' } }));

    expect(mocks.clear).not.toHaveBeenCalled();
    expect(result.current.user.id).toBe('user-a');
  });

  it('clears cached data before signing out', async () => {
    const { result } = renderHook(() => useAuth());
    await waitFor(() => expect(result.current.user?.id).toBe('user-a'));

    await act(async () => result.current.signOut());

    expect(mocks.clear).toHaveBeenCalledTimes(1);
    expect(mocks.signOut).toHaveBeenCalledTimes(1);
  });
});
