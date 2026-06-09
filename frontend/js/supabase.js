import { createClient } from 'https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2/+esm'

const supabaseUrl = 'https://cccsvrfqlnapjifnaykp.supabase.co'
const supabaseAnonKey = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImNjY3N2cmZxbG5hcGppZm5heWtwIiwicm9sZSI6ImFub24iLCJpYXQiOjE3ODA5MTAyNTUsImV4cCI6MjA5NjQ4NjI1NX0.KJ2Jibb6EJ2VFEPK0PaDZbujfOBohveLMWESlTJkR94'

export const supabase = createClient(supabaseUrl, supabaseAnonKey)
