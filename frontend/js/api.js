import { supabase } from './supabase.js';

const API_BASE = 'http://localhost:8000/v1';

async function getAuthHeaders() {
    const { data: { session } } = await supabase.auth.getSession();
    if (!session) throw new Error("No active session");
    
    return {
        'Authorization': `Bearer ${session.access_token}`,
        'Content-Type': 'application/json'
    };
}

export async function apiFetch(endpoint, options = {}) {
    try {
        const headers = await getAuthHeaders();
        const response = await fetch(`${API_BASE}${endpoint}`, {
            ...options,
            headers: {
                ...headers,
                ...options.headers
            }
        });

        // Handle 204 No Content
        if (response.status === 204) {
            return { data: null, meta: null, errors: null };
        }

        const json = await response.json();

        if (!response.ok) {
            // Check for our standard envelope error format
            if (json.errors && json.errors.length > 0) {
                throw new Error(json.errors[0].message || 'An API error occurred');
            }
            throw new Error(json.detail || 'An API error occurred');
        }

        return json;
    } catch (error) {
        console.error(`API Error on ${endpoint}:`, error);
        throw error;
    }
}
