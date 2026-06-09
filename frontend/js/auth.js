import { supabase } from './supabase.js';

export async function checkAuth() {
    const { data: { session }, error } = await supabase.auth.getSession();
    
    // If not logged in and not on login page, redirect
    if (!session && !window.location.pathname.endsWith('login.html') && window.location.pathname !== '/login') {
        window.location.href = '/login.html';
        return null;
    }
    
    // If logged in and on login page, redirect to dashboard
    if (session && (window.location.pathname.endsWith('login.html') || window.location.pathname === '/login')) {
        window.location.href = '/index.html';
        return session;
    }
    
    return session;
}

export async function login(email, password) {
    const { data, error } = await supabase.auth.signInWithPassword({
        email: email,
        password: password,
    });
    
    if (error) {
        throw error;
    }
    
    window.location.href = '/index.html';
    return data;
}

export async function signUp(email, password) {
    const { data, error } = await supabase.auth.signUp({
        email: email,
        password: password,
    });
    
    if (error) {
        throw error;
    }
    
    if (data.session) {
        window.location.href = '/index.html';
    }
    return data;
}

export async function logout() {
    const { error } = await supabase.auth.signOut();
    if (error) {
        console.error('Logout error:', error);
    }
    window.location.href = '/login.html';
}

// Automatically check auth on load
document.addEventListener('DOMContentLoaded', async () => {
    // Only block execution if we are redirecting
    await checkAuth();
});
