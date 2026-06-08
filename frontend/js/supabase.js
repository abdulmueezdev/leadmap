import { createClient } from 'https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2/+esm'

const supabaseUrl = 'https://cccsvrfqlnapjifnaykp.supabase.co'
const supabaseAnonKey = 'YOUR_SUPABASE_ANON_KEY' // Replace with actual anon key

export const supabase = createClient(supabaseUrl, supabaseAnonKey)
