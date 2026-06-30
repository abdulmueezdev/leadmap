import { createClient } from '@supabase/supabase-js';

const supabaseUrl = 'https://cccsvrfqlnapjifnaykp.supabase.co';
const serviceRoleKey = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImNjY3N2cmZxbG5hcGppZm5heWtwIiwicm9sZSI6InNlcnZpY2Vfcm9sZSIsImlhdCI6MTc4MDkxMDI1NSwiZXhwIjoyMDk2NDg2MjU1fQ.LkDXVFD1CM2W0849Gjrj1bkUOcu4UDPdSYS3b-60YUw';

const supabase = createClient(supabaseUrl, serviceRoleKey, {
  auth: {
    autoRefreshToken: false,
    persistSession: false
  }
});

async function setupUser() {
  const email = 'abdulmueezshahid550@gmail.com';
  const password = '123456';

  console.log(`Setting up user ${email}...`);

  // First check if the user exists by trying to list users
  const { data: usersData, error: listError } = await supabase.auth.admin.listUsers();
  
  if (listError) {
    console.error('Error listing users:', listError);
    return;
  }

  const existingUser = usersData.users.find(u => u.email === email);

  if (existingUser) {
    console.log('User exists. Updating password and confirming email...');
    const { data, error } = await supabase.auth.admin.updateUserById(
      existingUser.id,
      { password: password, email_confirm: true }
    );
    if (error) {
      console.error('Failed to update user:', error);
    } else {
      console.log('Successfully updated user password to 123456 and confirmed email.');
    }
  } else {
    console.log('User does not exist. Creating user...');
    const { data, error } = await supabase.auth.admin.createUser({
      email: email,
      password: password,
      email_confirm: true
    });
    
    if (error) {
      console.error('Failed to create user:', error);
    } else {
      console.log('Successfully created user with password 123456 and confirmed email.');
    }
  }
}

setupUser();
