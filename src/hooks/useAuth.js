import { useState, useEffect } from 'react';
import { supabase } from '../lib/supabase';
import { queryClient } from '../lib/queryClient';

const configurationFailure = () => ({ data: null, error: new Error('Supabase authentication is not configured.') });

export const useAuth = () => {
  const [session, setSession] = useState(null);
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(Boolean(supabase));

  useEffect(() => {
    if (!supabase) {
      setLoading(false);
      return undefined;
    }
    let currentUserId = null;
    let active = true;
    const { data: { subscription } } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      const nextUserId = nextSession?.user?.id || null;
      // Login from a signed-out session has no cross-user cache to purge.
      // Clearing then races with the first protected query mounted by the
      // SIGNED_IN event and can leave its observer pending. Clear when an
      // existing authenticated identity is replaced or removed.
      if (currentUserId && currentUserId !== nextUserId) queryClient.clear();
      currentUserId = nextUserId;
      setSession(nextSession);
      setUser(nextSession?.user ?? null);
      setLoading(false);
    });
    supabase.auth.getSession().then(({ data: { session: initialSession }, error }) => {
      if (!active) return;
      if (error) console.error('Unable to read Supabase session.');
      currentUserId = initialSession?.user?.id || null;
      setSession(initialSession);
      setUser(initialSession?.user ?? null);
      setLoading(false);
    }).catch(() => {
      if (active) setLoading(false);
    });
    return () => {
      active = false;
      subscription.unsubscribe();
    };
  }, []);

  const signIn = async (email, password) => supabase
    ? supabase.auth.signInWithPassword({ email, password })
    : configurationFailure();
  const signUp = async (email, password) => supabase
    ? supabase.auth.signUp({ email, password })
    : configurationFailure();
  const signOut = async () => {
    queryClient.clear();
    return supabase ? supabase.auth.signOut() : configurationFailure();
  };
  const resetPassword = async (email) => supabase
    ? supabase.auth.resetPasswordForEmail(email, { redirectTo: `${window.location.origin}/update-password` })
    : configurationFailure();
  const updatePassword = async (newPassword) => supabase
    ? supabase.auth.updateUser({ password: newPassword })
    : configurationFailure();

  return { session, user, loading, signIn, signUp, signOut, resetPassword, updatePassword };
};
