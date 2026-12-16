import { createClient } from '@supabase/supabase-js';

const { SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, TARGET_USER_EMAIL, TARGET_USER_PASSWORD } = process.env;
const required = {
  SUPABASE_URL,
  SUPABASE_SERVICE_ROLE_KEY,
  TARGET_USER_EMAIL,
  TARGET_USER_PASSWORD,
};
const missing = Object.entries(required).filter(([, value]) => !value).map(([name]) => name);

if (missing.length) {
  console.error(`Missing required environment variables: ${missing.join(', ')}`);
  process.exit(1);
}

if (!SUPABASE_URL.startsWith('https://')) {
  console.error('SUPABASE_URL must use https://');
  process.exit(1);
}

const supabase = createClient(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, {
  auth: { autoRefreshToken: false, persistSession: false },
});

async function setupUser() {
  const { data: usersData, error: listError } = await supabase.auth.admin.listUsers();
  if (listError) throw listError;

  const existingUser = usersData.users.find((user) => user.email === TARGET_USER_EMAIL);
  const result = existingUser
    ? await supabase.auth.admin.updateUserById(existingUser.id, {
      password: TARGET_USER_PASSWORD,
      email_confirm: true,
    })
    : await supabase.auth.admin.createUser({
      email: TARGET_USER_EMAIL,
      password: TARGET_USER_PASSWORD,
      email_confirm: true,
    });

  if (result.error) throw result.error;
  console.info(existingUser ? 'Target account updated.' : 'Target account created.');
}

setupUser().catch((error) => {
  console.error('Account setup failed:', error.message);
  process.exitCode = 1;
});
